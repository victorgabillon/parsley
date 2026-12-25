# Concepts and ownership

Parsley owns configuration composition and dataclass construction.

Composition determines values before constructing final dataclasses. Explicit
argv is independent of sys.argv; permissive parsing can preserve unconsumed
arguments while strict parsing rejects them. YAML failure retains path context
and cause. Applications, not Parsley, own experiment defaults, source provenance,
resume compatibility and migration decisions.
