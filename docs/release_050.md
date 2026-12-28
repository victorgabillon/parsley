# Parsley 0.5.0

Published from tag `v0.5.0` at commit
`742b83abfef36dacb4b22db4341314f506e4b50e` through the trusted PyPI workflow.
See the [GitHub Release](https://github.com/victorgabillon/parsley/releases/tag/v0.5.0)
and [PyPI distribution](https://pypi.org/project/parsley-coco/0.5.0/).
Read the Docs `stable` follows this tag; `latest` follows `master`.
The later workflow/documentation finalization does not replace these artifacts.

Ordinary Python dataclasses remain the schema. CLI, YAML and programmatic inputs
resolve as sparse mappings against those annotations, then the selected final
objects are constructed. Ordinary parsing generates no partial classes. Existing
public partial helpers remain supported, with dedicated compatibility tests.

## Migration and intentional differences

- Prefer `extra_args={"child": {"enabled": False}}` over generating a partial
  dataclass for incomplete input. Omission, explicit null, false, zero and empty
  collections remain distinct. No compatibility wrapper is needed for mappings.
- `resolve_extended_dict_to_dict_allow_notfilled` now returns sparse resolved
  mappings directly. Omitted fields are absent; schema validation and required
  defaults belong to final typed construction. The historical
  `raise_error_with_nones` keyword remains accepted. Code depending on populated
  omission placeholders must migrate; public partial helpers still provide their
  documented sentinel/nullable representations.
- Dataclass-union fields survive composition until the winning discriminator can
  select the final alternative. Fields supplied for a later-selected alternative
  are no longer discarded prematurely. Ordered Enum/preset conversion, typed
  atomic dataclass values, frozen objects, nested defaults and virtual path/
  overwrite attributes on object inputs retain compatibility coverage.
- The CLI file-selection control is added only when `config_file_name` is not a
  schema field. An application-owned field keeps its declared type and default.
- Construction retains the 0.4.0 contract: supplied nested mappings use the nested
  schema's defaults; omitted fields use their declared factory. Constructors are
  never speculative union probes. An arbitrary factory returning an already
  constructed object must return a resolved object; use the dataclass type itself
  as the factory to defer preset resolution until construction.
- Optional inspection extends `ParseResult` with sanitized contribution history
  and `explain()` / `as_dict()`. Its raw `configuration` is excluded from the result's
  representation, but remains the ordinary unredacted dataclass. Inspection errors
  intentionally use safe `InspectionError` diagnostics; ordinary parse exceptions,
  CLI exits and causes retain their existing contract.
- Parsley's informational value logs now format lazily. Final configuration logs
  use the dataclass representation rather than an eagerly copied dictionary.
  Application logger handlers and levels remain untouched.

See [input resolution](input_resolution.md), [construction](../README.md#configuration-construction-and-factories)
and [inspection](configuration_inspection.md) for executable examples and limits.

## P5 acceptance review

The initial optional feature added 427 production lines over integrated P3. That
cost provides safe snapshots, nested file/preset origins, overwrite history and
both text and programmatic views. It introduces no second parser, schema hierarchy,
construction path or dependency. The two private per-call contexts carry the
observer and its location through the existing resolver; they are not configuration
objects.

The critical review removed fabricated history and a full final-object snapshot
pass. It moved source composition into the existing resolution module and replaced
process-wide stderr capture with argparse's temporary per-instance exception mode.
Regressions cover restored parser/subparser behavior, constructor-owned stderr and
exits, dotted unknown keys, arbitrary exception paths and redaction of discarded
union/container inputs. Defaults and derived values appear in the effective view;
history records only inputs and preset reads actually observed.

The [real Chipiron example](configuration_inspection.md#a-real-chipiron-configuration)
demonstrates nested preset limits 100000→4 and 1000→40, CLI seed 19→programmatic 0,
and YAML GUI true→programmatic false. It also exercises real nested constructor
validation without starting an application. These are concrete debugging benefits
that justify retaining the feature after correction.

The accepted implementation contains 2,902 production Python lines, 115 function
and 31 class definitions across 12 modules, compared with integrated P3's
2,443 / 94 / 27 across 11. The net 459 lines include the correction pass above;
physical line/definition counts are not a cyclomatic-complexity measure.

Ordinary parsing creates no observer, history or redaction snapshots. Diagnostic
path strings and lightweight conditional checks remain in the common path. Shared
host timings do not establish an exact disabled-inspection overhead guarantee.

## Long-term maintenance

Keep one sparse composition/construction path and one ordinary dataclass schema.
Retain `_Plan` / `_Default`: they prevent speculative constructors, evaluate needed
factories once, and isolate mutable defaults. Delete duplication before adding
caches; require a measured consumer need before adding more reflection machinery.

Keep public partial helpers as a compatibility surface with focused witnesses.
New application inputs should use mappings. Deprecation would require an explicit
consumer inventory and migration period; it is not part of this release.

Keep inspection demand-driven and limited to local configuration diagnosis. Do not
add replay manifests, experiment management, dependency provenance, environment
capture or a general CLI framework. Applications own those contracts. Preserve
historical configurations, installed replay contracts and frozen environments
when adopting a new dependency.

The [measured architecture review](mapping_resolution_p3.md) retains before/after
measurements, candidate hashes and their limitations. Future maintenance should
focus on compatibility regressions, supported Python/tool updates and demonstrated
consumer friction; this modernization does not start another feature programme.
