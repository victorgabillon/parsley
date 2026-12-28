"""Plan configuration values without invoking user constructors speculatively."""

from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import MISSING, Field, dataclass, fields, is_dataclass
from enum import Enum
from types import NoneType, UnionType
from typing import Any, Literal, cast, get_args, get_origin, get_type_hints

import dacite
from dacite.exceptions import DaciteFieldError
from dacite.types import is_instance

from parsley.sentinels import is_notfilled, notfilled
from parsley.utils import (
    extract_union_types,
    is_or_contains_dataclass,
)

type DefaultResolver = Callable[[dict[str, Any], type[Any], str], dict[str, Any]]
type DataclassConverter = Callable[[Any, Mapping[str, Any]], Any]


def convert_value(
    field_type: Any,
    value: Any,
    dataclass_value: DataclassConverter,
    *,
    coerce: bool = True,
) -> Any:
    """Convert one annotation without constructing user dataclasses.

    Sparse resolution and final planning supply their dataclass operation;
    scalar, enum, union and collection conversion stays in this single path.
    """
    if isinstance(value, Mapping) and is_or_contains_dataclass(field_type):
        return dataclass_value(field_type, value)
    origin = get_origin(field_type)
    arguments = get_args(field_type)
    if origin is UnionType:
        # Match existing typed arms and Enum casts before legacy scalar coercion.
        # A later str arm must not hide an earlier enum/preset, while a nullable
        # value must not become the text "None" through an earlier str arm.
        for permit_coercion in (False, True) if coerce else (False,):
            for alternative in arguments:
                try:
                    return convert_value(
                        alternative, value, dataclass_value, coerce=permit_coercion
                    )
                except dacite.DaciteError:
                    continue
        raise dacite.UnionMatchError(field_type=field_type, value=value)
    if field_type is Any or is_instance(value, field_type):
        return value
    if origin is Literal:
        for literal in arguments:
            if getattr(literal, "value", literal) == value:
                return literal
    if isinstance(field_type, type) and issubclass(field_type, Enum):
        try:
            return field_type(value)
        except ValueError, TypeError:
            pass
    elif origin in (list, tuple, set, frozenset) and isinstance(
        value, (list, tuple, set, frozenset)
    ):
        if origin is tuple and len(arguments) > 1 and arguments[-1] is not Ellipsis:
            if len(value) != len(arguments):
                raise dacite.WrongTypeError(field_type=field_type, value=value)
            return tuple(
                convert_value(tp, item, dataclass_value, coerce=coerce)
                for tp, item in zip(arguments, value, strict=True)
            )
        item_type = arguments[0] if arguments else Any
        return origin(
            convert_value(item_type, item, dataclass_value, coerce=coerce)
            for item in value
        )
    elif origin is dict and isinstance(value, Mapping):
        key_type, item_type = arguments if arguments else (Any, Any)
        return {
            convert_value(key_type, key, dataclass_value, coerce=coerce): convert_value(
                item_type, item, dataclass_value
            )
            for key, item in value.items()
        }
    elif (
        coerce
        and isinstance(field_type, type)
        and field_type is not NoneType
        and not is_dataclass(field_type)
    ):
        try:
            return field_type(value)
        except ValueError, TypeError:
            pass
    raise dacite.WrongTypeError(field_type=field_type, value=value)


class UnresolvedDefaultError(ValueError):
    """Raised for a constructed default that would need another construction."""

    def __init__(self, field_name: str) -> None:
        """Explain how to defer construction until YAML references are resolved."""
        super().__init__(
            f"Default for {field_name!r} contains an unresolved YAML preset. "
            "Use the dataclass type itself as default_factory, or return a "
            "fully resolved object from the factory."
        )


