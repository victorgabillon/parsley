# Installation and quickstart

The Python requirement and runtime dependencies are declared in
[project metadata](../pyproject.toml). Examples target Python 3.14; a higher version is not automatically qualified.
Select a released version deliberately; a development checkout can differ from PyPI.

```bash
python -m pip install "parsley-coco==0.5.0"
```

This command is installation guidance, not part of building these docs.
Inspect resolved dependencies and reuse an existing compatible environment where
possible. Preserve frozen scientific environments and record actual package origins.

A small public-API example:

```python
from dataclasses import dataclass
from parsley import create_parsley


@dataclass
class Options:
    count: int = 2


parser = create_parsley(Options)
options = parser.parse_arguments(argv=["--count", "3"], strict=True)
assert options.count == 3
```

The distribution is `parsley-coco`; the import is `parsley`. Precedence is
`extra_args > CLI > YAML > dataclass defaults`. Omission differs from explicit
false, zero or null. `package_name` belongs to the factory, not `parse_arguments`.
