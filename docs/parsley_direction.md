---
no-search: true
---

# Parsley direction and consumer review

Review baseline: Parsley `b3bbc838` and Chipiron `38428d7e`, 28 December 2026.
The P0/P1 assessment below is retained as its original review. P1/P2 shipped in
0.4.0; P3–P5 shipped in [0.5.0](release_050.md). The
[architecture review](mapping_resolution_p3.md) retains the dated local measurements
and former recommendations; the 0.5.0 guide defines the accepted maintenance policy.

The [P2 release record](release_040.md) adds real consumer findings and the
publication/adoption sequence.

## Recommendation

Keep Parsley as a small typed composition library over argparse, PyYAML and
dacite. Its distinctive value is resolving existing YAML/preset/GUI inputs
before ordinary dataclass construction. Do not grow an experiment framework or
introduce another configuration language. Keep replacement an option: jsonargparse
is the closest integrated competitor; Tyro is especially attractive for new
dataclass-first CLIs. A replacement needs consumer parity evidence, not preference
for our implementation or an attractive demo.

The April 2025 history establishes the intention: recursive YAML (`2e7c0f1`),
enum presets (`9bfb208`), partial GUI input (`7460ba7`), and overwrites (`0870e55`)
precede discriminator support (`7659b7f`). README `9011df9` already promises
dataclass definitions shared by CLI, YAML and extra arguments. October 2026 added
boolean tokens, separate missing/null caches and explicit argv. `529a40a` made
construction occur after composition. Preserve that correction: required inputs,
once-only hooks, skipped overridden factories and custom-parent-factory semantics
are scientific compatibility contracts, not cleanup opportunities.

The main accidental complexity is successive generated schema variants,
permissive union fallback and broad exception swallowing. They lose metadata and
make rich typing harder to reason about. The root CLI extension unnecessarily
inherited the user's class, breaking frozen roots. Other confirmed gaps were
dropping explicit CLI None, losing source information, global logging setup at
import/factory time, and unknown keys disappearing during conversion. P1 fixes
these concrete boundaries without replacing construction or scientific defaults.
Click is declared but has no imports under `src/parsley`; dependency removal is a
separate reviewed change. No dependency identity changes are included here.

## Consumer inventory

Paths below are relative to the named repository. Review included current callers,
nearest tests and repository guides. Anemone was read at `7d88e18a`, Atomheart at
`338bc707`, Coral at `e79f6cf4`, Valanga at `7a700865`.

| Consumer | Current behavior and best opportunity |
| --- | --- |
| Chipiron `scripts/factory.py`, `scripts/script.py` | `create_parsley` feeds `Script.initiate`; the latter creates output directories. Keep read-only tools independent of that lifecycle. Remove the need for global logging suppression. |
| Chess player/game/match tags; `players/player_ids.py`, `games/domain/{game,match}` | Nested enum/package YAML and discriminator unions already work. Retain the public loaders and preset semantics; selectively adopt strict keys after inventory. |
| `scripts/gui_launcher/builders.py` | Generated partials and overwrites preserve selective GUI input. Mapping overrides reduce dynamic class construction at call sites. Do not conceal incomplete-player/name failures by supplying new defaults. |
| Chess `scripts/learn_nn_supervised/training_args.py`, dataset and Coral architecture schemas | Application validation, nullable paths and custom factories matter. Partial training input must keep explicit dataset/model selections under the 0.3 rule. |
| `docs/maintenance/parsley_030_adoption.md`, `tests/learning/test_parsley_consumer_compatibility.py` | Existing 58-case historical inventory is evidence of prior adoption, not qualification of P1. Its documented frozen-root/logging limitations are now addressable. |
| `bootstrap/growth_recap.py` | Already wraps argparse in Parsley; retains env fallback and independent rich/plain flags. P1 permits a frozen input DTO and removes the reason for global log suppression. |
| `bootstrap/training_recap.py` | Argparse directly supplies a render/watch loop with mutually exclusive modes. A typed adapter works, but adds a DTO without removing the parser: defer migration unless another consumer needs those typed inputs. |
| `bootstrap/launcher.py`, `bootstrap/bootstrap_args.py` | Large explicit argparse surface feeds frozen domain inputs; repeated argv scans track supplied scientific options. Strongest provenance opportunity, starting with a small option group. Fresh-operation defaults remain application policy. |
| `bootstrap/operator_cli.py`, `bootstrap/lifecycle.py` | Native shlex `experiment.args`, subcommands, refusal rules and saved-recipe comparison. Keep routing, nested-include refusal and resume authorization here. Replace supplied-option scans only after parser-contract adoption. |
| Anemone `node_selector/linoo/types.py`, `tree_manager/opening_expansion_config.py`, argument-contract tests | Direct test dependency on Parsley; nested Literal/enum selectors and frozen rollout dataclasses are inputs to Chipiron. Keep runtime annotations available and required discriminators explicit. |
| Coral `neural_networks/neural_net_architecture_args.py` | Indirect adoption through Chipiron's typed nested model arguments. No direct Parsley import/dependency found in source/tests/project metadata. Preserve its model/constructor contracts. |
| Atomheart game dynamics and Valanga protocols | No direct Parsley adoption found in source/tests/project metadata. These libraries own rules/protocols; introducing a configuration dependency here has no demonstrated value. |

