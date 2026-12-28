"""Parser utilities for command line and config file arguments.

Defines the Parsley class, which is responsible for parsing command line
arguments and config file arguments for a script.

Classes:
- Parsley: A class for parsing command line arguments and config file arguments.

"""

import logging
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from typing import Any

import yaml
from rich.pretty import pretty_repr

from parsley.alternative_dataclasses import (
    make_partial_dataclass_with_optional_paths,
)
from parsley.errors import ConfigFileProcessingError
from parsley.logger import get_parsley_logger
from parsley.recursive_dataclass_with_path_to_yaml import (
    resolve_dict_to_base_dataclass,
    resolve_extended_dict_to_dict_allow_notfilled,
    resolve_extended_object_to_dict,
    resolve_yaml_file_to_dict_allow_notfilled,
)
from parsley.resolution import (
    ParseResult,
    Source,
    check_keys,
    explicit_cli_destinations,
    input_source,
    require_cli_presence,
    resolution_result,
)
from parsley.utils import (
    IsDataclass,
    extend_with_config,
    merge_nested_dicts,
    remove_notfilled_values,
    unflatten,
)

__all__ = ["ArgsDataclassDefaultsError", "ConfigFileProcessingError", "Parsley"]

parsley_logger = get_parsley_logger()


class ArgsDataclassDefaultsError(ValueError):
    """Legacy error retained for compatibility; missing input now uses MissingValueError."""

    def __init__(self, dataclass_type: type[Any]) -> None:
        """Initialize the error for missing dataclass defaults."""
        super().__init__(
            "The Args dataclass should have all its attributes set to default "
            f"values to allow default instantiation. When dealing with {dataclass_type}()"
        )


