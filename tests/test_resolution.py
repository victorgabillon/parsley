"""Presence and input sources must survive composition and typed construction."""

import argparse
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from unittest.mock import patch

import pytest
import yaml

from parsley import (
    Parsley,
    Source,
    create_parsley,
    make_partial_dataclass_with_optional_paths,
)
from parsley.logger import get_parsley_logger
from parsley.resolution import PresenceTrackingError, UnknownConfigKeyError


@dataclass(frozen=True, slots=True)
class Rollout:
    """The distinction used by Bootstrap's rollout/resume inputs."""

    max_extra_steps: int | None = 2
    stop_on_existing_node: bool = True


@dataclass(frozen=True, slots=True, kw_only=True)
class Launch:
    """A frozen nested input, without any experiment lifecycle operations."""

    rollout: Rollout = field(default_factory=Rollout)
    seed: int = 0
    label: str | None = "default"


@pytest.mark.parametrize("value", [None, 0, 64, 2])
@pytest.mark.parametrize("source", ["cli", "yaml", "extra"])
def test_horizon_presence_across_sources(
    tmp_path: Path, source: str, value: int | None
) -> None:
    """Explicit null, zero and even the default differ from omission."""
    parser = create_parsley(Launch, allow_cli_none=True)
    omitted = parser.parse_result(argv=[])
    assert omitted.configuration.rollout.max_extra_steps == 2
    assert "rollout.max_extra_steps" not in omitted.provided
    assert omitted.sources["rollout.max_extra_steps"] == Source("default")
    data = {"rollout": {"max_extra_steps": value}}
    if source == "cli":
        result = parser.parse_result(
            argv=["--rollout.max_extra_steps", "none" if value is None else str(value)]
        )
    elif source == "extra":
        result = parser.parse_result(argv=[], extra_args=data)
    else:
        path = tmp_path / "experiment.yaml"
        path.write_text(yaml.safe_dump(data))
        result = parser.parse_result(argv=[], config_file_path=str(path))
        assert result.sources["rollout.max_extra_steps"].location == str(path)
    assert result.configuration.rollout.max_extra_steps == value
    assert "rollout.max_extra_steps" in result.provided
    assert result.sources["rollout.max_extra_steps"].kind == source
    assert result.sources["rollout.stop_on_existing_node"] == Source("default")
    # Earlier receipts remain independent of subsequent parsing.
    assert omitted.provided == frozenset()


def test_sources_follow_precedence_and_subtree_replacement(tmp_path: Path) -> None:
    """Overrides record their layer even when equal to defaults or lower sources."""
    path = tmp_path / "recipe.yaml"
    path.write_text(
        "rollout:\n  max_extra_steps: 64\n  stop_on_existing_node: true\nseed: 9\n"
    )
    parser = create_parsley(Launch)
    result = parser.parse_result(
        argv=[
            "--config_file_name",
            str(path),
            "--seed",
            "0",
            "--rollout.stop_on_existing_node",
            "false",
        ],
        extra_args={"seed": 0},
    )
    assert result.configuration == Launch(rollout=Rollout(64, False), seed=0)
    assert result.sources == {
        "rollout.max_extra_steps": Source("yaml", str(path)),
        "rollout.stop_on_existing_node": Source("cli"),
        "seed": Source("extra"),
        "label": Source("default"),
    }
    assert "config_file_name" not in result.provided
    with pytest.raises(TypeError):
        result.sources["seed"] = Source("default")  # type: ignore[index]

    @dataclass
    class OptionalRoot:
        """A branch can be removed entirely by an explicit null."""

        rollout: Rollout | None = None

    result = create_parsley(OptionalRoot).parse_result(
        argv=["--rollout.max_extra_steps", "64"], extra_args={"rollout": None}
    )
    assert result.configuration.rollout is None
    assert result.sources == {"rollout": Source("extra")}
    assert result.provided == {"rollout"}


