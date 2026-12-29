---
no-search: true
---

# P3: resolve mappings against the original schema

**Historical development review.** P3–P5 are now integrated and published in
[Parsley 0.5.0](release_050.md). Statements below about local/unreleased candidates,
pending qualification and proposed next phases describe the recorded review stage,
not current release status. Artifact hashes and measurements remain unchanged.

Initial P3 review, 28 December 2026. P3 subsequently integrated through PR20
and compatibility follow-up PR21; no new package was published. The P4/P5 local
review and current measurements follow below. Baseline is the published Parsley 0.4.0 wheel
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


## P4/P5 review: installed consumers and optional inspection

P3 and its compatibility correction are integrated at Parsley master
`da8bb3156dedf05461d528177a75c20cefb84b09`. PR20 CI52305102699 / strict
docs52305102703 and PR21 CI52308290207 / strict docs52308290049 passed;
actual-master CI52308801684 / docs52308801775 also passed. Both actual merges
have exactly their tested preview trees and ordered parents. No version/tag or
PyPI publication followed.

P4/P5 remains local on `feat/inspection-p4-p5`. Independently reviewable changes
are YAML-loading consolidation `b6ea98a`, inspection `19b8b70`, its guide and
benchmark mode `32f5774`, and redacted-origin/error corrections `1eb05e2`.
The attached-control compatibility change was integrated separately in PR21.
The local branch reconciles that merge; its package payload at `1eb05e2` is the
measured final implementation.

### Consumer code before and after

Chipiron local commits `f83acc9753` and `5a70c78ea6` separate match assembly and
remove **14 ordinary partial-factory calls** from one-match, replay, base-tree
and learning tests. Benchmark `8b424a173c` and base-tree configuration witness
`f6e056ae` are separate commits. Anemone local `67162d9` migrates Linoo inputs;
local merge `82f64484` preserves R117 at `a197710`. All 305 Python package members
and selected contract files remain byte-identical after that reconciliation:

```python
# Before: two generated schemas just to supply one discriminator.
partial = make_partial_dataclass_with_optional_paths
args = partial(SearchConfig)(selector=partial(LinooArgs)(type=NodeSelectorType.LINOO))

# After: the original dataclass remains the only schema.
args = {"selector": {"type": NodeSelectorType.LINOO}}
result = parser.parse_arguments(extra_args=args, argv=argv)
```

Learning inputs similarly supply `{"dataset_args": asdict(dataset)}` when a
partial parent configuration is needed. This also works with the currently
published 0.4.0 parser, whose generated input schema does not accept a typed
nested dataset object inside that particular mapping. Actual final application
configuration types and dataset selection remain unchanged.

The only remaining partial-helper calls in these consumer repositories are
purposeful compatibility witnesses: Chipiron's Python 3.14 contract actually
parses a legacy partial, and Anemone's runtime-annotation contract builds one.
Parsley's dedicated helper tests remain. No helper is deprecated or removed.

The demonstrated duplicate construction was:

```python
# Before: Script.initiate already constructed this configuration.
args = base_script.initiate(...)
create_match_manager_from_args(args.match_args, ...)
# The factory resolved/reconstructed MatchArgs again.

# After, in OneMatchScript:
args = base_script.initiate(...)
create_match_manager_from_resolved_args(args.match_args, ...)
```

Direct callers containing root or nested preset enums keep using
`create_match_manager_from_args`; it resolves once and delegates to the same
assembly function. The explicit resolved entrypoint preserves parsed object
identity and hooks. Its precondition is documented and existing narrowing
assertions protect the boundary. Match topology/schedule checks remain in actual
manager assembly. There is no second resolved schema, marker wrapper, cache or
heuristic `isinstance` fast path. Python's existing `MatchArgs` type still permits
preset-valued fields, so callers must select the documented entrypoint correctly.

### Installed qualification and artifact identities

Offline wheel builds and `pip --no-deps --no-index --target` staging used the
existing unfrozen Python 3.14 development interpreter; foundation dependencies
were read from the existing CPU donor. No dependency was downloaded or upgraded.
All imported candidate paths and wheel-to-installed package bytes were checked:

