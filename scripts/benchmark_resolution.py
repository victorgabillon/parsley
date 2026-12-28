"""Measure parser setup and parsing using the package selected by PYTHONPATH.

Run once per implementation in a fresh process. The optional Chipiron profile
parses real GUI presets and strength overrides; it launches no game or worker.
"""

import argparse
import dataclasses
import hashlib
import json
import logging
import statistics
import time
from typing import Any
from unittest.mock import patch

import parsley
from parsley import create_parsley


def _fixture(profile: str) -> tuple[type[Any], dict[str, Any], str | None]:
    """Use ordinary nested inputs or the application's actual configuration."""
    if profile == "minimal":

        @dataclasses.dataclass(frozen=True)
        class Child:
            """Defaults coexist with explicit null, false and empty input."""

            count: int = 7
            enabled: bool = True
            limit: int | None = 12
            labels: list[str] = dataclasses.field(default_factory=list)

        @dataclasses.dataclass(frozen=True)
        class Root:
            """A minimal original schema with a nested factory."""

            child: Child = dataclasses.field(default_factory=Child)
            seed: int = 5

        return (
            Root,
            {
                "argv": ["--child.enabled", "false"],
                "extra_args": {"seed": 0, "child": {"limit": None, "labels": []}},
            },
            None,
        )

    # Chipiron is an optional benchmark consumer, not a Parsley dependency.
    from chipiron.players.player_ids import PlayerConfigTag
    from chipiron.scripts.gui_launcher import ArgsChosenByUser, generate_inputs
    from chipiron.scripts.gui_launcher.models import ParticipantSelection
    from chipiron.scripts.one_match.one_match import MatchScriptArgs
    from chipiron.utils.small_tools import get_package_root_path, resolve_package_path

    choices = ArgsChosenByUser(
        participants=[
            ParticipantSelection(player_tag=PlayerConfigTag.UNIFORM, strength=0),
            ParticipantSelection(
                player_tag=PlayerConfigTag.RECUR_ZIPF_BASE_3, strength=1
            ),
        ]
    )
    _, extra, config = generate_inputs(choices)
    assert extra is not None
    # The real hook otherwise supplies the current clock time, which would make
    # repeated-result equality fail for an irrelevant application default.
    extra["base_script_args"]["relative_script_instance_experiment_output_folder"] = (
        "parser-benchmark"
    )
    return (
        MatchScriptArgs,
        {
            "argv": [],
            "extra_args": extra,
            "config_file_path": resolve_package_path(config),
        },
        get_package_root_path("chipiron"),
    )


def measure(profile: str, repetitions: int, inspect: bool = False) -> dict[str, Any]:
    """Count generated classes and time operations after consumer imports."""
    schema, inputs, package = _fixture(profile)
    generated = 0
    original = dataclasses.make_dataclass

    def counted(*args: Any, **kwargs: Any) -> Any:
        """Count actual class generation, including calls through imported aliases."""
        nonlocal generated
        generated += 1
        return original(*args, **kwargs)

    def make() -> Any:
        """Construct the same parser without application log output."""
        return create_parsley(schema, verbosity=logging.WARNING, package_name=package)

    def parse(parser: Any) -> Any:
        """Use the same resolution path, optionally retaining inspection history."""
        if inspect:
            return parser.parse_result(**inputs, inspect=True).configuration
        return parser.parse_arguments(**inputs)

    with (
        patch("dataclasses.make_dataclass", counted),
        patch("parsley.alternative_dataclasses.make_dataclass", counted),
        patch("parsley.utils.make_dataclass", counted),
    ):
        start = time.perf_counter()
        parser = make()
        cold_setup = time.perf_counter() - start
        setup_classes = generated
        start = time.perf_counter()
        result = parse(parser)
        cold_parse = time.perf_counter() - start
        parse_classes = generated - setup_classes
        expected = dataclasses.asdict(result)
        times: dict[str, list[float]] = {"setup": [], "parse": []}
        before = generated
        for _ in range(repetitions):
            start = time.perf_counter()
            make()
            times["setup"].append(time.perf_counter() - start)
            start = time.perf_counter()
            actual = parse(parser)
            times["parse"].append(time.perf_counter() - start)
            assert dataclasses.asdict(actual) == expected
        repeated_classes = generated - before
        before_legacy = generated
        parsley.make_partial_dataclass_with_optional_paths(schema)
        legacy_classes = generated - before_legacy
    return {
        "profile": profile,
        "inspection": inspect,
        "source": parsley.__file__,
        "repetitions": repetitions,
        "cold_setup_ms": cold_setup * 1000,
        "cold_parse_ms": cold_parse * 1000,
        "cold_setup_classes": setup_classes,
        "cold_parse_classes": parse_classes,
        "repeated_classes_total": repeated_classes,
        "legacy_helper_classes": legacy_classes,
        "median_setup_ms": statistics.median(times["setup"]) * 1000,
        "median_parse_ms": statistics.median(times["parse"]) * 1000,
        "samples_seconds": times,
        "result": repr(expected),
        "result_sha256": hashlib.sha256(repr(expected).encode()).hexdigest(),
    }


def main() -> None:
    """Print one bounded, reproducible measurement as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("minimal", "chipiron"))
    parser.add_argument("--repetitions", type=int, default=7)
    parser.add_argument(
        "--inspect", action="store_true", help="measure opt-in inspection"
    )
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("--repetitions must be positive")
    logging.disable(logging.CRITICAL)
    print(json.dumps(measure(args.profile, args.repetitions, args.inspect), indent=2))


if __name__ == "__main__":
    main()