def test_empty_values_and_false_are_not_missing(tmp_path: Path) -> None:
    """Empty CLI lists, YAML lists/mappings and programmatic values are explicit."""

    @dataclass
    class Config:
        """Collections remain atomic values except for the existing dict merge."""

        items: list[int] = field(default_factory=lambda: [1])
        weights: dict[str, int] = field(default_factory=lambda: {"old": 1})
        enabled: bool = True
        text: str = "default"

    cli = argparse.ArgumentParser(argument_default=argparse.SUPPRESS)
    cli.add_argument("--items", nargs="*", type=int)
    cli.add_argument("--enabled", action=argparse.BooleanOptionalAction)
    cli.add_argument("--text")
    path = tmp_path / "values.yaml"
    path.write_text("weights: {}\nitems: [2]\n")
    result = Parsley(cli, Config).parse_result(
        argv=["--items", "--no-enabled", "--text", ""], config_file_path=str(path)
    )
    assert result.configuration == Config([], {}, False, "")
    assert result.provided == {"items", "weights", "enabled", "text"}
    assert result.sources["weights"] == Source("yaml", str(path))
    assert result.sources["items"] == Source("cli")
    # Empty dicts preserve lower-layer entries under existing recursive merging.
    assert (
        Parsley(cli, Config)
        .parse_result(argv=[], extra_args={"weights": {}})
        .configuration.weights
        == {}
    )


def test_custom_parser_is_single_pass_and_not_modified(tmp_path: Path) -> None:
    """Aliases, equals syntax, response files and explicit defaults need no scan."""

    class RecipeParser(argparse.ArgumentParser):
        """Match the operator's shlex response-file convention."""

        def convert_arg_line_to_args(self, arg_line: str) -> list[str]:
            """Read comments and quoted native option spellings."""
            import shlex

            return shlex.split(arg_line, comments=True)

    parser = RecipeParser(
        argument_default=argparse.SUPPRESS,
        fromfile_prefix_chars="@",
        allow_abbrev=False,
    )
    parser.add_argument("--seed", "-s", type=int)
    recipe = tmp_path / "experiment.args"
    recipe.write_text("-s 0 # supplied default\n")
    wrapper = Parsley(parser, Launch)
    before = parser.format_help()
    with patch.object(
        parser, "parse_known_args", wraps=parser.parse_known_args
    ) as parse:
        result = wrapper.parse_result(argv=[f"@{recipe}", "--outer", "--", "--seed=64"])
    assert parse.call_count == 1
    assert result.sources["seed"] == Source("cli")
    assert result.remaining == ("--outer", "--", "--seed=64")
    assert parser.format_help() == before
    assert wrapper.parse_result(argv=[]).provided == frozenset()
    assert wrapper.parse_result(argv=["--seed=0"]).provided == {"seed"}


def test_foreign_defaults_require_explicit_adoption() -> None:
    """Keep legacy argparse defaults, but never misreport them as supplied."""
    cli = argparse.ArgumentParser()
    cli.add_argument("--seed", type=int, default=9)
    parser = Parsley(cli, Launch)
    assert parser.parse_arguments(argv=[]).seed == 9
    with pytest.raises(PresenceTrackingError, match=r"seed.*SUPPRESS|SUPPRESS.*seed"):
        parser.parse_result(argv=["--seed", "9"])
    assert cli.parse_args([]).seed == 9


def test_explicit_none_requires_no_foreign_default_guessing() -> None:
    """The ordinary entrypoint also preserves null when argparse suppresses absence."""
    cli = argparse.ArgumentParser(argument_default=argparse.SUPPRESS)
    cli.add_argument("--label", type=lambda _: None)
    assert Parsley(cli, Launch).parse_arguments(argv=["--label", "none"]).label is None
    assert (
        create_parsley(Launch).parse_arguments(argv=["--label", "none"]).label == "none"
    )
    assert (
        create_parsley(Launch, allow_cli_none=True)
        .parse_arguments(argv=["--label", "none"])
        .label
        is None
    )


@pytest.mark.parametrize("source", ["yaml", "extra", "nested_yaml"])
def test_strict_keys_keep_path_and_source(tmp_path: Path, source: str) -> None:
    """Typos fail before unknown values vanish, including nested preset files."""
    path = tmp_path / "bad.yaml"
    parser = create_parsley(Launch, strict_config=True)
    with pytest.raises(UnknownConfigKeyError) as error:
        if source == "extra":
            parser.parse_result(argv=[], extra_args={"rollout": {"max_extra_step": 64}})
        elif source == "yaml":
            path.write_text("rollout:\n  max_extra_step: 64\n")
            parser.parse_result(argv=[], config_file_path=str(path))
        else:
            path.write_text("max_extra_step: 64\n")
            parser.parse_result(argv=["--rollout_path_to_yaml_file", str(path)])
    assert "max_extra_step" in str(error.value)
    assert "max_extra_steps" in str(error.value)
    notes = " ".join(error.value.__notes__)
    assert ("extra_args" if source == "extra" else str(path)) in notes
    assert (
        create_parsley(Launch).parse_arguments(argv=[], extra_args={"unknown": 1})
        == Launch()
    )


