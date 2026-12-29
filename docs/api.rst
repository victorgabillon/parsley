.. _public-api:
.. _parsley-public-api-entrypoints:

API reference
=============

Import the main entrypoints from ``parsley``. The distribution installed by pip
is ``parsley-coco``. ``T`` is your ordinary dataclass type; ``IsDataclass`` is the
structural typing protocol used for dataclass inputs. Sparse mappings are the
preferred representation for incomplete inputs.

The declarations below are extracted from the checked-out Python source at build
time, including parameter types and defaults. Class blocks show the actual
dataclass field declarations. Documentation builds read source without importing
Parsley or its runtime dependencies.

Parser creation
---------------

.. _create-parsley:

create_parsley
~~~~~~~~~~~~~~

.. source-signature:: src/parsley/factory.py create_parsley

Create a ``Parsley[T]`` around an automatically configured
``argparse.ArgumentParser``. Use :doc:`getting_started` for a complete example.

``args_dataclass_name``
  The dataclass class, not an instance. Fields supply CLI types and names;
  defaults and factories remain on the dataclass.
``should_parse_command_line_arguments``
  When false, high-level parse methods ignore CLI input while still resolving
  YAML and programmatic overrides.
``logger`` / ``verbosity``
  Use the supplied logger or Parsley's logger. The optional verbosity gates this
  parser's messages without changing logger levels or handlers. Ordinary logs
  can contain configuration values; inspection suppresses Parsley's raw logs.
``package_name``
  Filesystem root prepended to ``package://`` YAML references. Despite the
  parameter name, this is a directory path, not an import lookup. Configure it
  here, not on ``parse_arguments``.
``strict_config``
  Reject unknown YAML and programmatic keys, including nested keys. This is
  independent of CLI strictness, which is chosen when parsing.
``allow_cli_none``
  Opt in to ``none``/``null`` tokens for nullable CLI fields. By default nullable
  string fields keep those tokens as text. YAML ``null`` is already explicit null.

Returns ``Parsley[T]``. Invalid schemas or unsupported field conversions can fail
during parser construction; it does not construct an application configuration.

.. _parsley:

Parsley
~~~~~~~

.. source-signature:: src/parsley/parser.py Parsley.__init__

Prefer ``create_parsley`` unless integrating an existing argparse parser. Supply
``parser`` and ``args_dataclass_name`` explicitly; the other options have the same
meaning as the factory. For ``parse_result``, optional argparse inputs must use
``default=argparse.SUPPRESS`` so omitted and supplied values remain distinguishable.
See :doc:`input_resolution` for this contract.

``parser`` exposes the underlying argparse parser, for example to call
``print_help()``. ``args_config_file`` and ``merged_args`` are mutable diagnostics
from the most recent resolution, not the final typed configuration. A ``Parsley``
instance keeps parse state; do not share one instance across concurrent parses.

Parsing methods
---------------

All high-level methods compose values in this order, from lowest to highest
precedence: dataclass defaults, YAML, CLI, then ``extra_args``. Nested mappings
merge; explicitly supplied null, false, zero and empty values remain supplied.
The selected configuration is constructed after composition. User constructors,
``__post_init__`` and required factories run on that selected configuration.

``extra_args`` accepts a sparse mapping or a dataclass instance. Every field of an
ordinary dataclass instance is supplied, including its defaults; use mappings or
legacy sentinel-based partial instances for selective overrides. Inputs are not
mutated. ``config_file_path`` names the root YAML file; when omitted, the
``config_file_name`` input control can select it. An explicit path takes priority
over that control.

Unless stated otherwise, CLI tokens exclude the program name. ``argv=None`` reads
``sys.argv[1:]``; ``argv=[]`` supplies no tokens. Missing required fields and invalid
types fail during construction; see :ref:`api-errors`.

.. _parse-arguments:

Parsley.parse_arguments
~~~~~~~~~~~~~~~~~~~~~~~

.. source-signature:: src/parsley/parser.py Parsley.parse_arguments

Return the final ``T``. Unknown CLI tokens are discarded by default; ``strict=True``
rejects them through argparse. Normal help exits with ``SystemExit(0)`` and CLI
errors with ``SystemExit(2)``. If CLI parsing is disabled, both ``argv`` and
``strict`` are ignored, including help and invalid tokens.

.. _parse-known-arguments:

Parsley.parse_known_arguments
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. source-signature:: src/parsley/parser.py Parsley.parse_known_arguments

