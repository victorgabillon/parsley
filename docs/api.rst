Parsley public API entrypoints
==============================

This is a curated source reference, not an automatically generated inventory of
private modules. Follow the linked definitions for signatures and docstrings.
The documentation builder does not import these modules or mock missing scientific
dependencies. Existing runtime/typing/installed-package CI validates imports and
behavior separately; a successful prose build does not replace those checks.

``create_parsley``
  Factory; package_name is configured here.
  :source:`Source <src/parsley/factory.py>`.

``Parsley.parse_arguments / parse_known_arguments``
  Explicit argv, strict validation and remaining-argument composition.
  :source:`Source <src/parsley/parser.py>`.

``configuration construction``
  Compose before final dataclass construction; isolate caller inputs.
  :source:`Source <src/parsley/construction.py>`.

``YAML resolution``
  Nested package references and contextual YAML failures.
  :source:`Source <src/parsley/recursive_dataclass_with_path_to_yaml.py>`.