class Parsley[T: IsDataclass]:  # pylint: disable=too-many-instance-attributes
    """A class for parsing command line arguments and config file arguments.

    Attributes:
        parser (Any): The parser object used for parsing command line arguments.
        args_command_line (dict[str, Any] | None): The parsed command line arguments.
        args_config_file (dict[str, Any] | None): The parsed config file arguments.
        merged_args (dict[str, Any] | None): The merged arguments from command line, config file, and extra arguments.
        should_parse_command_line_arguments (bool): Whether to parse command line arguments or not.

    Methods:
        __init__(self, parser: Any, should_parse_command_line_arguments: bool = True) -> None:
            Initialize the MyParser object.
        parse_command_line_arguments(self) -> dict[str, Any]:
            Parse the command line arguments using the parser object.
        parse_config_file_arguments(self, config_file_path: str) -> None:
            Parse the config file arguments from the specified config file.
        parse_arguments(self, extra_args=None, config_file_path=None, *, argv=None, strict=False) -> T:
            Parse the command line arguments, config file arguments, and extra arguments.
        parse_known_arguments(self, extra_args=None, config_file_path=None, *, argv=None) -> tuple[T, list[str]]:
            Parse configuration and return unconsumed command line arguments.
        log_parser_info(self, output_folder: str) -> None:
            Log the parser information to a file.

    """

    parser: Any
    args_config_file: dict[str, Any] | None
    merged_args: dict[str, Any] | None
    should_parse_command_line_arguments: bool = True
    args_dataclass_name: type[T]
    package_name: str | None = None

    def __init__(
        self,
        parser: Any,
        args_dataclass_name: type[T],
        should_parse_command_line_arguments: bool = True,
        package_name: str | None = None,
        *,
        strict_config: bool = False,
        logger: logging.Logger | None = None,
        verbosity: int | None = None,
    ) -> None:
        """Initialize the MyParser object.

        Args:
            parser (Any): The parser object used for parsing command line arguments.
            args_dataclass_name (type[T_Dataclass]): Dataclass that defines the arguments.
            should_parse_command_line_arguments (bool, optional): Whether to parse command line arguments or not.
                Defaults to True.
            package_name (str | None): Optional package root name for resolving package paths.
            strict_config: Reject unknown configuration keys.
            logger: Optional logger used without reconfiguring its handlers.
            verbosity: Optional minimum level for this parser instance.

        """
        self.parser = parser
        self.should_parse_command_line_arguments = should_parse_command_line_arguments
        self.args_dataclass_name = args_dataclass_name
        self.package_name = package_name
        self.strict_config = strict_config
        self.logger = logger if logger is not None else parsley_logger
        self.verbosity = verbosity
        self._layers: list[tuple[Mapping[str, Any], Source]] = []

        # attributes to be set and saved at runtime
        self.args_config_file = None
        self.merged_args = None

    def _info(self, message: str, *args: Any) -> None:
        """Apply local verbosity without altering logger or handler settings."""
        if self.verbosity is None or self.verbosity <= logging.INFO:
            self.logger.info(message, *args)

    def parse_command_line_arguments(
        self, args: Sequence[str] | None = None, *, strict: bool = False
    ) -> dict[str, Any]:
        """Parse the command line arguments using the parser object.

        Args:
            args: Tokens without the program name; None reads sys.argv[1:].
                An empty sequence supplies no tokens. The sequence is not modified.
            strict: Reject unknown CLI tokens with argparse's normal error handling.
                By default, unknown tokens are discarded for compatibility.

        This lower-level method explicitly parses CLI tokens even when
        should_parse_command_line_arguments is False.

        Returns:
            dict[str, Any]: A dictionary containing the parsed command line arguments.

        """
        parsed, _ = self._parse_command_line_arguments(args, strict=strict)
        return parsed

    def _parse_command_line_arguments(
        self, args: Sequence[str] | None, *, strict: bool = False
    ) -> tuple[dict[str, Any], list[str]]:
        """Parse and resolve CLI tokens once, retaining argparse's remainder."""
        tokens = None if args is None else list(args)
        if strict:
            args_obj = self.parser.parse_args(args=tokens)
            remaining: list[str] = []
        else:
            args_obj, remaining = self.parser.parse_known_args(args=tokens)

        args_command_line = vars(args_obj)  # converting into dictionary format
        explicit_destinations = explicit_cli_destinations(self.parser)
        args_command_line_without_none: dict[str, Any] = {
            key: value
            for key, value in args_command_line.items()
            if value is not None or key in explicit_destinations
        }

        args_command_line_without_none_unflatten = unflatten(
            args_command_line_without_none
        )

        try:
            parsed_command_line_dict = resolve_extended_dict_to_dict_allow_notfilled(
                dicto=args_command_line_without_none_unflatten,
                base_cls=extend_with_config(cls=self.args_dataclass_name),
                raise_error_with_nones=False,
                package_name=self.package_name,
                strict_keys=self.strict_config,
            )
        except Exception as exc:
            exc.add_note("While resolving CLI input.")
            raise

        return remove_notfilled_values(
            d=parsed_command_line_dict, keep_empty=True
        ), remaining

    def parse_config_file_arguments(self, config_file_path: str) -> None:
        """Parse arguments from a YAML config file.

        Args:
            config_file_path (str): Path to the YAML file.

        """
        try:
            args_config_file = resolve_yaml_file_to_dict_allow_notfilled(
                yaml_path=config_file_path,
                base_cls=self.args_dataclass_name,
                raise_error_with_nones=False,
                package_name=self.package_name,
                strict_keys=self.strict_config,
            )
            args_config_file = remove_notfilled_values(
                d=args_config_file, keep_empty=True
            )
            self._info(
                "Here are the yaml file arguments of the script: %s", args_config_file
            )
        except OSError as exc:
            raise ConfigFileProcessingError(
                config_file_path, self.args_dataclass_name
            ) from exc

        self.args_config_file = args_config_file

    def _resolve_extra_arguments(
        self, extra_args: IsDataclass | Mapping[str, Any] | None
    ) -> dict[str, Any]:
        """Normalize selective Python inputs with consistent source diagnostics."""
        if extra_args is None:
            return {}
        schema = extend_with_config(self.args_dataclass_name)
        try:
            if isinstance(extra_args, Mapping):
                resolved = resolve_extended_dict_to_dict_allow_notfilled(
                    dict(extra_args),
                    schema,
                    raise_error_with_nones=False,
                    package_name=self.package_name,
                    strict_keys=self.strict_config,
                )
            else:
                partial = make_partial_dataclass_with_optional_paths(schema)
                if self.strict_config:
                    check_keys(asdict(extra_args), partial)
                resolved = resolve_extended_object_to_dict(
                    extended_obj=extra_args,
                    base_cls=partial,
                    raise_error_with_notfilled=False,
                    package_name=self.package_name,
                    strict_keys=self.strict_config,
                )
        except Exception as exc:
            exc.add_note("While resolving extra_args input.")
            raise
        return remove_notfilled_values(resolved, keep_empty=True)

    def parse_arguments_with_command_line_args(
        self,
        extra_args: IsDataclass | Mapping[str, Any] | None = None,
        config_file_path: str | None = None,
        args_command_line: dict[str, Any] | None = None,
    ) -> T:
        """Parse the command line arguments, config file arguments, and extra arguments.

        Args:
            extra_args: A dataclass instance or nested mapping of overrides.
            config_file_path (str | None): Optional YAML config file path.
            args_command_line (dict[str, Any] | None): Parsed command line args, if already available.

        Returns:
            T_Dataclass: The merged dataclass arguments.

        """
        self._info("Parsing arguments with command line args %s", args_command_line)
        if args_command_line is None:
            args_command_line = {}

        extra_args_dict = self._resolve_extra_arguments(extra_args)

        #  the gui/external input  overwrite  the command line arguments
        #  that will overwrite the config file arguments that will overwrite the default arguments

        first_merged_args = merge_nested_dicts(args_command_line, extra_args_dict)

        # 'config_file_name' is a specific input that can be specified either in extra_args or in the command line
        # and that gives the path to a yaml file containing more args

        if config_file_path is None and "config_file_name" in first_merged_args:
            config_file_path = first_merged_args["config_file_name"]
        if config_file_path is None:
            self.args_config_file = {}
        else:
            self.parse_config_file_arguments(config_file_path)
        assert self.args_config_file is not None

        #  the gui input  overwrite  the command line arguments
        #  that overwrite the config file arguments that overwrite the default arguments

        self.merged_args = merge_nested_dicts(self.args_config_file, first_merged_args)
        layers: list[tuple[Mapping[str, Any], Source]] = [
            (self.args_config_file, Source("yaml", config_file_path)),
            (args_command_line, Source("cli")),
            (extra_args_dict, Source("extra")),
        ]
        # Preserve the legacy merged_args diagnostic, including the control.
        # Construction and result paths describe only the user's schema.
        controls = (
            set()
            if "config_file_name" in self.args_dataclass_name.__dataclass_fields__
            else {"config_file_name"}
        )
        self._layers = layers

        assert self.merged_args is not None

        self._info("Merged args %s", pretty_repr(self.merged_args))

        try:
            dataclass_args = resolve_dict_to_base_dataclass(
                dicto={
                    key: value
                    for key, value in self.merged_args.items()
                    if key not in controls
                },
                base_cls=self.args_dataclass_name,
                raise_error_with_nones=False,
                package_name=self.package_name,
                strict_keys=self.strict_config,
            )
        except Exception as exc:
            path = getattr(exc, "field_path", "")
            if path:
                exc.add_note(
                    f"Input source for {path!r}: {input_source(self._layers, path)}."
                )
            else:
                exc.add_note(
                    f"While constructing {self.args_dataclass_name.__name__} from composed inputs."
                )
            raise
        self._info("Final Merged args %s", asdict(dataclass_args))
        return dataclass_args

    def parse_arguments(
        self,
        extra_args: IsDataclass | Mapping[str, Any] | None = None,
        config_file_path: str | None = None,
        *,
        argv: Sequence[str] | None = None,
        strict: bool = False,
    ) -> T:
        """Parse the command line arguments, config file arguments, and extra arguments.

        Args:
            extra_args: A dataclass instance or nested mapping of overrides.
            config_file_path (str | None): Optional YAML config file path.
            argv: CLI tokens without the program name. None uses sys.argv[1:];
                an empty sequence parses no tokens. Neither input is modified.
            strict: Reject unknown CLI tokens via argparse. Defaults to False;
                YAML and dictionary-key validation are unaffected.

        If should_parse_command_line_arguments is False, argv and strict are
        ignored, including help and invalid CLI tokens. YAML and extra_args
        still apply. Help normally exits with status 0; CLI errors exit with 2.

        Returns:
            T_Dataclass: The merged dataclass arguments.

        """
        args_command_line: dict[str, Any]
        if self.should_parse_command_line_arguments:
            args_command_line = self.parse_command_line_arguments(
                args=argv, strict=strict
            )
        else:
            args_command_line = {}

        return self.parse_arguments_with_command_line_args(
            extra_args=extra_args,
            config_file_path=config_file_path,
            args_command_line=args_command_line,
        )

    def parse_known_arguments(
        self,
        extra_args: IsDataclass | Mapping[str, Any] | None = None,
        config_file_path: str | None = None,
        *,
        argv: Sequence[str] | None = None,
    ) -> tuple[T, list[str]]:
        """Return typed configuration and unconsumed CLI tokens in argparse order.

        Args:
            extra_args: Extra dataclass arguments, with the highest precedence.
            config_file_path: Optional YAML config file path.
            argv: Tokens without the program name. None uses sys.argv[1:];
                an empty sequence parses no tokens. Neither input is modified.

        Known tokens are parsed once and the existing merge pipeline runs once.
        Help and invalid known values retain argparse's normal exits (0 and 2).
        When should_parse_command_line_arguments is False, no CLI tokens are
        interpreted and all supplied tokens (or sys.argv[1:]) are returned in
        a fresh list. YAML and extra_args still apply.

        Returns:
            A configuration and a list of remaining arguments for another parser.

        """
        if self.should_parse_command_line_arguments:
            args_command_line, remaining = self._parse_command_line_arguments(argv)
        else:
            args_command_line = {}
            remaining = list(sys.argv[1:] if argv is None else argv)

        configuration = self.parse_arguments_with_command_line_args(
            extra_args=extra_args,
            config_file_path=config_file_path,
            args_command_line=args_command_line,
        )
        return configuration, remaining

    def parse_result(
        self,
        extra_args: IsDataclass | Mapping[str, Any] | None = None,
        config_file_path: str | None = None,
        *,
        argv: Sequence[str] | None = None,
        strict: bool = False,
    ) -> ParseResult[T]:
        """Return configuration and source information through the normal pipeline.

        Optional CLI actions must use default=argparse.SUPPRESS. Factory-created
        parsers already do. This records explicit defaults and nulls without a
        second parse, token scanning, parser mutation or default comparison.
        With CLI disabled, every token is returned untouched in remaining.
        """
        if self.should_parse_command_line_arguments:
            require_cli_presence(self.parser)
            cli, remaining = self._parse_command_line_arguments(argv, strict=strict)
        else:
            cli = {}
            remaining = list(sys.argv[1:] if argv is None else argv)
        configuration = self.parse_arguments_with_command_line_args(
            extra_args=extra_args,
            config_file_path=config_file_path,
            args_command_line=cli,
        )
        assert self.merged_args is not None
        inputs = self.merged_args
        if "config_file_name" not in self.args_dataclass_name.__dataclass_fields__:
            inputs = {
                key: value for key, value in inputs.items() if key != "config_file_name"
            }
        return resolution_result(configuration, self._layers, remaining, inputs)

    def log_parser_info(self, output_folder: str) -> None:
        """Log the parser information to a file.

        Args:
            output_folder (str): The output folder where the log file will be saved.

        """
        with open(
            os.path.join(output_folder, "inputs_and_parsing/base_script_merge.yaml"),
            "w",
            encoding="utf-8",
        ) as base_merge:
            yaml.dump(self.merged_args, base_merge, default_flow_style=False)
