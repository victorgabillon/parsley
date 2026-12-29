# How Parsley fits your application

Parsley combines sparse input from YAML, a command line and Python mappings into
an ordinary Python dataclass. Your dataclasses define the fields, types and
defaults; your application uses the resulting objects without depending on a
Parsley base class.

## Choose the amount of machinery you need

| Your application needs… | Start with… |
| --- | --- |
| A few flags, positional arguments or subcommands | Ordinary `argparse`. |
| Typed configuration with nested YAML and selective overrides | `create_parsley(YourDataclass)`. |
| Existing CLI aliases, converters or switches plus YAML configuration | `Parsley(your_argparse_parser, YourDataclass)`. |
| An explanation of a surprising configuration | `parse_result(inspect=True)` and `explain()`. |

A flat command-line tool does not need Parsley merely to turn an argparse
namespace into an object. Parsley becomes useful when the same configuration must
accept several sources, preserve omitted fields and compose nested presets.
Keep subcommand routing and application startup in ordinary Python.

See the [recipes](recipes.md) for all three entry points and the
[API reference](api.rst) for their parameters.

## A schema, sparse inputs and a final object

Consider a report with a nested output configuration:

```python
from dataclasses import dataclass, field
from parsley import create_parsley


@dataclass(frozen=True)
class Output:
    format: str = "text"
    color: bool = True


@dataclass(frozen=True)
class Report:
    title: str = "Weekly report"
    limit: int = 10
    output: Output = field(default_factory=Output)


report = create_parsley(Report).parse_arguments(
    argv=["--limit", "20"],
    extra_args={"output": {"color": False}},
    strict=True,
)
assert report == Report(limit=20, output=Output(color=False))
```

The mapping expresses only the requested change. A complete `Report()` passed as
an override would supply **all** its current fields, including its defaults.
Parsley cannot reconstruct which constructor arguments originally produced an
instance. Prefer mappings for incomplete input; use typed dataclasses for the
completed configuration.

The ordinary mapping path does not generate partial dataclasses. Existing callers
of the [public partial helpers](recipes.md#keep-existing-partial-helper-callers)
remain supported; new applications need no parallel hierarchy of input classes.

## Resolve values before constructing objects

At each conflicting leaf, programmatic `extra_args` wins over CLI, then YAML,
then dataclass defaults. Nested mappings merge recursively, so changing
`output.color` leaves an explicitly supplied `output.format` intact.

Parsley resolves YAML references and presets as data, composes the input layers,
and selects the final dataclass types before constructing user objects. It does
not construct a speculative root object to discover defaults. Each selected
user dataclass is constructed once on this path, and `__post_init__` receives the
composed values. Frozen and slotted dataclasses work normally.

This is not a blanket promise that arbitrary user code has no side effects:
preset providers, custom converters, factories and constructors are application
code. They may perform their own work. Keep configuration constructors focused on
validation and normalization; start services, create output directories and run
jobs only after parsing succeeds.

## Factories follow omission

An omitted field uses its default or calls its factory once per parse. A supplied
field skips that factory. This distinction matters for nested custom defaults:

```python
@dataclass
class CustomReport:
    output: Output = field(default_factory=lambda: Output(format="html"))


parser = create_parsley(CustomReport)
assert parser.parse_arguments(argv=[]).output.format == "html"
assert parser.parse_arguments(
    argv=[], extra_args={"output": {"color": False}}
).output == Output(format="text", color=False)
```

Supplying the nested mapping uses `Output`'s declared defaults. Parsley does not
call the parent's factory to obtain a template. An empty mapping also supplies
that field, although recursive merging can retain entries from a lower mapping.
See [presence and precedence](input_resolution.md#presence-and-precedence).

Use `field(default_factory=Child)` when a nested dataclass has defaults that
include unresolved presets. Parsley can resolve those before constructing
`Child`. An arbitrary callable returning an already constructed dataclass must
return a fully resolved object; Parsley copies that completed value without
rerunning its initializer. A returned object containing unresolved presets raises
`parsley.construction.UnresolvedDefaultError` rather than rebuilding an object
whose hooks have already run.

Mutable input values are copied so constructors and later parses do not share or
mutate a caller's supplied configuration. Fields declared `init=False` belong to
normal dataclass initialization and hooks. Constructor failures propagate after
the union arm is selected; they do not cause another arm to be tried.

## Validation and application ownership

Use `strict=True` to reject unknown CLI tokens and `strict_config=True` to reject
unknown YAML or mapping keys. These are separate controls. Existing conversions
and dacite type validation still apply; strict key validation is not a promise
of coercion-free input. Use `__post_init__` for domain constraints such as a
positive limit.

Parsley owns composition, typed construction and optional input diagnostics.
Applications own secret classification, logging destinations, persistence,
environment-variable handling, configuration migrations and compatibility with
old saved results. Inspection is an explanation of the current parse, not an
experiment manager or a reproducibility manifest.

For exact null/default behavior, source attribution and argparse compatibility,
continue with [input resolution](input_resolution.md). For constraints on unusual
constructors and recursive schemas, see the [0.5.0 compatibility notes](release_050.md).