def _contains_provider(value: Any) -> bool:
    """Check constructed defaults for references requiring configuration changes."""
    if not is_dataclass(value) or isinstance(value, type):
        return False
    hints = get_type_hints(type(value))
    for f in fields(value):
        item = getattr(value, f.name)
        if _contains_provider(item):
            return True
        if is_or_contains_dataclass(hints[f.name]) and hasattr(
            item, "get_yaml_file_path"
        ):
            return True
    return False


@dataclass
class _Default:
    """A default evaluated only after a complete input branch has been selected."""

    schema: type[Any]
    field: Field[Any]
    field_type: Any

    def build(self, resolve: DefaultResolver, path: str = "") -> Any:
        """Evaluate a needed factory once, retaining already constructed results."""
        factory = self.field.default_factory
        if factory is not MISSING:
            if isinstance(factory, type) and is_dataclass(factory):
                return _plan(factory, {}).build(resolve, path)
            value = factory()
        else:
            value = self.field.default

        if is_dataclass(value) and not isinstance(value, type):
            if _contains_provider(value):
                raise UnresolvedDefaultError(self.field.name)
            return deepcopy(value)

        if hasattr(value, "get_yaml_file_path"):
            resolved = resolve(
                {self.field.name: value}, self.schema, path.rpartition(".")[0]
            )[self.field.name]
            planned = _plan_value(self.field_type, resolved)
            return (
                planned.build(resolve, path) if isinstance(planned, _Plan) else planned
            )
        return deepcopy(value)


@dataclass
class _Plan:
    """A selected user dataclass and its prepared constructor arguments."""

    schema: type[Any]
    values: dict[str, Any]
    hints: dict[str, Any]

    def build(self, resolve: DefaultResolver, path: str = "") -> Any:
        """Construct each selected user object once, after composing its values."""
        values = {}
        for name, value in self.values.items():
            try:
                values[name] = (
                    value.build(resolve, f"{path}.{name}".lstrip("."))
                    if isinstance(value, _Plan | _Default)
                    else deepcopy(value)
                )
                if not is_instance(values[name], self.hints[name]):
                    raise dacite.WrongTypeError(
                        field_type=self.hints[name], value=values[name]
                    )
            except DaciteFieldError as exc:
                exc.update_path(name)
                raise
        return self.schema(**values)


def _plan_value(field_type: Any, value: Any) -> Any:
    """Choose a supported dataclass union arm without running user code."""
    candidates = [
        tp
        for tp in extract_union_types(field_type)
        if isinstance(tp, type) and is_dataclass(tp)
    ]
    if not isinstance(value, Mapping) or not candidates:
        return value

    errors: list[dacite.DaciteError] = []
    for candidate in candidates:
        try:
            return _plan(candidate, dict(value))
        except dacite.DaciteError as exc:
            errors.append(exc)
    if len(candidates) == 1:
        raise errors[0]
    missing = [exc for exc in errors if isinstance(exc, dacite.MissingValueError)]
    if len(missing) == 1:
        raise missing[0]
    raise dacite.UnionMatchError(field_type=field_type, value=value)


def _plan(schema: type[Any], data: dict[str, Any]) -> _Plan:
    """Validate original field annotations and defer omitted defaults."""
    hints = get_type_hints(schema)
    values: dict[str, Any] = {}
    for f in fields(schema):
        if not f.init:
            continue
        field_type = hints[f.name]
        value = data.get(f.name, notfilled)
        if is_notfilled(value):
            if f.default is not MISSING or f.default_factory is not MISSING:
                values[f.name] = _Default(schema, f, field_type)
            else:
                raise dacite.MissingValueError(f.name)
        else:
            try:
                values[f.name] = convert_value(field_type, value, _plan_value)
            except DaciteFieldError as exc:
                exc.update_path(f.name)
                raise
    return _Plan(schema, values, hints)


def build_configuration[T](
    schema: type[T], data: dict[str, Any], resolve_defaults: DefaultResolver
) -> T:
    """Compose defaults and construct user objects only after choosing a schema."""
    return cast("T", _plan(schema, data).build(resolve_defaults))
