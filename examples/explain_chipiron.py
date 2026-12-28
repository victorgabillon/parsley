"""Explain a real Chipiron match configuration without starting a script or game.

Run in an environment containing Chipiron and Parsley 0.5.0. No application output
directory, match manager, worker or scientific run is created.
"""

import argparse

from chipiron.players.player_ids import PlayerConfigTag
from chipiron.scripts.gui_launcher import ArgsChosenByUser, generate_inputs
from chipiron.scripts.gui_launcher.models import ParticipantSelection
from chipiron.scripts.one_match.one_match import MatchScriptArgs
from chipiron.utils.small_tools import get_package_root_path, resolve_package_path

from parsley import InspectionError, create_parsley


def main() -> None:
    """Show actual preset files, GUI strength overrides and CLI precedence."""
    controls = argparse.ArgumentParser(description=__doc__)
    controls.add_argument("--invalid", action="store_true", help="show a safe refusal")
    options = controls.parse_args()
    _, extra, config = generate_inputs(
        ArgsChosenByUser(
            participants=[
                ParticipantSelection(PlayerConfigTag.UNIFORM, strength=0),
                ParticipantSelection(PlayerConfigTag.RECUR_ZIPF_BASE_3, strength=1),
            ]
        )
    )
    assert extra is not None
    extra["gui"] = False
    extra["base_script_args"]["relative_script_instance_experiment_output_folder"] = (
        "configuration-explanation"
    )
    if options.invalid:
        extra["match_args"]["player_one_overwrite"]["main_move_selector"][
            "anemone_args"
        ]["opening_expansion"] = {"rollout": {"max_extra_steps": -1}}
    parser = create_parsley(
        MatchScriptArgs, package_name=get_package_root_path("chipiron")
    )
    try:
        result = parser.parse_result(
            argv=["--base_script_args.seed", "19"],
            config_file_path=resolve_package_path(config),
            extra_args=extra,
            inspect=True,
            redact=("*.model_bundle.uri",),
        )
    except InspectionError as exc:
        controls.exit(2, f"{exc}\n")
    print(result.explain())


if __name__ == "__main__":
    main()
