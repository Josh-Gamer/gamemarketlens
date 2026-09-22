"""Real task-PG/socket closure; only fixture loopback transports are used."""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.authentication.password_recovery_security import (
    PasswordChangeConfiguration,
    VerifiedPasswordChange,
)
from game_market_intel.storage.postgresql.password_recovery_gateway import (
    PasswordRecoveryGateway,
    PasswordRecoveryUnavailable,
)
from tools.password_change_receipt import inspect_receipt


def verify(
    admin: Engine,
    receiver: Engine,
    configuration: PasswordChangeConfiguration,
    passed: Callable[[str], None],
) -> None:
    assert receiver.url.host == admin.url.host == "127.0.0.1"
    assert receiver.url.port == admin.url.port
    receiver.dispose()
    # The dedicated fixture cluster has no TLS. Production URL admission retains
    # its own finite TLS requirements; this override belongs only to task PG.
    fixture_url = receiver.url.set(query={"sslmode": "disable", "connect_timeout": "2"})
    gateway = PasswordRecoveryGateway(
        SecretStr(fixture_url.render_as_string(hide_password=False)),
        configuration,
    )
    event = VerifiedPasswordChange(
        uuid4(),
        hashlib.sha256(b"synthetic resource boundary").digest(),
        configuration.issuer,
        "synthetic-existing-subject-1",
        None,
        None,
        datetime.now(UTC),
        datetime.now(UTC),
    )
    with admin.connect() as observer:
        owner = observer.scalar(
            text(
                "SELECT user_id FROM gmi.external_identities WHERE subject="
                "'synthetic-existing-subject-1'"
            )
        )
        assert owner is not None

    async def run() -> None:
        with admin.connect() as blocker:
            blocker.execute(
                text("SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE"),
                {"owner": owner},
            )
            start = time.monotonic()
            try:
                await gateway.apply(event, asyncio.get_running_loop().time() + 8)
            except PasswordRecoveryUnavailable:
                pass
            else:
                raise AssertionError("Real lock timeout must reject.")
            elapsed = time.monotonic() - start
            assert 1.5 <= elapsed < 8
            assert not gateway._connections
            blocker.rollback()
        with admin.connect() as observer:
            assert (
                observer.scalar(
                    text("SELECT count(*) FROM pg_stat_activity WHERE usename=:name"),
                    {"name": receiver.url.username},
                )
                == 0
            )
            assert (
                observer.scalar(
                    text(
                        "SELECT count(*) FROM gmi.password_change_receipts "
                        "WHERE delivery_id=:delivery"
                    ),
                    {"delivery": event.delivery_id},
                )
                == 0
            )
        assert (
            await gateway.apply(
                event,
                asyncio.get_running_loop().time() + 8,
            )
            == "unorderable"
        )
        await gateway.aclose()
        assert not gateway._connections

    # psycopg async explicitly requires SelectorEventLoop on Windows.
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(run())
    passed("receiver_real_lock_timeout_closes_socket_without_receipt_then_recovers")

    def connect() -> psycopg.Connection:
        return psycopg.connect(
            host=receiver.url.host,
            port=receiver.url.port,
            user=receiver.url.username,
            password=receiver.url.password,
            dbname=receiver.url.database,
            sslmode="disable",
            connect_timeout=2,
            autocommit=True,
        )

    inspected = inspect_receipt(connect, event.delivery_id, event.digest)
    assert inspected.found and inspected.outcome == "unorderable"
    assert not inspect_receipt(connect, uuid4(), event.digest).found
    assert not inspect_receipt(connect, event.delivery_id, b"X" * 32).found
    passed("narrow_readonly_receipt_tool_exact_delivery_and_digest_no_resend")

    node = shutil.which("node")
    assert node is not None
    artifact = (
        Path(__file__).resolve().parents[1] / "auth0_post_change_password_action.cjs"
    )
    script = """
const http = require('node:http');
const assert = require('node:assert/strict');
const action = require(process.argv[1]);
(async () => {
  for (const mode of ['success', 'redirect', 'timeout']) {
    let count = 0;
    const sockets = new Set();
    const server = http.createServer((req, res) => {
      count++;
      req.resume();
      if (mode === 'timeout') return;
      res.writeHead(mode === 'success' ? 200 : 302, {
        'location': 'https://must-not-be-followed.example.invalid/'
      });
      res.end('synthetic-body-not-read');
    });
    server.on('connection', socket => {
      sockets.add(socket);
      socket.on('close', () => sockets.delete(socket));
    });
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    const port = server.address().port;
    const origin = 'http://127.0.0.1:' + port;
    const began = Date.now();
    const result = await action._send(
      {body: Buffer.from('{}'), headers: {'content-length': '2'}},
      origin, http.request, 150
    );
    assert.equal(result, mode === 'success');
    assert.equal(count, 1);
    assert(Date.now() - began < 2000);
    // Completion of close waits for all actual fixture sockets, not a mock event.
    await new Promise(resolve => server.close(resolve));
    assert.equal(sockets.size, 0);
  }
  process.stdout.write(JSON.stringify({modes: 3, requests: 3, openSockets: 0}));
})().catch(() => { process.exitCode = 1; });
"""
    result = subprocess.run(
        [node, "-e", script, str(artifact)],
        capture_output=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    assert result.stderr == ""
    assert json.loads(result.stdout) == {"modes": 3, "requests": 3, "openSockets": 0}
    passed("actual_javascript_one_request_timeout_and_redirect_socket_termination")