def test_library_logging_does_not_reconfigure_application(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Parser construction and local verbosity never edit shared handler levels."""
    shared = get_parsley_logger()
    application = logging.Logger("application", logging.WARNING)  # noqa: LOG001 - isolated test logger
    handler = logging.StreamHandler()
    handler.setLevel(logging.ERROR)
    application.addHandler(handler)
    shared_before = (shared.level, tuple((id(h), h.level) for h in shared.handlers))
    create_parsley(Launch, logger=application, verbosity=logging.DEBUG).parse_arguments(
        argv=[]
    )
    create_parsley(Launch).parse_arguments(argv=[])
    assert application.level == logging.WARNING
    assert handler.level == logging.ERROR
    assert shared_before == (
        shared.level,
        tuple((id(h), h.level) for h in shared.handlers),
    )
    assert capsys.readouterr() == ("", "")


def test_result_does_not_evaluate_overridden_factories_or_repeat_hooks() -> None:
    """Provenance is derived from inputs, never a speculative default instance."""
    calls = []

    def factory() -> int:
        calls.append("factory")
        return 2

    @dataclass(frozen=True, slots=True)
    class Config:
        """Frozen constructor effects remain exactly once."""

        value: int = field(default_factory=factory)

        def __post_init__(self) -> None:
            """Record actual construction."""
            calls.append("constructor")

    parser = create_parsley(Config)
    assert parser.parse_result(argv=["--value", "2"]).provided == {"value"}
    assert calls == ["constructor"]
    calls.clear()
    assert parser.parse_result(argv=[]).sources["value"] == Source("default")
    assert calls == ["factory", "constructor"]


def test_generated_aliases_and_help_survive_schema_transforms() -> None:
    """The field's CLI documentation and aliases are defined only once."""

    @dataclass(frozen=True, slots=True)
    class Config:
        """A required path with an existing hyphenated spelling."""

        work_dir: Path = field(
            metadata={
                "aliases": ("--work-dir", "-w"),
                "description": "Read-only experiment directory",
            }
        )

    parser = create_parsley(Config)
    assert "Read-only experiment directory" in parser.parser.format_help()
    for spelling in ("--work_dir", "--work-dir", "-w"):
        result = parser.parse_result(argv=[spelling, "my experiment"], strict=True)
        assert result.configuration.work_dir == Path("my experiment")
        assert result.provided == {"work_dir"}


def test_subcommand_and_required_nullable_destinations() -> None:
    """A real subparser owns its boundary, including required nullable options."""

    @dataclass(frozen=True, slots=True)
    class Config:
        """Raw routed input for a harmless inspection command."""

        command: str
        horizon: int | None

    parser = argparse.ArgumentParser(argument_default=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest="command", required=True)
    child = commands.add_parser("inspect")
    child.add_argument(
        "--horizon",
        required=True,
        type=lambda token: None if token == "none" else int(token),
    )
    result = Parsley(parser, Config).parse_result(
        argv=["inspect", "--horizon", "none"], strict=True
    )
    assert result.configuration == Config("inspect", None)
    assert result.provided == {"command", "horizon"}
    assert all(source.kind == "cli" for source in result.sources.values())


def test_result_with_cli_disabled_preserves_unconsumed_tokens() -> None:
    """No CLI validation or help processing is performed when disabled."""
    parser = create_parsley(Launch, should_parse_command_line_arguments=False)
    result = parser.parse_result(
        argv=["--help", "--seed", "broken"], extra_args={"seed": 0}, strict=True
    )
    assert result.remaining == ("--help", "--seed", "broken")
    assert result.provided == {"seed"}


def test_invalid_type_keeps_expected_type_field_and_file(tmp_path: Path) -> None:
    """Source context augments existing conversion diagnostics and exception types."""
    from parsley.utils import FieldUnionParsingError

    path = tmp_path / "invalid.yaml"
    path.write_text("seed: [not_an_integer]\n")
    with pytest.raises(FieldUnionParsingError) as error:
        create_parsley(Launch).parse_result(argv=[], config_file_path=str(path))
    assert "seed" in str(error.value)
    assert "int" in str(error.value)
    assert str(path) in " ".join(error.value.__notes__)


@pytest.mark.parametrize("data", [[], [1], "scalar"])
def test_yaml_requires_mapping(tmp_path: Path, data: object) -> None:
    """A falsy nonmapping must not silently turn into default configuration."""
    path = tmp_path / "invalid-shape.yaml"
    path.write_text(yaml.safe_dump(data))
    with pytest.raises(TypeError, match="configuration mapping") as error:
        create_parsley(Launch).parse_arguments(argv=[], config_file_path=str(path))
    assert str(path) in " ".join(error.value.__notes__)


def test_strict_keys_respect_literal_discriminator() -> None:
    """A key belonging only to an unselected union arm must not disappear."""

    @dataclass
    class A:
        """First union alternative."""

        kind: Literal["a"]
        left: int = 0

    @dataclass
    class B:
        """Second union alternative."""

        kind: Literal["b"]
        right: int = 1

    @dataclass
    class Config:
        """Tagged nested configuration."""

        child: A | B

    parser = create_parsley(Config, strict_config=True)
    assert parser.parse_result(
        argv=[], extra_args={"child": {"kind": "b", "right": 4}}
    ).configuration.child == B("b", 4)
    with pytest.raises(UnknownConfigKeyError, match=r"child\.left"):
        parser.parse_result(argv=[], extra_args={"child": {"kind": "b", "left": 4}})


@pytest.mark.parametrize(
    "data", [{"child": None, "child.value": 1}, {"child.value": 1, "child": None}]
)
def test_conflicting_dotted_paths_refuse_in_both_orders(
    data: dict[str, object],
) -> None:
    """A parent scalar and child assignment cannot silently overwrite one another."""
    from parsley.utils import unflatten

    with pytest.raises(TypeError, match="Conflicting configuration paths"):
        unflatten(data)


def test_extra_file_selection_preserves_precedence_and_legacy_diagnostic(
    tmp_path: Path,
) -> None:
    """Programmatic file selection wins over CLI without becoming a config field."""
    first = tmp_path / "first.yaml"
    second = tmp_path / "second.yaml"
    first.write_text("seed: 1\n")
    second.write_text("seed: 2\n")
    parser = create_parsley(Launch, strict_config=True)
    result = parser.parse_result(
        argv=["--config_file_name", str(first)],
        extra_args={"config_file_name": str(second)},
    )
    assert result.configuration.seed == 2
    assert result.sources["seed"] == Source("yaml", str(second))
    assert "config_file_name" not in result.provided
    assert parser.merged_args["config_file_name"] == str(second)


@pytest.mark.parametrize("source", ["cli", "partial"])
def test_init_false_field_before_required_input(source: str) -> None:
    """An ordinary non-input field must not become a positional default."""
    calls: list[int] = []

    @dataclass
    class DerivedFirst:
        """A valid field order with a derived value and a required input."""

        derived: int = field(default=0, init=False)
        required: int

        def __post_init__(self) -> None:
            """Compute the derived value once after composition."""
            self.derived = self.required * 2
            calls.append(self.required)

    parser = create_parsley(DerivedFirst)
    extra = (
        make_partial_dataclass_with_optional_paths(DerivedFirst)(required=3)
        if source == "partial"
        else None
    )
    result = parser.parse_arguments(
        argv=["--required", "3"] if source == "cli" else [], extra_args=extra
    )
    assert result.required == 3
    assert result.derived == 6
    assert calls == [3]


def test_nested_alias_does_not_duplicate_overwrite_alias() -> None:
    """An alias belongs to its ordinary field, not generated overwrite paths."""

    @dataclass
    class Child:
        """Nested input with one canonical alias."""

        value: int = field(default=1, metadata={"aliases": ("-v",)})
        sibling: int = 2

    @dataclass
    class Root:
        """Root exposing generated ordinary and overwrite paths."""

        child: Child = field(default_factory=Child)

    parser = create_parsley(Root)
    assert parser.parse_arguments(argv=["-v", "3"]).child == Child(3, 2)
    assert parser.parse_arguments(argv=["--child_overwrite.value", "4"]).child == Child(
        4, 2
    )


@pytest.mark.parametrize(
    "other_provider", ["same_parser", "inactive_child", "defaults"]
)
def test_shared_destination_preserves_legacy_none_omission(
    other_provider: str,
) -> None:
    """A suppressed action cannot make a different action's None default explicit."""
    cli = argparse.ArgumentParser()
    cli.add_argument("--label", default=None)
    if other_provider == "same_parser":
        cli.add_argument("--other-label", dest="label", default=argparse.SUPPRESS)
    elif other_provider == "inactive_child":
        child = cli.add_subparsers().add_parser("child")
        child.add_argument("--label", default=argparse.SUPPRESS)
    else:
        cli.set_defaults(label=None)
    parser = Parsley(cli, Launch)
    assert parser.parse_arguments(argv=[]).label == "default"
    assert parser.parse_arguments(argv=["--label", "value"]).label == "value"
    with pytest.raises(PresenceTrackingError):
        parser.parse_result(argv=[])
