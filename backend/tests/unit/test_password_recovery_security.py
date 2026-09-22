"""Synthetic vectors execute the shipped JavaScript and Python verifier."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from game_market_intel.authentication.password_recovery_security import (
    PATH,
    PasswordChangeConfiguration,
    PasswordChangeRejected,
    authenticate_password_change,
    reset_cutoff,
    signing_bytes,
)

NOW = datetime(2026, 9, 21, 12, 0, tzinfo=UTC)
DELIVERY = "11111111-1111-4111-8111-111111111111"
CONFIG = PasswordChangeConfiguration(
    "https://tenant.example.invalid/",
    "https://gmi.example.invalid",
    "tenant",
    "con_synthetic",
    "password_1",
    b"P" * 32,
)
ARTIFACT = (
    Path(__file__).resolve().parents[2] / "tools/auth0_post_change_password_action.cjs"
)
EVENT = {
    "tenant": {"id": "tenant"},
    "connection": {"id": "con_synthetic", "strategy": "auth0"},
    "user": {
        "user_id": "auth0|synthetic",
        "last_password_reset": "2026-09-21T11:59:59.123456789Z",
    },
    "transaction": {"id": "must-not-be-an-event-id"},
}


def node(source: str, value: object) -> Any:
    executable = shutil.which("node")
    assert executable is not None, "Actual JavaScript parity requires Node."
    result = subprocess.run(
        [executable, "-e", source, str(ARTIFACT)],
        input=json.dumps(value),
        encoding="utf-8",
        capture_output=True,
        timeout=5,
        check=True,
    )
    assert result.stderr == ""
    return json.loads(result.stdout)


@pytest.fixture(scope="module")
def delivery() -> dict[str, Any]:
    value = node(
        """
const fs = require('node:fs');
const action = require(process.argv[1]);
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const prepared = action._prepare(input.event, input.config,
  Buffer.from(input.key, 'base64'), input.delivery, input.sent);
