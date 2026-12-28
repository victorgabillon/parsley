"""Utility functions for various operations."""

import argparse
from collections.abc import Mapping
from copy import copy
from dataclasses import (
    MISSING,
    Field,
    field,
    fields,
    is_dataclass,
    make_dataclass,
)
from enum import Enum
from functools import cache, partial
from types import MappingProxyType, UnionType
from typing import (
    Any,
    ClassVar,
    Literal,
    Protocol,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)

from dacite import Config, DaciteError, UnionMatchError, from_dict

from parsley.logger import get_parsley_logger
from parsley.sentinels import _NotFilled, is_notfilled, notfilled

parsley_logger = get_parsley_logger()
_PARSE_EXCEPTIONS: tuple[type[Exception], ...] = (
    DaciteError,
    UnionMatchError,
    TypeError,
    ValueError,
)


class UnionParsingError(Exception):
    """Raised when data cannot be parsed into any union member."""

    def __init__(self, union_types: tuple[Any, ...], errors: list[str]) -> None:
        """Initialize the error with union types and parse errors."""
        super().__init__(
            "Failed to parse data into any type of Union["
            + ", ".join(str(t) for t in union_types)
            + "].\n"
            + "\n".join(errors)
        )


class FieldUnionParsingError(Exception):
    """Raised when one or more fields fail union parsing."""

    def __init__(self, field_errors: list[str]) -> None:
        """Initialize the error with field parsing errors."""
        super().__init__("\n".join(field_errors))


def unflatten(dictionary: dict[Any, Any]) -> dict[Any, Any]:
    """Convert a flattened dictionary into a nested dictionary.

    Args:
        dictionary (dict): A dictionary with keys that are dot-separated strings.

    Returns:
        dict: A nested dictionary.

    """
    result_dict: dict[Any, Any] = {}
    for key, value in dictionary.items():
        parts = key.split(".")
        d = result_dict
        for part in parts[:-1]:
            if part not in d:
                d[part] = {}
            if not isinstance(d[part], dict):
                message = f"Conflicting configuration paths at {key!r}."
                raise TypeError(message)
            d = d[part]
        if (
            parts[-1] in d
            and isinstance(d[parts[-1]], dict)
            and not isinstance(value, dict)
        ):
            message = f"Conflicting configuration paths at {key!r}."
            raise TypeError(message)
        d[parts[-1]] = value
    return result_dict


class IsDataclass(Protocol):
    """Protocol to represent a dataclass.

    This protocol is used to check if an object is a dataclass by checking
    for the presence of the `__dataclass_fields__` attribute.
    """

    __dataclass_fields__: ClassVar[dict[Any, Any]]


def remove_none(d: dict[str, Any]) -> dict[str, Any]:
    """Recursively remove keys with None values from a dictionary.

    Args:
        d (dict): The input dictionary.

    Returns:
        dict: A new dictionary with None values removed.

    """
    result_: dict[str, Any] = {}
    if isinstance(d, dict):
        result_ = {k: remove_none(v) for k, v in d.items() if v is not None}
    elif isinstance(d, list):
        result_ = [remove_none(item) for item in d]
    else:
        result_ = d
    return result_


def is_or_contains_dataclass(tp: Any) -> bool:
    """Return True if a type is a dataclass or contains one within containers/unions."""
    origin = get_origin(tp)
    args = get_args(tp)

    if is_dataclass(tp):
        return True

    if origin is UnionType:
        return any(is_or_contains_dataclass(arg) for arg in args)

    if origin in (list, tuple, set, dict):
        return any(is_or_contains_dataclass(arg) for arg in args)

    return False


def extract_union_types(tp: Any) -> Any | list[Any]:
    """Return the list of union member types (or a list with the type itself)."""
    origin = get_origin(tp)

    if origin is UnionType:
        return list(get_args(tp))

    return [tp]


