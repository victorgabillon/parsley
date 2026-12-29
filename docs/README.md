# Documentation maintenance

The Sphinx source directory is the repository root, with configuration in
`docs/conf.py` and an explicit `include_patterns` list. This lets maintained
Markdown, the scientific glossary and existing guides keep their original paths
without copied prose. `index.rst` is the published landing page. Add a maintained
page to both the include list and navigation; keep dated reports in history.

The supplied Parsley artwork lives in `docs/_static/brand/`: the horizontal
wordmark is shared by the GitHub README and documentation, `parsley.svg` is the
favicon, and `parsley-avatar.png` is the square avatar. Keep these original assets
unchanged. The README uses an absolute image URL so it also renders outside GitHub.
Documentation branding follows the source version: `latest` receives updates on
`master`, while `stable` retains the artwork included in its release tag.

The documentation-only tool pins are in `docs/requirements.txt`. In a separately
approved tools environment (reuse existing tools first):

```bash
python -m pip install -r docs/requirements.txt
python -m sphinx -W --keep-going -b html -c docs . docs/_build/html
```

Dependency setup is separate from build execution. The docs install does not
install the application, Torch, Qt, GPU runtimes or optional game backends.
API signatures are extracted from Python source by `docs/_ext/public_api.py`,
without importing the runtime. Missing symbols fail the strict build. Runtime tests and installed-package acceptance
remain separate and required for runtime claims.

The dedicated docs workflow uses the same requirements and strict HTML command
as Read the Docs. No notebook execution, scientific launch or linkcheck crawl is
part of this small gate. Inspect local links and examples before review; use
existing consumer tests for behavior. Keep the final build commit and tool
versions with the HTML artifact. A local build with compatible older tools is
not exact pinned-tool hosted acceptance.

Read the Docs administration is separate from Git content: latest follows the
default branch, stable follows the highest eligible release tag, and PR previews
require configured project integration. Do not repair stale stable docs by
retagging a release. Apply configuration and trigger/review builds only with the
owner's authorization.


## Teaching and visual design

Keep tutorials, recipes, explanations and reference separate. The report example
in `docs/examples/` is the shared starting point; Chipiron is an advanced case
study. Historical reports live under the history page and use `no-search` metadata.
Keep their URLs and evidence intact. Furo supplies navigation, search and theme
switching; `parsley.css` supplies green accents and responsive diagrams on neutral reading
surfaces. The supplied logo retains its original cream canvas.
No external fonts, application framework or JavaScript package build is needed.

The design follows Anemone's [runnable interactive introduction](https://algorhino-anemone.readthedocs.io/en/latest/),
[Click's example-before-reference progression](https://click.palletsprojects.com/en/stable/),
and [OmegaConf's explicit input/output examples](https://omegaconf.readthedocs.io/en/latest/usage.html).
[Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
is a useful reference for making source priority and override behavior explicit.
Parsley's schema and semantics remain its own.

## Maintain the interactive example

`docs/examples/precedence_demo.py` runs the real parser for every permitted input
combination and writes `docs/_includes/precedence.html`. The JavaScript only picks
one of those outcomes. Do not add a second merge implementation to the browser.
The static table is a complete fallback when JavaScript is unavailable. Controls
are native inputs with labels; changed results are announced by a live region.

With the project already installed, regenerate and run the focused checks from
the checkout root:

```bash
PYTHONPATH=src python docs/examples/precedence_demo.py
python -m pytest -q -x --no-cov tests/test_documentation_examples.py tests/test_documentation_recipes.py tests/test_documentation_api.py tests/test_readme.py
python -m sphinx -W --keep-going -b html -c docs . docs/_build/html
python -m http.server 8792 --bind 127.0.0.1 --directory docs/_build/html
```

Open `http://127.0.0.1:8792/`. Check 320, 390, 768 and 1360 pixel widths in both
themes. Exercise all controls, keyboard focus, mobile navigation, search and code
copying. Disable JavaScript and read the fallback. Inspect the API page: Furo
already provides a page contents panel, so do not insert a duplicate `contents`
directive. Check actual rendered pages as well as overflow measurements.

README Python/YAML snippets are executed directly by regression tests. Recipe
blocks are tested with their stated fixtures. Documentation files and fixtures
are included in the source archive so these tests work after extraction. Keep the
README compatible with ordinary CommonMark/GFM: absolute asset/documentation
URLs, fenced code and simple image markup; no scripts, embedded widgets or custom
CSS. The PyPI description changes only with a future package release. A docs-only
merge updates GitHub and Read the Docs `latest`, not an existing PyPI artifact or
released tag.

## Release publication and recovery

The permanent default branch is `master`; development branches are temporary and
retired after verified integration. Package and tag versions must match exactly.
After review and successful CI, push the reviewed `vVERSION` tag to run the existing
trusted PyPI publisher. The release workflow then creates its GitHub Release with
automatically generated change notes. Only that final job has `contents: write`;
only the PyPI job has `id-token: write`. Runs for one tag are serialized.

If GitHub Release creation fails after PyPI succeeds, retry **only the failed
`github-release` job** (or use **Re-run failed jobs**). This does not rebuild or
republish packages. An existing published release is preserved, including curated
notes and its latest designation. Existing drafts require review; authentication
or creation failures remain failures. Prerelease versions are marked as such.
Do not rerun the complete publisher to repair a missing GitHub Release, move an
existing tag, or replace published PyPI artifacts. Review generated release notes
for migration guidance; maintain the release compatibility pages alongside them.
