# Parsley 0.4.0 release

Published 28 December 2026 through the existing trusted release workflow.
[PR 19](https://github.com/victorgabillon/parsley/pull/19) merged at
`f714636c54f5c7a1b45cf0bce489be1b29d64369`; tag `v0.4.0` names that source.
PR/master CI and docs passed, followed by
[release run 52290631032](https://github.com/victorgabillon/parsley/actions/runs/52290631032).
No scientific runtime was migrated. This page retains the dated 0.4.0 adoption
record; the subsequent modernization is now published in
[0.5.0](release_050.md).

The actual public wheel (49,774 bytes) has SHA-256
`6e02910679391b12b6627ad34814b6108b90c6ecc362445d32ec71ed073b4c15`;
the sdist (93,937 bytes) has SHA-256
`244149f2d82f6220d2248684b4e6f75df2806e1e83f410821bf95643dbb863bd`.
Sizes/hashes, package metadata and all 13 package payload members match PyPI and
the exact tagged source. PyPI's verified provenance binds both artifacts to the
GitHub publisher, `release.yml`, tag, source SHA and release attempt. This check
uses PyPI's attestation verification; it is not an independent Sigstore trust-chain
verification. Public artifact bytes, provenance and `receipt.json` are retained in
the existing Parsley Git directory under `public-040/`.

## Recommendation and changelog

Version **0.4.0** is appropriate rather than a patch release: the optional result API and mapping
inputs extend the public surface, and library logging becomes application-owned.
Keep Parsley small; the production Bootstrap proof chose direct argparse where
source composition was unnecessary.

- Preserve explicit null, false, zero, empty inputs and supplied defaults.
- Add `ParseResult[T]`/`Source` for effective input paths and layer origins.
- Accept mapping overrides alongside existing partial dataclasses.
- Support frozen root configurations and retain field help/aliases.
- Add opt-in unknown-key validation and nullable CLI spellings; preserve existing
  exception types while adding source context.
- Stop configuring application handlers/levels implicitly. Explicit legacy
  logging helpers remain available.
- Reuse the control-field schema, retaining metadata and keyword-only fields.
  Inspect already-composed values for provenance instead of merging them again.

See [input resolution](input_resolution.md) for precise contracts. The result
requires suppressed optional argparse defaults. It does not offer scientific
identity, full source history, strict coercion or unambiguous union selection.
Mapping overrides contain input mappings/scalars; existing constructed leaf
objects can be converted with `dataclasses.asdict` at the application boundary.

Compatibility review against upstream master also corrects three release edge
cases: method-free schemas preserve `init=False`, nested field aliases do not
duplicate generated overwrite aliases, and shared argparse destinations retain
legacy None-default omission. Focused negative controls reproduced all three.

Intentional changes: explicit YAML/programmatic null is preserved; nonmapping YAML
and conflicting dotted paths fail clearly; generated CLI namespaces omit absent
options; parser creation no longer configures global logging. Nullable CLI words
and unknown-key checking remain opt-in. Existing partial helpers, source precedence
and default-factory/constructor behavior remain supported.

## P1 design review

Keep ordinary dataclasses, one composition/construction path and the small optional
result object. The existing constructor plan protects required values, once-only
hooks and skipped overridden factories; replacing it would not simplify the real
callers. Generated schema variants and permissive union trials remain a bounded
P3 concern, not justification for another parser hierarchy.

Two concrete costs were removed. The config-file extension previously generated
a new class on every CLI/extra-input resolution, defeating the downstream schema
caches. It now reuses one method-free schema per root type without evaluating
factories. Result construction no longer performs three extra recursive merges
or copies each source layer to remove the control field. It inspects the final
composed keys and at most three layers for each leaf. No new public API was added
in P2. These are structural reductions, not a measured runtime speedup claim.

## Real compatibility evidence

The candidate was imported from source with the existing Python 3.14 interpreter.
Read-only dependency payloads matched Chipiron's current contract exactly:
Anemone 0.9.0 (305 files), Coral 0.3.0 (24), Atomheart 0.3.2 (46), Valanga 0.3.0
(13), and the published Parsley 0.3.0 baseline (12). Candidate source identity is
separate from installed distribution metadata. No installation or frozen-runtime
modification was performed.

- 135 selected Parsley construction, presence, cache and CLI cases passed.
- 56 actual Chipiron consumer cases passed, including every player/match tag,
  learning defaults and required fields, eight chess GUI selections, actual
  `Script.initiate`, frozen Anemone inputs and growth recap subprocess output.
- 45 actual launcher/operator cases and 11 existing persisted-rollout cases passed.
  They exercise `experiment.args`, fresh defaults, matching/conflicting recipes,
  forbidden options and unchanged domain refusals without launching a worker.
- 12 current Anemone argument-contract cases passed against source `7d88e18a`.

The GUI's existing strength bug was reproduced before correction: replacing the
selected preset lost the required player name. The new input uses the preset plus
`player_one_overwrite`/`player_two_overwrite`, following the actual nested Anemone
argument path. Incomplete replacement input still fails. Detailed real examples,
counts and the approved external GUI representation change live in Chipiron's
`docs/maintenance/parsley_040_adoption.md`.

Growth output, exit codes, invocation-time environment fallback and read-only
behavior are retained. The recap now uses instance-local suppression; script
factory logging still emits when requested through the application's logger.
Training recap remains unchanged because migration did not reduce complexity.
These checks are development compatibility evidence, not installed qualification,
scientific replay, a real recovery run or complete NORMAL/FULL evidence.

## Adoption record

[Chipiron PR 204](https://github.com/victorgabillon/chipiron/pull/204) integrates
all three reviewed consumer changes and the public 0.4.0 identity. The project
pin, CPU constraint and complete 13-member `candidate_package_overrides` entry
changed together. Historical `packages`, Python constraints and replay references
remain unchanged. The GUI representation change includes the legacy import module;
final configurations remain ordinary typed application dataclasses.

Ordinary installed [PR CI 52293977890](https://github.com/victorgabillon/chipiron/actions/runs/52293977890)
and docs passed for head `55e4807c`, tested merge `2c6d9bc6`, tree
`c76cb76021cf4b84eb460e0da434f1492017840b`. The complete NORMAL qualification
archive has SHA-256
`f3b45cab221d384412b380aa041104c71490cf5229dd28b8757463f9274b241f`, verified
against the downloaded bytes. All nine installed lanes agree before/after and
identify Parsley 0.4.0 with the exact 13 package members. NORMAL is not FULL.
The original failed run is retained: one replay-contract test incorrectly equated
the live candidate override with archived 0.3.0. Its correction keeps the frozen
and archived assertions while checking the actual public 0.4.0 identity separately.

Actual merged source is `6dd2c4b662abda180e42595f62e2f040752e075a`, tree
`392d49b486b907058824378a01e9843e493e2382`, parents `ae32857b` / `55e4807c`.
C's independent PR 205 landed during the final PR read/merge window. The actual
merge therefore differs from the tested preview: old evidence cannot qualify it.
[Main CI 52297641719](https://github.com/victorgabillon/chipiron/actions/runs/52297641719)
refused stale reuse and executed NORMAL for that combined source. The authenticated
route archive has SHA-256
`cdcff8cd896bc8a55cf1fcba6e107e31e4b144e6aca01c1634464c087f67d9a5`.
That attempt failed one unchanged process-cleanup fixture: it observed an empty
PID readiness file between creation and writing. A deterministic publication-window
check reproduces the error; the finding and proposed atomic-publication fix were
handed to G.
A failed-only retry was cancelled when a newer qualified default superseded it.
The original failure remains unqualified and is not relabelled as a pass.

The subsequent H [PR 203](https://github.com/victorgabillon/chipiron/pull/203)
preserves the adoption and has complete successful NORMAL evidence from
[CI 52297782952](https://github.com/victorgabillon/chipiron/actions/runs/52297782952).
Its actual default `ff0fde0534e668743073f6862a526843726a9fa5` and tested preview
`43d1f08f` share tree `43127f9b7c1f13652257a00b5468a3741e81c1d4`, ordered parents
and every CI Git input. H's authenticated qualification archive has SHA-256
`d68933c35dd57fe6ed8746cd077b31d6054a85a45b4821a257224381929ccb13`.
Reusing that existing receipt verifies the current default, not the failed older
source. All nine installed lanes retain Parsley 0.4.0 and its exact 13 members;
pins, source override and the three adoption paths are unchanged. The final
[main check 52301114852](https://github.com/victorgabillon/chipiron/actions/runs/52301114852)
passed on attempt 2, along with docs. It reused the authenticated equivalent PR
tree; no runtime tests were rerun on main. The verified route archive has SHA-256
`768ab21c2a36d5ea54442b1af0d4348687267ca51b10e4a5bd8018c6c3974942`.
P's older-main retry had displaced this check through Actions' shared main
concurrency group; cancelling it allowed H to complete the final check. H's
existing authenticated receipt is reused here without a duplicate watcher.

[Anemone PR 116](https://github.com/victorgabillon/anemone/pull/116) independently
updates only the test dependency pin and hash-qualified validation wheel URL.
Actual main `c3df076eee698dc18099bdbbad25fadf81c62d3e` has the same tree as its
tested preview. PR and [main CI 52293496627](https://github.com/victorgabillon/anemone/actions/runs/52293496627),
including docs, passed: 2,276 tests passed / 15 skipped plus two optional neural
cases, static checks and package build. Logs identify the public Parsley wheel
and its SHA-256. No Anemone runtime dependency or native implementation changed.

Source holders and local branches are retained for review. Existing scientific
environments and saved producer identities remain bound to their original
packages. No Chipiron release, scientific execution or environment migration was
part of this adoption. The shared coordination handoff retains the detailed CI
receipts and the correction distinguishing the actual merge from its preview.

## Historical next priorities at the 0.4.0 release

The following proposal is retained as history. P3–P5 have since been completed;
see [0.5.0](release_050.md) for the accepted architecture and maintenance policy.


**P3 is implemented locally**, separately from 0.4.0. The
[mapping-resolution review](mapping_resolution_p3.md) gives the before/after,
compatibility differences, concrete consumer inventory and reproducible
measurements. **P4:** review/qualify that single path with installed consumers,
then migrate named partial inputs and address one demonstrated typing/diagnostic
edge. Nested source locations and environment adapters need a named inspection
consumer. **P5:** compare a pinned jsonargparse/Tyro adapter against these same real
consumer contracts before deciding on replacement. The short proposed coding
convention is in the Chipiron adoption guide, for coordination with its design
owner; no AGENTS or skill changes are included.
