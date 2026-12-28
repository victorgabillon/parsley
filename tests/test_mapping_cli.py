"""Original schemas serve CLI registration, sparse inputs and typed construction."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from unittest.mock import patch

import pytest

from parsley import create_parsley, make_partial_dataclass_with_optional_paths
from parsley.resolution import UnknownConfigKeyError, check_keys


def test_ordinary_pipeline_needs_no_generated_classes(tmp_path: Path) -> None:
    """Nested YAML, CLI aliases and mapping overrides share the original schema."""
    calls: list[str] = []

    @dataclass(frozen=True, slots=True)
    class Child:
        """Nested nullable input with an ordinary CLI alias."""

        count: int | None = field(default=2, metadata={"aliases": ("-n",)})
        enabled: bool = True

        def __post_init__(self) -> None:
            """Record only final user construction."""
            calls.append("child")

    @dataclass(frozen=True, slots=True)
    class Root:
        """Application schema whose nested default need not be evaluated."""

        child: Child = field(default_factory=Child)
        label: str = "default"

    path = tmp_path / "config.yaml"
    path.write_text("child:\n  count: 7\n  enabled: true\n")
    with (
        patch(
            "parsley.alternative_dataclasses.make_dataclass",
            side_effect=AssertionError("ordinary parsing generated a partial class"),
        ),
        patch(
            "parsley.utils.make_dataclass",
            side_effect=AssertionError("ordinary parsing generated a control class"),
        ),
    ):
        parser = create_parsley(Root, allow_cli_none=True, strict_config=True)
        result = parser.parse_result(
            argv=[
                "--config_file_name",
                str(path),
                "-n",
                "0",
                "--child_overwrite.count",
                "none",
                "--child.enabled",
                "false",
            ],
            extra_args={"label": "supplied"},
        )
    assert result.configuration.child.count is None
    assert result.configuration.child.enabled is False
    assert result.configuration.label == "supplied"
    assert result.sources["child.count"].kind == "cli"
    assert "config_file_name" not in result.provided
    assert calls == ["child"]


def test_raw_cli_mapping_resolves_paths_and_overwrites(tmp_path: Path) -> None:
    """The public pre-parsed entrypoint still accepts unresolved input mappings."""

    @dataclass
    class Child:
        """A required value supplied by a nested configuration file."""

        count: int
        enabled: bool = True

    @dataclass
    class Root:
        """The application owns the final nested type."""

        child: Child

    path = tmp_path / "child.yaml"
    path.write_text("count: 9\nenabled: true\n")
    parser = create_parsley(Root, strict_config=True)
    result = parser.parse_arguments_with_command_line_args(
        args_command_line={
            "child_path_to_yaml_file": str(path),
            "child_overwrite": {"enabled": False},
        }
    )
    assert result == Root(Child(9, False))
    assert parser.parse_command_line_arguments(
        ["--child_path_to_yaml_file", str(path), "--child_overwrite.count", "0"]
    ) == {"child": {"count": 0, "enabled": True}}


def test_schema_owned_file_control_keeps_typed_value(tmp_path: Path) -> None:
    """An explicitly declared file field is registered once and remains observable."""

    @dataclass
    class Root:
        """Applications may retain the file selector in their final configuration."""

        config_file_name: str | None = None
        count: int = 2

    path = tmp_path / "config.yaml"
    path.write_text("count: 7\n")
    parser = create_parsley(Root, strict_config=True)
    result = parser.parse_result(argv=["--config_file_name", str(path)])
    assert result.configuration == Root(str(path), 7)
    assert result.sources["config_file_name"].kind == "cli"
    assert "config_file_name" in result.provided


def test_legacy_partial_file_control_uses_same_mapping_boundary(tmp_path: Path) -> None:
    """Sparse legacy instances retain file selection without a generated proxy."""

    @dataclass
    class Root:
        """A final schema without the parser's file control."""

        count: int = 2

    @dataclass
    class Extra:
        """A caller-owned input with a file selector and selective value."""

        config_file_name: str
        count: int = 0

    path = tmp_path / "config.yaml"
    path.write_text("count: 7\n")
    parser = create_parsley(Root, strict_config=True)
    assert parser.parse_arguments(argv=[], extra_args=Extra(str(path))) == Root(0)
    assert parser.merged_args == {"config_file_name": str(path), "count": 0}


@pytest.mark.parametrize("legacy_schema", [False, True])
def test_strict_virtual_overwrite_keys_follow_discriminator(
    legacy_schema: bool,
) -> None:
    """Both original and compatibility schemas validate the selected nested arm."""

    @dataclass
    class A:
        """The first tagged alternative."""

        kind: Literal["a"]
        left: int = 0

    @dataclass
    class B:
        """The second tagged alternative."""

        kind: Literal["b"]
        right: int = 1

    @dataclass
    class Root:
        """A union whose overwrite input uses the same original field schema."""

        child: A | B

    schema = make_partial_dataclass_with_optional_paths(Root) if legacy_schema else Root
    check_keys({"child_overwrite": {"kind": "b", "right": 4}}, schema)
    with pytest.raises(UnknownConfigKeyError, match=r"child_overwrite\.left"):
        check_keys({"child_overwrite": {"kind": "b", "left": 4}}, schema)


def test_nested_virtual_option_help_preserves_field_description() -> None:
    """Nested path and overwrite options require no dynamic input dataclasses."""

    @dataclass
    class Leaf:
        """Original metadata is shared by ordinary and overwrite options."""

        count: int = field(default=1, metadata={"description": "Requested count"})

    @dataclass
    class Branch:
        """A second level exercises virtual paths inside overwrite inputs."""

        leaf: Leaf = field(default_factory=Leaf)

    @dataclass
    class Root:
        """An ordinary nested application schema."""

        branch: Branch = field(default_factory=Branch)

    parser = create_parsley(Root)
    help_text = parser.parser.format_help()
    assert "--branch_overwrite.leaf_path_to_yaml_file" in help_text
    assert "--branch_overwrite.leaf_overwrite.count" in help_text
    assert "Requested count" in help_text
    result = parser.parse_arguments(
        argv=["--branch_overwrite.leaf_overwrite.count", "0"]
    )
    assert result.branch.leaf.count == 0