Return ``(configuration, remaining_tokens)``. Known arguments are parsed once;
unknown tokens remain in argparse's order for another parser. Invalid known
values still fail. With CLI parsing disabled, all supplied tokens (or
``sys.argv[1:]``) are returned in a new list.

.. _parse-result:

Parsley.parse_result
~~~~~~~~~~~~~~~~~~~~

.. source-signature:: src/parsley/parser.py Parsley.parse_result

Return a :ref:`parse-result-type` with the configuration, supplied paths, sources
and remaining CLI tokens from the same parse. ``strict=True`` rejects unknown CLI
tokens; otherwise they are preserved in ``remaining``.

``inspect=False`` collects effective source information without input history.
``inspect=True`` additionally records sanitized contributions, suppresses Parsley's
raw-value logging, and turns resolution/construction failures into
:ref:`inspection-error`. It does not evaluate unused factories or reparse inputs.
``redact`` accepts dotted field paths and glob patterns; it affects inspection
views, never the application's raw ``configuration``. See
:doc:`configuration_inspection` for a runnable example and security boundaries.

For an existing argparse parser, unsuppressed optional defaults raise
``PresenceTrackingError``. Use dataclass defaults and ``argparse.SUPPRESS``;
``parse_arguments`` retains legacy argparse-default behavior.

Lower-level methods
~~~~~~~~~~~~~~~~~~~

.. source-signature:: src/parsley/parser.py Parsley.parse_command_line_arguments

Parse CLI tokens and resolve their sparse mapping, without constructing ``T`` or
merging YAML/programmatic layers. Unlike the high-level methods, this explicitly
parses even when ``should_parse_command_line_arguments=False``. ``args`` has the
same token semantics as ``argv`` above. Unknown arguments are discarded unless
``strict=True``.

.. source-signature:: src/parsley/parser.py Parsley.parse_config_file_arguments

Read and resolve the YAML file into ``args_config_file``; return ``None``. This
mutates parser state and does not construct ``T``. ``strict_config`` and
``package_name`` apply. High-level parsing calls it as needed; calling it first
does not make that file the default for subsequent high-level parses.

.. source-signature:: src/parsley/parser.py Parsley.parse_arguments_with_command_line_args

Return ``T`` from already parsed, nested ``args_command_line``, optional YAML and
``extra_args``. ``None`` means no CLI values. It performs the same resolution and
construction as the high-level methods; it does not interpret argv or apply
argparse token validation. Prefer this method only when another caller already
owns token parsing.

.. source-signature:: src/parsley/parser.py Parsley.log_parser_info

Write the most recent ``merged_args`` to
``<output_folder>/inputs_and_parsing/base_script_merge.yaml``. The directory must
already exist; filesystem errors propagate. This legacy diagnostic contains raw
values and is **not** a redacted inspection export. Use ``ParseResult.as_dict`` or
``explain`` for inspection.

Result and inspection types
---------------------------

.. _parse-result-type:

ParseResult
~~~~~~~~~~~

.. source-signature:: src/parsley/resolution.py ParseResult

A frozen, slotted generic dataclass. Obtain it from ``parse_result``:

``configuration``
  The final ``T``, with raw application values. It is omitted from ``repr`` but
  is not redacted or made immutable by ``ParseResult``.
``provided``
  Effective supplied dotted paths, including explicitly empty collections.
  Omitted defaults are not supplied inputs.
``sources``
  Mapping of leaf paths to ``Source``. Sources describe inputs before user
  constructor normalization; non-mapping collections are atomic. Presets belong
  to their selecting layer here, with root YAML location rather than line numbers.
``remaining``
  Unconsumed CLI tokens as a tuple.
``history``
  ``None`` unless inspection was requested; otherwise a mapping of paths to
  sanitized ``Contribution`` tuples. This records observed input contributions,
  not an exhaustive audit of every overwritten/default/constructor-derived value.
``_redact``
  Internal remembered redaction patterns; use the public ``redact`` parameters.

.. source-signature:: src/parsley/resolution.py ParseResult.as_dict

Return a new inspection dictionary with ``configuration`` (a sanitized snapshot)
and ``fields`` (dotted paths mapped to ``value``, ``source`` and ``history``).
Each history item has ``source``, ``value``, ``via`` and ``selected``. Source
objects become dictionaries with ``kind`` and ``location``. Extra ``redact``
patterns add to those supplied at parse time. Unsupported arbitrary objects are
represented by type name, without calling their ``repr``. This is an inspection
view, not a lossless configuration serialization or replay format.

