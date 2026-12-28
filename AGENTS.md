# Working in Parsley

The distribution is `parsley-coco` and the Python package is `parsley`.
Trace [argument composition](src/parsley/parser.py) separately from
[dataclass construction](src/parsley/construction.py). Applications own
experiment defaults, configuration provenance and migration policy; Parsley owns
input composition and construction, not scientific lifecycle orchestration.

Reuse the existing composition/construction path when its semantics fit; a new
consumer does not require a parser hierarchy or a project-wide migration. For
example, an explicit CLI `false` must override YAML `true` while leaving a sibling
untouched. Resolve the winning values before constructing objects, rather than
invoking default factories to discover which values to discard. Resume
compatibility remains the consumer's decision.

- Reproduce precedence bugs with a small dataclass, explicit argv and a temporary
  YAML file. For a conflicting leaf, check extra arguments, CLI, YAML and
  dataclass defaults in that order. Include one untouched sibling field.
- Distinguish omission from explicit false, zero, an empty value and null where
  the target type allows them. Exercise strict parsing and preservation of
  unknown arguments through [CLI composition](tests/test_cli_composition.py).
- For [construction](tests/test_configuration_construction.py), verify when
  constructors and default factories run. Ensure overridden factories do not
  produce side effects. Keep the caller's input dataclass intact.
- Keep `package_name` on `create_parsley`, not `parse_arguments`. Test nested
  `package://` references separately from top-level filesystem paths.
- For [YAML errors](tests/test_yaml_errors.py), preserve path context and the
  original cause. Keep [README examples](tests/test_readme.py) aligned with the
  public parser. Include fixture availability when testing a source archive.

## Changes and evidence

Read the parser caller and regression test before adding an abstraction. Use the
[Tox configuration](pyproject.toml) and [CI workflow](.github/workflows/ci.yaml)
for test, lint, type and packaging scope; README examples need real YAML fixtures.
Record the source revision, imported package location and checks when reporting
parser behavior. A source change does not change an installed scientific parser.
Preserve configuration inputs, frozen environments and historical parse evidence.
Prefer one composition/construction path; add compatibility only for a named
consumer with a tested need. Retire obsolete contracts through recoverable history.

## Dependency maintenance

[Dependabot](.github/dependabot.yml) proposes monthly grouped updates; security
fixes follow repository settings independently. Review scientific and internal
library changes explicitly; never update frozen consumers or automerge them.
Keep Ruff revisions in pre-commit, project extras and Tox aligned. Dependabot
can rewrite matching duplicate pins in embedded Tox configuration. Verify Tox
minimum versions, workflow shell pins, documentation requirements, hooks and
constraints explicitly; bot proposals do not establish coherent tool identities.
Whole-repository Ruff checks in Tox and pre-commit must remain non-mutating.

Use `increase-if-necessary` for pip proposals: exact tool pins remain eligible
for updates, while an already compatible runtime range keeps its supported
minimum. Raising a minimum requires an identified consumer or compatibility need.
