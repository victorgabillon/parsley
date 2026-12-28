"""Isolated consumer input fixtures; no Chipiron imports or scientific execution.

CLI shapes and Random/Gui_Human YAML come from Chipiron 38428d7e, inspected
2026-12-28. These are bounded parser comparisons, not installed consumer tests.
"""

import argparse
import os
import shlex
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

import pytest

from parsley import (
    Parsley,
    Source,
    create_parsley,
    make_partial_dataclass_with_optional_paths,
)


@dataclass(frozen=True, slots=True)
class GrowthInputs:
    """The real growth recap input fields, now allowed to be frozen."""

    work_dir: Path
    worker_max_cycles: str | None = None
    force_rich: bool = False
    force_plain: bool = False


def growth_parser() -> argparse.ArgumentParser:
    """Retain growth_recap.main's argparse declarations and invocation-time env."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument(
        "--worker-max-cycles",
        default=os.environ.get("MORPION_GROWTH_WORKER_MAX_CYCLES"),
    )
    parser.add_argument("--rich", action="store_true", dest="force_rich")
    parser.add_argument("--no-rich", action="store_true", dest="force_plain")
    return parser


@pytest.mark.parametrize("env", [None, "7", "9"])
@pytest.mark.parametrize(
    "options", [[], ["--worker-max-cycles", "0"], ["--rich", "--no-rich"]]
)
def test_growth_recap_legacy_adapter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, env: str | None, options: list[str]
) -> None:
    """Legacy defaults/env/both rich flags retain their exact namespace values."""
    if env is None:
        monkeypatch.delenv("MORPION_GROWTH_WORKER_MAX_CYCLES", raising=False)
    else:
        monkeypatch.setenv("MORPION_GROWTH_WORKER_MAX_CYCLES", env)
    argv = ["--work-dir", str(tmp_path / "absent"), *options]
    cli = growth_parser()
    before = vars(cli.parse_args(argv))
    after = Parsley(cli, GrowthInputs).parse_arguments(argv=argv, strict=True)
    assert asdict(after) == before
    assert not (tmp_path / "absent").exists()


@dataclass(frozen=True, slots=True)
class TrainingInputs:
    """A prototype DTO for training_recap, without changing its render/watch loop."""

    work_dir: Path
    watch: float | None = None
    clear: bool = False
    emit_json: bool = False
    force_rich: bool = False
    force_plain: bool = False
    single: bool = False


def training_parser(*, presence: bool) -> argparse.ArgumentParser:
    """Preserve training recap spelling and mutual exclusion in a single parser."""
    parser = argparse.ArgumentParser(
        argument_default=argparse.SUPPRESS if presence else None
    )
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--watch", type=float)
    parser.add_argument("--clear", action="store_true")
    parser.add_argument("--json", action="store_true", dest="emit_json")
    rich_mode = parser.add_mutually_exclusive_group()
    rich_mode.add_argument("--rich", action="store_true", dest="force_rich")
    rich_mode.add_argument("--no-rich", action="store_true", dest="force_plain")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--all-evaluators", action="store_false", dest="single")
    mode.add_argument("--single", action="store_true")
    if not presence:
        parser.set_defaults(single=False, force_rich=False, force_plain=False)
    return parser


@pytest.mark.parametrize(
    "options",
    [
        [],
        ["--watch", "0", "--clear", "--json", "--no-rich"],
        ["--single"],
        ["--all-evaluators"],
    ],
)
def test_training_recap_typed_prototype(tmp_path: Path, options: list[str]) -> None:
    """The typed adapter retains every observable parsed value in this subset."""
    argv = ["--work-dir", str(tmp_path), *options]
    before = vars(training_parser(presence=False).parse_args(argv))
    after = Parsley(training_parser(presence=True), TrainingInputs).parse_result(
        argv=argv, strict=True
    )
    assert asdict(after.configuration) == before
    if options == ["--all-evaluators"]:
        assert after.configuration.single is False
        assert "single" in after.provided


@pytest.mark.parametrize(
    "options",
    [
        ["--rich", "--no-rich"],
        ["--single", "--all-evaluators"],
        ["--watch", "oops"],
        ["--watc", "1", "--unknown"],
    ],
)
def test_training_recap_refusals(tmp_path: Path, options: list[str]) -> None:
    """Mutual exclusions and invalid inputs keep argparse's exit behavior."""
    argv = ["--work-dir", str(tmp_path), *options]
    with pytest.raises(SystemExit) as before:
        training_parser(presence=False).parse_args(argv)
    with pytest.raises(SystemExit) as after:
        Parsley(training_parser(presence=True), TrainingInputs).parse_result(
            argv=argv, strict=True
        )
    assert before.value.code == after.value.code == 2


class RecipeParser(argparse.ArgumentParser):
    """The operator's experiment.args format, with recursive includes refused."""

    def convert_arg_line_to_args(self, arg_line: str) -> list[str]:
        """Match operator_cli._RecipeParser's native quoting/comment boundary."""
        tokens = shlex.split(arg_line, comments=True)
        if any(token.startswith("@") for token in tokens):
            message = "Nested recipe files are unsupported."
            raise argparse.ArgumentError(None, message)
        return tokens


