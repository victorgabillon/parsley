# Case study: explain a Chipiron match configuration

Chipiron is a board-game application that uses Parsley for nested match, player
and search configuration. Its GUI selects named player presets and applies a
small number of strength overrides. This is a useful advanced example of why
sparse inputs matter: changing a search limit must retain the selected player's
other settings.

Start with the [general recipes](recipes.md) and [inspection guide](configuration_inspection.md)
if you are new to Parsley. Chipiron is not needed to use Parsley or to run those
examples. This case study requires a compatible existing Chipiron installation;
it is not an instruction to install its scientific dependencies or run a match.

## Follow the real input path

The [GUI builder](https://github.com/victorgabillon/chipiron/blob/main/src/chipiron/scripts/gui_launcher/builders.py)
returns a script selector, a sparse mapping and a YAML configuration path. The
important part of its input has this shape:

```python
# Shape of GUI input; the real builder supplies the enum selectors and full keys.
{
    "base_script_args": {"seed": 0},
    "match_args": {
        "player_one": "Uniform",
        "player_one_overwrite": {
            "main_move_selector": {
                "anemone_args": {"stopping_criterion": {"tree_branch_limit": 4}}
            }
        },
    },
}
```

This illustration is not a replacement for the runnable builder: real inputs also
include literal/enum type discriminators and a match preset. The selected player
preset remains an input until Parsley composes its YAML with the override. No
partial dataclass is needed to represent this choice.

In ordinary application startup, `Script.initiate` passes CLI, root YAML and that
mapping to a parser for `MatchScriptArgs`. The explanation example calls that
parser directly, avoiding script startup and its output-directory creation.

## Run the configuration-only example

In an environment containing Chipiron and Parsley 0.5.0, run from the Parsley
checkout. The [example source](../examples/explain_chipiron.py) uses the real GUI
builder rather than a copied schema:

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

## Keep the construction boundary explicit

The useful application pattern is to resolve incomplete inputs once, then pass the
completed dataclass to the code that uses it. Do not call a resolver again merely
because a nested object crosses a function boundary: `resolve_extended_object`
is a compatibility resolution entry point, not an identity-preserving marker for
an already resolved object. It can reconstruct dataclasses and run their hooks.

Chipiron also retains a call to this helper at its match-manager boundary for
callers that may supply unresolved presets. This case study does not claim that
all Chipiron paths have eliminated repeated construction. Distinguish such direct
callers from inputs already resolved by `Script.initiate` before simplifying that
boundary; preserve tests for constructor behavior and custom factories.

Inspection explains observed input contributions. It does not record game
execution, scientific replay identity, artifact hashes or saved-run compatibility.
Those remain Chipiron's responsibility. The example creates no match manager and
performs no scientific execution.
