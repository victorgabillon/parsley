"""Sparse resolution preserves original-schema values until final construction."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, ClassVar

import pytest

from parsley import create_parsley
from parsley.resolution import UnknownConfigKeyError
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
