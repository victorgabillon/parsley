"""Resolve a YAML file to a dataclass object with optional paths and overwrite fields."""

import os
from collections.abc import Mapping
from dataclasses import Field, fields, is_dataclass
from pathlib import Path
from types import UnionType
from typing import Any, get_args, get_origin

import yaml
from dacite import DaciteError

from parsley.construction import build_configuration, convert_value
from parsley.errors import ConfigFileProcessingError
from parsley.inspection import _Trace  # noqa: TC001 - public resolver annotations remain introspectable
from parsley.logger import get_parsley_logger
from parsley.resolution import check_keys, schema_hints
from parsley.sentinels import is_notfilled, notfilled
from parsley.utils import (
    FieldUnionParsingError,
    IsDataclass,
    is_or_contains_dataclass,
    merge_nested_dicts,
)

parsley_logger = get_parsley_logger()


class UnresolvedResolvedValError(NameError):
    """Raised when local variable `resolved_val` was expected to be set but was not."""

    def __init__(self, field: Field[Any], value: Any | None = None) -> None:
        """Initialize the error with the field and optional value."""
        msg = f"`resolved_val` was not set while resolving field {field.name}"
        if value is not None:
            msg += f" (value={value!r})"
        super().__init__(msg)


class PackageRootRequiredError(ValueError):
    """Raised when a package root is required but not provided."""

    def __init__(self, path: str) -> None:
        """Initialize the error with the unresolved package path."""
        super().__init__(
            f"'package://' path used ({path}), but no package_root was provided."
        )


class YamlFileReadError(FileNotFoundError):
    """Raised when a YAML file cannot be read."""

    def __init__(self, yaml_path: str) -> None:
        """Initialize the error with the YAML path."""
        super().__init__(f"Could not read file: {yaml_path}")


class PathValueTypeError(TypeError):
    """Raised when a YAML path value is not a string."""

    def __init__(self, actual_type: type[Any]) -> None:
        """Initialize the error with the offending value type."""
        super().__init__(f"path_val must be a str, got {actual_type}")


class DataclassUnionResolutionError(LookupError):
    """Raised when a dataclass union cannot be resolved."""

    def __init__(self, field: Field[Any], value: Any) -> None:
        """Initialize the error with the field and value."""
        super().__init__(
            f"Could not resolve dataclass union for field {field} with value {value}"
        )


class MissingYamlPathProviderError(TypeError):
    """Raised when a YAML path provider object is missing the required method."""

    def __init__(self, field_name: str, actual_type: type[Any]) -> None:
        """Initialize the error with the field name and value type."""
        super().__init__(
            "Expected dataclass or object with get_yaml_file_path for field "
            f"{field_name}, got {actual_type}"
        )


class NotFilledYamlPathError(TypeError):
    """Raised when a notfilled value is used where a YAML path is required."""

    def __init__(self, field_name: str) -> None:
        """Initialize the error with the field name."""
        super().__init__(f"Field {field_name}: notfilled has no yaml path")


class YamlBackedUnionResolutionError(LookupError):
    """Raised when a YAML-backed union cannot be resolved."""

    def __init__(self, field: Field[Any], value: Any) -> None:
        """Initialize the error with the field and value."""
        super().__init__(
            f"Could not resolve YAML-backed union for field {field} with value {value}"
        )


class OverwriteValueTypeError(TypeError):
    """Raised when an overwrite value is not a dataclass."""

    def __init__(self, field_name: str, actual_type: type[Any]) -> None:
        """Initialize the error with the field name and value type."""
        super().__init__(
            f"overwrite_val must be a dataclass for field {field_name}, got {actual_type}"
        )


class OverwriteUnionResolutionError(LookupError):
    """Raised when an overwrite union cannot be resolved."""

    def __init__(self, field: Field[Any], value: Any) -> None:
        """Initialize the error with the field and value."""
        super().__init__(
            f"Could not resolve overwrite union for field {field} with value {value}"
        )


class MissingValueOrPathError(ValueError):
    """Raised when neither a value nor a YAML path is provided for a field."""

    def __init__(self, field_name: str) -> None:
        """Initialize the error with the field name."""
        super().__init__(
            f"Exactly one of '{field_name}' or '{field_name}_path_to_yaml_file' must be provided."
        )