def optional_horizon(raw: str) -> int | None:
    """Retain Bootstrap's three unbounded spellings and non-negative check."""
    if raw.lower() in {"none", "null", "unbounded"}:
        return None
    try:
        value = int(raw)
        if value >= 0:
            return value
    except ValueError:
        pass
    message = "expected 'none' or a non-negative integer"
    raise argparse.ArgumentTypeError(message)


@dataclass(frozen=True, slots=True)
class LauncherInputs:
    """Raw CLI defaults, before scientific-operation policy applies."""

    work_dir: Path
    rollout_max_extra_steps: int | None = None
    rollout_after_opening: bool = False
    rollout_stop_on_existing_node: bool = False


def launcher_parser() -> RecipeParser:
    """Keep the launcher's public option spelling and type conversion."""
    parser = RecipeParser(
        argument_default=argparse.SUPPRESS,
        fromfile_prefix_chars="@",
        allow_abbrev=False,
    )
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--rollout-max-extra-steps", type=optional_horizon)
    parser.add_argument("--rollout-after-opening", action="store_true")
    parser.add_argument("--rollout-stop-on-existing-node", action="store_true")
    return parser


@pytest.mark.parametrize("token", [None, "none", "0", "64", "unbounded"])
def test_launcher_recipe_and_resume_presence(tmp_path: Path, token: str | None) -> None:
    """A saved horizon survives omission; explicit None/0/64 are compared instead."""
    recipe = tmp_path / "experiment.args"
    recipe.write_text(
        f'--work-dir "{tmp_path / "path with spaces"}"\n'
        + ("" if token is None else f"--rollout-max-extra-steps={token} # horizon\n")
    )
    result = Parsley(launcher_parser(), LauncherInputs).parse_result(
        argv=[f"@{recipe}"], strict=True
    )
    assert ("rollout_max_extra_steps" in result.provided) is (token is not None)
    effective = (
        17
        if "rollout_max_extra_steps" not in result.provided
        else result.configuration.rollout_max_extra_steps
    )
    assert effective == (17 if token is None else optional_horizon(token))
    assert not (tmp_path / "path with spaces").exists()


def test_launcher_response_file_boundary(tmp_path: Path) -> None:
    """Parser-owned response-file refusals remain intact."""
    recipe = tmp_path / "experiment.args"
    recipe.write_text("@nested.args\n")
    with pytest.raises(SystemExit) as error:
        Parsley(launcher_parser(), LauncherInputs).parse_result(
            argv=[f"@{recipe}"], strict=True
        )
    assert error.value.code == 2


class SelectorKind(StrEnum):
    """The two actual lightweight chess preset discriminators."""

    RANDOM = "Random"
    GUI_HUMAN = "GuiHuman"


@dataclass(frozen=True, slots=True)
class RandomSelector:
    """The RandomSelectorArgs contract, isolated from game dependencies."""

    type: Literal[SelectorKind.RANDOM] = SelectorKind.RANDOM


@dataclass(frozen=True, slots=True)
class HumanSelector:
    """The GUI human discriminator arm."""

    type: Literal[SelectorKind.GUI_HUMAN] = SelectorKind.GUI_HUMAN


@dataclass
class Player:
    """PlayerArgs' fields with the two relevant selector arms."""

    name: str
    main_move_selector: RandomSelector | HumanSelector
    oracle_play: bool


def test_chess_preset_and_gui_override(tmp_path: Path) -> None:
    """Actual lightweight preset payloads resolve with both old and new overrides."""
    random_path = tmp_path / "Random.yaml"
    random_path.write_text(
        "name: Random\nmain_move_selector:\n  type: Random\noracle_play: False\n"
    )
    human_path = tmp_path / "Gui_Human.yaml"
    human_path.write_text(
        "name: Gui_Human\nmain_move_selector:\n  type: GuiHuman\noracle_play: False\n"
    )

    @dataclass
    class Match:
        """A minimal pair of real player preset structures."""

        player_one: Player
        player_two: Player

    parser = create_parsley(Match, strict_config=True)
    argv = [
        "--player_one_path_to_yaml_file",
        str(random_path),
        "--player_two_path_to_yaml_file",
        str(human_path),
    ]
    partial = make_partial_dataclass_with_optional_paths
    old = partial(Match)(player_one_overwrite=partial(Player)(oracle_play=True))
    before = parser.parse_arguments(argv=argv, extra_args=old)
    after = parser.parse_result(
        argv=argv, extra_args={"player_one_overwrite": {"oracle_play": True}}
    )
    assert after.configuration == before
    assert after.configuration.player_one.oracle_play is True
    assert isinstance(after.configuration.player_one.main_move_selector, RandomSelector)
    assert isinstance(after.configuration.player_two.main_move_selector, HumanSelector)
    assert after.sources["player_one.oracle_play"] == Source("extra")
    assert after.sources["player_two.name"] == Source("cli")
