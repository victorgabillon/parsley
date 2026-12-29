# Historical material and reproducibility

Start with the [getting-started guide](getting_started.md), [recipes](recipes.md)
and [API reference](api.rst) for current usage. Earlier material is retained here
for readers who need the history behind a behavior or an older example.

The [earlier detailed README examples](legacy_examples.md) preserve the former
long-form usage reference. Some examples build on earlier snippets; the current
recipes make prerequisites explicit.

Dated architecture reviews remain available below at their original URLs, but
are excluded from full-text search so old candidate descriptions do not compete
with current guidance. Generated inventories and experiment evidence remain in
the repository and retained evidence locations.
They remain preserved in [repository history](https://github.com/victorgabillon/parsley/tree/f8d0ca259cec0e69dc1fe17db795281d9edb19a6/docs)
and in their original retained experiment evidence. Exclusion is not deletion.

Use a report's commit, dependency/source hashes, recipe, artifacts and validation
scope. An old proposal may describe a capability that was later implemented or
rejected. It is not a current operational instruction or a new qualification.
`latest` follows the default branch and includes current documentation improvements;
`stable` follows the released tag. A documentation-only improvement can therefore
appear on `latest` before it appears on `stable`. Neither label changes the
version installed from PyPI. Never move a release tag merely to refresh its
documentation or relabel historical results.

The [0.5.0 release notes](release_050.md) describe direct sparse resolution,
consumer simplification, optional inspection and the long-term maintenance policy.
The [P3/P4/P5 review](mapping_resolution_p3.md) retains the dated development
measurements and their original qualification limits.

```{toctree}
:hidden:
:maxdepth: 1

parsley_direction
mapping_resolution_p3
legacy_examples
```
