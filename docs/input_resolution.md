# Input presence and resolution

Use `parse_result` when you need to distinguish a supplied value from an omitted
field, retain unconsumed CLI tokens or identify the winning input source. Use
`parse_arguments` when you only need the typed configuration. Both compose the
same inputs and construct the same ordinary dataclasses.

Parsley 0.5.0 resolves ordinary mapping inputs against the original schema without
generating partial dataclasses. See the [0.5.0 compatibility notes](release_050.md)
for intentional low-level representation changes. Public partial helpers remain supported.

The [inspection guide](configuration_inspection.md) describes optional
`parse_result(inspect=True)`, redacted `explain()` / `as_dict()` views and nested
input history. Ordinary parsing collects no history.

## Inspect a parse

```python
from dataclasses import dataclass, field
from parsley import create_parsley, Source


@dataclass(frozen=True, slots=True)
class Rollout:
    max_extra_steps: int | None = 2
    stop_on_existing_node: bool = True


@dataclass(frozen=True, slots=True)
class Inputs:
    rollout: Rollout = field(default_factory=Rollout)


parser = create_parsley(Inputs, allow_cli_none=True, strict_config=True)
omitted = parser.parse_result(argv=[])
supplied = parser.parse_result(argv=["--rollout.max_extra_steps", "none"])
assert omitted.configuration.rollout.max_extra_steps == 2
assert "rollout.max_extra_steps" not in omitted.provided
assert supplied.configuration.rollout.max_extra_steps is None
assert supplied.sources["rollout.max_extra_steps"] == Source("cli")
```

`parse_result` uses the same parsing, source resolution and construction path as
`parse_arguments`. Its `ParseResult[T]` contains:

| Attribute | Meaning |
| --- | --- |
| `configuration: T` | The ordinary constructed dataclass, with its normal hooks. |
| `provided: frozenset[str]` | Effective supplied paths after resolution/precedence, including parent paths. An explicitly supplied value equal to its default is included. |
| `sources: Mapping[str, Source]` | Read-only leaf input origins: `default`, `yaml`, `cli`, or `extra`. A YAML source's `location` identifies the top-level file. |
| `remaining: tuple[str, ...]` | Unconsumed tokens; `strict=True` rejects unknown tokens instead. With CLI disabled, all input tokens remain. |

These are input origins, before constructor normalization, not dependency tracking
for derived values. `init=False` fields are excluded. Results survive later parses
unchanged; the configuration itself is mutable if its dataclass is mutable.
Parser instances retain diagnostic state and are not intended for concurrent use.

Preset-expanded fields belong to the layer selecting the preset. The ordinary `provided` and `sources` attributes do
not record nested YAML filenames, line numbers, environment origins, shadowed
history or the identity of an `@argument-file`. Opt-in inspection adds observed
nested-file and overwritten-value history, but not those other forms of provenance. Lists/tuples/sets are atomic;
mapping keys use dotted paths and keys containing dots are not disambiguated.
This information must not be used as a scientific replay manifest. Applications
still own artifact hashes, resume rules, migrations and provenance persistence.

## Presence and precedence

The order is **extra arguments > CLI > YAML > dataclass defaults**. Presence
comes from actual supplied keys, never comparing values with defaults or creating
a speculative default object.

| Input | Meaning |
| --- | --- |
| Omitted key | Use lower layers, then the field's default/factory; required fields still fail. |
| `None` / YAML `null` | Explicit null; accepted only when the target type allows it. |
| `False`, `0`, `""`, `[]` | Explicit values, including when equal to defaults. |
| `{}` | An explicit mapping. Existing recursive dictionary merging retains lower mapping entries. Without a lower mapping, it bypasses a parent factory and uses nested type defaults. |
| Generated partial's `notfilled` | Omission, as before. |

For generated options, `allow_cli_none=True` enables case-insensitive `none` and
`null` on nullable fields. It is opt-in because `str | None` previously accepted
these words as literal strings. Without it, existing boolean tokens and string
interpretation remain unchanged. An existing argparse parser can keep its own
converter, including application-specific tokens such as `unbounded`.

`extra_args` now also accepts nested mappings:

