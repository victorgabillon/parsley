# Practical recipes

These recipes use Parsley 0.5.0 and Python 3.14 or newer. The first examples share
this schema; copy it into a Python file before the snippets that follow. Later
sections explicitly define their own schemas where needed.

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
```

## Override only what changed

Pass nested mappings to `extra_args`. Missing keys leave lower-priority sources
and defaults in control; zero, false and empty values are actual overrides.

```python
parser = create_parsley(Report, strict_config=True)
report = parser.parse_arguments(
    argv=["--limit", "20", "--output.format", "html"],
    extra_args={"limit": 0, "output": {"color": False}},
    strict=True,
)
assert report == Report(limit=0, output=Output(format="html", color=False))
```

Precedence is **extra arguments > CLI > YAML > dataclass defaults**. A full input
dataclass supplies all its current values, so it is usually a poor representation
of a small override. Inputs are not mutated.

## Load YAML and override one nested field

Save `report.yaml` in your working directory:

```yaml
title: Monthly report
limit: 30
output:
  format: html
  color: true
```

Then use the shared schema:

```python
report = create_parsley(Report, strict_config=True).parse_arguments(
    config_file_path="report.yaml",
    argv=["--output.color", "false"],
    extra_args={"limit": 5},
    strict=True,
)
assert report == Report(
    title="Monthly report", limit=5, output=Output(format="html", color=False)
)
```

A generated parser also accepts `--config_file_name report.yaml`. The explicit
`config_file_path` argument takes precedence over that file selector. If it is
absent, `extra_args["config_file_name"]` wins over the CLI selector. This control
is not part of the final object unless your schema declares that field.

## Reuse a nested file

Save `output.yaml` alongside `report.yaml`:

```yaml
format: html
color: true
```

Replace `report.yaml` with:

```yaml
title: Monthly report
output_path_to_yaml_file: output.yaml
output_overwrite:
  color: false
```

```python
report = create_parsley(Report).parse_arguments(config_file_path="report.yaml", argv=[])
assert report.output == Output(format="html", color=False)
```

The generated control names refer to the real `output` field; do not declare
separate path or overwrite fields on `Report`. Within one source, a referenced
file is followed by a direct mapping or preset, then `_overwrite`. Across sources,
the usual extra/CLI/YAML precedence applies. Explicit scalar values, including
null when allowed, replace a branch instead of receiving these nested controls.

**Relative paths resolve from the process working directory**, not from the YAML
file that mentions them. For an installed application's bundled files, pass a
filesystem root as `package_name`:

```python
from pathlib import Path


parser = create_parsley(Report, package_name=str(Path.cwd()))
report = parser.parse_arguments(
    argv=[],
    extra_args={
        "output_path_to_yaml_file": "package://output.yaml",
        "output_overwrite": {"color": False},
    },
)
assert report.output == Output(format="html", color=False)
```

Here the current directory stands in for your application's resource directory.
`package_name` is a filesystem root, **not an import name**. `package://` is for
nested references/preset paths; resolve a top-level `config_file_path` yourself.
It is not a sandbox or an automatic package-resource extractor.

## Select a named preset

A preset enum can supply `get_yaml_file_path()`. This complete schema uses the
`output.yaml` file above:

```python
from dataclasses import dataclass
from enum import Enum
from parsley import create_parsley


class OutputPreset(str, Enum):
    WEB = "web"

    def get_yaml_file_path(self) -> str:
        return "output.yaml"


@dataclass(frozen=True)
class Output:
    format: str = "text"
    color: bool = True


@dataclass(frozen=True)
class PresetReport:
    output: OutputPreset | Output = OutputPreset.WEB


report = create_parsley(PresetReport).parse_arguments(
    argv=[],
    extra_args={"output": "web", "output_overwrite": {"color": False}},
)
assert report.output == Output(format="html", color=False)
```

The selected preset is replaced by the resolved `Output`. The union permits both
the preset selector and direct configuration; it does not add a second schema.
Nested `_overwrite` changes just the selected fields, retaining the rest of the
preset. Omitted default presets are resolved only when needed.

## Keep an existing argparse interface

Use ordinary argparse for aliases, switches, custom converters, repeated options
and subcommands. Suppress optional CLI defaults so omitted options cannot mask
YAML or be mistaken for supplied input:

```python
import argparse
from dataclasses import dataclass, field
from parsley import Parsley


@dataclass(frozen=True)
class Options:
    enabled: bool = True
    limit: int = 10
    labels: list[str] = field(default_factory=list)


cli = argparse.ArgumentParser(argument_default=argparse.SUPPRESS, allow_abbrev=False)
cli.add_argument("--enabled", action=argparse.BooleanOptionalAction)
cli.add_argument("--limit", "-n", type=int)
cli.add_argument("--label", dest="labels", action="append")
result = Parsley(cli, Options, strict_config=True).parse_result(
    argv=["--no-enabled", "-n", "0", "--label", "daily"], strict=True
)
assert result.configuration == Options(False, 0, ["daily"])
assert result.provided == {"enabled", "limit", "labels"}
```

