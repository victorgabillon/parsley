"""Literal enum member regression contracts."""

from dataclasses import dataclass
from enum import Enum, StrEnum
from typing import Literal

from dacite import Config

from parsley.utils import from_dict_with_union_handling


class Kind(StrEnum):
    """String-valued discriminator fixture on supported Python versions."""

    A = "A"
    B = "B"


@dataclass
class UsesLiteralEnumMember:
    """Configuration fixture for UsesLiteralEnumMember."""

    kind: Literal[Kind.A] | Literal[Kind.B]
    x: int


@dataclass
class OptionA:
    """Configuration fixture for OptionA."""

    discriminator: Literal["A"]
    value: int


@dataclass
class OptionB:
    """Configuration fixture for OptionB."""

    discriminator: Literal["B"]
    name: str


def test_literal_enum_member_accepts_string_value() -> None:
    """Verify literal enum member accepts string value."""
    cfg = Config(cast=[Enum])
    obj = from_dict_with_union_handling(
        UsesLiteralEnumMember, {"kind": "A", "x": 1}, config=cfg
    )
    assert obj.kind == "A"
    assert obj.x == 1


def test_literal_enum_member_rejects_unknown_string() -> None:
    """Verify literal enum member rejects unknown string."""
    cfg = Config(cast=[Enum])
    try:
        from_dict_with_union_handling(
            UsesLiteralEnumMember, {"kind": "C", "x": 1}, config=cfg
        )
    except Exception as exc:
        assert "Failed to parse" in str(exc) or "Union" in str(exc)
    else:
        message = "Expected parsing to fail for unknown Literal value"
        raise AssertionError(message)


def test_union_selection_uses_discriminator() -> None:
    """Verify union selection uses discriminator."""
    cfg = Config(cast=[Enum])
    obj = from_dict_with_union_handling(
        OptionA | OptionB, {"discriminator": "B", "name": "choice"}, config=cfg
    )
    assert isinstance(obj, OptionB)
    assert obj.name == "choice"


if __name__ == "__main__":
    test_literal_enum_member_accepts_string_value()
    test_literal_enum_member_rejects_unknown_string()
    test_union_selection_uses_discriminator()
    print("All tests passed.")