```python
result = parser.parse_result(
    argv=[],
    extra_args={"rollout": {"max_extra_steps": 0, "stop_on_existing_node": False}},
)
assert result.configuration.rollout.max_extra_steps == 0
```

Generated partial dataclasses, enum presets, `_path_to_yaml_file` and `_overwrite`
inputs remain supported. A full input dataclass supplies all its current values;
Parsley cannot recover which arguments originally constructed that instance.
Inputs are not mutated. The existing nested custom-factory rule is unchanged:
supplying a nested mapping uses that type's defaults, not a custom parent factory.

## Embed an existing argparse parser

For truthful presence, optional actions must use `default=argparse.SUPPRESS`.
Prefer `ArgumentParser(argument_default=argparse.SUPPRESS)` and put defaults on
the dataclass. Required actions may retain their defaults because successful
parsing requires an input. `set_defaults` is rejected by `parse_result`.

```python
import argparse
from dataclasses import dataclass
from parsley import Parsley


@dataclass(frozen=True, slots=True)
class Options:
    enabled: bool = True
    horizon: int | None = 2


cli = argparse.ArgumentParser(argument_default=argparse.SUPPRESS, allow_abbrev=False)
cli.add_argument("--enabled", action=argparse.BooleanOptionalAction)
cli.add_argument("--horizon", "-H", type=lambda s: None if s == "none" else int(s))
result = Parsley(cli, Options).parse_result(argv=["--no-enabled", "-H", "none"])
assert result.configuration == Options(False, None)
assert result.provided == {"enabled", "horizon"}
```

Argparse still owns aliases, converters, mutually exclusive groups, subcommands,
response-file expansion, errors and help. Parsley neither mutates it nor parses
tokens twice. `parse_known_arguments` remains available for composition; use
`allow_abbrev=False` when forwarding unknown options. A root parser that routes
using `set_defaults(func=...)` should keep routing outside the configuration
parser. Do not have a permissive parser consume another subcommand's options.

`parse_arguments` retains legacy external argparse-default behavior, including
application defaults read from the environment at invocation time. Such defaults can override
YAML just as before; they are not reliable supplied-field evidence. Its legacy
`None`-default actions still cannot distinguish omission from explicit null.
Suppressed-default or required actions preserve explicit null through either API
when no other action/default provider shares that destination. Ambiguous shared
destinations retain legacy omission behavior; suppress defaults consistently to
use the presence contract.

For generated options, description and aliases can live on the field:

```python
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class OptionsWithAlias:
    work_dir: Path = field(
        metadata={
            "aliases": ("--work-dir", "-w"),
            "description": "Input directory",
        }
    )
```

The original `--work_dir` spelling remains accepted. Alias spellings are literal
and must be unique; nested reusable types should avoid conflicting global aliases.
Aliases apply to the ordinary field path; generated `_overwrite` paths keep their
long option without copying the alias.
Generated boolean options still take explicit true/false/1/0 values. Use ordinary
argparse actions for switches and complex collection CLI syntax.

## Validation and logging

`strict=True` controls unknown CLI tokens. Separately, `strict_config=True` on
`create_parsley` or `Parsley` rejects unknown keys in YAML, nested YAML references,
and programmatic inputs. `UnknownConfigKeyError` (in `parsley.resolution`) names
the path and accepted fields; source notes identify YAML filenames or extra input.
Literal discriminators narrow accepted union keys. Ambiguous undiscriminated
unions retain legacy arm selection. This option is key validation, not a new
strict-coercion policy; dacite and existing conversion rules still apply.

Existing conversion exception types are preserved, with source notes added.
Malformed YAML keeps its cause. Nonmapping YAML documents now fail explicitly
instead of silently treating an empty list as absent. Conflicting dotted paths
fail rather than depending on insertion order. User constructor/domain validation
still runs after composition and is never retried as another union branch.

Importing Parsley and creating parsers no longer configure global log levels or
application handlers. A `NullHandler` makes ordinary library use quiet. Supplying
`logger=` uses it without mutation; `verbosity=` filters this parser's information
messages without changing that logger's level. Existing explicit global logging
helpers remain for compatibility. Applications control output destinations.

For runnable patterns, see the [recipes](recipes.md). For errors intended for
end users without raw input values, use [optional inspection](configuration_inspection.md).
