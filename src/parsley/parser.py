"""Parser utilities for command line and config file arguments.

Defines the Parsley class, which is responsible for parsing command line
arguments and config file arguments for a script.

Classes:
- Parsley: A class for parsing command line arguments and config file arguments.

"""

import argparse
import logging
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

import yaml
from dacite.exceptions import DaciteFieldError

from parsley.construction import build_configuration
from parsley.errors import ConfigFileProcessingError
from parsley.inspection import InspectionError, _Inspection, _Trace, cli_errors
from parsley.logger import get_parsley_logger
from parsley.recursive_dataclass_with_path_to_yaml import (
    resolve_extended_dict_to_dict_allow_notfilled,
    resolve_yaml_file_to_dict_allow_notfilled,
    sparse_values,
)
from parsley.resolution import (
    ParseResult,
    Source,
    explicit_cli_destinations,
    input_source,
    require_cli_presence,
    resolution_result,
)
from parsley.sentinels import is_notfilled, notfilled
from parsley.utils import (
    IsDataclass,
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
        self._inspection: _Inspection | None = None

        # attributes to be set and saved at runtime
        self.args_config_file = None
        self.merged_args = None

    def _info(self, message: str, *args: Any) -> None:
        """Apply local verbosity without altering logger or handler settings."""
        if self._inspection is None and (
            self.verbosity is None or self.verbosity <= logging.INFO
        ):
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
        return self._resolve_inputs(parsed, "CLI")

    def _parse_command_line_arguments(
        self, args: Sequence[str] | None, *, strict: bool = False
    ) -> tuple[dict[str, Any], list[str]]:
        """Parse CLI tokens once, retaining sparse values and argparse's remainder."""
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

        return unflatten(args_command_line_without_none), remaining

    def _resolve_inputs(self, inputs: Mapping[str, Any], source: str) -> dict[str, Any]:
        """Resolve one sparse input layer while retaining the parser's file control."""
        data = dict(inputs)
        control: object = notfilled
        if "config_file_name" not in self.args_dataclass_name.__dataclass_fields__:
            control = data.pop("config_file_name", notfilled)
        try:
            if (
                not is_notfilled(control)
                and control is not None
                and not isinstance(control, str)
            ):
                control = str(control)
            resolved = resolve_extended_dict_to_dict_allow_notfilled(
                dicto=data,
                base_cls=self.args_dataclass_name,
                raise_error_with_nones=False,
                package_name=self.package_name,
                strict_keys=self.strict_config,
                _trace=_Trace(
                    self._inspection, Source("cli" if source == "CLI" else "extra")
                )
                if self._inspection
                else None,
            )
        except Exception as exc:
            exc.add_note(f"While resolving {source} input.")
            raise
        if not is_notfilled(control):
            resolved["config_file_name"] = control
        return remove_notfilled_values(resolved, keep_empty=True)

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
                _trace=_Trace(self._inspection, Source("yaml", config_file_path))
                if self._inspection
                else None,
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
        data = sparse_values(extra_args)
        return self._resolve_inputs(data, "extra_args")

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
        args_command_line = self._resolve_inputs(args_command_line or {}, "CLI")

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

        self._info("Merged args %s", self.merged_args)

        if self._inspection:
            self._inspection.current = ("", Source("derived"))
        try:
            dataclass_args = build_configuration(
                schema=self.args_dataclass_name,
                data={
                    key: value
                    for key, value in self.merged_args.items()
                    if key not in controls
                },
                resolve_defaults=lambda data, schema, path: (
                    resolve_extended_dict_to_dict_allow_notfilled(
                        data,
                        schema,
                        raise_error_with_nones=False,
                        package_name=self.package_name,
                        strict_keys=self.strict_config,
                        _trace=_Trace(self._inspection, Source("default"), path)
                        if self._inspection
                        else None,
                    )
                ),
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
        self._info("Final Merged args %s", dataclass_args)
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
            args_command_line, _ = self._parse_command_line_arguments(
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
        inspect: bool = False,
        redact: Sequence[str] = (),
    ) -> ParseResult[T]:
        """Parse once, optionally collecting redacted input history.

        Inspection observes the normal resolver and never evaluates unused
        factories. It suppresses Parsley's raw value logs and reports value-free
        InspectionError diagnostics. The returned configuration remains raw.
        Redaction accepts dotted field paths or glob patterns; sensitive metadata,
        repr=False fields and common credential names are hidden automatically.
        """
        inspection = _Inspection(self.args_dataclass_name, redact) if inspect else None
        self._inspection = inspection
        try:
            if inspection:
                result = self._parse_result(
                    extra_args, config_file_path, argv=argv, strict=strict
                )
                return replace(
                    result, history=inspection.finish(), _redact=inspection.redact
                )
            result = self._parse_result(
                extra_args, config_file_path, argv=argv, strict=strict
            )
            return replace(result, _redact=tuple(redact)) if redact else result
        except argparse.ArgumentError:
            if inspection is None:
                raise
            raise InspectionError(
                "", "invalid CLI option or value; consult --help", Source("cli")
            ) from None
        except Exception as exc:
            if inspection is None:
                raise
            current_path, source = inspection.current
            path = (
                (exc.field_path or "")
                if isinstance(exc, DaciteFieldError)
                else current_path
            )
            categories = {
                "MissingValueError": "required value is missing",
                "WrongTypeError": "value does not match the field type",
                "UnionMatchError": "value does not match a supported union alternative",
                "FieldUnionParsingError": "value does not match the field type",
                "UnknownConfigKeyError": "unknown configuration key",
                "ConfigFileProcessingError": "YAML file cannot be parsed",
                "YamlFileReadError": "YAML file cannot be read",
                "UnresolvedDefaultError": "default contains an unresolved preset",
                "PresenceTrackingError": "optional argparse defaults must use SUPPRESS",
            }
            if type(exc).__name__ not in categories and not isinstance(
                exc, DaciteFieldError
            ):
                path, source = "", Source("derived")
            reason = categories.get(
                type(exc).__name__,
                f"resolution or constructor validation failed ({type(exc).__name__})",
            )
            cause = exc.__cause__ or exc
            expected = getattr(cause, "field_type", None)
            if isinstance(expected, type):
                reason += f"; expected {expected.__name__}"
            if type(exc).__name__ == "UnknownConfigKeyError":
                # An unknown key is itself untrusted input, not a schema path.
                path = current_path
            if isinstance(exc, DaciteFieldError):
                source = input_source(self._layers, path)
            raise InspectionError(path, reason, Source(source.kind)) from None
        finally:
            self._inspection = None

    def _parse_result(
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
            if self._inspection:
                with cli_errors(self.parser):
                    cli, remaining = self._parse_command_line_arguments(
                        argv, strict=strict
                    )
            else:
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
