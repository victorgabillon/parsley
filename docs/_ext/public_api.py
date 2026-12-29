"""Render exact public declarations without importing the runtime package."""

from __future__ import annotations

import ast
import textwrap
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sphinx.application import Sphinx


def declaration(path: Path, symbol: str) -> str:
    """Extract a function header or class header and annotated field declarations."""
    source = path.read_text(encoding="utf-8")
    node: ast.Module | ast.ClassDef | ast.FunctionDef = ast.parse(source)
    for component in symbol.split("."):
        node = next(
            child
            for child in node.body
            if isinstance(child, (ast.ClassDef, ast.FunctionDef))
            and child.name == component
        )
    if isinstance(node, ast.Module):
        raise TypeError(symbol)
    lines = source.splitlines()
    start = (
        node.decorator_list[0].lineno - 1 if node.decorator_list else node.lineno - 1
    )
    header = textwrap.dedent("\n".join(lines[start : node.body[0].lineno - 1]))
    if isinstance(node, ast.ClassDef):
        fields = [
            ast.get_source_segment(source, item)
            for item in node.body
            if isinstance(item, ast.AnnAssign)
        ]
        header += "\n" + textwrap.indent(
            "\n".join(item for item in fields if item), "    "
        )
    return header.rstrip()


def setup(app: Sphinx) -> dict[str, bool]:
    """Register a source-only directive; missing declarations fail strict builds."""
    from docutils import nodes
    from sphinx.util.docutils import SphinxDirective

    class SourceSignature(SphinxDirective):
        """Show a Python declaration from a repository-relative source path."""

        required_arguments = 2

        def run(self) -> list[nodes.Node]:
            """Track the source dependency and emit its declaration as Python."""
            relative, symbol = self.arguments
            path = Path(self.env.srcdir) / relative
            self.env.note_dependency(str(path))
            try:
                code = declaration(path, symbol)
            except (OSError, StopIteration, SyntaxError, TypeError) as exc:
                message = f"Cannot document {relative}:{symbol}: {exc}"
                raise self.error(message) from exc
            block = nodes.literal_block(
                code, code, language="python", classes=["source-signature"]
            )
            self.set_source_info(block)
            return [block]

    app.add_directive("source-signature", SourceSignature)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
