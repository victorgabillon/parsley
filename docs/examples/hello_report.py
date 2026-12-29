"""The complete two-minute README example."""

from dataclasses import dataclass

from parsley import create_parsley


@dataclass
class Report:
    """Settings for a small report."""

    title: str = "Weekly report"
    limit: int = 10


parser = create_parsley(Report)
report = parser.parse_arguments(argv=["--limit", "3"], strict=True)
print(report)