Keep configuration defaults on the dataclass. `parse_result` rejects implicit
optional argparse defaults and `set_defaults`; `parse_arguments` retains legacy
behavior for existing callers. Subcommand dispatch such as `set_defaults(func=…)`
can live in an outer application parser. Parsley does not replace argparse help,
mutually exclusive groups or converters. See the [detailed compatibility
contract](input_resolution.md#embed-an-existing-argparse-parser).

For a generated option, put `metadata={"aliases": ("--report-limit", "-n"),
"description": "Maximum rows"}` on its dataclass field. Its original long
spelling remains valid. Aliases must be globally unique, including nested fields.

## Control argv and forward unknown options

`argv=[]` supplies no CLI tokens. `argv=None`, including omission of that argument,
reads `sys.argv[1:]`. Do not modify global `sys.argv` in tests or embedded code.

With the `Report` schema at the top of this page:

```python
parser = create_parsley(Report)
parser.parser.allow_abbrev = False
report, remaining = parser.parse_known_arguments(
    argv=["--limit", "7", "--plugin-mode", "fast"]
)
assert report.limit == 7
assert remaining == ["--plugin-mode", "fast"]
```

`parse_result` exposes the remainder as a tuple in `result.remaining`.
`parse_arguments` discards unknown tokens by default for compatibility; prefer
`strict=True` at a complete application boundary. Disable argparse abbreviation
when forwarding options, and ensure the first parser does not own another
component's option names. With `should_parse_command_line_arguments=False`, the
high-level APIs ignore CLI input and preserve its tokens in remainder-returning
APIs.

## Distinguish omission, null and empty values

This standalone example also demonstrates frozen, slotted and collection fields:

```python
from dataclasses import dataclass, field
from parsley import create_parsley


@dataclass(frozen=True, slots=True)
class Options:
    limit: int | None = 10
    enabled: bool = True
    labels: list[str] = field(default_factory=lambda: ["daily"])


parser = create_parsley(Options, allow_cli_none=True)
assert parser.parse_arguments(argv=[]).limit == 10
options = parser.parse_arguments(
    argv=["--limit", "null", "--enabled", "false"],
    extra_args={"labels": []},
)
assert options == Options(None, False, [])
```

CLI null tokens require `allow_cli_none=True`; programmatic `None` and YAML `null`
do not. The target annotation must permit null. `value: int | None` without a
field default still requires a supplied value; use `= None` to allow omission.
Generated booleans take an explicit value (`true`, `false`, `1` or `0`). Use
argparse actions for switches and collection CLI syntax, or supply collections
as YAML/Python values. Lists, tuples and sets replace their previous values;
mappings merge recursively. `{}` does not clear an existing lower mapping.

## Select a union using a discriminator

Give dataclass alternatives distinct `Literal` fields:

```python
from dataclasses import dataclass
from typing import Literal
from parsley import create_parsley


@dataclass(frozen=True)
class Text:
    kind: Literal["text"]
    width: int = 80


@dataclass(frozen=True)
class Json:
    kind: Literal["json"]
    indent: int = 2


@dataclass(frozen=True)
class Export:
    output: Text | Json


config = create_parsley(Export, strict_config=True).parse_arguments(
    argv=[], extra_args={"output": {"kind": "json", "indent": 4}}
)
assert config.output == Json(kind="json", indent=4)
```

`kind` is an ordinary field, not a reserved name. Matching literal fields select
the arm and narrow accepted keys. Ambiguous unions without discriminators retain
legacy arm selection; do not rely on an arbitrary constructor failing to select
a different type. Scalar alternatives such as `Output | int` are also supported.

## Test configuration without starting the application

This pytest test uses the initial `Report` schema and a temporary YAML file:

```python
def test_override_keeps_yaml_sibling(tmp_path):
    path = tmp_path / "report.yaml"
    path.write_text("output:\n  format: html\n  color: true\n", encoding="utf-8")
    result = create_parsley(Report, strict_config=True).parse_result(
        config_file_path=str(path),
        argv=["--output.color", "false"],
        strict=True,
    )
    assert result.configuration.output == Output(format="html", color=False)
    assert result.sources["output.color"].kind == "cli"
    assert result.sources["output.format"].kind == "yaml"
```

Test the conflicting leaf and an untouched sibling. Add omission/null/false/zero
cases when meaningful for your schema, and test constructor constraints without
starting application services. [Inspection](configuration_inspection.md) adds
safe errors and optional overwritten-value history when debugging such a test.

## Keep existing partial-helper callers

`make_partial_dataclass_with_optional_paths` remains public for compatibility:

```python
from parsley import make_partial_dataclass_with_optional_paths


PartialReport = make_partial_dataclass_with_optional_paths(Report)
report = create_parsley(Report).parse_arguments(
    argv=[], extra_args=PartialReport(limit=0)
)
assert report == Report(limit=0)
```

New code can express the same override as `{"limit": 0}`. Keep dedicated tests for
public partial-helper behavior when maintaining an existing integration; do not
replace incomplete inputs with fully populated dataclasses. Consult the
[compatibility notes](release_050.md) before migrating lower-level helper calls.
The [earlier detailed examples](legacy_examples.md) remain available as reference.
