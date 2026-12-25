# Working in Parsley

The distribution is `parsley-coco` and the Python package is `parsley`.
Trace [argument composition](src/parsley/parser.py) separately from
[dataclass construction](src/parsley/construction.py). Applications own
experiment defaults, configuration provenance and migration policy; Parsley owns
input composition and construction, not scientific lifecycle orchestration.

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

Read the relevant caller and regression test before proposing a new abstraction.
Use the smallest check that distinguishes the bug from correct behavior. Follow
the local execution and approval rules. Use this repository's [Tox configuration](pyproject.toml)
and [CI workflow](.github/workflows/ci.yaml) for broader validation.

Design for the next five years of research. Preserve results, provenance and
reproducible inputs. Retire obsolete designs through recoverable history. Add
compatibility code only for a named consumer or experiment with a tested need.
Keep frozen environments and historical artifacts intact.

Report the exact revision, checks run, limitations and any consumer follow-up.
Distinguish a local change, a verified merge and a published package. Check for
unique work and live users before proposing cleanup. Follow the owner's approval
scope for publishing, merging and deleting.
