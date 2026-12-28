# P3: resolve mappings against the original schema

Local review, 28 December 2026. Baseline is the published Parsley 0.4.0 wheel
from `f714636c54f5c7a1b45cf0bce489be1b29d64369`; implementation is local commit
`9a80de1b855d1220272e9ce5e8d5a90c7724c63c`, preceded by compatibility fixtures in
`3a28f26`. P3 is not published and does not change the version or dependencies.

## Decision and implementation

Keep the original dataclass as the schema throughout ordinary parsing. Resolve
supplied mappings, compose sources, then construct the selected user dataclasses.
Keep public partial-class helpers for their existing consumers. There is no new
configuration class hierarchy, public parser API, registry or schema cache.

The 0.4.0 mapping resolver first manufactured an extended partial class, converted
the mapping into an instance, then recursively resolved it using another generated
partial schema. Its final constructor planner generated a further validation
class. The essential before/after is:

```python
# Before: excerpt from the mapping-resolution boundary in 0.4.0.
extended_obj = from_dict_with_union_handling(
    data_class=extended_cls, data=dicto, config=dacite.Config(cast=[Enum])
)
resolved_data = resolve_extended_object_to_dict(
    extended_obj=extended_obj,
    base_cls=make_partial_dataclass_notfilled(base_cls),
    # ... existing package/validation options ...
)

# After: the same boundary in P3.
return _resolve_mapping(dicto, base_cls, package_name, strict_keys)
```

`_resolve_field` handles nested values, preset paths and selective overrides.
`convert_value` supplies the shared scalar/enum/union/container conversion for
sparse resolution and final construction. `_Plan` and `_Default` still defer
user constructors and factories until composition and arm selection are complete;
the plan now uses original field annotations instead of a generated validator.
The legacy object adapter extracts supplied fields and calls this same resolver.

Generated CLI options also read the original fields. Path and overwrite options
are input spellings, represented as options rather than generated schema classes.
Raw CLI values are resolved once by the high-level parser. The existing public
lower-level CLI method still returns resolved values. Field metadata, aliases,
argparse ownership and the optional `ParseResult[T]` contract remain intact.

Source validation still occurs before composition: an invalid YAML value cannot
be hidden by a valid higher-precedence CLI value. Final required-field validation,
union selection and construction occur after composition. This deliberate split
preserves diagnostics while allowing required values to arrive from several layers.

## Real consumer and typing

The adopted Chipiron GUI already removed eight partial-class factory declarations
in P2. Its input stays a mapping in P3; its output stays `MatchScriptArgs`:

```python
_, overrides, config_path = generate_inputs(choices)
parser = create_parsley(MatchScriptArgs, package_name=chipiron_package_root)
configuration: MatchScriptArgs = parser.parse_arguments(
    argv=[], extra_args=overrides, config_file_path=resolved_config_path
)
```

For example, the actual strength override under `match_args` is shaped as follows;
the independently selected `player_one` preset still supplies name and defaults:

```python
{
    "player_one_overwrite": {
        "main_move_selector": {
            "type": MoveSelectorTypes.TREE_AND_VALUE,
            "anemone_args": {
                "stopping_criterion": {
                    "type": StoppingCriterionTypes.TREE_BRANCH_LIMIT,
                    "tree_branch_limit": 4 * 10**strength,
                }
            },
        }
    }
}
```

No consumer declarations or wrappers are added by P3. Sparse heterogeneous inputs
remain `Mapping[str, Any]`; their keys are runtime-validated, not statically proven.
The final generic return type remains the user's dataclass. A parallel TypedDict
schema would duplicate the domain definition without fixing that boundary.

## Measurements

Same Python 3.14.10 interpreter and read-only dependency payloads, fresh process
per implementation/profile, one cold setup/parse followed by seven repetitions.
Imports are outside the timed region. Repeated setup creates new parsers; repeated
parse reuses the initial parser. The baseline uses the verified public wheel,
not an editable pre-release source tree. Chipiron source is `55e4807c`.

| Profile / metric | Published 0.4.0 | Local P3 |
| --- | ---: | ---: |
| Minimal cold setup / parse | 1.36 / 6.88 ms | 0.27 / 0.38 ms |
| Minimal median repeated setup / parse | 1.09 / 3.16 ms | 0.13 / 0.16 ms |
| Minimal generated classes, cold setup + parse | 4 + 19 | 0 + 0 |
| Minimal generated classes, all seven repetitions | 112 | 0 |
| Chipiron cold setup / parse | 93.62 / 163.19 ms | 25.46 / 10.18 ms |
| Chipiron median repeated setup / parse | 91.68 / 132.89 ms | 21.97 / 7.46 ms |
| Chipiron generated classes, cold setup + parse | 94 + 677 | 0 + 0 |
| Chipiron generated classes, all seven repetitions | 4,396 | 0 |

The minimal fixture combines a frozen nested factory with null, false, zero and
an empty list. The Chipiron fixture uses real `MatchScriptArgs`, packaged YAML and
GUI selections UNIFORM/strength 0 and RECUR_ZIPF_BASE_3/strength 1. Its existing
output-folder input is fixed to avoid a clock-derived default. No game, training
worker, output-directory lifecycle or scientific experiment is launched.

Serialized complete configurations match between implementations, and every
repeated result equals its cold result. SHA-256 of the comparison representation:
minimal `b388684a1f92a7976ef7d93cd1ed726c3b3b41ab3adf6e48d3b0aba7e5c21b47`;
Chipiron `ce6f6dff2ab5f754bf6f0707331781c0cc2780934e231478ec6a55c57fab85cc`.
Explicitly calling the retained legacy helper afterward still generates 4/94
classes respectively in both implementations. Zero refers to the ordinary path.

