"""Execute the rendered Action entry point with synthetic event and HTTPS seams."""

from __future__ import annotations

import base64
import copy
import json
from typing import TYPE_CHECKING, Any

import pytest

from tools.auth0_post_change_password_action import render_password_change_action

if TYPE_CHECKING:
    from test_password_recovery_security import CONFIG, EVENT, node
else:
    from tests.unit.test_password_recovery_security import CONFIG, EVENT, node

RUN = """
const fs = require('node:fs'), vm = require('node:vm');
const { EventEmitter } = require('node:events');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const logs = [], requests = [];
const fakeHttps = { request(url, options, callback) {
  const req = new EventEmitter();
  let closed = false;
  req.destroy = () => {
    if (!closed) { closed = true; setImmediate(() => req.emit('close')); }
  };
  req.end = (body) => {
    requests.push({url, method: options.method, body: body.toString('base64')});
    const res = new EventEmitter();
    res.statusCode = 200;
    res.destroy = () => {};
    setImmediate(() => callback(res));
  };
  return req;
}};
const sandbox = {
  exports: {}, Buffer, URL, setTimeout, clearTimeout,
  console: Object.fromEntries(['log','error','warn','info','debug'].map(
    (name) => [name, (...args) => logs.push(args)]
  )),
  require: (name) => name === 'node:https' ? fakeHttps : require(name)
};
vm.runInNewContext(input.source, sandbox);
sandbox.exports.onExecutePostChangePassword(input.event).then(() =>
  process.stdout.write(JSON.stringify({requests, logs}))
);
"""


@pytest.mark.parametrize(
    "variant",
    [
        "complete",
        "reset_missing",
        "reset_null",
        "subject_missing",
        "user_missing",
        "tenant_missing",
        "connection_missing",
        "wrong_strategy",
        "secret_missing",
    ],
)
def test_actual_entrypoint_missing_fields_and_no_secret_logging(variant: str) -> None:
    source = render_password_change_action(CONFIG)
    key = base64.urlsafe_b64encode(CONFIG.key).rstrip(b"=").decode()
    assert key.encode() not in source and CONFIG.key not in source
    assert b"__GMI_" not in source
    event: dict[str, Any] = copy.deepcopy(EVENT)
    event["secrets"] = {"GMI_PASSWORD_CHANGE_HMAC_KEY": key}
    if variant == "reset_missing":
        del event["user"]["last_password_reset"]
    elif variant == "reset_null":
        event["user"]["last_password_reset"] = None
    elif variant == "subject_missing":
        del event["user"]["user_id"]
    elif variant in ("user_missing", "tenant_missing", "connection_missing"):
        del event[variant.removesuffix("_missing")]
    elif variant == "wrong_strategy":
        event["connection"]["strategy"] = "development"
    elif variant == "secret_missing":
        del event["secrets"]
    result = node(RUN, {"source": source.decode(), "event": event})
    assert result["logs"] == []
    accepted = variant in ("complete", "reset_missing", "reset_null")
    assert len(result["requests"]) == int(accepted)
    if accepted:
        request = result["requests"][0]
        assert (
            request["url"]
            == CONFIG.target_origin + "/api/v1/auth/password-change-events"
        )
        assert request["method"] == "POST"
        body = json.loads(base64.b64decode(request["body"]))
        assert body["subject"] == EVENT["user"]["user_id"]
        assert body["last_password_reset"] == (
            EVENT["user"]["last_password_reset"] if variant == "complete" else None
        )
        assert set(body) == {
            "v",
            "issuer",
            "tenant",
            "connection_id",
            "connection_strategy",
            "subject",
            "last_password_reset",
        }