.. source-signature:: src/parsley/resolution.py ParseResult.explain

Return human-readable text for the same redacted view, with one effective value
per line and available selected/overwritten contributions underneath. It returns
a string; it does not print, write files or add an automatic CLI flag.

.. _source:

Source
~~~~~~

.. source-signature:: src/parsley/resolution.py Source

A frozen, slotted dataclass. ``kind`` names the layer or attribution category;
``location`` optionally names a YAML file. ``preset`` is used in inspected
history; ``derived`` and ``mixed`` can describe values in inspection views when
one original leaf source cannot be assigned. Locations are not YAML line/column
coordinates and are omitted for redacted paths in inspection views.

.. _contribution:

Contribution
~~~~~~~~~~~~

.. source-signature:: src/parsley/resolution.py Contribution

A frozen, slotted snapshot in ``ParseResult.history``. ``source`` is the immediate
origin, ``value`` is sanitized, and ``via`` lists the selecting source chain for
nested YAML/preset references. Frozen records do not imply deep immutability of
arbitrary values. Redaction protects known sensitive fields and requested paths;
applications must still identify their own secrets.

.. _inspection-error:

InspectionError
~~~~~~~~~~~~~~~

.. source-signature:: src/parsley/inspection.py InspectionError.__init__

A ``ValueError`` exported from ``parsley``. Attributes ``path``, ``reason`` and
``source`` describe invalid configuration without raw input values or a displayed
original exception chain. Available when ``inspect=True``; normal parsing retains
its original exception types. Unknown-key text is treated as untrusted input,
not automatically exposed as a schema path. Application callbacks, custom
argparse actions and user code can emit their own messages outside this protection.

Direct YAML and object resolution
---------------------------------

.. _resolve-yaml-file-to-base-dataclass:

resolve_yaml_file_to_base_dataclass
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. source-signature:: src/parsley/recursive_dataclass_with_path_to_yaml.py resolve_yaml_file_to_base_dataclass

Resolve ``yaml_path`` against ``base_cls`` and construct ``T``, without CLI or
extra-argument layers. ``package_name`` supplies the package root for
``package://`` paths. ``strict_keys=True`` rejects unknown configuration keys,
including nested YAML references. ``raise_error_with_nones`` and
``level_of_recursion`` remain accepted compatibility parameters; they no longer
control null validation or logging depth. Required/nullable fields are validated
by final construction, and explicit nullable ``None`` is preserved.

Malformed YAML raises ``ConfigFileProcessingError``; unreadable files raise
``YamlFileReadError``. Their original causes and file context are retained.
Construction and constructor failures propagate with contextual notes.

.. _resolve-extended-object:

resolve_extended_object
~~~~~~~~~~~~~~~~~~~~~~~

.. source-signature:: src/parsley/recursive_dataclass_with_path_to_yaml.py resolve_extended_object

Resolve a sparse mapping, legacy partial dataclass or ordinary dataclass against
``base_cls`` and return ``T``. Presets and nested path/overwrite controls use the
same resolver as parser input. The parameters have the same semantics as the YAML
helper above. An ordinary dataclass contributes all its fields; this function is
not a pass-through identity operation for already resolved objects. Consumers
that already own a validated final ``T`` should avoid resolving it again.

Retained partial-dataclass helpers
----------------------------------

These helpers remain available for compatibility. New incomplete inputs should
normally be sparse mappings against the original schema. The generated classes
are input representations, not replacements for the final application dataclass.

.. _make-partial-dataclass-with-optional-paths:

make_partial_dataclass_with_optional_paths
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. source-signature:: src/parsley/alternative_dataclasses.py make_partial_dataclass_with_optional_paths

Exported from ``parsley``. Given dataclass class ``cls``, return a generated class
whose fields default to ``notfilled`` and which supports nested
``<field>_path_to_yaml_file`` and ``<field>_overwrite`` controls. Construct that
class with keyword arguments and pass the instance as ``extra_args`` or to
``resolve_extended_object``. The sentinel means omission; explicit ``None`` is a
supplied value, valid only where the original field permits it.

Other compatibility helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Import these from ``parsley.alternative_dataclasses``:

.. source-signature:: src/parsley/alternative_dataclasses.py make_partial_dataclass