def merge_nested_dicts(d1: dict[Any, Any], d2: dict[Any, Any]) -> dict[Any, Any]:
    """Recursively merge two nested dictionaries.

    Args:
        d1 (dict): The first dictionary.
        d2 (dict): The second dictionary.

    Returns:
        dict: A new dictionary that is the result of merging d1 and d2.

    """
    result = d1.copy()
    for key, val in d2.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = merge_nested_dicts(result[key], val)
        else:
            result[key] = val
    return result


def is_optional_type(t: Any) -> bool:
    """Check if the type `t` is a Union that includes None (i.e., Optional)."""
    origin = get_origin(t)
    args = get_args(t)

    return (origin is UnionType) and type(None) in args


def print_dataclass_schema(cls: Any, indent: int = 0, seen: Any = None) -> None:
    """Print the schema of a dataclass."""
    if seen is None:
        seen = set()

    prefix = "    " * indent

    if cls in seen:
        print(f"{prefix}{cls.__name__} (already seen)")
        return
    seen.add(cls)

    if not is_dataclass(cls):
        print(f"{prefix}{get_pretty_type(cls)} (not a dataclass)")
        return

    hints = get_type_hints(cls)

    for f in fields(cls):
        field_type = hints.get(f.name, f.type)
        type_str = get_pretty_type(field_type)

        if f.default is not MISSING:
            default_str = f" = {f.default!r}"
        elif f.default_factory is not MISSING:
            default_str = " = <factory>"
        else:
            default_str = ""

        print(f"{prefix}  - {f.name}: {type_str}{default_str}")

        for sub_type in extract_dataclass_types(field_type):
            print_dataclass_schema(sub_type, indent + 1, seen)


def get_pretty_type(tp: Any) -> str:
    """Return a human-readable version of the type."""
    origin = get_origin(tp)
    args = get_args(tp)

    if origin is None:
        if isinstance(tp, type):
            return tp.__name__
        return str(tp)

    if origin is UnionType:
        return " | ".join(get_pretty_type(arg) for arg in args)

    if hasattr(origin, "__name__"):
        return f"{origin.__name__}[{', '.join(get_pretty_type(arg) for arg in args)}]"
    return str(tp)


def extract_dataclass_types(tp: Any) -> Any:
    """Yield all dataclass types contained within the given type."""
    origin = get_origin(tp)
    args = get_args(tp)

    if origin is UnionType or origin in (list, tuple, set, dict):
        for arg in args:
            yield from extract_dataclass_types(arg)
    elif is_dataclass(tp):
        yield tp


