"""Keep virtual inputs attached by legacy regular-dataclass callers."""

from dataclasses import dataclass, field

from parsley import create_parsley, resolve_extended_object


@dataclass
class Child:
    """A regular nested configuration."""

    count: int = 3


@dataclass
class Root:
    """A regular input that historically accepted attached virtual attributes."""

    child: Child = field(default_factory=Child)


def test_attached_overwrite_is_preserved_by_public_object_resolver() -> None:
    """A virtual attribute need not be declared as a generated dataclass field."""
    original = Root()
    original.child_overwrite = Child(0)  # type: ignore[attr-defined]
    assert resolve_extended_object(original, Root).child.count == 0
    assert original.child.count == 3


def test_nested_attached_overwrite_is_preserved() -> None:
    """The schema-directed adapter preserves virtual attributes at each level."""

    @dataclass
    class Outer:
        """A second nesting level."""

        root: Root = field(default_factory=Root)

    original = Outer()
    original.root.child_overwrite = Child(0)  # type: ignore[attr-defined]
    assert resolve_extended_object(original, Outer).root.child.count == 0


def test_programmatic_object_input_retains_attached_controls() -> None:
    """The parser's object entrypoint uses the same legacy adapter."""
    original = Root()
    original.child_overwrite = Child(0)  # type: ignore[attr-defined]
    assert (
        create_parsley(Root).parse_arguments(argv=[], extra_args=original).child.count
        == 0
    )