| Candidate | Source | Wheel SHA256 | Package members |
| --- | --- | --- | ---: |
| Parsley local P5 | `1eb05e2` | `5d7f3a2dd7d5f4a825dfb30c9fc6d59104d180bd95bb05a5230312a4529701d8` | 14 |
| Chipiron local P4 | `8b424a173c` | `9b45e01f012bf41c341aee0a73314c98069674705ef76e9321d06a699f675f48` | 645 |
| Anemone contract candidate | `67162d9` | `cf5d8134290b2ddee0b11f9cc6e88a66ce9b2f71e91d87e985ceb5ec8dbd1331` | 305 |

The extra Chipiron `f6e056ae` commit changes only a test; its tested package
payload is identical to the built wheel. Parsley sdist SHA256 is
`e384a000be7a54e49abdd98568e51bce7321e1ae221ace388ba6066feb633397`;
all 14 package members match committed source, wheel and installed files.
Candidate metadata deliberately still says 0.4.0; these hashes identify **local
unreleased artifacts**, not the public 0.4.0 distribution. No pins, CPU
constraints, candidate source override or historical dependency contracts changed.

Final artifact validation: **338 Parsley cases, 44 actual Chipiron cases and 12
Anemone cases passed**. Consumer cases include real script initiation and manager
configuration, all collected GUI strength/preset cases, direct nested presets,
learning defaults/overrides/nulls, sparse one-match variants, replay and base-tree
configuration, and dedicated public-helper compatibility. This is focused
installed qualification, not Chipiron NORMAL/FULL, scientific execution or game
resource qualification. Whole pinned Parsley Ruff and Mypy/Pylint/Pyright passed;
consumer affected-path Ruff passed. Local P5 Sphinx `-W` passed with installed
Sphinx9.2.0/theme3.1.0/MyST5.1.0; the latter two differ from hosted pins3.1.1/5.2.1.
P3's hosted strict docs used the exact pins. P4/P5 has no hosted qualification.

### Real configuration-path measurements

The runnable Chipiron `scripts/benchmark_match_configuration.py` imports the
installed candidates and exercises real GUI Uniform strength0 / RecurZipf
strength1 inputs through `Script.initiate` and `OneMatchScript`. It retains seed
setup and YAML persistence; only final `create_match_manager` resource assembly
is replaced. No engine, game, worker or training run starts. Warm boundary order
alternates; seven repetitions follow an explicitly recorded cold wrapper run.

| Median, milliseconds | Public 0.4 + resolving boundary | P5 + resolving boundary | P5 + resolved boundary |
| --- | ---: | ---: | ---: |
| Parser setup | 95.72 | 20.53 | 20.53 |
| Script initiation | 118.96 | 7.13 | 7.02 |
| Match configuration boundary | 7.25 | 2.10 | 0.31 |
| Initiation through assembly boundary | 126.40 | 9.26 | 7.32 |
| Complete OneMatchScript initialization | 128.73 | 11.46 | 9.26 |

Each two-player parse executes two rollout constructor hooks. The resolving
boundary repeats both; the resolved boundary repeats **zero** and retains every
passed nested object's identity. Successive parses have disjoint nested dataclass
graphs. Across the complete benchmark public 0.4 generates7,493 classes versus
**zero** for P5; public partial helpers remain separately callable.

Every typed value agrees across boundaries and artifacts. The complete typed
configuration digest is `dfb9406a86804fb7cd41f26adf4847e09b7cb8562818fd090f42f635a64b348e`.
Only the temporary experiment output directory is normalized. Measurements are
local shared-host observations, not production throughput or statistical guarantees.

`scripts/benchmark_resolution.py` separately compares ordinary parsing with
`--inspect`. Final seven-sample medians: minimal0.129→0.209ms; actual Chipiron
GUI configuration8.096→10.304ms. Both modes generate zero classes and return
identical complete configurations. Rendering `explain()` is separate, not included
in those parse timings. Inspection-only reflection and snapshots are absent from
ordinary parsing; a regression rejects accidental collector creation.

