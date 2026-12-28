"""Inspection observes real resolution without exposing secrets or repeating work."""

import argparse
import logging
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Literal
from unittest.mock import patch

import pytest

from parsley import InspectionError, Parsley, Source, create_parsley


@dataclass
class Child:
    """A branch with falsy values and sensitive metadata."""

    x: int = 3
    y: int = 4
    token: str = "default-secret"
    label: str = field(default="metadata-secret", metadata={"sensitive": True})


@dataclass
class Config:
    """A defaulted configuration."""

    child: Child | None = field(default_factory=Child)
    enabled: bool = True
    items: list[int] = field(default_factory=list)


def test_nested_origins_overwrites_and_redaction(tmp_path: Path) -> None:
    """Nested files and each overwritten input remain distinguishable."""
    child = tmp_path / "child.yaml"
    child.write_text("x: 7\ntoken: file-secret\n")
    root = tmp_path / "root.yaml"
    root.write_text(f"child_path_to_yaml_file: {child}\nchild_overwrite:\n  x: 8\n")
    parser = create_parsley(Config)
    result = parser.parse_result(
        argv=["--child.x", "9", "--enabled", "false"],
        config_file_path=str(root),
        extra_args={"child": {"x": 0, "token": "extra-secret"}},
        inspect=True,
    )
    assert result.configuration.child == Child(x=0, token="extra-secret")
    assert result.sources["child.x"] == Source("extra")
    assert result.history is not None
    contributions = result.history["child.x"]
    assert [item.value for item in contributions] == [7, 8, 9, 0]
    assert contributions[0].source == Source("yaml", str(child))
    assert contributions[0].via == (Source("yaml", str(root)),)
    assert [item.source.kind for item in contributions] == [
        "yaml",
        "yaml",
        "cli",
        "extra",
    ]
    text = result.explain()
    assert "child.x = 0" in text
    assert str(child) in text
    assert "enabled = false" in text
    assert "secret" not in text
    assert "secret" not in repr(result.history)
    assert "secret" not in repr(result)
    assert result.as_dict()["configuration"]["child"]["token"] == "<redacted>"
    # A previous receipt remains stable when the same parser handles another call.
    parser.parse_arguments(argv=[], extra_args={"child": None})
    assert result.explain() == text


def test_actual_merge_grouping_keeps_resurrected_yaml_origin(tmp_path: Path) -> None:
    """YAML + (CLI + extra) differs from sequential layer replacement."""
    root = tmp_path / "root.yaml"
    root.write_text("child:\n  x: 1\n")
    cli = argparse.ArgumentParser(argument_default=argparse.SUPPRESS)
    cli.add_argument("--clear-child", dest="child", action="store_const", const=None)
    result = Parsley(cli, Config).parse_result(
        argv=["--clear-child"],
        config_file_path=str(root),
        extra_args={"child": {"y": 2}},
        inspect=True,
    )
    assert result.configuration.child == Child(x=1, y=2)
    assert result.sources["child.x"] == Source("yaml", str(root))
    assert result.sources["child.y"] == Source("extra")
    assert result.history is not None
    assert result.history["child"][0].value is None


def test_default_preset_origin_and_constructor_normalization(tmp_path: Path) -> None:
    """Default-selected presets are read once and hooks own final values."""
    preset_file = tmp_path / "preset.yaml"
    preset_file.write_text("x: 5\n")
    calls: list[str] = []

    class Preset(Enum):
        """A real YAML provider."""

        STANDARD = "standard"

        def get_yaml_file_path(self) -> str:
            """Return the file while counting actual provider execution."""
            calls.append("preset")
            return str(preset_file)

    @dataclass
    class Normalized:
        """The constructor normalizes supplied data and creates derived state."""

        x: int = 3
        derived: int = field(init=False)

        def __post_init__(self) -> None:
            calls.append("hook")
            self.x += 1
            self.derived = self.x * 2

    @dataclass
    class Root:
        """A provider default is evaluated only if needed."""

        child: Normalized | Preset = Preset.STANDARD

    result = create_parsley(Root).parse_result(argv=[], inspect=True)
    assert calls == ["preset", "hook"]
    assert result.configuration.child == Normalized(5)
    assert result.history is not None
    assert result.history["child.x"][0].value == 5
    assert result.history["child.x"][0].source == Source("preset", str(preset_file))
    assert result.history["child.x"][0].via == (Source("default"),)
    assert result.as_dict()["fields"]["child.x"]["value"] == 6
    assert result.as_dict()["fields"]["child.derived"]["source"]["kind"] == "derived"


def test_inspection_never_evaluates_overridden_factory() -> None:
    """History cannot discover a discarded factory's hypothetical output."""
    calls: list[str] = []

    def factory() -> Child:
        calls.append("factory")
        return Child(x=99)

    @dataclass
    class Root:
        """Use a custom parent factory."""

        child: Child = field(default_factory=factory)

    result = create_parsley(Root).parse_result(
        argv=[], extra_args={"child": {"x": 0}}, inspect=True
    )
    assert calls == []
    assert result.configuration.child.x == 0
    assert result.as_dict()["fields"]["child.y"]["source"]["kind"] == "default"


