# Concepts and ownership

Parsley owns configuration composition and dataclass construction.

Composition determines values before constructing final dataclasses. Explicit
argv is independent of sys.argv; permissive parsing can preserve unconsumed
arguments while strict parsing rejects them. YAML failure retains path context
and cause. The optional [resolution result](input_resolution.md) records input
presence and effective source layers. Applications own experiment defaults,
artifact provenance, resume compatibility and migration decisions.

See the [consumer review and direction](parsley_direction.md) for the architecture
recommendation, comparisons and bounded adoption examples.
