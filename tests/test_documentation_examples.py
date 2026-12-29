"""Exercise the exact maintained documentation examples and generated demo."""

import re
import runpy
import shutil
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "docs/examples"


def test_demo_controls_preserve_every_choice() -> None:
    """Malformed HTML must not silently remove a selectable zero value."""

    class Controls(HTMLParser):
        """Collect select options exactly as an HTML reader sees them."""

        current: str = ""

        def __init__(self) -> None:
            """Initialize an independent option inventory."""
            super().__init__()
            self.options: dict[str, list[str | None]] = {}
            self.selected: dict[str, str | None] = {}

        def handle_starttag(
            self, tag: str, attrs: list[tuple[str, str | None]]
        ) -> None:
            """Retain labels' actual option values and initial selection."""
            values = dict(attrs)
            if tag == "select":
                self.current = values["id"] or ""
                self.options[self.current] = []
            if tag == "option":
                self.options[self.current].append(values.get("value"))
                if "selected" in values:
                    self.selected[self.current] = values.get("value")

    controls = Controls()
    controls.feed((ROOT / "docs/_includes/precedence.html").read_text())
    assert controls.options == {
        "demo-cli": ["off", "0", "5"],
        "demo-extra": ["off", "0", "3"],
    }
    assert controls.selected == {"demo-cli": "0", "demo-extra": "off"}


def test_readme_code_and_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The README's copied Python and YAML run in an empty working directory."""
    monkeypatch.chdir(tmp_path)
    readme = (ROOT / "README.md").read_text()
    yaml = re.findall(r"```yaml\n(.*?)```", readme, re.DOTALL)
    (tmp_path / "report.yaml").write_text(yaml[0])
    namespace: dict[str, Any] = {}
    for block in re.findall(r"```python\n(.*?)```", readme, re.DOTALL):
        exec(compile(block, "README.md", "exec"), namespace)
    assert capsys.readouterr().out.splitlines() == [
        "Report(title='Weekly report', limit=3)",
        "Report(title='Friday report', limit=3)",
    ]


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (
            ["--limit", "5", "--output.color", "false"],
            "Report(title='Weekly report', limit=5, output=Output(format='text', color=False))",
        ),
        (
            ["--config_file_name", "report.yaml"],
            "Report(title='Weekly report', limit=20, output=Output(format='html', color=True))",
        ),
        (
            [
                "--config_file_name",
                "report.yaml",
                "--limit",
                "0",
                "--output.color",
                "false",
            ],
            "Report(title='Weekly report', limit=0, output=Output(format='html', color=False))",
        ),
    ],
)
def test_report_tutorial(
    argv: list[str], expected: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Use the tutorial's real companion program and exact displayed outputs."""
    monkeypatch.chdir(tmp_path)
    shutil.copyfile(EXAMPLES / "report.yaml", tmp_path / "report.yaml")
    program = runpy.run_path(str(EXAMPLES / "report.py"))
    result = program["configure"](argv)
    assert repr(result) == expected
    assert expected in (ROOT / "docs/tutorial.md").read_text()


def test_every_interactive_state_matches_parsley(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject stale browser results and preserve explicit zero, false and siblings."""
    monkeypatch.syspath_prepend(str(EXAMPLES))
    program = runpy.run_path(str(EXAMPLES / "precedence_demo.py"))
    assert program["render"]() == (ROOT / "docs/_includes/precedence.html").read_text()
    states = program["states"]()
    assert len(states) == 36
    for key, state in states.items():
        yaml, cli, color, extra = key.split("|")
        rows = {row["path"]: row for row in state["rows"]}
        expected = (
            extra
            if extra != "off"
            else cli
            if cli != "off"
            else "20"
            if yaml == "1"
            else "10"
        )
        assert rows["limit"]["value"] == expected
        assert rows["output.color"]["value"] == ("False" if color == "1" else "True")
        assert rows["output.format"]["value"] == ("'html'" if yaml == "1" else "'text'")
        assert rows["title"]["source"] == "Default"
    initial = states["1|0|1|off"]["rows"]
    assert initial[1]["source"] == "CLI"
    assert initial[1]["overwritten"] == "YAML: 20"
    assert states["1|0|1|3"]["rows"][1]["overwritten"] == "YAML: 20; CLI: 0"