def _from_dict_with_union_handling_impl(
    data_class: Any,
    data: Any,
    config: Config | None = None,
) -> Any:
    """Implement from_dict with enhanced handling for Unions and dataclasses, including better error messages."""
    # --- Literal shim ---
    if get_origin(data_class) is Literal:
        allowed = get_args(data_class)
        for literal_value in allowed:
            if data == literal_value:
                return data
            if hasattr(literal_value, "value") and data == literal_value.value:
                return data
            if (
                hasattr(data, "value")
                and hasattr(literal_value, "value")
                and data.value == literal_value.value
            ):
                return data
        raise UnionMatchError(field_type=data_class, value=data)

    # --- Union targets ---
    if get_origin(data_class) is UnionType:
        union_types = get_args(data_class)
        errors: list[str] = []
        for union_type in union_types:
            try:
                return _from_dict_with_union_handling_impl(union_type, data, config)
            except _PARSE_EXCEPTIONS as inner_error:
                errors.append(f"Failed with {union_type}: {inner_error}")
        raise UnionParsingError(union_types, errors) from None

    # --- Base cases ---
    if data_class is Any:
        return data

    # pylint will nag here; this is an intentional type-object check
    if data_class is type(None):  # pylint: disable=unidiomatic-typecheck
        if data is None:
            return None
        raise UnionMatchError(field_type=data_class, value=data)

    if data_class is _NotFilled:
        if is_notfilled(data):
            return data
        raise UnionMatchError(field_type=data_class, value=data)

    # Enums
    try:
        if isinstance(data_class, type) and issubclass(data_class, Enum):
            if isinstance(data, data_class):
                return data
            if isinstance(data, str):
                return data_class(data)
            raise UnionMatchError(field_type=data_class, value=data)
    except TypeError:
        pass

    # Primitives / normal classes
    if isinstance(data_class, type) and not is_dataclass(data_class):
        # Special-case: object() takes no args -> avoid object(data)
        if data_class is object:
            return data

        if isinstance(data, data_class):
            return data
        try:
            return data_class(data)
        except TypeError, ValueError:
            raise UnionMatchError(field_type=data_class, value=data) from None

    # dacite.from_dict expects a mapping
    if not isinstance(data, Mapping):
        raise UnionMatchError(field_type=data_class, value=data)

    data_dict: dict[Any, Any] = dict(data)

    try:
        return from_dict(
            data_class=cast("Any", data_class), data=data_dict, config=config
        )

    except UnionMatchError:
        if is_dataclass(data_class):
            field_errors: list[str] = []
            hints = get_type_hints(data_class)

            for field_name, field_type in hints.items():
                if field_name not in data_dict:
                    continue

                if get_origin(field_type) is UnionType:
                    union_types = get_args(field_type)
                    field_union_errors: list[str] = []
                    matched = False

                    for union_type in union_types:
                        try:
                            parsed = _from_dict_with_union_handling_impl(
                                union_type, data_dict[field_name], config
                            )
                            data_dict[field_name] = parsed
                            matched = True
                            break
                        except _PARSE_EXCEPTIONS as inner_error:
                            field_union_errors.append(
                                f"Failed with {union_type}: {inner_error}"
                            )

                    if not matched:
                        field_errors.append(
                            f"Failed to parse field '{field_name}' into any type of "
                            f"Union[{', '.join(str(t) for t in union_types)}].\n"
                            + "\n".join(field_union_errors)
                        )

                elif is_dataclass(field_type):
                    try:
                        value = data_dict[field_name]
                        if isinstance(value, Mapping):
                            data_dict[field_name] = _from_dict_with_union_handling_impl(
                                field_type, dict(value), config
                            )
                    except _PARSE_EXCEPTIONS as inner_error:
                        field_errors.append(
                            f"Failed to parse nested dataclass field '{field_name}': {inner_error}"
                        )

            if field_errors:
                raise FieldUnionParsingError(field_errors) from None

            # IMPORTANT: data_class must stay a *type*, never cast to T
            return from_dict(
                data_class=cast("Any", data_class), data=data_dict, config=config
            )

        raise


def from_dict_with_union_handling[T](
    data_class: type[T],
    data: Any,
    config: Config | None = None,
) -> T:
    """Public API: fully typed, returns T."""
    return cast("T", _from_dict_with_union_handling_impl(data_class, data, config))


def remove_none_values(d: dict[Any, Any]) -> dict[Any, Any]:
    """Recursively remove keys with None values from a nested dictionary."""
    if not isinstance(d, dict):
        return d  # Leave non-dict values untouched

    result = {}
    for k, v in d.items():
        if isinstance(v, dict):
            nested = remove_none_values(v)
            if nested:  # Only keep non-empty dicts
                result[k] = nested
        elif v is not None:
            result[k] = v

    return result


def remove_notfilled_values(
    d: dict[Any, Any], *, keep_empty: bool = False
) -> dict[Any, Any]:
    """Remove sentinel values, optionally retaining explicitly supplied mappings."""
    if not isinstance(d, dict):
        return d  # Leave non-dict values untouched

    result = {}
    for k, v in d.items():
        if isinstance(v, dict):
            nested = remove_notfilled_values(v, keep_empty=keep_empty)
            if nested or keep_empty:
                result[k] = nested
        elif not is_notfilled(v):
            result[k] = v
    return result


def resolve_type(typ: Any) -> Any:
    """Resolve a type by removing optional/notfilled wrappers when possible."""
    origin = get_origin(typ)

    if origin is UnionType:
        args = [
            arg for arg in get_args(typ) if arg not in (type(None), type(notfilled))
        ]
        if len(args) == 1:
            return args[0]
        # Fallback if multiple types remain - assume str or raise
        return str
    return typ


