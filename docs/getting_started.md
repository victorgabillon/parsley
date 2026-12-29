# Your first configuration

In about two minutes, you will turn a command-line value into a typed Python
configuration. You need **Python 3.14 or newer**. These examples target Parsley 0.5.0.

## Install

```bash
python -m pip install "parsley-coco==0.5.0"
```

The package name is `parsley-coco`; the Python import is `parsley`. To check your
installation:

```bash
python -c "from importlib.metadata import version; print(version('parsley-coco'))"
```

Expected output: `0.5.0`. If `python` is older than 3.14, select a compatible Python
interpreter before installing. An `ImportError` often means the script is running
with a different interpreter from the one used for installation.

## Define, parse, use

Save this complete file as `hello_report.py`, or
{download}`download it <examples/hello_report.py>`:

```{literalinclude} examples/hello_report.py
:language: python
:lines: 3-
```

Run it:

```bash
python hello_report.py
```

```text
Report(title='Weekly report', limit=3)
```

You defined the field names, types and defaults **once**. Parsley converted the CLI
text `"3"` to an integer, kept the title's default and constructed your `Report`.
There is no new configuration class to learn: `report.limit` is an `int` on an
ordinary dataclass.

## Read your actual command line

The example passes `argv` explicitly so it runs identically anywhere. Change the
parsing line to:

```python
report = parser.parse_arguments(strict=True)
```

Now your terminal supplies the arguments:

```bash
python hello_report.py --title "Friday report" --limit 5
```

```text
Report(title='Friday report', limit=5)
```

Use `python hello_report.py --help` to see the generated options. `strict=True`
rejects unknown options such as `--limti`; without it, the compatibility default
ignores unknown CLI arguments. Use `argv=[]` when you deliberately want no CLI
input, especially in tests and notebooks.

## Next: one app, several sources

[Build the report CLI](tutorial.md) adds a YAML file, nested output settings and a
Python override to this same application. Or [try the precedence demo](../index.rst#which-value-wins)
to see which source wins before writing more code.

For exact released documentation, choose [stable](https://parsley-coco.readthedocs.io/en/stable/).
The **latest** site follows the development branch; improvements to these guides
can appear before the next package release.
