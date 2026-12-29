# Build a report CLI

Our application previews settings for a weekly report. It does not write files or
contact a service: you can experiment safely and see the complete configuration.
Start with the [two-minute example](getting_started.md) if Parsley is new to you.

## 1. Add nested output settings

Save {download}`report.py <examples/report.py>` in an empty directory.
This is the entire program:

```{literalinclude} examples/report.py
:language: python
:lines: 3-
```

`Output` describes presentation. `Report` has its own fields and an `Output`.
`default_factory=Output` gives each configuration its own nested default. Both
classes are frozen: Parsley constructs them normally, with no later mutation.
The `configure` function lets the terminal and another Python caller share this
same entry point.

```bash
python report.py --limit 5 --output.color false
```

```text
Report(title='Weekly report', limit=5, output=Output(format='text', color=False))
```

A dotted option selects a nested field. Changing `output.color` leaves
`output.format` alone. Boolean options accept explicit values: `--output.color false`
is different from leaving that option out.

## 2. Add YAML

Save {download}`report.yaml <examples/report.yaml>` beside the script:

```{literalinclude} examples/report.yaml
:language: yaml
```

```bash
python report.py --config_file_name report.yaml
```

```text
Report(title='Weekly report', limit=20, output=Output(format='html', color=True))
```

The YAML file is sparse: it needs only the settings you want to change.
`--config_file_name` is a generated Parsley option. A Python caller can instead
pass `config_file_path="report.yaml"` directly to a parser method.

## 3. Override just one value

```bash
python report.py --config_file_name report.yaml --limit 0 --output.color false
```

```text
Report(title='Weekly report', limit=0, output=Output(format='html', color=False))
```

Zero really wins over YAML's twenty. `False` really wins over the default `True`.
The title is still the default, and the HTML format still comes from YAML.
Parsley does not give zero any special application meaning: here it is simply an
integer. Your report implementation decides whether zero means no rows or
something else.

## 4. Call the same application from Python

Save this as `scheduled_report.py`, beside the other files:

```python
from report import configure

report = configure(
    ["--config_file_name", "report.yaml", "--limit", "0", "--output.color", "false"],
    extra_args={"limit": 3},
)
print(report)
```

```bash
python scheduled_report.py
```

```text
Report(title='Weekly report', limit=3, output=Output(format='html', color=False))
```

The explicit Python override wins. It does not reset `output` or `title`.
For nested overrides, use a sparse mapping such as
`extra_args={"output": {"format": "text"}}`. Avoid constructing an entire `Report`
merely to supply one value: its other fields would then be supplied too.

## 5. Ask where a value came from

In the same directory, run this Python code:

```python
from parsley import create_parsley
from report import Report

result = create_parsley(Report).parse_result(
    config_file_path="report.yaml",
    argv=["--limit", "0", "--output.color", "false"],
    extra_args={"limit": 3},
    inspect=True,
)
assert result.configuration.limit == 3
assert result.sources["limit"].kind == "extra"
assert result.sources["output.format"].kind == "yaml"
print(result.explain())
```

The explanation lists final values, input sources and available overwritten
contributions. Inspection is optional; the ordinary `parse_arguments` path does
not collect that history. See [inspection and redaction](configuration_inspection.md)
for the exact limits and safe handling of secrets.

## When something goes wrong

| Symptom | What to check |
| --- | --- |
| An option seems ignored | Use `strict=True`; check spelling and higher-priority `extra_args`. |
| YAML file is not found | Paths are relative to the process's working directory; use an absolute path when appropriate. |
| `--limit many` fails | The schema declares `int`; CLI text must convert to that type. |
| A YAML typo is accepted | Use `strict_config=True`, as this program does. CLI strictness and configuration-key strictness are separate. |
| Unexpected arguments appear in a notebook | Pass `argv=[]` rather than reading the notebook process's command line. |

Continue with [recipes](recipes.md), the [presence and merging contract](input_resolution.md),
or the [API reference](api.rst). The companion files are also used by the interactive
homepage and its regression tests.
