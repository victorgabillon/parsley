# Parsley Coco

<p align="center">
  <img src="https://raw.githubusercontent.com/victorgabillon/parsley/master/docs/_static/brand/parsley-horizontal.png" alt="Parsley — a friendly kitchen knife with a sprig of parsley" width="420">
</p>

**One dataclass. Defaults, YAML, command-line arguments and Python overrides.**

Parsley combines your configuration inputs and returns an ordinary Python dataclass,
including nested objects. Define names, types and defaults once, then use the same
configuration in a script, a configuration file or another Python program.

```bash
python -m pip install "parsley-coco==0.5.0"
```

Requires **Python 3.14+**. Install `parsley-coco`; import `parsley`.

<a id="basic-example"></a>

## A working example

Save this as `hello_report.py` and run `python hello_report.py`:

```python
from dataclasses import dataclass
from parsley import create_parsley


@dataclass
class Report:
    title: str = "Weekly report"
    limit: int = 10


parser = create_parsley(Report)
report = parser.parse_arguments(argv=["--limit", "3"], strict=True)
print(report)
```

```text
Report(title='Weekly report', limit=3)
```

`limit` comes from the command line; the untouched `title` keeps its default.
Omit `argv` to read your program's actual command line.

**[Try “Which value wins?”](https://parsley-coco.readthedocs.io/en/latest/#which-value-wins)** ·
**[Two-minute quickstart](https://parsley-coco.readthedocs.io/en/latest/docs/getting_started.html)** ·
**[API reference](https://parsley-coco.readthedocs.io/en/latest/docs/api.html)**

## Add a file; keep the same schema

Save `report.yaml`:

```yaml
limit: 20
```

Replace the parsing call above with:

```python
report = parser.parse_arguments(
    config_file_path="report.yaml",
    argv=["--limit", "3"],
    extra_args={"title": "Friday report"},
    strict=True,
)
print(report)
# Report(title='Friday report', limit=3)
```

**Python overrides > CLI > YAML > dataclass defaults.** Nested mappings preserve
untouched siblings. `False`, `0` and empty lists are supplied values, not omissions.
Use `parse_result(inspect=True)` when you want to explain the final values and their
origins, with optional redacted history.

## Continue learning

- [Build a real report CLI](https://parsley-coco.readthedocs.io/en/latest/docs/tutorial.html): YAML, nested settings and overrides, with runnable files.
- [Practical recipes](https://parsley-coco.readthedocs.io/en/latest/docs/recipes.html): presets, argparse integration, unions, nulls and testing.
- [Inspect and troubleshoot](https://parsley-coco.readthedocs.io/en/latest/docs/configuration_inspection.html): origins, overwritten values and sensitive inputs.
- [When to use Parsley](https://parsley-coco.readthedocs.io/en/latest/docs/concepts.html): sometimes a dataclass or ordinary argparse is enough.
- [Earlier detailed examples](https://parsley-coco.readthedocs.io/en/latest/docs/legacy_examples.html): retained partial-dataclass and compatibility patterns.

The linked **latest** documentation follows `master`; its tutorials target 0.5.0.
[Stable documentation](https://parsley-coco.readthedocs.io/en/stable/) is the
unchanged documentation from the released tag.
[Migration notes](https://parsley-coco.readthedocs.io/en/latest/docs/release_050.html)
explain intentional compatibility changes. Published PyPI descriptions update only
with a future package release.

## Contribute

See the [development and documentation guide](https://github.com/victorgabillon/parsley/blob/master/docs/README.md).
[Report a bug](https://github.com/victorgabillon/parsley/issues) with a small dataclass,
the input sources and the output you expected.

Parsley builds on Python's dataclasses and argparse, PyYAML and dacite.
Licensed under [GPL-3.0-only](https://github.com/victorgabillon/parsley/blob/master/LICENSE).
