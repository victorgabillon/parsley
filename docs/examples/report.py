"""A report preview: ordinary dataclasses, YAML, CLI and sparse overrides."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from parsley import create_parsley


@dataclass(frozen=True)
class Output:
    """Choose presentation without changing the report's content."""

    format: str = "text"
    color: bool = True


@dataclass(frozen=True)
class Report:
    """Define configuration once, including nested defaults."""

    title: str = "Weekly report"
    limit: int = 10
    output: Output = field(default_factory=Output)


def configure(
    argv: Sequence[str] | None = None,
    *,
    extra_args: Mapping[str, Any] | None = None,
) -> Report:
    """Read explicit argv, or the real command line when omitted."""
    return create_parsley(Report, strict_config=True).parse_arguments(
        argv=argv, extra_args=extra_args, strict=True
    )


if __name__ == "__main__":
    print(configure())
