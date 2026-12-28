"""Describe input resolution without re-parsing tokens or evaluating defaults."""

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, fields, is_dataclass
from types import MappingProxyType
from typing import Any, Literal, get_args, get_origin, get_type_hints

from parsley.sentinels import is_notfilled
from parsley.utils import (
    extract_union_types,
    is_or_contains_dataclass,
    merge_nested_dicts,
)


@dataclass(frozen=True, slots=True)
class Source:
    """The input layer responsible for a value, optionally naming its root file."""

    kind: Literal["default", "yaml", "preset", "cli", "extra", "derived", "mixed"]
    location: str | None = None


@dataclass(frozen=True, slots=True)
class Contribution:
    """One sanitized input snapshot, with the sources that selected it."""

    source: Source
    value: Any
    via: tuple[Source, ...] = ()


@dataclass(frozen=True, slots=True)
class ParseResult[T]:
    """Typed configuration, effective input paths, leaf sources and CLI remainder.

    Sources describe inputs before user constructor normalization. Collections
    other than mappings are atomic. Presets belong to the layer selecting them;
    location identifies the top-level YAML file, not a nested include or line.
    """

    configuration: T = field(repr=False)
    provided: frozenset[str]
    sources: Mapping[str, Source]
    remaining: tuple[str, ...] = ()
    history: Mapping[str, tuple[Contribution, ...]] | None = None
    _redact: tuple[str, ...] = field(default=(), repr=False)

    def as_dict(self, *, redact: Sequence[str] = ()) -> dict[str, Any]:
        """Return a redacted inspection view; the raw configuration stays separate."""
        from parsley.inspection import inspection_dict  # pylint: disable=import-outside-toplevel,cyclic-import

        return inspection_dict(self, (*self._redact, *redact))

    def explain(self, *, redact: Sequence[str] = ()) -> str:
        """Describe final values and optional input history without raw repr calls."""
        from parsley.inspection import explain  # pylint: disable=import-outside-toplevel,cyclic-import

        return explain(self.as_dict(redact=redact))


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


def source_tree(data: Mapping[str, Any], source: Source) -> dict[str, Any]:
    """Mirror only merge structure so source attribution uses the real grouping."""
    return {
        key: source_tree(value, source) if isinstance(value, dict) else source
        for key, value in data.items()
    }


def composed_sources(
    layers: Sequence[tuple[Mapping[str, Any], Source]],
) -> dict[str, Any]:
    """Preserve YAML + (CLI + extra), including scalar-to-mapping replacement."""
    trees = [source_tree(data, source) for data, source in layers]
    if len(trees) == 3:
        return merge_nested_dicts(trees[0], merge_nested_dicts(trees[1], trees[2]))
    result: dict[str, Any] = {}
    for tree in trees:
        result = merge_nested_dicts(result, tree)
    return result


def input_source(
    layers: Sequence[tuple[Mapping[str, Any], Source]],
    path: str,
    composed: Mapping[str, Any] | None = None,
) -> Source:
    """Find the winning input using the parser's actual merge grouping."""
    value: Any = composed_sources(layers) if composed is None else composed
    for part in path.split("."):
        if not isinstance(value, Mapping) or part not in value:
            return Source("default")
        value = value[part]
    if isinstance(value, Source):
        return value
    # An empty dictionary still carries explicit presence, although it has no
    # leaf in the structural source map.
    for data, source in layers[::-1]:
        item: Any = data
        for part in path.split("."):
            if not isinstance(item, Mapping) or part not in item:
                break
            item = item[part]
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
    composed = composed_sources(layers)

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
            sources[prefix] = input_source(layers, prefix, composed)

    leaves(configuration)
    return ParseResult(
        configuration=configuration,
        provided=frozenset(_paths(merged)),
        sources=MappingProxyType(sources),
        remaining=tuple(remaining),
    )