def test_redaction_covers_ancestors_custom_objects_and_repr_fields() -> None:
    """Neither history nor rendering invokes an arbitrary object's repr."""

    class Opaque:
        """A payload which must never be formatted as arbitrary user code."""

        def __repr__(self) -> str:
            pytest.fail("raw repr invoked")

    @dataclass
    class Root:
        """A custom payload and private field."""

        payload: Any = None
        private: str = field(default="hidden", repr=False)
        child: Child = field(default_factory=Child)

    result = create_parsley(
        Root, should_parse_command_line_arguments=False
    ).parse_result(
        extra_args={"payload": Opaque(), "child": {"x": 0}},
        inspect=True,
        redact=["child"],
    )
    view = result.as_dict()
    assert view["configuration"] == {
        "payload": "<Opaque>",
        "private": "<redacted>",
        "child": "<redacted>",
    }
    assert "hidden" not in result.explain()
    assert "child.x =" not in result.explain()


@pytest.mark.parametrize("mode", ["extra", "yaml", "cli", "unknown", "hook"])
def test_invalid_inspection_is_value_free(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], mode: str
) -> None:
    """Safe inspection diagnostics never echo invalid values, causes or CLI text."""

    @dataclass
    class Root:
        """A field with a domain refusal."""

        count: int = 0

        def __post_init__(self) -> None:
            if self.count == 11:
                message = "secret-hook-value"
                raise ValueError(message)

    parser = create_parsley(Root, strict_config=True)
    kwargs: dict[str, Any] = {"argv": [], "inspect": True}
    if mode == "yaml":
        path = tmp_path / "input.yaml"
        path.write_text("count: [secret-input\n")
        kwargs["config_file_path"] = str(path)
    elif mode == "cli":
        kwargs["argv"] = ["--count", "secret-input"]
    else:
        kwargs["extra_args"] = {
            "wrong" if mode == "unknown" else "count": 11
            if mode == "hook"
            else "secret-input"
        }
    with pytest.raises(InspectionError) as caught:
        parser.parse_result(**kwargs)
    assert "secret" not in str(caught.value)
    assert "secret" not in capsys.readouterr().err
    assert caught.value.__suppress_context__
    assert parser._inspection is None  # pylint: disable=protected-access


