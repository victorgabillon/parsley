# Parsley 0.4.0 release

Published 28 December 2026 through the existing trusted release workflow.
[PR 19](https://github.com/victorgabillon/parsley/pull/19) merged at
`f714636c54f5c7a1b45cf0bce489be1b29d64369`; tag `v0.4.0` names that source.
PR/master CI and docs passed, followed by
[release run 52290631032](https://github.com/victorgabillon/parsley/actions/runs/52290631032).
No scientific runtime was migrated. The subsequent
[P3 work](mapping_resolution_p3.md) remains local and unpublished.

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

## Publication and adoption sequence

1. Integrate the reviewed library candidate with version 0.4.0 and this changelog.
   The owner accepted the GUI mapping representation; its external compatibility
   note accompanies consumer adoption.
2. Use ordinary Parsley [PR CI](../.github/workflows/ci.yaml),
   [docs CI](../.github/workflows/docs.yml) and the existing
   [release build](../.github/workflows/release.yml) checks. Verify wheel/sdist members
   and hashes against the exact released source; publish only after approval.
3. Adopt that published identity in Chipiron: update `pyproject.toml`,
   `.github/ci-cpu-constraints.txt` and the complete Parsley entry under
   `candidate_package_overrides` in `.github/ci-source-contracts.json`. Include
   `resolution.py` in exact membership. Do not change the historical `packages`
   map or its reference, merge old/new member maps, or invent artifact hashes now.
4. Reconcile current Chipiron main and run its ordinary authenticated candidate
   CI on the actual resulting source. Growth/GUI require the new package; the
   argparse-only rollout commit is independently integrable. No extra FULL lane
   is proposed merely for this adoption.
5. Update Anemone's **test-only** Parsley pin independently after publication,
   together with its hash-qualified `requirements/validation-py314.txt` entry and
   ordinary argument/type checks. No synchronized runtime release is necessary.

Publication/adoption authorization has been granted. Remaining gates are the
ordinary required checks, trusted release, actual artifact verification and
exact installed-consumer qualification. Existing scientific environments and saved
producer identities remain bound to their original packages; this sequence does
not authorize migration or resume with a different producer.

## Next priorities

**P3 (central objective):** simplify dynamic dataclass construction. Investigate
resolving sparse mappings directly against the original schema, then constructing
final typed objects only after composition. Preserve omission/null/defaults,
custom factories and constructor behavior, nested presets and discriminators.
Inventory remaining consumers of public partial-class helpers and establish
migration paths before considering removal; retain justified compatibility.
Use actual typed-collection/union cases and the constructor corpus as the gate. **P4:** add
nested source locations or environment adapters only for a named inspection
consumer. **P5:** compare a pinned jsonargparse/Tyro adapter against these same real
consumer contracts before deciding on replacement. The short proposed coding
convention is in the Chipiron adoption guide, for coordination with its design
owner; no AGENTS or skill changes are included.
