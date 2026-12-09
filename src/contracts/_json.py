"""Strict JSON codecs shared by the immutable data contracts."""

from __future__ import annotations

import json
from dataclasses import fields
from enum import Enum
from functools import lru_cache
from types import UnionType
from typing import ClassVar, TypeAlias, TypeVar, Union, get_args, get_origin, get_type_hints

JsonValue: TypeAlias = "None | bool | int | str | list[JsonValue] | dict[str, JsonValue]"
Model = TypeVar("Model", bound="JsonModel")


@lru_cache(maxsize=None)
def _annotations(model: type[JsonModel]) -> dict[str, object]:
    return get_type_hints(model)


class JsonModel:
    """A dataclass contract using JSON scalars, tuples and nested models."""

    _tagged: ClassVar[bool] = False
    _abstract: ClassVar[bool] = False
    _variants: ClassVar[dict[str, type[JsonModel]]] = {}

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        if cls._tagged:
            cls._variants[cls.__name__] = cls

    def __post_init__(self) -> None:
        if vars(type(self)).get('_abstract', False):
            raise ValueError('Use a concrete contract variant')
        annotations = _annotations(type(self))
        for field in fields(self):
            try:
                _typed(getattr(self, field.name), annotations[field.name], decode=False)
            except ValueError as error:
                raise ValueError(f"{type(self).__name__}.{field.name}: {error}") from error

    def to_dict(self) -> dict[str, JsonValue]:
        data = {field.name: _encode(getattr(self, field.name)) for field in fields(self)}
        if self._tagged:
            return {"kind": type(self).__name__, **data}
        return data

    @classmethod
    def from_dict(cls: type[Model], data: dict[str, JsonValue]) -> Model:
        if type(data) is not dict or any(type(key) is not str for key in data):
            raise ValueError(f"{cls.__name__} requires an object with string keys")
        model = cls
        payload = data
        if cls._tagged:
            tag = data.get("kind")
            variant = cls._variants.get(tag) if type(tag) is str else None
            if variant is None or not issubclass(variant, cls) or vars(variant).get("_abstract", False):
                raise ValueError(f"Invalid kind for {cls.__name__}: {tag!r}")
            model = variant
            payload = {key: value for key, value in data.items() if key != "kind"}

        expected = {field.name for field in fields(model)}
        if payload.keys() != expected:
            missing = sorted(expected - payload.keys())
            extra = sorted(payload.keys() - expected)
            raise ValueError(f"{model.__name__} fields: missing {missing}, unexpected {extra}")

        annotations = _annotations(model)
        values = {}
        for key, value in payload.items():
            try:
                values[key] = _typed(value, annotations[key], decode=True)
            except ValueError as error:
                raise ValueError(f"{model.__name__}.{key}: {error}") from error
        return model(**values)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, allow_nan=False)

    @classmethod
    def from_json(cls: type[Model], payload: str) -> Model:
        return cls.from_dict(json.loads(payload, object_pairs_hook=_unique_object))


def _unique_object(pairs: list[tuple[str, JsonValue]]) -> dict[str, JsonValue]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _encode(value: object) -> JsonValue:
    if isinstance(value, JsonModel):
        return value.to_dict()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, tuple):
        return [_encode(item) for item in value]
    if value is None or type(value) in (bool, int, str):
        return value
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def _typed(value: object, annotation: object, *, decode: bool) -> object:
    origin = get_origin(annotation)
    if origin in (Union, UnionType):
        for choice in get_args(annotation):
            try:
                return _typed(value, choice, decode=decode)
            except ValueError:
                continue
        raise ValueError(f"{value!r} does not match {annotation}")
    if origin is tuple:
        if type(value) is not (list if decode else tuple):
            raise ValueError("Expected a JSON array" if decode else "Expected an immutable tuple")
        item_type, _ = get_args(annotation)
        if decode:
            return tuple(_typed(item, item_type, decode=True) for item in value)
        for item in value:
            _typed(item, item_type, decode=False)
        return value
    if isinstance(annotation, type) and issubclass(annotation, JsonModel):
        if decode:
            return annotation.from_dict(value)
        if isinstance(value, annotation):
            return value
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        if decode and type(value) is str:
            return annotation(value)
        if not decode and type(value) is annotation:
            return value
    if annotation in (type(None), bool, int, str) and type(value) is annotation:
        return value
    raise ValueError(f"Expected {annotation}, received {type(value).__name__}")

