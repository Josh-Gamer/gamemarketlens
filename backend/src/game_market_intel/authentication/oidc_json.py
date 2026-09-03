"""Strict bounded JSON primitives for provider-neutral OIDC documents."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from types import MappingProxyType

_JSON_ERROR = "invalid OIDC JSON"
_MAX_DEPTH = 16
_MAX_NODES = 2048
_MAX_MEMBERS = 128
_MAX_STRING_BYTES = 16384
_MAX_NUMBER_CHARACTERS = 128


def _invalid_json() -> ValueError:
    return ValueError(_JSON_ERROR)


def _bounded_integer(source: str) -> int:
    if type(source) is not str or not 1 <= len(source) <= _MAX_NUMBER_CHARACTERS:
        raise _invalid_json()
    try:
        return int(source, 10)
    except (TypeError, ValueError):
        raise _invalid_json() from None


def _bounded_float(source: str) -> float:
    if type(source) is not str or not 1 <= len(source) <= _MAX_NUMBER_CHARACTERS:
        raise _invalid_json()
    try:
        value = float(source)
    except (TypeError, ValueError, OverflowError):
        raise _invalid_json() from None
    if not math.isfinite(value):
        raise _invalid_json()
    return value


def _reject_constant(_source: str) -> object:
    raise _invalid_json()


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    if len(pairs) > _MAX_MEMBERS:
        raise _invalid_json()
    result: dict[str, object] = {}
    for key, value in pairs:
        if type(key) is not str or key in result:
            raise _invalid_json()
        result[key] = value
    return result


def _bounded_utf8(value: str) -> bool:
    try:
        return len(value.encode("utf-8")) <= _MAX_STRING_BYTES
    except UnicodeError:
        return False


def _validate_tree(root: dict[str, object]) -> None:
    nodes = 0
    stack: list[tuple[object, int]] = [(root, 1)]
    while stack:
        value, depth = stack.pop()
        nodes += 1
        if nodes > _MAX_NODES or depth > _MAX_DEPTH:
            raise _invalid_json()
        if type(value) is dict:
            mapping = value
            if len(mapping) > _MAX_MEMBERS:
                raise _invalid_json()
            for key, child in mapping.items():
                if type(key) is not str or not _bounded_utf8(key):
                    raise _invalid_json()
                stack.append((child, depth + 1))
        elif type(value) is list:
            items = value
            if len(items) > _MAX_MEMBERS:
                raise _invalid_json()
            for child in reversed(items):
                stack.append((child, depth + 1))
        elif type(value) is str:
            if not _bounded_utf8(value):
                raise _invalid_json()
        elif type(value) is float:
            if not math.isfinite(value):
                raise _invalid_json()
        elif type(value) not in (type(None), bool, int):
            raise _invalid_json()


def _parse_oidc_json_object(payload: bytes) -> dict[str, object]:
    """Parse one exact bytes payload into a bounded unique-name JSON object."""

    if type(payload) is not bytes or payload.startswith(b"\xef\xbb\xbf"):
        raise _invalid_json()
    try:
        source = payload.decode("utf-8", "strict")
        value = json.loads(
            source,
            object_pairs_hook=_unique_object,
            parse_int=_bounded_integer,
            parse_float=_bounded_float,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError):
        raise _invalid_json() from None
    if type(value) is not dict:
        raise _invalid_json()
    _validate_tree(value)
    return value


def _deep_freeze_oidc_json(value: object) -> object:
    """Return an immutable recursive copy of a previously parsed JSON value."""

    if type(value) is dict:
        copied = {key: _deep_freeze_oidc_json(child) for key, child in value.items()}
        return MappingProxyType(copied)
    if type(value) is list:
        return tuple(_deep_freeze_oidc_json(child) for child in value)
    if type(value) in (type(None), bool, int, float, str):
        return value
    raise _invalid_json()


def _oidc_json_exact_equal(left: object, right: object) -> bool:
    """Compare JSON-like values recursively without bool/integer coercion."""

    if isinstance(left, Mapping) and isinstance(right, Mapping):
        if len(left) != len(right) or set(left) != set(right):
            return False
        return all(
            type(key) is str and _oidc_json_exact_equal(left[key], right[key])
            for key in left
        )
    if (
        isinstance(left, Sequence)
        and not isinstance(left, (str, bytes, bytearray))
        and isinstance(right, Sequence)
        and not isinstance(right, (str, bytes, bytearray))
    ):
        return len(left) == len(right) and all(
            _oidc_json_exact_equal(left_value, right_value)
            for left_value, right_value in zip(left, right, strict=True)
        )
    return type(left) is type(right) and left == right
