"""Renderer validation, byte identity, source ownership and privacy acceptance."""

from __future__ import annotations

import ast
import copy
import hashlib
import importlib
import inspect
import json
import traceback
from collections.abc import Callable
from dataclasses import fields, replace
from pathlib import Path
from typing import cast

import pytest

import tools.auth0_post_login_action as renderer
from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration as Profile,
)

_ERROR = "Auth0 Action rendering failed."
_FIELDS = (
    "client_identity",
    "connection_id",
    "connection_name",
    "attestation_claim_name",
)


def _profile() -> Profile:
    return Profile(
        'synthetic "client" \\ \U0001f3ae \u2028\u2029 ";globalThis.injected=true;//',
        'synthetic-"connection"\\id',
        "Synthetic-Database",
        "https://synthetic-claims.example:443/claims/auth0-session-attestation",
    )


def _render(value: object) -> bytes:
    return renderer.render_auth0_post_login_action(profile=cast(Profile, value))


def _assert_redacted(operation: Callable[[], object]) -> None:
    with pytest.raises(ValueError) as caught:
        operation()
    assert str(caught.value) == _ERROR
    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__ is True
    displayed = "".join(traceback.format_exception_only(caught.value))
    assert displayed == "ValueError: " + _ERROR + "\n"


class _Subclass(Profile):
    pass


class _Duck:
    def __getattr__(self, name: str) -> str:
        if name in _FIELDS:
            raise AssertionError("Rejected profile fields must not be inspected")
        raise AttributeError(name)


class _Text(str):
    pass


