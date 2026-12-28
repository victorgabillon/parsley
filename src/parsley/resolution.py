"""Describe input resolution without re-parsing tokens or evaluating defaults."""

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields, is_dataclass
from types import MappingProxyType
from typing import Any, Literal, get_args, get_origin, get_type_hints

from parsley.sentinels import is_notfilled
from parsley.utils import extract_union_types, is_or_contains_dataclass


@dataclass(frozen=True, slots=True)
class Source:
    """The input layer responsible for a value, optionally naming its root file."""

    kind: Literal["default", "yaml", "cli", "extra"]
    location: str | None = None


@dataclass(frozen=True, slots=True)
class ParseResult[T]:
    """Typed configuration, effective input paths, leaf sources and CLI remainder.

    Sources describe inputs before user constructor normalization. Collections
    other than mappings are atomic. Presets belong to the layer selecting them;
    location identifies the top-level YAML file, not a nested include or line.
    """

    configuration: T
    provided: frozenset[str]
    sources: Mapping[str, Source]
    remaining: tuple[str, ...] = ()


class PresenceTrackingError(ValueError):
    """Reject parser defaults that cannot be distinguished from supplied inputs."""

    def __init__(self, names: Sequence[str]) -> None:
        """Explain the single-pass argparse presence contract."""
        super().__init__(
            "parse_result requires default=argparse.SUPPRESS for optional CLI "
            f"inputs: {', '.join(sorted(names))}. Put defaults on the dataclass "
            "or use parse_arguments for legacy argparse-default behavior."
        )


def explicit_cli_destinations(parser: argparse.ArgumentParser) -> set[str]:
    """Find destinations with no possible implicit argparse value provider."""
    destinations: set[str] = set()
    implicit: set[str] = set()

    def visit(current: argparse.ArgumentParser) -> None:
        # argparse exposes no public action iterator. Keep this compatibility
        # seam here; parsing/conversion/response files remain argparse-owned.
        implicit.update(current._defaults)  # pylint: disable=protected-access
        for action in current._actions:  # pylint: disable=protected-access
            if action.dest != argparse.SUPPRESS:
                if action.default == argparse.SUPPRESS or action.required:
                    destinations.add(action.dest)
                else:
                    implicit.add(action.dest)
            if isinstance(action, argparse._SubParsersAction):  # pylint: disable=protected-access
                for child in action.choices.values():
                    visit(child)

    visit(parser)
    # A shared destination or inactive subparser must not turn a different
    # action's legacy None default into explicit input.
    return destinations - implicit


def require_cli_presence(parser: argparse.ArgumentParser) -> None:
    """Require suppressed defaults rather than guessing from values or argv."""
    invalid = []
    for action in parser._actions:  # pylint: disable=protected-access
        if (
            action.dest != argparse.SUPPRESS
            and action.default != argparse.SUPPRESS
            and not action.required
        ):
            invalid.append(action.dest)
        if isinstance(action, argparse._SubParsersAction):  # pylint: disable=protected-access
            for child in action.choices.values():
                require_cli_presence(child)
    invalid.extend(parser._defaults)  # pylint: disable=protected-access
    if invalid:
        raise PresenceTrackingError(invalid)


class UnknownConfigKeyError(ValueError):
    """An unknown key in an opt-in strict configuration source."""

    def __init__(self, path: str, expected: Sequence[str]) -> None:
        """Name the full path and accepted field names without echoing values."""
        self.path = path
        super().__init__(
            f"Unknown configuration key {path!r}; expected one of: "
            + ", ".join(sorted(expected))
        )


def schema_hints(schema: Any, data: Mapping[str, Any]) -> dict[str, Any]:
    """Read original fields of union arms compatible with supplied discriminators."""
    candidates = []
    for candidate in extract_union_types(schema):
        if is_dataclass(candidate):
            annotations = get_type_hints(candidate)
            candidates.append(
                {item.name: annotations[item.name] for item in fields(candidate)}
            )

    def compatible(hints: dict[str, Any]) -> bool:
        for name, hint in hints.items():
            literals = [
                getattr(value, "value", value)
                for arm in extract_union_types(hint)
                if get_origin(arm) is Literal
                for value in get_args(arm)
            ]
            if (
                name in data
                and not is_notfilled(data[name])
                and literals
                and getattr(data[name], "value", data[name]) not in literals
            ):
                return False
        return True

    candidates = [
        candidate for candidate in candidates if compatible(candidate)
    ] or candidates
    hints: dict[str, Any] = {}
    for candidate in candidates:
        for name, hint in candidate.items():
            hints[name] = hints[name] | hint if name in hints else hint
    return hints


def check_keys(data: Any, schema: Any, prefix: str = "") -> None:
    """Check real and virtual input keys before permissive resolution drops them.

    Literal discriminators narrow the accepted keys. Otherwise union fields
    accept keys declared by any arm; construction owns type/arm validation.
    """
    if is_dataclass(data) and not isinstance(data, type):
        data = {item.name: getattr(data, item.name) for item in fields(data)}
    if not isinstance(data, Mapping) or not any(
        is_dataclass(candidate) for candidate in extract_union_types(schema)
    ):
        return
    hints = schema_hints(schema, data)
    # Original schemas describe real fields once. Paths and selective overrides
    # are accepted input spellings, not another generated dataclass hierarchy.
    # Existing generated schemas already declare these keys explicitly.
    for name, hint in tuple(hints.items()):
        is_overwrite = (
            name.endswith("_overwrite") and name.removesuffix("_overwrite") in hints
        )
        if is_or_contains_dataclass(hint) and not is_overwrite:
            hints.setdefault(f"{name}_path_to_yaml_file", str | None)
            hints.setdefault(f"{name}_overwrite", hint)
    for name, value in data.items():
        path = f"{prefix}.{name}" if prefix else str(name)
        if name not in hints:
            raise UnknownConfigKeyError(path, list(hints))
        check_keys(value, hints[name], path)


def _paths(data: Any, prefix: str = "") -> set[str]:
    paths = {prefix} if prefix else set()
    if isinstance(data, Mapping):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            paths.update(_paths(value, path))
    return paths


def input_source(
    layers: Sequence[tuple[Mapping[str, Any], Source]], path: str
) -> Source:
    """Find the winning supplied field for a construction diagnostic."""
    for data, source in layers[::-1]:
        value: Any = data
        for part in path.split("."):
            if not isinstance(value, Mapping):
                # A higher layer replaced this branch; older descendants no
                # longer describe its inputs, even if a hook adds fields later.
                return Source("default")
            if part not in value:
                break
            value = value[part]
        else:
            return source
    return Source("default")


def resolution_result[T](
    configuration: T,
    layers: Sequence[tuple[Mapping[str, Any], Source]],
    remaining: Sequence[str],
    merged: Mapping[str, Any],
) -> ParseResult[T]:
    """Inspect already-composed input paths without merging the inputs again."""
    sources: dict[str, Source] = {}

    def leaves(value: Any, prefix: str = "") -> None:
        if is_dataclass(value) and not isinstance(value, type):
            for item in fields(value):
                if item.init:
                    path = f"{prefix}.{item.name}" if prefix else item.name
                    leaves(getattr(value, item.name), path)
        elif isinstance(value, dict) and value:
            for key, item in value.items():
                leaves(item, f"{prefix}.{key}")
        else:
            sources[prefix] = input_source(layers, prefix)

    leaves(configuration)
    return ParseResult(
        configuration=configuration,
        provided=frozenset(_paths(merged)),
        sources=MappingProxyType(sources),
        remaining=tuple(remaining),
    )
