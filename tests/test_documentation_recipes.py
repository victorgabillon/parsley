"""Execute maintained guide snippets and their actual Markdown YAML fixtures."""

import re
from pathlib import Path
from typing import Any

import pytest

DOCS = Path(__file__).resolve().parents[1] / "docs"
_RECIPE_PARTS = re.split(
    r"^## ", (DOCS / "recipes.md").read_text(encoding="utf-8"), flags=re.MULTILINE
)
RECIPES = {section.splitlines()[0]: section for section in _RECIPE_PARTS[1:]}


def _blocks(text: str, language: str) -> list[str]:
    """Extract fenced source without maintaining a second copy of the examples."""
    return re.findall(rf"```{language}\n(.*?)```", text, re.DOTALL)


def _execute(text: str, label: str, namespace: dict[str, Any]) -> None:
    """Give failures the guide and section name as their source filename."""
    blocks = _blocks(text, "python")
    assert blocks, f"No Python examples found in {label}"
    for number, block in enumerate(blocks, start=1):
        exec(compile(block, f"{label}, Python block {number}", "exec"), namespace)


@pytest.mark.parametrize("section", RECIPES)
def test_recipe_section(
    section: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Run each recipe with its stated shared schema and file prerequisites."""
    monkeypatch.chdir(tmp_path)
    report_yaml = _blocks(RECIPES["Load YAML and override one nested field"], "yaml")
    nested_yaml = _blocks(RECIPES["Reuse a nested file"], "yaml")
    (tmp_path / "report.yaml").write_text(
        nested_yaml[1] if section == "Reuse a nested file" else report_yaml[0],
        encoding="utf-8",
    )
    (tmp_path / "output.yaml").write_text(nested_yaml[0], encoding="utf-8")
    namespace: dict[str, Any] = {}
    _execute(_RECIPE_PARTS[0], "docs/recipes.md shared schema", namespace)
    _execute(RECIPES[section], f"docs/recipes.md: {section}", namespace)
    if section == "Test configuration without starting the application":
        namespace["test_override_keeps_yaml_sibling"](tmp_path)


@pytest.mark.parametrize(
    "name", ["concepts.md", "input_resolution.md", "configuration_inspection.md"]
)
def test_explanation_guide(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Run related blocks together while isolating each guide's schemas and cwd."""
    monkeypatch.chdir(tmp_path)
    _execute((DOCS / name).read_text(encoding="utf-8"), f"docs/{name}", {})