def resolve_package_path(path: str | Path, package_root: str | None = None) -> str:
    """Replace 'package://' at the start of the path with the given package root.

    Args:
        path (str): The input path, possibly starting with 'package://'.
        package_root (Optional[str]): The base path to replace 'package://' with.

    Returns:
        str: The resolved path.

    Raises:
        ValueError: If path starts with 'package://' and package_root is None.

    """
    path = str(path)  # Ensure path is a string

    if path.startswith("package://"):
        if package_root is None:
            parsley_logger.debug(
                "Path starts with 'package://', but no package_root was provided."
            )
            raise PackageRootRequiredError(path)
        relative_path = path[len("package://") :]
        return os.path.join(package_root, relative_path)
    return path


def sparse_values(value: Any) -> Any:
    """Extract one sparse input layer without erasing schema-atomic objects."""
    if is_dataclass(value) and not isinstance(value, type):
        instance = value
        value = {f.name: getattr(instance, f.name, notfilled) for f in fields(instance)}
        # Legacy object callers could attach the two documented virtual inputs
        # without declaring them as dataclass fields. Keep only these names.
        for item in fields(instance):
            for suffix in ("_path_to_yaml_file", "_overwrite"):
                name = item.name + suffix
                if hasattr(instance, name):
                    value[name] = getattr(instance, name)
    if isinstance(value, Mapping):
        return {key: item for key, item in value.items() if not is_notfilled(item)}
    return value


def _resolve_field(
    name: str,
    hint: Any,
    data: Mapping[str, Any],
    package_name: str | None,
    strict_keys: bool,
    trace: _Trace | None = None,
) -> Any:
    """Resolve one supplied value/path/overwrite through the original field type."""
    value = data.get(name, notfilled)
    path = data.get(f"{name}_path_to_yaml_file", notfilled)
    overwrite = data.get(f"{name}_overwrite", notfilled)
    if all(is_notfilled(item) for item in (value, path, overwrite)):
        return notfilled

    def resolve_nested(field_type: Any, item: Mapping[str, Any]) -> dict[str, Any]:
        # Container items are observed as one atomic parent contribution.
        # Conversion supplies no item position; do not invent dotted leaf paths.
        nested_trace = trace if field_type is hint else None
        return _resolve_mapping(
            item, field_type, package_name, strict_keys, nested_trace
        )

    if not is_or_contains_dataclass(hint):
        return convert_value(hint, value, resolve_nested)

    value = sparse_values(value)
    overwrite = sparse_values(overwrite)

    # Explicit scalars (including null) retain the old replacement rule:
    # path/overwrite syntax applies to a dataclass or preset input.
    if not is_notfilled(value) and not isinstance(value, Mapping):
        value = None if value is None else convert_value(hint, value, resolve_nested)
        if not hasattr(value, "get_yaml_file_path"):
            return value

    parts: list[Mapping[str, Any]] = []
    if not is_notfilled(path):
        if not isinstance(path, str):
            raise PathValueTypeError(type(path))
        parts.append(
            resolve_yaml_file_to_dict_allow_notfilled(
                path,
                hint,
                False,
                package_name,
                strict_keys=strict_keys,
                _trace=trace.file(path) if trace else None,
            )
        )
    if not is_notfilled(value):
        provider = getattr(value, "get_yaml_file_path", None)
        if provider is not None:
            preset_path = provider()
            parts.append(
                resolve_yaml_file_to_dict_allow_notfilled(
                    preset_path,
                    hint,
                    False,
                    package_name,
                    strict_keys=strict_keys,
                    _trace=trace.file(preset_path, preset=True) if trace else None,
                )
            )
        else:
            assert isinstance(value, Mapping)
            parts.append(resolve_nested(hint, value))
    if not is_notfilled(overwrite):
        if not isinstance(overwrite, Mapping):
            raise OverwriteValueTypeError(name, type(overwrite))
        parts.append(resolve_nested(hint, overwrite))
    merged: dict[str, Any] = {}
    for part in parts:
        merged = merge_nested_dicts(merged, dict(part))
    return merged


