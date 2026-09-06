"""Actual rendered Action execution and captured-output parity with existing C1."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from typing import BinaryIO, cast

import pytest

from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration as Profile,
)
from game_market_intel.authentication.auth0_profile import (
    build_auth0_provider_claim_policy,
)
from game_market_intel.authentication.oidc_json import (
    _deep_freeze_oidc_json,
    _parse_oidc_json_object,
)
from tools.auth0_post_login_action import render_auth0_post_login_action

_BACKEND = Path(__file__).resolve().parents[2]
_DRIVER = _BACKEND / "tests/unit/auth0_post_login_action.test.cjs"
_LIMIT = 262_144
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


def _event(profile: Profile) -> dict[str, object]:
    return {
        "client": {"client_id": profile.client_identity},
        "connection": {
            "id": profile.connection_id,
            "name": profile.connection_name,
            "strategy": "auth0",
        },
        "user": {"email_verified": True},
        "authentication": {"methods": [{"name": "pwd"}]},
    }


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=True, allow_nan=False).encode(
        "utf-8", "strict"
    )


def _node_environment(temp: Path) -> dict[str, str]:
    # No ambient provider values, PATH, NODE_OPTIONS or NODE_PATH enter Node.
    result = {
        key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ
    }
    result.update({"TEMP": str(temp), "TMP": str(temp)})
    return result


def _run_node(
    node: Path, arguments: list[str], *, temp: Path, payload: bytes = b""
) -> tuple[int, bytes, bytes]:
    assert node.is_absolute() and node.is_file()
    assert len(payload) <= _LIMIT
    overflow = threading.Event()
    io_failed = threading.Event()
    buffers = [bytearray(), bytearray()]
    started = time.monotonic()
    with subprocess.Popen(
        [str(node), *arguments],
        cwd=_BACKEND,
        shell=False,
        env=_node_environment(temp),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as child:
        assert child.stdin is not None and child.stdout is not None
        assert child.stderr is not None

        def drain(pipe: BinaryIO, target: bytearray) -> None:
            try:
                while True:
                    chunk = pipe.read(4096)
                    if not chunk:
                        return
                    if len(target) + len(chunk) > _LIMIT:
                        overflow.set()
                        return
                    target.extend(chunk)
            except OSError:
                io_failed.set()

        def supply() -> None:
            assert child.stdin is not None
            try:
                child.stdin.write(payload)
                child.stdin.flush()
            except BrokenPipeError:
                pass
            except OSError:
                io_failed.set()
            finally:
                child.stdin.close()

        workers = [
            threading.Thread(target=drain, args=(child.stdout, buffers[0])),
            threading.Thread(target=drain, args=(child.stderr, buffers[1])),
            threading.Thread(target=supply),
        ]
        for worker in workers:
            worker.start()
        expired = False
        try:
            while child.poll() is None:
                expired = time.monotonic() - started >= 10
                if overflow.is_set() or io_failed.is_set() or expired:
                    child.kill()
                    break
                overflow.wait(0.01)
            child.wait(timeout=2)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=2)
            for worker in workers:
                worker.join(timeout=2)
            assert child.poll() is not None
            assert not any(worker.is_alive() for worker in workers)
        assert not expired, "Node child exceeded the ten-second deadline"
        assert not overflow.is_set(), "Node child exceeded the bounded output protocol"
        assert not io_failed.is_set(), "Node child pipe failure"
        return child.returncode, bytes(buffers[0]), bytes(buffers[1])


@pytest.fixture(scope="module")
def node(tmp_path_factory: pytest.TempPathFactory) -> Path:
    executable = shutil.which("node")
    assert executable is not None, (
        "Node 22.x >=22.12.0 is required; missing is a failure"
    )
    selected = Path(executable).resolve()
    temp = tmp_path_factory.mktemp("node-version")
    code, output, error = _run_node(selected, ["--version"], temp=temp)
    assert code == 0 and error == b""
    match = re.fullmatch(rb"v22\.(\d+)\.(\d+)\r?\n", output)
    assert match is not None and int(match.group(1)) >= 12, "Incompatible Node"
    return selected


@pytest.fixture(scope="module")
def artifact(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("canonical-action")
    assert not root.resolve().is_relative_to(_BACKEND.parent)
    target = root / "gmi-auth0-post-login.cjs"
    rendered = render_auth0_post_login_action(profile=_profile())
    target.write_bytes(rendered)
    assert target.read_bytes() == rendered
    return target


def _capture(node: Path, artifact: Path, event: object) -> dict[str, object]:
    before = artifact.read_bytes()
    code, output, error = _run_node(
        node,
        [str(_DRIVER), "--capture", str(artifact)],
        temp=artifact.parent,
        payload=_json_bytes(event),
    )
    assert code == 0 and error == b""
    assert len(output) <= _LIMIT and output.endswith(b"\n")
    assert not output.startswith(b"\xef\xbb\xbf") and b"\r" not in output
    result: object = json.loads(output.decode("utf-8", "strict"))
    assert type(result) is dict
    assert tuple(result) == ("outcome", "claims", "denials")
    assert result["outcome"] in {
        "success",
        "denied",
        "api_unavailable",
        "api_failed",
        "execution_failed",
    }
    assert type(result["claims"]) is list and type(result["denials"]) is list
    assert artifact.read_bytes() == before
    assert (
        hashlib.sha256(artifact.read_bytes()).digest()
        == hashlib.sha256(before).digest()
    )
    return cast(dict[str, object], result)


def _actual_child(result: dict[str, object], profile: Profile) -> dict[str, object]:
    assert result["outcome"] == "success" and result["denials"] == []
    pairs = cast(list[list[object]], result["claims"])
    assert len(pairs) == 1 and len(pairs[0]) == 2
    name, child = pairs[0]
    assert name == profile.attestation_claim_name
    assert type(child) is dict
    assert tuple(child) == (
        "v",
        "connection_id",
        "connection_strategy",
        "password_method_present",
    )
    assert child == {
        "v": 1,
        "connection_id": profile.connection_id,
        "connection_strategy": "auth0",
        "password_method_present": True,
    }
    return cast(dict[str, object], child)


def _claims(child: object, profile: Profile) -> dict[str, object]:
    return {
        "iss": "https://synthetic-issuer.example",
        "sub": "synthetic-subject",
        "aud": profile.client_identity,
        "azp": profile.client_identity,
        "iat": 1_788_652_800,
        "exp": 1_788_653_100,
        "nonce": "synthetic-nonce",
        "email": "synthetic-user@example.com",
        "email_verified": True,
        profile.attestation_claim_name: child,
        "unrelated": {"items": [True, None]},
    }


def _frozen(claims: dict[str, object]) -> Mapping[str, object]:
    parsed = _parse_oidc_json_object(_json_bytes(claims))
    frozen = _deep_freeze_oidc_json(parsed)
    assert type(frozen) is MappingProxyType
    return cast(Mapping[str, object], frozen)


def test_actual_artifact_syntax_and_node_behavior(
    node: Path,
    artifact: Path,
    record_property: Callable[[str, object], None],
) -> None:
    before = artifact.read_bytes()
    code, version, error = _run_node(node, ["--version"], temp=artifact.parent)
    assert code == 0 and error == b""
    record_property("node_version", version.decode("ascii").strip())
    record_property("rendered_bytes", len(before))
    record_property("rendered_sha256", hashlib.sha256(before).hexdigest())
    for arguments in (
        ["--check", str(artifact)],
        [str(_DRIVER), "--artifact", str(artifact)],
    ):
        code, output, error = _run_node(node, arguments, temp=artifact.parent)
        assert code == 0, "Actual Action syntax/behavior child failed"
        assert error == b""
        if "--artifact" in arguments:
            counts = {
                label: int(value)
                for label, value in re.findall(
                    rb"(?m)^# (tests|pass|fail|cancelled|skipped|todo) (\d+)\r?$",
                    output,
                )
            }
            assert counts[b"tests"] == counts[b"pass"] > 0
            assert all(
                counts[label] == 0
                for label in (b"fail", b"cancelled", b"skipped", b"todo")
            )
            record_property("node_behavior_tests", counts[b"tests"])
    assert artifact.read_bytes() == before


def test_actual_output_is_accepted_by_existing_c1(node: Path, artifact: Path) -> None:
    profile = _profile()
    event = _event(profile)
    before = copy.deepcopy(event)
    child = _actual_child(_capture(node, artifact, event), profile)
    assert event == before
    assert (
        build_auth0_provider_claim_policy(profile).validate(
            _frozen(_claims(child, profile))
        )
        is True
    )


@pytest.mark.parametrize(
    "name,value",
    [
        ("client_identity", 'different "\U0001f600" \\ \u2028client'),
        ("connection_id", 'different!"\\connection'),
        ("connection_name", "Different-Database"),
        (
            "attestation_claim_name",
            "https://different-claims.example:443/claims/auth0-session-attestation",
        ),
    ],
)
def test_exact_supplied_profile_reaches_real_action(
    name: str,
    value: str,
    node: Path,
    tmp_path: Path,
) -> None:
    profile = replace(_profile(), **{name: value})
    artifact = tmp_path / "gmi-auth0-post-login.cjs"
    artifact.write_bytes(render_auth0_post_login_action(profile=profile))
    child = _actual_child(_capture(node, artifact, _event(profile)), profile)
    assert (
        build_auth0_provider_claim_policy(profile).validate(
            _frozen(_claims(child, profile))
        )
        is True
    )
    if name in ("client_identity", "connection_id", "connection_name"):
        rejected = _capture(node, artifact, _event(_profile()))
        assert rejected == {
            "outcome": "denied",
            "claims": [],
            "denials": ["GMI authentication unavailable."],
        }
    else:
        assert (
            build_auth0_provider_claim_policy(_profile()).validate(
                _frozen(_claims(child, profile))
            )
            is False
        )


@pytest.mark.parametrize(
    "parent,key,value",
    [
        ("client", "client_id", "wrong"),
        ("connection", "id", "wrong"),
        ("connection", "name", "wrong"),
        ("connection", "strategy", "google-oauth2"),
        ("user", "email_verified", False),
        ("user", "email_verified", "true"),
        ("authentication", "methods", [{"name": "mfa"}]),
        ("authentication", "methods", [{"name": "pwd"}, None]),
    ],
)
def test_rejected_real_events_produce_no_c1(
    parent: str,
    key: str,
    value: object,
    node: Path,
    artifact: Path,
) -> None:
    event = _event(_profile())
    cast(dict[str, object], event[parent])[key] = value
    result = _capture(node, artifact, event)
    assert result == {
        "outcome": "denied",
        "claims": [],
        "denials": ["GMI authentication unavailable."],
    }
    assert (
        build_auth0_provider_claim_policy(_profile()).validate(
            _frozen(_claims(None, _profile()))
        )
        is False
    )


@pytest.mark.parametrize(
    "name,value",
    [
        ("v", True),
        ("v", 1.0),
        ("v", "1"),
        ("v", 0),
        ("v", 2),
        ("connection_id", "wrong"),
        ("connection_id", True),
        ("connection_strategy", "oidc"),
        ("connection_strategy", 1),
        ("password_method_present", False),
        ("password_method_present", 1),
        ("password_method_present", "true"),
        ("extra", None),
    ],
)
def test_captured_c1_child_mutations_reject(
    name: str,
    value: object,
    node: Path,
    artifact: Path,
) -> None:
    profile = _profile()
    child = _actual_child(_capture(node, artifact, _event(profile)), profile)
    child[name] = value
    assert (
        build_auth0_provider_claim_policy(profile).validate(
            _frozen(_claims(child, profile))
        )
        is False
    )


@pytest.mark.parametrize(
    "name", ["v", "connection_id", "connection_strategy", "password_method_present"]
)
def test_captured_c1_missing_child_key_rejects(
    name: str, node: Path, artifact: Path
) -> None:
    profile = _profile()
    child = _actual_child(_capture(node, artifact, _event(profile)), profile)
    del child[name]
    assert (
        build_auth0_provider_claim_policy(profile).validate(
            _frozen(_claims(child, profile))
        )
        is False
    )


@pytest.mark.parametrize(
    "mode",
    ["missing-namespace", "wrong-namespace", "wrong-profile-id", "mutable-child"],
)
def test_captured_policy_ownership_and_freeze_boundary(
    mode: str, node: Path, artifact: Path
) -> None:
    profile = _profile()
    child = _actual_child(_capture(node, artifact, _event(profile)), profile)
    claims = _claims(child, profile)
    if mode == "mutable-child":
        with pytest.raises(ValueError):
            build_auth0_provider_claim_policy(profile).validate(
                MappingProxyType(claims)
            )
        return
    if mode in ("missing-namespace", "wrong-namespace"):
        del claims[profile.attestation_claim_name]
        if mode == "wrong-namespace":
            claims["https://wrong.example/claims/auth0-session-attestation"] = child
    else:
        profile = replace(profile, connection_id="different-profile-id")
    assert build_auth0_provider_claim_policy(profile).validate(_frozen(claims)) is False


@pytest.mark.parametrize("payload", [b"", b"{", b"\xff", b"{}\n{}", b"\xef\xbb\xbf{}"])
def test_invalid_capture_protocol_exits_nonzero(
    payload: bytes,
    node: Path,
    artifact: Path,
) -> None:
    code, output, error = _run_node(
        node,
        [str(_DRIVER), "--capture", str(artifact)],
        temp=artifact.parent,
        payload=payload,
    )
    assert code != 0 and output == b""
    assert error == b"Auth0 Action test driver failed.\n"


def test_node_environment_excludes_startup_and_provider_authority(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    for name in ("NODE_OPTIONS", "NODE_PATH", "OPENAI_API_KEY", "GMI_PROVIDER"):
        monkeypatch.setenv(name, "synthetic-forbidden")
    environment = _node_environment(tmp_path)
    assert set(environment) <= {"SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
    assert environment["TEMP"] == environment["TMP"] == str(tmp_path)