process.stdout.write(JSON.stringify({
  body: prepared.body.toString('base64'), headers: prepared.headers
}));
""",
        {
            "event": EVENT,
            "config": {
                "issuer": CONFIG.issuer,
                "targetOrigin": CONFIG.target_origin,
                "tenant": CONFIG.tenant,
                "connectionId": CONFIG.connection_id,
                "keyId": CONFIG.key_id,
            },
            "key": base64.b64encode(CONFIG.key).decode(),
            "delivery": DELIVERY,
            "sent": int(NOW.timestamp()),
        },
    )
    assert type(value) is dict
    return value


def request(delivery: dict[str, Any], **changes: Any) -> dict[str, Any]:
    result = {
        "configuration": CONFIG,
        "method": "POST",
        "scheme": "https",
        "path": PATH,
        "raw_path": PATH.encode(),
        "query": b"",
        "root_path": "",
        "headers": [(b"host", b"gmi.example.invalid")]
        + [
            (name.encode(), value.encode())
            for name, value in delivery["headers"].items()
        ],
        "body": base64.b64decode(delivery["body"]),
        "received_at": NOW,
    }
    result.update(changes)
    return result


def resign(arguments: dict[str, Any], body: bytes) -> dict[str, Any]:
    fields = dict(arguments["headers"])
    fields[b"content-length"] = str(len(body)).encode()
    canonical = signing_bytes(
        origin=CONFIG.target_origin,
        key_id=CONFIG.key_id,
        sent_at=str(int(NOW.timestamp())),
        delivery_id=DELIVERY,
        digest=hashlib.sha256(body).hexdigest(),
    )
    fields[b"x-gmi-signature"] = (
        "v1=" + hmac.new(CONFIG.key, canonical, hashlib.sha256).hexdigest()
    ).encode()
    return {**arguments, "headers": list(fields.items()), "body": body}


def test_actual_artifact_signature_and_exact_projection(
    delivery: dict[str, Any],
) -> None:
    arguments = request(delivery)
    event = authenticate_password_change(**arguments)
    assert event.subject == "auth0|synthetic"
    assert event.reset_text == "2026-09-21T11:59:59.123456789Z"
    assert event.cutoff_second == int(NOW.timestamp())
    assert event.digest == hashlib.sha256(arguments["body"]).digest()
    assert event.sent_at == event.received_at == NOW
    assert "transaction" not in json.loads(arguments["body"])
    assert repr(event) == "VerifiedPasswordChange()"
    assert repr(CONFIG) == "PasswordChangeConfiguration()"


@pytest.mark.parametrize(
    "delta,accepted",
    [
        (-60, True),
        (60, True),
        (-60.000001, False),
        (60.000001, False),
    ],
)
def test_finite_signature_window(
    delivery: dict[str, Any], delta: float, accepted: bool
) -> None:
    arguments = request(delivery, received_at=NOW + timedelta(seconds=delta))
    if accepted:
        authenticate_password_change(**arguments)
    else:
        with pytest.raises(PasswordChangeRejected):
            authenticate_password_change(**arguments)


@pytest.mark.parametrize(
    "field,value",
    [
        ("method", "GET"),
        ("scheme", "http"),
        ("path", PATH + "/"),
        ("raw_path", b"/api/v1/auth/%70assword-change-events"),
        ("query", b"target=evil"),
        ("root_path", "/mounted"),
        ("body", b"x" * 4097),
        ("body", b""),
        ("body", b"{}"),
    ],
)
def test_wrong_target_and_bounded_body(
    delivery: dict[str, Any], field: str, value: object
) -> None:
    with pytest.raises(PasswordChangeRejected):
        authenticate_password_change(**request(delivery, **{field: value}))


@pytest.mark.parametrize(
    "name,value",
    [
        (b"host", b"evil.example.invalid"),
        (b"x-gmi-key-id", b"other"),
        (b"x-gmi-signature", b"v1=" + b"0" * 64),
        (b"x-gmi-sent-at", b"01"),
        (b"x-gmi-delivery-id", b"correlation-id"),
        (b"content-type", b"application/json; charset=utf-8"),
        (b"content-length", b"999"),
        (b"content-encoding", b"gzip"),
        (b"transfer-encoding", b"chunked"),
        (b"authorization", b"Bearer synthetic"),
        (b"cookie", b"session=synthetic"),
        (b"x-http-method-override", b"POST"),
    ],
)
def test_header_authentication_and_framing(
    delivery: dict[str, Any],
    name: bytes,
    value: bytes,
) -> None:
    arguments = request(delivery)
    headers = dict(arguments["headers"])
    headers[name] = value
    with pytest.raises(PasswordChangeRejected):
        authenticate_password_change(**{**arguments, "headers": list(headers.items())})


def test_duplicate_headers_are_rejected(delivery: dict[str, Any]) -> None:
    arguments = request(delivery)
    arguments["headers"].append(
        (b"x-gmi-signature", delivery["headers"]["x-gmi-signature"].encode())
    )
    with pytest.raises(PasswordChangeRejected):
        authenticate_password_change(**arguments)


@pytest.mark.parametrize(
    "body",
    [
        b'{"v":1,"v":1}',
        b"[]",
        b"null",
        b'{"v":NaN}',
        b'{"v":1,"unknown":true}',
        b"\xef\xbb\xbf{}",
    ],
)
def test_signed_malformed_json_is_rejected(
    delivery: dict[str, Any], body: bytes
) -> None:
    with pytest.raises(PasswordChangeRejected):
        authenticate_password_change(**resign(request(delivery), body))


@pytest.mark.parametrize(
    "field,value",
    [
        ("v", True),
        ("v", 1.0),
        ("issuer", "https://other.example.invalid/"),
        ("tenant", "other"),
        ("connection_id", "development"),
        ("connection_strategy", "google-oauth2"),
        ("subject", None),
        ("subject", "x" * 256),
        ("last_password_reset", 0),
    ],
)
def test_signed_wrong_projection_is_rejected(
    delivery: dict[str, Any],
    field: str,
    value: object,
) -> None:
    arguments = request(delivery)
    data = json.loads(arguments["body"])
    data[field] = value
    with pytest.raises(PasswordChangeRejected):
        authenticate_password_change(**resign(arguments, json.dumps(data).encode()))


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, None),
        ("bad", None),
        ("2026-02-30T12:00:00Z", None),
        ("2026-09-21T12:01:01Z", None),
        ("2026-09-21T11:59:59.000000000Z", int(NOW.timestamp()) - 1),
        ("2026-09-21T11:59:59.000000001Z", int(NOW.timestamp())),
        ("2026-09-21T12:00:00Z", int(NOW.timestamp())),
    ],
)
def test_reset_precision_and_no_invented_occurrence(
    value: str | None, expected: int | None
) -> None:
    assert reset_cutoff(value, NOW) == expected


def test_actual_producer_ends_resources_without_retry_or_redirect() -> None:
    results = node(
        """
const {EventEmitter} = require('node:events');
const action = require(process.argv[1]);
async function scenario(status) {
  let count = 0, closed = false, destroyed = 0;
  function request(url, options, callback) {
    count++;
    if (url !== 'https://gmi.example.invalid/api/v1/auth/password-change-events' ||
        options.method !== 'POST' || options.agent !== false) {
      throw Error('bad contract');
    }
    const req = new EventEmitter();
    req.destroy = () => {
      if (!closed) {
        closed = true; destroyed++; setImmediate(() => req.emit('close'));
      }
    };
    req.end = () => {
      if (status !== null) setImmediate(() => {
        const res = new EventEmitter(); res.statusCode = status;
        res.destroy = () => {};
        callback(res);
      });
    };
    return req;
  }
  const accepted = await action._send({headers:{},body:Buffer.from('{}')},
    'https://gmi.example.invalid', request, 10);
  return {accepted, count, closed, destroyed};
}
(async () => process.stdout.write(JSON.stringify(
  [await scenario(200), await scenario(302), await scenario(null)]
)))();
""",
        None,
    )
    assert results == [
        {"accepted": True, "count": 1, "closed": True, "destroyed": 1},
        {"accepted": False, "count": 1, "closed": True, "destroyed": 1},
        {"accepted": False, "count": 1, "closed": True, "destroyed": 1},
    ]