The initial separate-process timings varied on the shared host. A bounded
P4/P5/P5/P4 check used 25 repetitions per process (50 parse samples per candidate),
with unchanged installed consumers. Per-process ordinary-parse medians were
17.46 / 7.11 / 10.44 / 7.22ms in that order. This large variation makes a pooled
median unsuitable for an overhead claim. No stable unused-inspection slowdown
was demonstrated; the structural guarantee is that ordinary parsing performs no
inspection reflection, collector allocation or history snapshots. A controlled
latency guarantee remains unverified. All raw samples are retained.

### Inspection and remaining complexity

The [inspection guide](configuration_inspection.md) includes runnable API and
CLI examples, redaction rules, errors and limitations. The core call is:

```python
result = parser.parse_result(argv=argv, inspect=True, redact=("service.credentials",))
print(result.explain())
view = result.as_dict()  # redacted; result.configuration is deliberately raw
```

For this retained workspace, this command runs the isolated candidate directly
without changing an environment or dependency pin:

```bash
cd /home/pompote/oldata/victor/parsley-release-040-20261228
PYTHONPATH=/home/pompote/oldata/victor/parsley_coco/.git/candidates/p5-final/installed:/home/pompote/oldata/victor/runtimes/chipiron-0.4.0-cpu/lib/python3.14/site-packages \
  /home/pompote/oldata/victor/python314-chipiron-20261028/venv/bin/python -B \
  examples/explain_config.py --explain-config --workers 0 --enabled false
```

The existing resolver observes nested YAML/preset reads and overwritten inputs;
composition and final construction remain single paths. `ParseResult` gains
sanitized contribution history and human/programmatic views. The source-attribution
correction follows actual `YAML + (CLI + extra)` grouping without changing values.
Final hook-normalized values are separate from input history; derived fields and
mixed redacted parents are labeled explicitly. Inspection errors hide input values,
unknown input keys and raw constructor/YAML messages; normal exceptions remain.
`ParseResult` repr no longer prints the raw configuration. Source's vocabulary
adds preset/derived/mixed for detailed inspection. Ordinary logs format values
lazily, with dataclass repr replacing an eager `asdict` copy in final-value logs.

The YAML entrypoints now share loading/error handling, deleting17 production lines.
P3 reduced production modules from2,667 to2,443 lines (including the compatibility
fix). P4/P5 totals2,870 lines across12 modules: net+427 over integrated P3, largely
the optional279-line inspection module and parser integration. Inspection adds
one public value record (`Contribution`) and two private, per-call collector/context
objects; it adds no schema hierarchy, dependency, persistent cache or framework.
Including methods and nested functions, counts change from 94 functions /
27 classes at integrated P3 to 113 / 31. The fourth added class is the public
`InspectionError` diagnostic. This feature has a real code cost; it should remain
optional and narrowly scoped.

Retain `_Plan`/`_Default`: they prevent speculative constructors, evaluate needed
factories once, isolate defaults and preserve ordered unions. Retain generated
partial machinery for the named public compatibility tests. Candidate future
consolidations are unused legacy resolver exception names/type-extraction helpers
(after an external-import audit), and repeated strict-key/schema walks if a
profile and refusal-boundary tests justify changing their validation order.
Do not replace either with another cache or resolution path. Existing Literal CLI,
recursive schema, InitVar and typed-container limitations remain; this programme
does not silently expand those contracts.

### Proposed release/adoption sequence

1. Review these local P4/P5 commits, especially inspection/error/redaction contracts
   and the explicit resolved-consumer precondition. Then authorize their ordinary
   PRs and required CI, including exact pinned strict docs and consumer installed
   CI. No further architecture framework is needed.
2. If approved, prepare Parsley0.5.0 with the documented P3 low-level behavior
   differences and optional inspection API; verify ordinary release checks,
   trusted publication and actual public artifact hashes/provenance.
3. Coordinate C/R adoption of those public artifacts. Update Chipiron's live pin,
   CPU constraint and exact candidate source override together; retain all frozen
   and historical replay identities. Anemone's test dependency can proceed
   independently. Merge local consumer simplifications through ordinary CI.

No P4/P5 push, package publication, production adoption, scientific/B3 execution
or new dependency is included in this delivery. Keep the current clean holders
and original receipts through review; retirement is a separate authorized action.