Return a cached generated class with keyword-only fields defaulting to ``None``.
Nested dataclasses and unions are transformed. This older representation cannot
reliably express omission separately from explicit null; prefer mappings or the
sentinel-based helper. A non-dataclass raises ``DataclassTypeError``.

.. source-signature:: src/parsley/alternative_dataclasses.py make_partial_dataclass_notfilled

Return a cached generated class with keyword-only fields defaulting to
``parsley.sentinels.notfilled``. Nested dataclasses, unions and generic containers
are transformed. It preserves omission separately from explicit null and raises
``DataclassTypeError`` for a non-dataclass.

.. source-signature:: src/parsley/alternative_dataclasses.py make_dataclass_with_optional_paths_and_overwrite

Return an extended dataclass class with nested YAML-path and overwrite controls.
``cls`` must be a dataclass (the implementation asserts this). ``_processed`` is
an internal recursion cache; leave it unset. Scalar defaults/factories are
retained in this intermediate class. Combining it with the sentinel-based partial
helper is what ``make_partial_dataclass_with_optional_paths`` does.

``parsley.sentinels.notfilled`` and ``is_notfilled(value)``
  The omission sentinel and its type-based predicate. Use ``is_notfilled`` rather
  than relying on object identity after copying. These are compatibility imports,
  not needed for ordinary sparse mappings. ``None`` is never this sentinel.

.. source-signature:: src/parsley/sentinels.py is_notfilled

.. _api-errors:

Errors and validation boundaries
--------------------------------

Normal parsing preserves errors from argparse, YAML, conversion, dataclass
construction and your own constructors. Catch specific exceptions at your
application boundary; use ``parse_result(inspect=True)`` when the diagnostic must
avoid raw input values.

.. list-table:: Common failure types
   :header-rows: 1
   :widths: 28 31 41

   * - Import / type
     - Trigger
     - Recovery
   * - ``SystemExit``
     - argparse help (0) or CLI errors (2)
     - Use valid tokens; enable CLI strictness to reject unknown tokens.
   * - ``parsley.resolution.PresenceTrackingError``
     - ``parse_result`` with implicit optional argparse defaults
     - Put defaults on the dataclass and suppress optional argparse defaults.
   * - ``parsley.resolution.UnknownConfigKeyError``
     - Unknown key with strict configuration validation
     - Correct the dotted key; ``path`` identifies the offending key.
   * - ``parsley.errors.ConfigFileProcessingError``
     - Invalid YAML, or parser-level file processing failure
     - Inspect the file context and chained cause in a trusted diagnostic.
   * - ``parsley.recursive_dataclass_with_path_to_yaml.YamlFileReadError``
     - Direct YAML helper cannot read a file
     - Check its path and availability.
   * - ``parsley.recursive_dataclass_with_path_to_yaml.PackageRootRequiredError``
     - ``package://`` without a configured package root
     - Supply ``package_name``.
   * - ``PathValueTypeError`` / ``OverwriteValueTypeError`` in the same module
     - Non-string path or non-mapping nested overwrite
     - Supply a path string or sparse nested mapping.
   * - ``dacite.MissingValueError`` / ``dacite.WrongTypeError`` / ``dacite.UnionMatchError``
     - Required field missing or final value incompatible with the schema
     - Complete or correct the winning configuration value.
   * - ``parsley.utils.FieldUnionParsingError``
     - A supplied value cannot be converted to the declared field type
     - Correct the supplied representation or supported union selection.
   * - ``parsley.construction.UnresolvedDefaultError``
     - A constructed default still contains an unresolved preset
     - Move the preset to a supported input/default resolution boundary.
   * - ``parsley.InspectionError``
     - Resolution/construction error with inspection enabled
     - Use ``path``, ``reason`` and ``source`` for a sanitized report.

These are the relevant supported error boundaries, not an exhaustive inventory
of every historical exception class in implementation modules. User constructors
may raise their own exceptions. See :doc:`concepts` for supported field shapes
and :doc:`input_resolution` for omission, precedence and strictness.

Implementation reference
------------------------

The public signatures above are source-backed. For implementation details:
:source:`factory <src/parsley/factory.py>`,
:source:`parser <src/parsley/parser.py>`,
:source:`result types <src/parsley/resolution.py>`,
:source:`construction <src/parsley/construction.py>`,
:source:`YAML resolution <src/parsley/recursive_dataclass_with_path_to_yaml.py>` and
:source:`partial helpers <src/parsley/alternative_dataclasses.py>`.