@pytest.mark.parametrize("value", [None, {}, [], 1, True, "profile", _Duck()])
def test_reject_nonexact_profile_before_read(
    value: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    def forbidden(_path: Path) -> bytes:
        pytest.fail("Invalid profile read the source")

    monkeypatch.setattr(Path, "read_bytes", forbidden)
    _assert_redacted(lambda: _render(value))


def test_subclass_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    profile = _profile()
    subclass = _Subclass(*(getattr(profile, name) for name in _FIELDS))
    _assert_redacted(lambda: _render(subclass))


@pytest.mark.parametrize("name", _FIELDS)
@pytest.mark.parametrize("mode", ["missing", "tampered", "subclass-string"])
def test_forged_fields_are_revalidated(name: str, mode: str) -> None:
    profile = copy.copy(_profile())
    if mode == "missing":
        object.__delattr__(profile, name)
    else:
        object.__setattr__(
            profile, name, None if mode == "tampered" else _Text("value")
        )
    _assert_redacted(lambda: _render(profile))


def test_uninitialized_exact_class() -> None:
    _assert_redacted(lambda: _render(object.__new__(Profile)))


def test_public_constructor_reuse_and_caller_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = Profile.__post_init__
    profile = _profile()
    before = tuple(getattr(profile, name) for name in _FIELDS)
    seen: list[Profile] = []

    def checked(self: Profile) -> None:
        seen.append(self)
        original(self)

    monkeypatch.setattr(Profile, "__post_init__", checked)
    _render(profile)
    assert len(seen) == 1 and seen[0] is not profile
    assert seen[0] == profile
    assert tuple(getattr(profile, name) for name in _FIELDS) == before


def test_extra_keyword_fails_binding_before_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    profile = _profile()

    def forbidden(self: Profile) -> None:
        pytest.fail("Argument binding must precede reconstruction")

    monkeypatch.setattr(Profile, "__post_init__", forbidden)
    function = cast(Callable[..., bytes], renderer.render_auth0_post_login_action)
    with pytest.raises(TypeError):
        function(profile=profile, template_path="synthetic-forbidden")
    with pytest.raises(TypeError):
        function(profile)


@pytest.mark.parametrize(
    "name,value",
    [
        ("client_identity", "a"),
        ("client_identity", "x" * 255),
        ("client_identity", "é" * 127 + "x"),
        ("client_identity", "internal space"),
        ("client_identity", "start\U0001f3ae\u2028\u2029end"),
        ("client_identity", '";throw new Error("synthetic");//\\'),
        ("connection_id", "!"),
        ("connection_id", "~" * 128),
        ("connection_name", "A"),
        ("connection_name", "A" + "-" * 33 + "9"),
        (
            "attestation_claim_name",
            "https://synthetic-claims.example/claims/auth0-session-attestation",
        ),
        (
            "attestation_claim_name",
            "https://notauth0.com:443/claims/auth0-session-attestation",
        ),
    ],
)
def test_valid_profile_boundaries_preserve_exact_values(name: str, value: str) -> None:
    profile = replace(_profile(), **{name: value})
    parsed = _embedded(_render(profile))
    assert parsed[name] == value
    assert tuple(parsed) == _FIELDS


@pytest.mark.parametrize(
    "name,value",
    [
        ("client_identity", ""),
        ("client_identity", "a" * 256),
        ("client_identity", "é" * 128),
        ("client_identity", " leading"),
        ("client_identity", "trailing\u2003"),
        ("client_identity", "bad\ud800"),
        *[
            ("client_identity", "bad" + chr(n))
            for n in (0, 1, 9, 10, 31, 127, 128, 159)
        ],
        ("connection_id", ""),
        ("connection_id", "a" * 129),
        ("connection_id", "two words"),
        ("connection_id", "é"),
        ("connection_id", "a\n"),
        ("connection_name", ""),
        ("connection_name", "A" * 36),
        ("connection_name", "A_1"),
        ("connection_name", "-A"),
        ("connection_name", "A-"),
        ("connection_name", "A\n"),
        *[
            ("attestation_claim_name", value)
            for value in (
                "http://claims.example/claims/auth0-session-attestation",
                "https://claims.example:444/claims/auth0-session-attestation",
                "https://claims.example:0443/claims/auth0-session-attestation",
                "https://Claims.example/claims/auth0-session-attestation",
                "https://claims.example/claims/auth0-session-attestation?",
                "https://claims.example/claims/auth0-session-attestation#",
                "https://claims.example/claims/other",
                "https://auth0.com/claims/auth0-session-attestation",
                "https://sub.webtask.io/claims/auth0-session-attestation",
                "https://webtask.run/claims/auth0-session-attestation",
                "https://localhost/claims/auth0-session-attestation",
                "https://127.0.0.1/claims/auth0-session-attestation",
                "https://x.local/claims/auth0-session-attestation",
                "https://user:password@claims.example/claims/auth0-session-attestation",
                "https://claims.example/claims/auth0-session-attestation\n",
                "https://é.example/claims/auth0-session-attestation",
                "x" * 2049,
            )
        ],
    ],
)
def test_invalid_boundaries_match_public_constructor(name: str, value: str) -> None:
    with pytest.raises(ValueError):
        replace(_profile(), **{name: value})
    forged = copy.copy(_profile())
    object.__setattr__(forged, name, value)
    _assert_redacted(lambda: _render(forged))


def _embedded(artifact: bytes) -> dict[str, object]:
    line = artifact.split(b"\n")[2]
    prefix = b"const GMI_AUTH0_PROFILE = Object.freeze("
    assert line.startswith(prefix) and line.endswith(b");")
    result: object = json.loads(line[len(prefix) : -2])
    assert type(result) is dict
    return cast(dict[str, object], result)


def test_canonical_framing_determinism_hashes_and_body_bytes(
    record_property: Callable[[str, object], None],
) -> None:
    profile = _profile()
    body = Path(renderer.__file__).with_suffix(".cjs").read_bytes()
    first = _render(profile)
    second = _render(copy.copy(profile))
    expected_json = json.dumps(
        {name: getattr(profile, name) for name in _FIELDS},
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=False,
    ).encode("ascii")
    expected = (
        b"// GMI Auth0 Action contract v1; runtime=node22; trigger=post-login/v3\n"
        b'"use strict";\nconst GMI_AUTH0_PROFILE = Object.freeze('
        + expected_json
        + b");\n"
        + body
    )
    assert first == second == expected
    assert tuple(_embedded(first)) == tuple(field.name for field in fields(profile))
    assert _embedded(first) == {name: getattr(profile, name) for name in _FIELDS}
    for content in (body, first):
        assert not content.startswith(b"\xef\xbb\xbf")
        assert b"\r" not in content
        assert content.endswith(b"\n") and not content.endswith(b"\n\n")
        assert content.decode("utf-8").encode("utf-8") == content
    assert b"\\ud83c\\udfae" in first and b"\\u2028\\u2029" in first
    assert b":443/claims/" in first
    assert hashlib.sha256(body).digest() != hashlib.sha256(first).digest()
    record_property("template_bytes", len(body))
    record_property("template_sha256", hashlib.sha256(body).hexdigest())
    record_property("rendered_bytes", len(first))
    record_property("rendered_sha256", hashlib.sha256(first).hexdigest())


@pytest.mark.parametrize(
    "body", [b"", b"x", b"x\n\n", b"x\r\n", b"\xef\xbb\xbfx\n", b"\xff\n"]
)
def test_source_framing_failure_has_no_partial_artifact(
    body: bytes, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(Path, "read_bytes", lambda _path: body)
    destination = tmp_path / "gmi-auth0-post-login.cjs"

    def publish() -> None:
        result = _render(_profile())
        destination.write_bytes(result)

    _assert_redacted(publish)
    assert not destination.exists()


@pytest.mark.parametrize("size", [65536, 65537])
def test_complete_artifact_size_boundary(
    size: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_body = Path(renderer.__file__).with_suffix(".cjs").read_bytes()
    overhead = len(_render(_profile())) - len(real_body)
    injected = b"/" * (size - overhead - 1) + b"\n"
    monkeypatch.setattr(Path, "read_bytes", lambda _path: injected)
    if size == 65536:
        assert len(_render(_profile())) == size
    else:
        _assert_redacted(lambda: _render(_profile()))


def test_fixed_sibling_read_independent_of_cwd(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    expected_path = Path(renderer.__file__).with_suffix(".cjs")
    body = expected_path.read_bytes()
    expected = _render(_profile())
    calls: list[Path] = []

    def read(path: Path) -> bytes:
        calls.append(path)
        return body

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "read_bytes", read)
    assert _render(_profile()) == expected
    assert calls == [expected_path]
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("stage", ["read", "serialize", "constructor", "ascii"])
def test_ordinary_errors_are_fixed_and_unlogged(
    stage: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    profile = _profile()

    def fail(*_args: object, **_kwargs: object) -> object:
        raise OSError("SYNTHETIC_PRIVATE_INPUT_AND_PATH")

    if stage == "read":
        monkeypatch.setattr(Path, "read_bytes", fail)
    elif stage == "serialize":
        monkeypatch.setattr(json, "dumps", fail)
    elif stage == "constructor":
        monkeypatch.setattr(Profile, "__post_init__", fail)
    else:
        monkeypatch.setattr(json, "dumps", lambda *a, **kw: "é")
    _assert_redacted(lambda: _render(profile))
    assert capsys.readouterr() == ("", "")
    assert not caplog.records


@pytest.mark.parametrize("error", [KeyboardInterrupt, SystemExit, GeneratorExit])
def test_baseexception_propagates(
    error: type[BaseException], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_path: Path) -> bytes:
        raise error

    monkeypatch.setattr(Path, "read_bytes", fail)
    with pytest.raises(error):
        _render(_profile())


def test_import_is_inert_and_surface_remains_tooling_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = Path(renderer.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imports = [
        node.module if isinstance(node, ast.ImportFrom) else node.names[0].name
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
    ]
    assert imports == [
        "__future__",
        "json",
        "pathlib",
        "game_market_intel.authentication.auth0_profile",
    ]
    assert not any(
        isinstance(node, ast.ImportFrom)
        and any(alias.name.startswith("_") for alias in node.names)
        for node in ast.walk(tree)
    )

    def forbidden(_path: Path) -> bytes:
        pytest.fail("Import must not render or read the body")

    monkeypatch.setattr(Path, "read_bytes", forbidden)
    importlib.reload(renderer)
    assert renderer.__all__ == ("render_auth0_post_login_action",)
    assert {
        name
        for name, value in vars(renderer).items()
        if not name.startswith("_") and inspect.isfunction(value)
    } == set(renderer.__all__)
    assert (
        len(inspect.signature(renderer.render_auth0_post_login_action).parameters) == 1
    )