def test_inspection_suppresses_value_logs_and_plain_parse_does_not_collect(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Inspection is demand-driven; logger configuration remains application-owned."""
    logger = logging.getLogger("inspection-test")
    parser = create_parsley(Config, logger=logger)
    with caplog.at_level(logging.INFO, logger=logger.name):
        parser.parse_result(argv=[], inspect=True)
    assert "secret" not in caplog.text
    with patch(
        "parsley.parser._Inspection", side_effect=AssertionError("collector created")
    ):
        result = parser.parse_result(argv=[])
        assert result.history is None
        assert parser.parse_arguments(argv=[]).child is not None


@pytest.mark.parametrize("value", [None, False, 0, "", [], {}])
def test_explicit_empty_values_survive_inspection(value: Any) -> None:
    """Presence never depends on truthiness or equality to a default."""

    @dataclass
    class Root:
        """An atomic input for each explicit value."""

        value: Any = "default"

    result = create_parsley(
        Root, should_parse_command_line_arguments=False
    ).parse_result(extra_args={"value": value}, inspect=True)
    assert result.configuration.value == value
    assert result.provided == {"value"}
    assert result.as_dict()["configuration"]["value"] == value


def test_redaction_in_discarded_union_arm(tmp_path: Path) -> None:
    """The selected arm cannot unmask sensitive fields from a lower source."""

    @dataclass
    class A:
        """An arm carrying confidential metadata."""

        kind: Literal["a"] = "a"
        value: str = field(default="", metadata={"sensitive": True})

    @dataclass
    class B:
        """A different arm with an ordinary same-named field."""

        kind: Literal["b"] = "b"
        value: str = "public"

    @dataclass
    class Root:
        """An ordered discriminated union."""

        child: A | B = field(default_factory=A)

    path = tmp_path / "input.yaml"
    path.write_text("child:\n  kind: a\n  value: hidden-secret\n")
    result = create_parsley(Root).parse_result(
        argv=[],
        config_file_path=str(path),
        extra_args={"child": {"kind": "b"}},
        inspect=True,
    )
    assert isinstance(result.configuration.child, B)
    assert "hidden-secret" not in result.explain()
    assert "hidden-secret" not in repr(result.history)
    assert result.as_dict()["configuration"]["child"]["value"] == "<redacted>"


def test_redacted_yaml_winner_and_collapsed_parent_sources(tmp_path: Path) -> None:
    """Removing source locations must not mislabel selected secret inputs."""
    path = tmp_path / "input.yaml"
    path.write_text("child:\n  token: confidential\n  x: 1\n")
    result = create_parsley(Config).parse_result(
        argv=[], config_file_path=str(path), inspect=True
    )
    token = result.as_dict()["fields"]["child.token"]
    assert token["history"][-1]["selected"] is True
    assert token["history"][-1]["source"]["location"] is None
    assert (
        result.as_dict(redact=["child"])["fields"]["child"]["source"]["kind"] == "mixed"
    )


@pytest.mark.parametrize("key", ["confidential-input", "confidential.input"])
def test_unknown_key_diagnostic_does_not_echo_user_supplied_key(key: str) -> None:
    """An invalid key can contain sensitive text just like an invalid value."""
    with pytest.raises(InspectionError) as caught:
        create_parsley(Config, strict_config=True).parse_result(
            argv=[], extra_args={key: 0}, inspect=True
        )
    assert "confidential" not in str(caught.value)
    assert caught.value.path == ""


@pytest.mark.parametrize(
    "argv", [["--count", "confidential"], [], ["--unknown", "confidential"]]
)
def test_inspection_cli_errors_restore_argparse_without_stderr(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """Use argparse exception mode for known, required and unknown input errors."""

    @dataclass
    class Required:
        """A required argument exercises argparse's required-field checks."""

        count: int

    cli = argparse.ArgumentParser(argument_default=argparse.SUPPRESS)
    cli.add_argument("--count", type=int, required=True)
    parser = Parsley(cli, Required)
    with pytest.raises(InspectionError):
        parser.parse_result(argv=argv, strict=True, inspect=True)
    assert capsys.readouterr().err == ""
    assert parser.parser.exit_on_error is True
    with pytest.raises(SystemExit) as caught:
        parser.parse_arguments(argv=argv, strict=True)
    assert caught.value.code == 2


def test_inspection_preserves_constructor_stderr_and_exit(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Application side effects retain their identity outside CLI conversion."""

    @dataclass
    class Exiting:
        """A user constructor owns its process exit and stderr."""

        def __post_init__(self) -> None:
            print("application message", file=sys.stderr)
            raise SystemExit(7)

    parser = create_parsley(Exiting)
    with pytest.raises(SystemExit) as caught:
        parser.parse_result(argv=[], inspect=True)
    assert caught.value.code == 7
    assert capsys.readouterr().err == "application message\n"
    assert parser.parser.exit_on_error is True
    assert parser._inspection is None  # pylint: disable=protected-access


def test_inspection_restores_subparser_cli_modes() -> None:
    """Nested parser conversion is silent and every original mode is restored."""

    @dataclass
    class Root:
        """The subparser supplies one schema field."""

        count: int = 0

    cli = argparse.ArgumentParser(argument_default=argparse.SUPPRESS)
    commands = cli.add_subparsers()
    child = commands.add_parser(
        "run", aliases=["alias"], argument_default=argparse.SUPPRESS
    )
    child.add_argument("--count", type=int)
    parser = Parsley(cli, Root)
    with pytest.raises(InspectionError):
        parser.parse_result(argv=["alias", "--count", "confidential"], inspect=True)
    assert cli.exit_on_error is True
    assert child.exit_on_error is True


def test_default_hook_values_do_not_fabricate_input_history() -> None:
    """Final defaults stay visible without inventing post-constructor inputs."""

    @dataclass
    class Normalized:
        """Constructor normalization is separate from input history."""

        count: int = 3

        def __post_init__(self) -> None:
            self.count += 1

    result = create_parsley(Normalized).parse_result(argv=[], inspect=True)
    assert result.history == {}
    entry = result.as_dict()["fields"]["count"]
    assert entry["value"] == 4
    assert entry["source"]["kind"] == "default"
    assert entry["history"] == []


@pytest.mark.parametrize("container", ["list", "dict"])
def test_container_metadata_redacts_discarded_mapping_inputs(
    tmp_path: Path, container: str
) -> None:
    """An overwritten untyped container cannot leak a nested sensitive field."""

    @dataclass
    class Credential:
        """The schema marks a secret whose name alone is not sensitive."""

        pin: str = field(metadata={"sensitive": True})

    @dataclass
    class Root:
        """Containers retain their existing construction/atomic-history contract."""

        children: list[Credential] | dict[str, Credential]

    path = tmp_path / "input.yaml"
    if container == "list":
        path.write_text("children: [{pin: confidential}]\n")
        winning: Any = [Credential("public")]
    else:
        path.write_text("children: {first: {pin: confidential}}\n")
        winning = {"first": Credential("public")}
    result = create_parsley(Root).parse_result(
        argv=[],
        config_file_path=str(path),
        extra_args={"children": winning},
        inspect=True,
    )
    assert "confidential" not in repr(result.history)
    assert "confidential" not in result.explain()
    assert "public" not in result.explain()


def test_constructor_error_does_not_expose_arbitrary_path() -> None:
    """Only Parsley's known schema positions belong in safe diagnostics."""

    @dataclass
    class Root:
        """A constructor error may carry arbitrary application attributes."""

        count: int = 0

        def __post_init__(self) -> None:
            error = ValueError("confidential")
            error.path = "confidential.path"  # type: ignore[attr-defined]
            raise error

    with pytest.raises(InspectionError) as caught:
        create_parsley(Root).parse_result(argv=[], inspect=True)
    assert caught.value.path == ""
    assert caught.value.source == Source("derived")
    assert "confidential" not in str(caught.value)