def _resolve_mapping(
    data: Mapping[str, Any],
    schema: Any,
    package_name: str | None,
    strict_keys: bool,
    trace: _Trace | None = None,
) -> dict[str, Any]:
    """Resolve supplied fields against original annotations, without defaults."""
    if trace:
        trace.inspection.current = (trace.path, trace.source)
    if strict_keys:
        check_keys(data, schema)
    resolved: dict[str, Any] = {}
    for name, hint in schema_hints(schema, data).items():
        child = trace.child(name) if trace else None
        if child:
            child.inspection.current = (child.path, child.source)
        try:
            value = _resolve_field(name, hint, data, package_name, strict_keys, child)
        except DaciteError as exc:
            raise FieldUnionParsingError(
                [f"Failed to parse field {name!r} as {hint}: {exc}"]
            ) from exc
        if not is_notfilled(value):
            resolved[name] = value
            if child and (
                not is_or_contains_dataclass(hint)
                or not isinstance(value, Mapping)
                or not value
            ):
                child.record(value)
    return resolved


def resolve_extended_dict_to_dict_allow_notfilled[T: IsDataclass](
    dicto: dict[str, Any],
    base_cls: type[T],
    raise_error_with_nones: bool = True,
    package_name: str | None = None,
    *,
    strict_keys: bool = False,
    _trace: _Trace | None = None,
) -> dict[str, Any]:
    """Resolve sparse mapping input without generating or constructing dataclasses.

    The historical flag is retained; omission remains absence in this partial
    result, while final construction validates required and nullable fields.
    """
    del (
        raise_error_with_nones
    )  # Compatibility keyword; construction owns missing values.
    if dicto is None:
        return {}
    if not isinstance(dicto, Mapping):
        message = f"Expected a configuration mapping for {base_cls}, got {type(dicto).__name__}."
        raise TypeError(message)
    return _resolve_mapping(dicto, base_cls, package_name, strict_keys, _trace)


def resolve_dict_to_base_dataclass[T: IsDataclass](
    dicto: dict[str, Any],
    base_cls: type[T],
    raise_error_with_nones: bool = True,
    package_name: str | None = None,
    level_of_recursion: int = 0,
    *,
    strict_keys: bool = False,
) -> T:
    """Resolve sparse input, then construct the selected original dataclasses."""
    del level_of_recursion  # Retain the former diagnostic-depth keyword.
    resolved = resolve_extended_dict_to_dict_allow_notfilled(
        dicto, base_cls, raise_error_with_nones, package_name, strict_keys=strict_keys
    )
    return build_configuration(
        base_cls,
        resolved,
        lambda data, schema, _path: resolve_extended_dict_to_dict_allow_notfilled(
            data, schema, False, package_name, strict_keys=strict_keys
        ),
    )


def resolve_yaml_file_to_dict_allow_notfilled[T: IsDataclass](
    yaml_path: str,
    base_cls: type[T],
    raise_error_with_nones: bool = True,
    package_name: str | None = None,
    *,
    strict_keys: bool = False,
    _trace: _Trace | None = None,
) -> dict[str, Any]:
    """Resolve a YAML file to a dataclass object.

    Args:
        yaml_path (str): The path to the YAML file.
        base_cls (Type[T_Dataclass]): The dataclass type to resolve to.
        raise_error_with_nones (bool): Whether to raise an error if None values are encountered.
        package_name (str | None): Optional package root name for resolving package paths.
        strict_keys: Reject unknown keys, including in nested YAML references.

    Returns:
        T_Dataclass: The resolved dataclass object.

    Raises:
        Exception: If the YAML file cannot be read.

    """
    if _trace:
        _trace.inspection.current = (_trace.path, _trace.source)
    yaml_path_resolved = resolve_package_path(path=yaml_path, package_root=package_name)
    try:
        with open(yaml_path_resolved, encoding="utf-8") as f:
            yaml_data = yaml.safe_load(f)
    except (yaml.YAMLError, ValueError) as exc:
        # UTF-8 decoding and PyYAML's date constructor can raise ValueError directly.
        raise ConfigFileProcessingError(yaml_path, base_cls) from exc
    except OSError as exc:
        raise YamlFileReadError(yaml_path) from exc

    try:
        return resolve_extended_dict_to_dict_allow_notfilled(
            dicto=yaml_data,
            base_cls=base_cls,
            raise_error_with_nones=raise_error_with_nones,
            package_name=package_name,
            strict_keys=strict_keys,
            _trace=_trace,
        )
    except Exception as exc:
        exc.add_note(f"While resolving YAML file {yaml_path!r}.")
        raise


