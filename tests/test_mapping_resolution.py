"""Sparse resolution preserves original-schema values until final construction."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, ClassVar, Literal

import pytest

from parsley import create_parsley
from parsley.recursive_dataclass_with_path_to_yaml import (
    resolve_extended_object_to_dict,
)
from parsley.resolution import UnknownConfigKeyError
from parsley.sentinels import is_notfilled
from parsley.utils import FieldUnionParsingError


@pytest.mark.parametrize("annotation", [Any, object, list[Any], dict[str, Any]])
def test_atomic_dataclass_values_keep_their_type(annotation: Any) -> None:
    """An arbitrary payload is not another configuration schema or constructor."""
    calls = []

    @dataclass
    class Payload:
        """An already constructed application value."""

        value: int

        def __post_init__(self) -> None:
            """Record construction, which parsing must not repeat."""
            calls.append(self.value)

    @dataclass
    class Root:
        """The field annotation controls whether a value is configuration."""

        payload: annotation

    payload = Payload(3)
    value = [payload] if annotation == list[Any] else payload
    if annotation == dict[str, Any]:
        value = {"item": payload}
    result = create_parsley(Root).parse_arguments(argv=[], extra_args=Root(value))
    assert result.payload == value
    assert result.payload is not value
    assert calls == [3]


def test_enum_cast_precedes_later_scalar_union_arm() -> None:
    """Retain ordered Enum casting without turning nullable values into text."""

    class Mode(Enum):
        """An enum whose input spelling is also a valid scalar string."""

        A = "a"

    @dataclass
    class Root:
        """Ordered union conversion mirrors published parsing."""

        mode: Mode | str
        nullable: str | None

    result = create_parsley(Root).parse_arguments(
        argv=[], extra_args={"mode": "a", "nullable": None}
    )
    assert result.mode is Mode.A
    assert result.nullable is None


def test_class_variables_remain_outside_the_input_schema() -> None:
    """Class metadata is neither a provided input nor an accepted strict key."""

    @dataclass
    class Root:
        """Ordinary fields alone define accepted inputs."""

        count: int = 1
        marker: ClassVar[str] = "class metadata"

    result = create_parsley(Root).parse_result(argv=[], extra_args={"marker": "input"})
    assert result.configuration.marker == "class metadata"
    assert "marker" not in result.provided
    with pytest.raises(UnknownConfigKeyError, match="marker"):
        create_parsley(Root, strict_config=True).parse_arguments(
            argv=[], extra_args={"marker": "input"}
        )


def test_late_discriminator_preserves_other_arm_fields(tmp_path: Path) -> None:
    """A sparse lower layer must not prematurely choose the first union arm."""
    calls = []

    @dataclass
    class A:
        """The first alternative does not declare B's supplied field."""

        kind: Literal["a"]
        left: int = 1

    @dataclass
    class B:
        """The eventual selection receives values composed from both sources."""

        kind: Literal["b"]
        right: int = 2

        def __post_init__(self) -> None:
            """Record only final construction."""
            calls.append(self.right)

    @dataclass
    class Root:
        """Select after composing the supplied discriminator."""

        choice: A | B

    path = tmp_path / "partial.yaml"
    path.write_text("choice:\n  right: 7\n")
    result = create_parsley(Root, strict_config=True).parse_arguments(
        argv=[], extra_args={"choice": {"kind": "b"}}, config_file_path=str(path)
    )
    assert isinstance(result.choice, B)
    assert result.choice.right == 7
    assert calls == [7]


def test_invalid_lower_source_is_not_hidden_by_an_override(tmp_path: Path) -> None:
    """Compatibility retains validation of every supplied source before merging."""

    @dataclass
    class Root:
        """An invalid YAML field cannot be ignored just because CLI wins."""

        count: int = 1

    path = tmp_path / "invalid.yaml"
    path.write_text("count: [invalid]\n")
    with pytest.raises(FieldUnionParsingError, match="count") as error:
        create_parsley(Root).parse_arguments(
            argv=["--count", "3"], config_file_path=str(path)
        )
    assert str(path) in " ".join(error.value.__notes__)


def test_legacy_object_dictionary_keeps_root_omission_markers() -> None:
    """The object compatibility adapter retains its observable sentinel keys."""

    @dataclass
    class Root:
        """Original fields, including one omitted by the legacy input."""

        count: int = 1
        label: str = "default"

    @dataclass
    class Extra:
        """A sparse caller-owned dataclass remains a supported input."""

        count: int = 0

    result = resolve_extended_object_to_dict(Extra(), Root)
    assert result["count"] == 0
    assert is_notfilled(result["label"])


def test_programmatic_file_control_keeps_pathlike_coercion(tmp_path: Path) -> None:
    """The parser control retains the old string conversion for path objects."""

    @dataclass
    class Root:
        """The file selector belongs to the parser, not this schema."""

        count: int = 1

    path = tmp_path / "input.yaml"
    path.write_text("count: 7\n")
    result = create_parsley(Root).parse_arguments(
        argv=[], extra_args={"config_file_name": path}
    )
    assert result.count == 7
