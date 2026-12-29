"""Build curated documentation without importing scientific runtimes."""

from __future__ import annotations

import os
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

from docutils import nodes
from sphinx import addnodes
from sphinx.util import logging

if TYPE_CHECKING:
    from sphinx.application import Sphinx

repository_root = Path(__file__).resolve().parent.parent
with (repository_root / "pyproject.toml").open("rb") as metadata_file:
    metadata = tomllib.load(metadata_file)["project"]
project = "Parsley"
author = "Victor Gabillon"
release = metadata["version"]
sys.path.insert(0, str(repository_root / "docs" / "_ext"))
extensions = ["myst_parser", "sphinx.ext.extlinks", "public_api"]
root_doc = "index"
source_suffix = {".rst": "restructuredtext", ".md": "markdown"}
include_patterns = [
    "index.rst",
    "docs/getting_started.md",
    "docs/tutorial.md",
    "docs/recipes.md",
    "docs/chipiron_case_study.md",
    "docs/legacy_examples.md",
    "docs/concepts.md",
    "docs/input_resolution.md",
    "docs/configuration_inspection.md",
    "docs/release_050.md",
    "docs/mapping_resolution_p3.md",
    "docs/parsley_direction.md",
    "docs/release_040.md",
    "docs/api.rst",
    "docs/ecosystem.md",
    "docs/history.md",
    "docs/README.md",
]
exclude_patterns = ["**/_build/**", "**/.tox/**", "**/.venv/**"]
myst_heading_anchors = 4
html_theme = "furo"
html_title = f"{project} {release}"
html_show_copyright = False
html_static_path = ["_static"]
html_logo = "_static/brand/parsley-horizontal.png"
html_favicon = "_static/brand/parsley.svg"
html_css_files = ["parsley.css"]
html_js_files = ["parsley.js"]
pygments_style = "friendly"
pygments_dark_style = "monokai"
html_theme_options = {
    "sidebar_hide_name": True,
    "light_css_variables": {
        "color-brand-primary": "#005D49",
        "color-brand-content": "#005D49",
        "color-background-primary": "#FFFDFA",
        "color-background-secondary": "#F8F6EF",
        "color-foreground-primary": "#183D33",
        "color-foreground-secondary": "#52655D",
        "color-background-border": "#D8E0D7",
    },
    "dark_css_variables": {
        "color-brand-primary": "#95DBAC",
        "color-brand-content": "#95DBAC",
        "color-background-primary": "#14231F",
        "color-background-secondary": "#1C3029",
        "color-foreground-primary": "#F0F5EE",
        "color-foreground-secondary": "#C2D3C8",
        "color-background-border": "#466053",
    },
}

source_revision = (
    os.environ.get("READTHEDOCS_GIT_COMMIT_HASH")
    or os.environ.get("GITHUB_SHA")
    or "master"
)
extlinks = {
    "source": (
        f"https://github.com/victorgabillon/parsley/blob/{source_revision}/%s",
        "%s",
    )
}


def _link_retained_sources(app: Sphinx, doctree: nodes.document) -> None:
    """Link excluded Markdown/RST to exact Git source without publishing it as a guide."""
    prefix = extlinks["source"][0].split("%s", 1)[0]
    for reference in doctree.findall(nodes.reference):
        uri = reference.get("refuri", "")
        if uri.startswith(prefix):
            target = uri[len(prefix) :].split("#", 1)[0]
            if not (repository_root / target).is_file():
                logging.getLogger(__name__).warning(
                    "Missing API source: %s", target, location=reference
                )
    for node in doctree.findall(addnodes.pending_xref):
        target = node.get("reftarget", "")
        if node.get("refdomain") != "doc" or target in app.env.found_docs:
            continue
        for suffix in (".md", ".rst"):
            path = repository_root / (target + suffix)
            if not path.is_file() or not path.resolve().is_relative_to(repository_root):
                continue
            relative = path.relative_to(repository_root).as_posix()
            fragment = node.get("reftargetid")
            url = extlinks["source"][0] % relative
            if fragment:
                url += "#" + fragment
            node.replace_self(nodes.reference("", "", *node.children, refuri=url))
            break


def setup(app: Sphinx) -> dict[str, bool]:
    """Keep archived sources reachable; unresolved or missing links still warn."""
    app.connect("doctree-read", _link_retained_sources)
    return {"parallel_read_safe": True, "parallel_write_safe": True}


html_baseurl = os.environ.get("READTHEDOCS_CANONICAL_URL", "")
html_context = {
    "display_github": True,
    "github_user": "victorgabillon",
    "github_repo": "parsley",
    "github_version": source_revision,
    "conf_py_path": "/",
}