Production Python source across the same 11 modules falls from **2,667 to 2,442
lines** (225 fewer, 8.4%). The recursive resolver alone removes a net 335 lines.
AST function definitions remain 94; class definitions fall from 28 to 27. These
are physical source/definition counts, not a cyclomatic-complexity claim. Tests
and the standalone benchmark are excluded. Remaining traversal and conversion
functions serve concrete responsibilities rather than another schema hierarchy.

These are local timing samples with normal host affinity and shared host load,
not a robust latency distribution, memory measurement or cross-host speed promise.
Raw samples and environment/source identities are retained beside the existing
release evidence in the Parsley Git directory (`p3-final-*.json`). Reproduce with
the committed [benchmark](../scripts/benchmark_resolution.py), selecting either
the extracted public wheel or candidate `src` first on `PYTHONPATH`:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PARSLEY_PAYLOAD:$CHIPIRON_SRC:$DEPENDENCIES" \
  "$PYTHON314" -B scripts/benchmark_resolution.py minimal --repetitions 7
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PARSLEY_PAYLOAD:$CHIPIRON_SRC:$DEPENDENCIES" \
  "$PYTHON314" -B scripts/benchmark_resolution.py chipiron --repetitions 7
```

## Behavior and compatibility boundaries

At the implementation commit, **315 library cases, 56 actual Chipiron consumer
cases and 12 actual Anemone contract cases pass**. Whole-repository pinned Ruff,
strict Mypy, Pylint and Pyright pass. This is bounded source-based development
evidence; P3 has no hosted or installed-package qualification. The existing log
retains original failures and exact test IDs, dependency paths and elapsed times.
The local documentation build was not run: the installed theme is 3.1.0 while
the repository pins 3.1.1. No tools were installed or silently substituted.

Coverage includes public partial callers, frozen/nested schemas, aliases and
argparse composition, omission/null/false/zero/empty inputs, presets and YAML
precedence, factories/hooks, selective overrides, logging isolation and source
diagnostics. New witnesses protect atomic dataclass payloads under `Any`, `object`
and untyped containers, ordered enum conversion, ClassVar exclusion, root legacy
omission markers and file-control Path coercion. Nine compatibility witnesses
also pass against the published wheel. A regression patches class generation to
fail, proving that ordinary CLI/YAML/mapping resolution needs none.

Intentional P3 differences requiring review before a later release:

- A discriminator supplied by a higher layer can now select a union arm without
  losing that arm's fields from a sparse lower layer. For YAML `choice.right: 7`
  and extra input `choice.kind: b`, the old path silently returned `B(right=2)`;
  P3 returns `B(right=7)`, running only B's final hook once. The published-wheel
  negative control reproduces the old loss.
- A schema that itself declares `config_file_name` no longer causes duplicate
  CLI registration. It remains a typed field and file-selection control.
- Low-level mapping-to-dictionary resolvers now return genuinely sparse mappings:
  absent keys are absent, rather than filled with `notfilled`. High-level APIs
  already exposed sparse mappings. The legacy object-to-dictionary adapter keeps
  its root omission markers. Historical compatibility keywords remain accepted;
  final construction owns required/null validation. Code depending on sentinel
  keys from a low-level mapping resolver needs review before adoption.

## Remaining machinery and P4 recommendation

Public partial helpers and their caches remain for explicit callers. Current
Chipiron production retains `games/domain/match/match_factories.py`'s
`resolve_extended_object` adapter; learning/tree/runtime tests retain partial
fixtures. Anemone's `test_linoo_argument_contract.py` and
`test_runtime_argument_annotations.py` explicitly use partial helpers. Parsley's
own helper examples/tests and standalone conversion utility also remain. None
requires ordinary new mappings to create a generated class. Migrate each caller
to a mapping only when it removes application code; keep compatibility tests and
do not remove the public helpers until remaining external usage is addressed.

Original-field introspection still occurs for each source and union arm. Strict
key checking revisits nested mappings; merge/copy work protects caller ownership.
The constructor plan is justified by deferred factories and once-only hooks.
CLI registration of the large real schema is now the larger setup cost. Legacy
exception names and the two YAML loading entrypoints remain; removing them needs
an import/caller audit, not a replacement framework or speculative cache.

Recursive CLI schemas, InitVar constructor support and typed dataclass containers
are not expanded here. Literal-valued generated CLI conversion also retains an
existing limitation; the late-discriminator fixture supplies its value through
programmatic input. Source origins still identify layers/root files, not nested
include history. Ambiguous unions retain ordered legacy conversion.

**P4 recommendation:** first review and qualify this single path against the
installed consumers, then migrate the remaining named partial inputs where that
simplifies callers. Take one demonstrated typing/diagnostic edge next (for example
Literal CLI conversion), with a baseline witness and an explicit compatibility
decision. Defer include-history APIs, environment adapters and additional caches
until a concrete consumer needs them. Keep replacement by another library open,
but evaluate it against these same real contracts and constructor semantics.

### Attached virtual controls

The public object adapters continue to accept documented `_overwrite` and
`_path_to_yaml_file` attributes attached to a regular dataclass instance, including
nested instances. They are read alongside declared fields without copying arbitrary
undeclared attributes. New consumers should prefer sparse mappings. This form was
used by Chipiron one-match callers; `tests/test_object_controls.py` preserves its
compatibility with the published 0.4.0 behavior.
