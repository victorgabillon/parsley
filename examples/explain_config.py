"""Run with --explain-config to inspect inputs without starting an application."""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field

from parsley import InspectionError, create_parsley


@dataclass(frozen=True)
class Options:
    """The application's only configuration schema."""

    workers: int = 2
    enabled: bool = True
    api_key: str = field(default="", metadata={"sensitive": True})


def main(argv: Sequence[str] | None = None) -> int:
    """Keep the inspection switch in an ordinary application-owned argparse."""
    controls = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    controls.add_argument("--explain-config", action="store_true")
    options, remaining = controls.parse_known_args(argv)
    parser = create_parsley(Options, strict_config=True)
    if options.explain_config:
        try:
            result = parser.parse_result(argv=remaining, strict=True, inspect=True)
        except InspectionError as exc:
            print(exc, file=sys.stderr)
            return 2
        print(result.explain())
        return 0
    configuration = parser.parse_arguments(argv=remaining, strict=True)
    # This is where an application would start work with its typed configuration.
    print(f"Ready: workers={configuration.workers}, enabled={configuration.enabled}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
