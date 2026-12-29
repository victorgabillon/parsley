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
API pages link real source definitions instead of mocking import failures or
importing the complete runtime. Runtime tests and installed-package acceptance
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