def resolve_yaml_file_to_base_dataclass[T: IsDataclass](
    yaml_path: str,
    base_cls: type[T],
    raise_error_with_nones: bool = True,
    package_name: str | None = None,
    level_of_recursion: int = 0,
    *,
    strict_keys: bool = False,
) -> T:
    """Resolve a YAML file to a dataclass object.

    Args:
        yaml_path (str): The path to the YAML file.
        base_cls (Type[T]): The dataclass type to resolve to.
        raise_error_with_nones (bool): Whether to raise an error if None values are encountered.
        package_name (str | None): Optional package root name for resolving package paths.
        strict_keys: Reject unknown keys, including in nested YAML references.
        level_of_recursion (int): Current recursion depth for logging.

    Returns:
        T: The resolved dataclass object.

    Raises:
        Exception: If the YAML file cannot be read.

    """
    del level_of_recursion
    resolved = resolve_yaml_file_to_dict_allow_notfilled(
        yaml_path,
        base_cls,
        raise_error_with_nones,
        package_name,
        strict_keys=strict_keys,
    )
    try:
        return build_configuration(
            base_cls,
            resolved,
            lambda data, schema, _path: resolve_extended_dict_to_dict_allow_notfilled(
                data, schema, False, package_name, strict_keys=strict_keys
            ),
        )
    except Exception as exc:
        exc.add_note(f"While resolving YAML file {yaml_path!r}.")
        raise


def extract_dataclass_type(t: Any) -> type | None:
    """If t is a dataclass or Union containing one, return the dataclass type."""
    if is_dataclass(t):
        assert isinstance(t, type)
        return t
    origin = get_origin(t)
    # Python 3.14 uses UnionType for both union spellings.
    if origin is UnionType:
        for arg in get_args(t):
            if isinstance(arg, type) and is_dataclass(arg):
                return arg
    return None


def resolve_extended_object_to_dict[T: IsDataclass](
    extended_obj: IsDataclass,
    base_cls: type[T],
    raise_error_with_notfilled: bool = True,
    history_of_recursive_fields: list[str] | None = None,
    package_name: str | None = None,
    level_of_recursion: int = 0,
    *,
    strict_keys: bool = False,
) -> dict[str, Any]:
    """Adapt legacy partial instances to the same sparse mapping resolver."""
    del history_of_recursive_fields, level_of_recursion
    assert is_dataclass(extended_obj)
    resolved = resolve_extended_dict_to_dict_allow_notfilled(
        sparse_values(extended_obj),
        base_cls,
        raise_error_with_notfilled,
        package_name,
        strict_keys=strict_keys,
    )
    # This legacy object API exposed root omissions as sentinel values.
    return {item.name: resolved.get(item.name, notfilled) for item in fields(base_cls)}


def resolve_extended_object_to_dict_one_field(
    extended_obj: IsDataclass,
    field: Field[Any],
    raise_error_with_notfilled: bool = True,
    history_of_recursive_fields: list[str] | None = None,
    package_name: str | None = None,
    level_of_recursion: int = 0,
    *,
    strict_keys: bool = False,
) -> Any:
    """Retain the legacy field adapter without a second resolution algorithm."""
    del raise_error_with_notfilled, history_of_recursive_fields, level_of_recursion
    return _resolve_field(
        field.name, field.type, sparse_values(extended_obj), package_name, strict_keys
    )


def resolve_extended_object[T: IsDataclass](
    extended_obj: Any,
    base_cls: type[T],
    raise_error_with_nones: bool = True,
    package_name: str | None = None,
    level_of_recursion: int = 0,
    *,
    strict_keys: bool = False,
) -> T:
    """Resolve legacy partial input through the ordinary mapping entrypoint."""
    return resolve_dict_to_base_dataclass(
        sparse_values(extended_obj),
        base_cls,
        raise_error_with_nones,
        package_name,
        level_of_recursion,
        strict_keys=strict_keys,
    )
