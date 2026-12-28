"""Argument parser factory for command line arguments.

The `create_parser` function takes in the name of a dataclass, which represents the arguments
that can be parsed from the command line. It creates an instance of `argparse.ArgumentParser`
and adds arguments based on the fields of the dataclass.

The function also allows specifying a YAML file that contains additional arguments, which can
be turned into the dataclass using the `dacite` library. These arguments can be overwritten
by specifying them directly on the command line.

The function returns an instance of `MyParser`, which is a custom wrapper around
`argparse.ArgumentParser`. This wrapper provides additional functionality for parsing
and accessing the command line arguments.

Example usage:
    # Create an argument parser for MyArgs dataclass
    parser = create_parser(MyArgs)

    # Parse command line arguments
    args = parser.parse_args()

    # Access the parsed arguments
    print(args.my_argument)
"""

import argparse
import logging

from parsley.alternative_dataclasses import (
    make_partial_dataclass_with_optional_paths,
)
from parsley.parser import Parsley
from parsley.utils import IsDataclass, add_arguments_from_dataclass


def create_parsley[T: IsDataclass](
    args_dataclass_name: type[T],
    should_parse_command_line_arguments: bool = True,
    logger: logging.Logger | None = None,
    verbosity: int | None = None,
    package_name: str | None = None,
    *,
    strict_config: bool = False,
    allow_cli_none: bool = False,
) -> Parsley[T]:
    """Create an argument parser for command line arguments.

    Args:
        args_dataclass_name: Dataclass representing the script arguments.
        should_parse_command_line_arguments: Whether to parse command line arguments.
        logger: Optional logger to configure parsley logging.
        verbosity: Logging verbosity level.
        package_name: Optional package root name for resolving package paths.
        strict_config: Reject unknown YAML and programmatic configuration keys.
        allow_cli_none: Accept none/null tokens for nullable CLI fields. Opt-in
            because nullable strings previously interpreted these as text.

    Returns:
        An instance of Parsley, which wraps argparse.ArgumentParser.

    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser()

    # one can specify a path to a yaml file containing parameters
    # that can be turned into the class named args_class_name (with dacite)
    parser.add_argument(
        "--config_file_name",
        type=str,
        default=argparse.SUPPRESS,
        help="path to a yaml file with arguments for the script",
    )

    add_arguments_from_dataclass(
        parser=parser,
        cls=make_partial_dataclass_with_optional_paths(cls=args_dataclass_name),
        allow_cli_none=allow_cli_none,
    )

    my_parser: Parsley[T] = Parsley(
        parser=parser,
        args_dataclass_name=args_dataclass_name,
        should_parse_command_line_arguments=should_parse_command_line_arguments,
        package_name=package_name,
        strict_config=strict_config,
        logger=logger,
        verbosity=verbosity,
    )

    return my_parser
