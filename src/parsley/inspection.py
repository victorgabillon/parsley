"""Demand-driven, redacted views of the existing configuration resolution path."""

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
from fnmatch import fnmatchcase
from pathlib import Path
from types import MappingProxyType
from typing import Any, get_type_hints

from parsley.resolution import Contribution, ParseResult, Source  # pylint: disable=cyclic-import
from parsley.utils import extract_union_types, merge_nested_dicts

_SECRET = re.compile(
    r"(^|_)(password|passwd|secret|token|api_key|credential|private_key|authorization)($|_)",
    re.IGNORECASE,
)
_REDACTED = "<redacted>"


def _sensitive_fields(
    schema: Any, prefix: str = "", seen: tuple[Any, ...] = ()
) -> set[str]:
    """Read metadata across all union arms without constructing any defaults."""
    paths: set[str] = set()
    for candidate in extract_union_types(schema):
        if not is_dataclass(candidate) or candidate in seen:
            continue
        hints = get_type_hints(candidate)
        for item in fields(candidate):
            path = f"{prefix}.{item.name}" if prefix else item.name
            if not item.repr or item.metadata.get("sensitive"):
                paths.add(path)
            else:
                paths.update(
                    _sensitive_fields(hints[item.name], path, (*seen, candidate))
                )
    return paths


def _hidden(path: str, redact: Sequence[str]) -> bool:
    parts = path.split(".")
    return any(_SECRET.search(part) for part in parts) or any(
        fnmatchcase(".".join(parts[:end]), pattern)
        for end in range(1, len(parts) + 1)
        for pattern in redact
    )


def _snapshot(value: Any, path: str, redact: Sequence[str]) -> Any:
    """Copy only known data shapes, never invoking an arbitrary object's repr."""
    if _hidden(path, redact):
        return _REDACTED
    if isinstance(value, Enum):
        return _snapshot(value.value, path, redact)
    if value is None or type(value) in (str, bool, int, float):
        return value
    if isinstance(value, Path):
        return str(value)
    if is_dataclass(value) and not isinstance(value, type):
        return {
            item.name: _snapshot(
                getattr(value, item.name),
                f"{path}.{item.name}" if path else item.name,
                (*redact, f"{path}.{item.name}".lstrip("."))
                if not item.repr or item.metadata.get("sensitive")
                else redact,
            )
            for item in fields(value)
        }
    if isinstance(value, Mapping):
        return {
            str(key) if type(key) in (str, int, float, bool) else "<key>": _snapshot(
                item, f"{path}.{key}" if type(key) in (str, int) else path, redact
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set, frozenset)):
        return [
            _snapshot(item, f"{path}.{index}", redact)
            for index, item in enumerate(value)
        ]
    return f"<{type(value).__name__}>"


def _leaves(value: Any, prefix: str = "") -> dict[str, Any]:
    if isinstance(value, Mapping) and value:
        result: dict[str, Any] = {}
        for key, item in value.items():
            result.update(_leaves(item, f"{prefix}.{key}" if prefix else str(key)))
        return result
    return {prefix: value}


class InspectionError(ValueError):
    """A value-free inspection diagnostic; normal parsing retains original errors."""

    def __init__(self, path: str, reason: str, source: Source) -> None:
        """Expose a field, category and source without input values or raw causes."""
        self.path = path
        self.reason = reason
        self.source = source
        super().__init__(
            f"Invalid configuration at {path or '<root>'}: {reason} ({source.kind})."
        )


class _Inspection:
    """Per-call collector shared by the existing resolver, only when requested."""

    def __init__(self, schema: Any, redact: Sequence[str]) -> None:
        self.redact = tuple(sorted(set(redact) | _sensitive_fields(schema)))
        self.layers: dict[str, dict[str, list[Contribution]]] = {}
        self.current: tuple[str, Source] = ("", Source("default"))

    def record(
        self, layer: str, path: str, value: Any, source: Source, via: tuple[Source, ...]
    ) -> None:
        """Retain sanitized leaves in actual within-layer resolution order."""
        data = _snapshot(value, path, self.redact)
        for leaf, item in _leaves(data, path).items():
            hidden = _hidden(leaf, self.redact)
            contribution = Contribution(
                Source(source.kind) if hidden else source,
                item,
                tuple(Source(parent.kind) for parent in via) if hidden else via,
            )
            self.layers.setdefault(layer, {}).setdefault(leaf, []).append(contribution)

    def finish(
        self, result: ParseResult[Any]
    ) -> Mapping[str, tuple[Contribution, ...]]:
        """Freeze observed history without evaluating overwritten factories."""
        history: dict[str, tuple[Contribution, ...]] = {}
        for layer in ("default", "yaml", "cli", "extra"):
            for path, contributions in self.layers.get(layer, {}).items():
                history[path] = (*history.get(path, ()), *contributions)
        # Needed defaults were already constructed once. Report their final values
        # only when no resolver event supplied a more precise default/preset origin.
        for path, value in _leaves(
            _snapshot(result.configuration, "", self.redact)
        ).items():
            if path not in history:
                history[path] = (
                    Contribution(result.sources.get(path, Source("derived")), value),
                )
        return MappingProxyType(history)


