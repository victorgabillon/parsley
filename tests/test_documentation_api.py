"""Keep the source-only API reference aligned with the actual public surface."""

import ast
import re
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DECLARATION = runpy.run_path(str(ROOT / "docs/_ext/public_api.py"))["declaration"]


def test_api_documents_all_exports_and_public_parser_methods() -> None:
    """New exports or parser methods require an explicit reference entry."""
    document = (ROOT / "docs/api.rst").read_text(encoding="utf-8")
    references = set(re.findall(r"\.\. source-signature:: (\S+) (\S+)", document))
    initializer = ast.parse((ROOT / "src/parsley/__init__.py").read_text())
    exports = next(
        ast.literal_eval(node.value)
        for node in initializer.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(name, ast.Name) and name.id == "__all__" for name in node.targets
        )
    )
    for node in initializer.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            path = "src/" + node.module.replace(".", "/") + ".py"
            for name in node.names:
                if name.name in exports:
                    assert (path, name.name) in references or (
                        path,
                        name.name + ".__init__",
                    ) in references
    parser = ast.parse((ROOT / "src/parsley/parser.py").read_text())
    cls = next(
        node
        for node in parser.body
        if isinstance(node, ast.ClassDef) and node.name == "Parsley"
    )
    for method in cls.body:
        if isinstance(method, ast.FunctionDef) and not method.name.startswith("_"):
            assert ("src/parsley/parser.py", f"Parsley.{method.name}") in references
    for path, symbol in references:
        assert DECLARATION(ROOT / path, symbol)


def test_declarations_preserve_source_without_imports(tmp_path: Path) -> None:
    """Preserve generics, keyword-only defaults and fields without running code."""
    source = tmp_path / "schema.py"
    source.write_text(
        'raise RuntimeError("must not import")\n'
        "def parse[T](schema: type[T], *, strict: bool = False) -> T:\n"
        '    """Only the declaration is displayed."""\n'
        "    return schema()\n"
        "@dataclass(frozen=True)\n"
        "class Result[T]:\n"
        '    """A result record."""\n'
        "    value: T = field(repr=False)\n"
        "    remaining: tuple[str, ...] = ()\n"
        "    def explain(self) -> str:\n"
        '        return "ok"\n',
        encoding="utf-8",
    )
    assert DECLARATION(source, "parse") == (
        "def parse[T](schema: type[T], *, strict: bool = False) -> T:"
    )
    assert DECLARATION(source, "Result") == (
        "@dataclass(frozen=True)\nclass Result[T]:\n"
        "    value: T = field(repr=False)\n"
        "    remaining: tuple[str, ...] = ()"
    )
    assert DECLARATION(source, "Result.explain") == "def explain(self) -> str:"
    with pytest.raises(StopIteration):
        DECLARATION(source, "removed_symbol")
