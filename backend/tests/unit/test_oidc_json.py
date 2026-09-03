from __future__ import annotations

import ast
import json
from pathlib import Path
from types import MappingProxyType

import pytest

import game_market_intel.authentication as authentication
from game_market_intel.authentication.oidc_json import (
    _deep_freeze_oidc_json,
    _oidc_json_exact_equal,
    _parse_oidc_json_object,
)

_MODULE = (
    Path(__file__).parents[2] / "src/game_market_intel/authentication/oidc_json.py"
)
_ERROR = "invalid OIDC JSON"


def _parse(value: object) -> dict[str, object]:
    return _parse_oidc_json_object(
        json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )


@pytest.mark.parametrize(
    "payload",
    [
        b'{"value":null}',
        b'{"value":true}',
        b'{"value":-12}',
        b'{"value":1.25e2}',
        b'{"value":"text"}',
        b'{"value":[1,{"nested":false}]}',
    ],
)
def test_parses_valid_object_values(payload: bytes) -> None:
    assert type(_parse_oidc_json_object(payload)) is dict


@pytest.mark.parametrize(
    "payload",
    [
        b"\xff",
        b"\xef\xbb\xbf{}",
        b'{"x":1,"x":2}',
        b'{"x":{"y":1,"y":2}}',
        b'{"x":NaN}',
        b'{"x":Infinity}',
        b'{"x":-Infinity}',
        b"{} trailing",
        b"[]",
        b"null",
    ],
)
def test_rejects_invalid_json_without_values(payload: bytes) -> None:
    with pytest.raises(ValueError, match=f"^{_ERROR}$") as error:
        _parse_oidc_json_object(payload)
    assert repr(error.value) == f"ValueError('{_ERROR}')"


def test_requires_exact_bytes() -> None:
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _parse_oidc_json_object(bytearray(b"{}"))  # type: ignore[arg-type]


def test_depth_sixteen_is_accepted_and_seventeen_is_rejected() -> None:
    value: object = 0
    for _ in range(14):
        value = [value]
    assert _parse({"value": value})
    value = [value]
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _parse({"value": value})


def test_total_node_boundary_is_exact() -> None:
    exact: dict[str, object] = {f"group-{index}": [0] * 128 for index in range(15)}
    exact["tail"] = [0] * 111
    assert _parse(exact)
    exact["tail"] = [0] * 112
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _parse(exact)


def test_object_and_array_member_boundaries() -> None:
    assert _parse({str(index): index for index in range(128)})
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _parse({str(index): index for index in range(129)})
    assert _parse({"items": list(range(128))})
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _parse({"items": list(range(129))})


def test_string_utf8_boundary() -> None:
    assert _parse({"value": "é" * 8192})
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _parse({"value": "é" * 8193})
    assert _parse({"k" * 16384: 1})
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _parse({"k" * 16385: 1})


def test_number_source_boundary_and_exact_types() -> None:
    integer = "1" * 128
    result = _parse_oidc_json_object(f'{{"value":{integer}}}'.encode())
    assert type(result["value"]) is int
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _parse_oidc_json_object(f'{{"value":{integer}1}}'.encode())
    floating = "0." + "1" * 126
    result = _parse_oidc_json_object(f'{{"value":{floating}}}'.encode())
    assert type(result["value"]) is float
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _parse_oidc_json_object(f'{{"value":{floating}1}}'.encode())


def test_deep_freeze_copies_mutable_aliases() -> None:
    child: list[object] = [{"value": 1}]
    source: dict[str, object] = {"child": child}
    frozen = _deep_freeze_oidc_json(source)
    assert isinstance(frozen, MappingProxyType)
    child.append(2)
    source["other"] = 3
    assert _oidc_json_exact_equal(frozen, {"child": [{"value": 1}]})
    with pytest.raises(TypeError):
        frozen["other"] = 4  # type: ignore[index]


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        (True, 1, False),
        (False, 0, False),
        ({"a": [1, True]}, {"a": [1, True]}, True),
        ({"a": [1, True]}, {"a": [True, 1]}, False),
        ({"a": 1}, {"a": 1.0}, False),
        ([1, 2], (1, 2), True),
    ],
)
def test_recursive_exact_equality(left: object, right: object, expected: bool) -> None:
    assert _oidc_json_exact_equal(left, right) is expected


def test_module_has_only_standard_library_imports() -> None:
    tree = ast.parse(_MODULE.read_text(encoding="utf-8"))
    imports = {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    } | {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert imports <= {"__future__", "collections", "json", "math", "types"}


def test_runtime_two_names_are_not_package_root_exports() -> None:
    assert not {
        "_parse_oidc_json_object",
        "_deep_freeze_oidc_json",
        "_oidc_json_exact_equal",
    }.intersection(authentication.__all__)
