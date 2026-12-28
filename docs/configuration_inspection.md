# Explain a configuration

Available in **0.5.0**. Ordinary dataclasses still define the schema. Inspection observes the
same resolution and construction as ordinary parsing; it does not parse again,
reload files, construct a second configuration or evaluate discarded factories.

```python
from dataclasses import dataclass, field
from parsley import create_parsley


@dataclass(frozen=True)
class Options:
    workers: int = 2
    enabled: bool = True
    api_key: str = field(default="", metadata={"sensitive": True})


parser = create_parsley(Options)
result = parser.parse_result(
    argv=["--workers", "4"],
    extra_args={"workers": 0, "api_key": "example credential"},
    inspect=True,
)
print(result.explain())
assert result.configuration.workers == 0
assert result.as_dict()["configuration"]["api_key"] == "<redacted>"
```

The output includes the final value and its input layer, with the overwritten
CLI value and selected programmatic value underneath:

```text
workers = 0  [extra]
  overwritten cli: 4
  selected extra: 0
enabled = true  [default]
api_key = "<redacted>"  [extra]
```

`result.configuration` remains the application's ordinary, **unredacted** typed
object. `result.as_dict()` produces a separate redacted data view with
`configuration` and dotted-path `fields`. Each field contains its final `value`,
coarse `source` and available `history`; a contribution marked `selected` is the
effective input before constructor normalization. `result.explain()` formats that
view as plain text. Both methods also work without collecting history.

`result.history`, when requested, maps paths to tuples of `Contribution(source,
value, via)`. Values are sanitized snapshots, independent of later parser calls.
Nested file contributions name the file actually read. `Source("preset", path)`
identifies a provider-selected file; `via` records the selecting source chain.
This includes presets selected by a dataclass default. Ordinary `sources` keeps
its earlier coarse input-layer contract: a CLI-selected preset still belongs to
CLI there. File origins appear in the detailed history.

Within a field, paths, direct values or presets, and `_overwrite` inputs retain
their existing composition order. Across sources, Parsley retains its actual
`YAML + (CLI + extra)` grouping. A CLI scalar replaced by an extra mapping can
therefore leave lower YAML descendants effective; their origins remain YAML.

## Use it from a command line

The application owns the inspection switch using ordinary argparse. No reserved
Parsley option, automatic process exit or application startup is introduced.
The runnable [example](../examples/explain_config.py) exits after explanation:

```bash
python examples/explain_config.py --explain-config --workers 0 --enabled false
python examples/explain_config.py --explain-config --config_file_name options.yaml
python examples/explain_config.py --explain-config --workers invalid
```

The last command reports a value-free error and exits 2. Normal invocation uses
`parse_arguments` and starts the application's ordinary path. Existing argparse
aliases and converters still run once. As with `parse_result`, optional argparse
defaults must use `argparse.SUPPRESS`; put application defaults on the dataclass.

## Redaction and errors

Redaction hides common credential-like field names, fields with `repr=False`,
and `field(metadata={"sensitive": True})`. Metadata across all union alternatives and container item/value types
is considered, including overwritten or unselected arms. It hides descendants
of a sensitive parent and applies to history snapshots as they are collected.
Opaque objects are represented by a type placeholder without invoking their
`repr`. Lists and other collections are atomic contributions, with their contents
sanitized recursively.

Use `parse_result(..., inspect=True, redact=("service.credentials", "*.token"))`
for application-specific sensitive paths. Additional paths can be hidden when
calling `explain(redact=...)` or `as_dict(redact=...)`; they cannot unhide snapshots
already redacted during collection. Dotted paths/globs are an inspection
convention, not another schema. Applications must mark secrets with non-obvious
names or secrets embedded in otherwise ordinary text. Arbitrary strings cannot
reliably be classified as confidential.

Inspection suppresses Parsley's raw input logs and wraps failures in
`InspectionError`, exposing `path`, a value-free `reason`, and source kind.
During CLI inspection only, argparse's `exit_on_error` is temporarily disabled
on the parser and its subparsers, then restored even on failure. Standard argparse
errors become safe exceptions; help retains its normal successful exit. YAML snippets, raw input values and arbitrary constructor error
messages are not rendered. Normal parsing keeps its original exception types,
messages and causes. Ordinary value logs now format lazily; final-object logs use
the dataclass representation instead of eagerly copying it with `asdict`. Logger
levels and handlers remain application-owned. User converters, factories and constructors
remain responsible for their own logging and side effects.

## Deliberate limits

- Final values reflect constructor hooks; input history describes values before
  those hooks. `init=False` final fields are marked `derived`, without inventing
  dependency tracking for them. A redacted parent containing values from several
  sources is marked `mixed`.
- History records supplied values and needed preset reads. It never evaluates an
  unused factory to guess an overwritten default. Ordinary static defaults are
  visible as effective defaults, not a complete hypothetical default tree.
- Parent replacement and discarded union fields remain available in the sanitized
  `history` mapping even when they have no final leaf to display in `explain()`.
- No line/column attribution, environment capture, argparse response-file identity,
  include graph, artifact hashes or replay guarantees are promised. Collections
  remain atomic; keys containing dots are not disambiguated.
- The returned configuration and existing coarse source locations are raw public
  data. Only the inspection views and collected contribution snapshots are
  redacted. Do not serialize the configuration or exception context as a safe view.
- Parser instances retain diagnostic state and are not for concurrent use.
  Inspection temporarily uses argparse's exception mode on that instance. It does
  not redirect process output or suppress user factories' or constructors' output.
  Custom parsers and converters own their own output and exit behavior.

Applications own scientific provenance, experiment management and persistence.
The ordinary parse does not allocate the collector or snapshot history.

## A real Chipiron configuration

In an environment containing Chipiron and Parsley 0.5.0, run from the Parsley
checkout:

```bash
python examples/explain_chipiron.py
python examples/explain_chipiron.py --invalid
```

The example uses Chipiron's actual GUI input builder, one-match dataclass,
root YAML, player presets and nested strength overrides. It calls only
`parse_result`; it creates no script, manager, output folder, worker or game.
The ordinary GUI builder may log its selected participants.

The relevant explanation includes these values (installation prefixes omitted):

```text
base_script_args.seed = 0  [extra]
  overwritten cli: 19
  selected extra: 0
match_args.player_one.main_move_selector.anemone_args.stopping_criterion.tree_branch_limit = 4  [extra]
  overwritten preset (.../chess/Uniform.yaml) via extra: 100000
  selected extra: 4
match_args.player_two.main_move_selector.anemone_args.stopping_criterion.tree_branch_limit = 40  [extra]
  overwritten preset (.../chess/RecurZipfBase3.yaml) via extra: 1000
  selected extra: 40
gui = false  [extra]
  overwritten yaml (.../gui_launcher/exp_options.yaml): true
  selected extra: false
```

The programmatic view contains the same final configuration plus structured
source/history entries. It also demonstrates application-specific redaction of
`*.model_bundle.uri`. `--invalid` supplies a negative rollout limit and reaches
Anemone's actual constructor validation. It exits 2 with a value-free root
constructor diagnostic, preserving the original exception behavior for ordinary
parsing. Arbitrary constructor messages or attributes are never used as safe paths.