# --- Helper to flatten dataclass fields ---
def flatten_fields(
    cls: type[Any], prefix: str = "", *, include_overrides: bool = False
) -> dict[str, Field[Any]]:
    """Read dotted fields and optional input paths directly from the user schema."""
    flat_fields: dict[str, Field[Any]] = {}
    hints = get_type_hints(cls)
    for f in fields(cls):
        field_type = hints[f.name]
        full_name = f"{prefix}{f.name}" if prefix else f.name
        if is_or_contains_dataclass(field_type):
            nested: dict[str, Field[Any]] = {}
            for sub_type in extract_dataclass_types(field_type):
                nested.update(
                    flatten_fields(sub_type, include_overrides=include_overrides)
                )
            flat_fields.update(
                (f"{full_name}.{name}", item) for name, item in nested.items()
            )
            if include_overrides:
                path_field = copy(f)
                path_field.type = str | None
                path_field.metadata = MappingProxyType({})
                flat_fields[full_name + "_path_to_yaml_file"] = path_field
                flat_fields.update(
                    (f"{full_name}_overwrite.{name}", item)
                    for name, item in nested.items()
                )
        else:
            resolved_field = copy(f)
            resolved_field.type = field_type
            flat_fields[full_name] = resolved_field
    return flat_fields


class InvalidBooleanValueError(argparse.ArgumentTypeError):
    """Raised when a CLI boolean token is not recognized."""

    def __init__(self, value: str) -> None:
        """Describe the invalid token and the accepted boolean values."""
        super().__init__(
            f"expected true, false, 1, or 0 (case-insensitive), got {value!r}"
        )


def _parse_cli_bool(value: str) -> bool:
    """Convert an explicit CLI boolean token without using string truthiness."""
    token = value.lower()
    if token in ("true", "1"):
        return True
    if token in ("false", "0"):
        return False
    raise InvalidBooleanValueError(value)


# --- Add argparse arguments from flat fields ---
def _nullable_cli_value(value: str, converter: Any) -> Any:
    """Handle an explicitly enabled null spelling before ordinary conversion."""
    return None if value.lower() in ("none", "null") else converter(value)


def add_arguments_from_dataclass(
    parser: argparse.ArgumentParser,
    cls: type[Any],
    *,
    allow_cli_none: bool = False,
    include_overrides: bool = False,
) -> None:
    """Add argparse options based on dataclass fields."""
    flat_fields = flatten_fields(cls, include_overrides=include_overrides)
    for name, f in flat_fields.items():
        argument_type = resolve_type(f.type)
        converter = _parse_cli_bool if argument_type is bool else argument_type
        if allow_cli_none and is_optional_type(f.type):
            converter = partial(_nullable_cli_value, converter=converter)
        # Generated overwrite paths keep their long option, not the original
        # field's aliases; copying them would register each nested alias twice.
        aliases = (
            ()
            if any(part.endswith("_overwrite") for part in name.split("."))
            else f.metadata.get("aliases", ())
        )
        parser.add_argument(
            f"--{name}",
            *aliases,
            dest=name,
            type=converter,
            default=argparse.SUPPRESS,
            help=(f.metadata.get("description", "to be written in dataclass metadata")),
        )


@cache
def extend_with_config(cls: type[Any]) -> type[Any]:
    """Reuse a method-free input schema without invoking user hooks or factories."""
    hints = get_type_hints(cls)
    specifications = [
        (
            f.name,
            hints[f.name],
            field(  # pylint: disable=invalid-field-call
                default=f.default,
                default_factory=f.default_factory,
                metadata=f.metadata,
                kw_only=f.kw_only,
                init=f.init,
            ),
        )
        for f in fields(cls)
    ]
    specifications.append(("config_file_name", str | None, field(default=None)))  # pylint: disable=invalid-field-call
    return make_dataclass(
        cls.__name__ + "WithConfig", specifications, module=cls.__module__
    )