Bootstrap's argparse use is substantially justified: stable hyphenated options,
special converters, response files, mutually exclusive groups, command routing,
and lifecycle refusal/authorization are real application boundaries. Frozen root
failure, missing explicitness, global logging and incomplete generic CLI support
also made generated Parsley unsuitable. Manual source scans, duplicate input
defaults and namespace-to-DTO boilerplate are migration targets; saved-recipe
compatibility, fresh-run defaults, validation of budgets and side effects are not.

## Alternatives and ideas to adopt

Primary documentation and source reviewed on 28 December 2026; no alternative
was installed or benchmarked. Dependency descriptions concern the linked current
source, not a promise about every released version. Complexity judgments are
architectural assessments, not measured performance rankings.

| Approach | Fit, tradeoff and useful design idea |
| --- | --- |
| [Tyro](https://brentyi.github.io/tyro/api/tyro/) | Typed dataclasses/functions, explicit argv, unknown-token returns and constructor extensions. Excellent single-definition ergonomics. Existing YAML is supplied as defaults, not Parsley's preset composition contract. Adopt field-derived help and explicit missing markers. |
| [jsonargparse](https://jsonargparse.readthedocs.io/en/stable/) | Argparse-shaped API, structured types, configuration files and delayed instantiation. Closest replacement candidate, but config options apply at their CLI position, unlike Parsley's fixed layer precedence. Its broad linking/subclass/loader surface is more machinery than the immediate task requires. |
| [Pydantic](https://docs.pydantic.dev/latest/concepts/dataclasses/) / [Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) | Strong diagnostics, adapters, aliases and validation; Settings supplies configurable source order and CLI support. Plain dataclass support exists, but Settings centers a model/source system and different default/coercion behavior. Adopt explicit source hooks, not mandatory model inheritance. |
| [Hydra](https://hydra.cc/docs/tutorials/structured_config/intro/) / [OmegaConf](https://omegaconf.readthedocs.io/en/latest/structured_config.html) | Strong composition and experiment-oriented configuration. Dataclasses provide schema, but effective config is a configuration container; unions have limits. Interpolation/config groups and run machinery are a poor fit for Bootstrap's existing ownership. Adopt visible composition order and full-key diagnostics. |
| [Cyclopts](https://cyclopts.readthedocs.io/en/stable/) | Typed functions and user classes, help from documentation, custom converters/validators and configuration sources. Compelling new command applications; replacing established argparse routing remains a migration. Adopt source-aware errors and separate token presence from value truthiness. |
| [Click](https://click.palletsprojects.com/en/stable/commands-and-groups/) / [Typer](https://typer.tiangolo.com/features/) | Excellent commands, switches and application CLI conventions; Typer derives options from annotations. Nested dataclass/preset composition still needs a layer. Click's parameter-source API is the right precedent for explicit-default tracking. |
| [argparse](https://docs.python.org/3.14/library/argparse.html) + [dataclasses](https://docs.python.org/3.14/library/dataclasses.html) | No third-party CLI dependency; predictable custom actions and ordinary constructors. `SUPPRESS` directly expresses omission. Typed construction, merging and diagnostics still require glue: keep that glue in Parsley. |
| [cattrs](https://catt.rs/en/stable/why.html) | Elegant conversion at application boundaries without modifying domain types. A future alternative to conversion internals, not a CLI/source-resolution replacement. Constructor/default-factory parity would need proof before swapping dacite. |

Source inspection sharpens these comparisons. Tyro's maintained
[configuration guidance](https://brentyi.github.io/tyro/examples/overriding_configs/)
warns that preconstructed defaults can run hooks again; that is directly relevant
to Parsley's existing constructor tests. Hydra's
[defaults-list guidance](https://hydra.cc/docs/tutorials/structured_config/defaults/)
documents unintuitive composition order, and its
[run guide](https://hydra.cc/docs/tutorials/basic/running_your_app/working_directory/)
describes output directories/logging; default cwd changes are **not** assumed.
These maintainer accounts are useful practitioner evidence of real integration
costs, not reasons to dismiss the libraries.

jsonargparse's current
[implementation](https://github.com/mauvilsa/jsonargparse/blob/main/jsonargparse/_core.py)
contains value-source/provenance handling, including private dump options; stable
documentation did not establish a public equivalent of the proposed result API.
Do not claim it lacks provenance or bind a migration to private hooks. Cyclopts'
[argument implementation](https://github.com/BrianPugh/cyclopts/blob/main/cyclopts/argument/_argument.py)
tracks token sources and explicit empty mappings. Pydantic Settings exposes
previous source data to custom sources, which is more useful than inferring
explicitness from a final model alone.

Dependency cost also differs: current Tyro
[metadata](https://github.com/brentyi/tyro/blob/main/pyproject.toml) lists typeguard,
docstring-parser and typing helpers; jsonargparse uses
[optional extras](https://github.com/mauvilsa/jsonargparse/blob/main/pyproject.toml)
for YAML/signatures and other formats. Cyclopts
[metadata](https://github.com/BrianPugh/cyclopts/blob/main/pyproject.toml) includes
attrs, Rich, rich-rst and docstring-parser, with YAML optional. Settings adds
[Pydantic, dotenv and typing helpers](https://github.com/pydantic/pydantic-settings/blob/main/pyproject.toml).
Adopting one of these is not justified merely to repair omission tracking.

## P1 proof and before/after

[Resolution regressions](../tests/test_resolution.py) cover explicit null, false,
zero, empty values, explicit defaults, all three input layers, nested sources,
frozen/slots types, constructor/factory counts, aliases, help, subcommands,
argfiles, disabled CLI, invalid keys/types and logging isolation. Existing
construction/CLI/boolean/preset/YAML/README regressions protect the prior behavior.

[Isolated Chipiron prototypes](../tests/test_chipiron_prototypes.py) use copied
input shapes and the actual Random/Gui_Human YAML payloads. They compare parsed
values for nine growth combinations and four training combinations, preserve four
training refusal cases, and exercise omitted/none/0/64/unbounded horizon recipes
plus nested-argfile refusal. No render/watch loop, installed Chipiron package,
scientific execution or resume operation runs in these fixtures.

| Boundary | Before | After / measured scope |
| --- | --- | --- |
| Frozen root | `TypeError` before parsing | Frozen nested/slots fixtures construct successfully. |
| Explicit null | Suppressed argparse action returning None was dropped; default 2 won | Same input now yields None; omission still yields 2. |
| GUI player override | Partial factory plus two generated class calls | One nested mapping through the same resolver; both yield identical resolved player values. |
| Launcher horizon subset | One separate argv/prefix scan needed in addition to parsing | Zero scans/reparses; membership in `provided` distinguishes omission and explicit default even inside an argfile. |
| Help/alias | Metadata was discarded by generated schemas | One field supplies description plus old/new spellings; exact help and parse tests cover it. |
| Training recap | Existing parser/namespace | Typed adapter adds a seven-field DTO and preserves CLI declarations. No net code reduction claimed; defer broad migration. |

For example, the old GUI form needs
`partial(Match)(player_one_overwrite=partial(Player)(oracle_play=True))`.
The new form is `extra_args={"player_one_overwrite": {"oracle_play": True}}`.
The unchanged CLI-selected preset supplies name and selector in both cases.

For the launcher subset, replace token-prefix inference with:

```python
result = Parsley(suppressed_default_parser, LauncherInputs).parse_result(argv=argv)
if "rollout_max_extra_steps" in result.provided:
    compare_with_saved_recipe(result.configuration.rollout_max_extra_steps)
```

The application still decides whether that comparison rejects a resume. Omitted
raw input and explicit `none` may both have value None, while only the latter
requests a comparison. The prototype uses an in-memory saved horizon of 17 to
prove this distinction; it does not change or resume an experiment.

## P2–P5 priorities

1. **P2: real consumer proof, locally implemented.** Growth freezes its input
   DTO and uses local logging; GUI mapping overrides preserve selected presets and
   final typed configuration. The owner accepted the intermediate GUI representation
   change, including the legacy import path. The actual rollout group uses
   `argparse.SUPPRESS` alone: a Parsley adapter was unnecessary. Production argument
   files, fresh defaults and saved-recipe refusals are covered. Publication, exact
   dependency identities and ordinary hosted qualification remain separate.
2. **P3: simplify dynamic dataclass construction.** Make fewer intermediate
   representations and less metaprogramming the central objective. Investigate
   resolving most partial input as mappings against the original dataclass schema,
   constructing final domain objects only after composition. Preserve explicit
   omission/null/defaults, custom factories, constructor behavior, nested presets
   and discriminators. Inventory remaining public partial-helper consumers and
   give each a clean migration path before considering helper removal. Use actual
   Anemone/Coral cases and the constructor corpus; typed collections, recursive
   schemas, InitVar, aliases and ambiguous unions are discriminating cases,
   not a reason to expand the public API preemptively.
3. **P4: richer inspection when needed.** Record nested preset filenames/locations,
   duplicate YAML key errors, environment adapters and redaction-aware inspection.
   Decide whether exact source history is worth its retention/API cost. Keep
   artifact provenance and scientific recipe compatibility in Bootstrap.
4. **P5: adoption decision and conventions.** Run the same consumer corpus against
   a specific jsonargparse or Tyro adapter, under separately approved setup.
   Prefer replacement/integration if it removes more recurring complexity than
   it introduces while preserving semantics. Measure application declarations,
   custom converters and error quality, not just package LOC or startup speed.

Proposed future coding-agent convention: define a parameter's type, default and
meaning once on its input dataclass; keep help/aliases as field metadata when
generating CLI. Use suppressed argparse defaults for hand-written compatibility
surfaces. Never infer supplied values by truthiness/default equality. Apply domain
validation after composition; keep persistence and launch effects outside parsing.
Every new scientific option needs omission, explicit-default and resume-refusal
coverage. This is a proposal, not a change to AGENTS.md or workspace policy.

Remaining P1 limits are explicit in [the API guide](input_resolution.md): source
layers rather than a complete include/history graph, strict keys rather than
strict coercion/union uniqueness, and legacy parser defaults requiring deliberate
adoption. Consumer fixtures are bounded development evidence, not hosted or
installed qualification. No production dependency was added.