@dataclass(frozen=True, slots=True)
class _Trace:
    """An explicit position in one inspection call, shared by nested resolution."""

    inspection: _Inspection
    source: Source
    path: str = ""
    via: tuple[Source, ...] = ()

    def child(self, name: str) -> _Trace:
        """Follow a schema field without creating another input representation."""
        return _Trace(
            self.inspection, self.source, f"{self.path}.{name}".lstrip("."), self.via
        )

    def file(self, location: str, *, preset: bool = False) -> _Trace:
        """Record the file actually read and the input which selected it."""
        return _Trace(
            self.inspection,
            Source("preset" if preset else "yaml", location),
            self.path,
            (*self.via, self.source),
        )

    def record(self, value: Any) -> None:
        """Snapshot supplied values in their selecting input layer."""
        layer = self.via[0].kind if self.via else self.source.kind
        self.inspection.record(layer, self.path, value, self.source, self.via)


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


def _source_dict(source: Source, hidden: bool) -> dict[str, Any]:
    return {"kind": source.kind, "location": None if hidden else source.location}


def inspection_dict(result: ParseResult[Any], redact: Sequence[str]) -> dict[str, Any]:
    """Render final state separately from sanitized pre-construction input history."""
    redactions = (*redact, *_sensitive_fields(type(result.configuration)))
    effective = _snapshot(result.configuration, "", redactions)
    entries: dict[str, Any] = {}
    for path, value in _leaves(effective).items():
        hidden = _hidden(path, redactions)
        source = result.sources.get(path)
        if source is None:
            descendants = {
                value
                for key, value in result.sources.items()
                if key.startswith(path + ".")
            }
            source = (
                next(iter(descendants))
                if len(descendants) == 1
                else Source("mixed")
                if descendants
                else Source("derived")
            )
        contributions = (result.history or {}).get(path, ())
        selected = -1
        for index, contribution in enumerate(contributions):
            origin = contribution.via[0] if contribution.via else contribution.source
            if origin.kind == source.kind and (hidden or origin == source):
                selected = index
        history = [
            {
                "source": _source_dict(contribution.source, hidden),
                "value": _snapshot(contribution.value, path, redactions),
                "via": [_source_dict(parent, hidden) for parent in contribution.via],
                "selected": index == selected,
            }
            for index, contribution in enumerate(contributions)
        ]
        entries[path] = {
            "value": value,
            "source": _source_dict(source, hidden),
            "history": history,
        }
    return {"configuration": effective, "fields": entries}


def explain(view: Mapping[str, Any]) -> str:
    """Format the safe programmatic view as concise, stable, plain text."""
    lines = []
    for path, entry in view["fields"].items():
        source = entry["source"]
        origin = source["kind"]
        if source["location"]:
            origin += f" ({source['location']})"
        lines.append(
            f"{path} = {json.dumps(entry['value'], ensure_ascii=True)}  [{origin}]"
        )
        for contribution in entry["history"]:
            if (
                len(entry["history"]) == 1
                and not contribution["via"]
                and contribution["value"] == entry["value"]
            ):
                continue
            detail = contribution["source"]["kind"]
            if contribution["source"]["location"]:
                detail += f" ({contribution['source']['location']})"
            via = " -> ".join(parent["kind"] for parent in contribution["via"])
            if via:
                detail += f" via {via}"
            status = "selected" if contribution["selected"] else "overwritten"
            lines.append(
                f"  {status} {detail}: {json.dumps(contribution['value'], ensure_ascii=True)}"
            )
    return "\n".join(lines)
