"""One SC171-method failure through the pinned SDK and a sealed handoff."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch
from uuid import uuid4, uuid5

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.research_reports.quality_pair import experiment_panel_blocks
from game_market_intel.services import experiment_panel_error
from game_market_intel.services.experiment_panel_audit import FailureAudit, SealedId
from game_market_intel.services.experiment_panel_wire import (
    BlindResponses,
    ResponseStatus,
)

if TYPE_CHECKING:
    import test_experiment_panel_citation_equivalence as samples
    from test_experiment_panel_bytes import _bind
    from test_experiment_panel_http import _sdk
else:
    from tests.unit import test_experiment_panel_citation_equivalence as samples
    from tests.unit.test_experiment_panel_bytes import _bind
    from tests.unit.test_experiment_panel_http import _sdk


game = samples.game


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(65537, 3072)


def _encode(key: rsa.RSAPrivateKey) -> str:
    return (
        key.public_key()
        .public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        .hex()
    )


@pytest.mark.parametrize("offset", [0, 2], ids=["initial", "arbitration"])
@pytest.mark.parametrize(
    ("status", "fault"),
    [
        (200, ""),
        (400, ""),
        (429, "duplicate"),
        (500, ""),
        (500, "missing"),
        (500, "oversize"),
        (500, "incomplete"),
        (500, "disconnect"),
        (500, "timeout"),
        (500, "timeout_close"),
        (500, "classify"),
        (500, "seal"),
        (500, "store"),
        (502, "unsafe"),
        (503, "close"),
    ],
)
def test_one_failure(
    game: samples._Game,
    key: rsa.RSAPrivateKey,
    offset: int,
    status: int,
    fault: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    task, contact = uuid4(), uuid4()
    op = uuid5(task, f"blind-v1/{4 + offset}")
    packet = samples._packet(game, "zh-CN", "first_visible", offset, empty=False)
    body = _bind(experiment_panel_blocks.payload(packet.body))
    body["metadata"]["gml_operation_id"] = str(op)
    now = datetime.now(UTC)
    payload = (
        b'{"error":{"type":"server_error","code":"server_error","message":"canary"}}'
    )
    ref = "req_canary"
    sent = reads = closes = 0
    rows: list[SealedId] = []
    events: list[str] = []

    def store(sealed: SealedId) -> None:
        rows.append(sealed)
        if fault == "store":
            raise ConnectionError("canary")

    audit = FailureAudit(
        task, _encode(key), now + timedelta(hours=1), lambda: now, store, lambda: None
    )

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            nonlocal reads
            reads += 1
            if fault == "disconnect":
                raise httpx.ReadError("canary")
            if fault.startswith("timeout"):
                await asyncio.sleep(3)
            yield b"{}" if status == 200 else payload

        async def aclose(self) -> None:
            nonlocal closes
            closes += 1
            if fault == "timeout_close":
                raise TimeoutError("canary")
            if fault == "close":
                raise httpx.ReadError("canary")

    async def handle(request: httpx.Request) -> httpx.Response:
        nonlocal sent
        sent += 1
        assert request.method == "POST"
        length = 4097 if fault == "oversize" else len(payload) + (fault == "incomplete")
        headers = [
            ("Content-Type", "application/json"),
            ("Content-Length", str(length)),
        ]
        headers.extend(
            [("x-request-id", ref)] * {"missing": 0, "duplicate": 2}.get(fault, 1)
        )
        return httpx.Response(status, headers=headers, stream=Stream())

    http = httpx.AsyncClient(transport=httpx.MockTransport(handle), trust_env=False)
    real = experiment_panel_error.classify_error
    with (
        asyncio.Runner() as runner,
        patch.object(experiment_panel_error, "classify_error", wraps=real) as classify,
        patch.object(
            FailureAudit, "seal", autospec=True, side_effect=FailureAudit.seal
        ) as seal,
    ):
        if fault == "classify":
            classify.side_effect = RuntimeError("canary")
        if fault == "unsafe":
            classify.return_value = ("parsed", "canary", "canary")
        if fault == "seal":
            seal.side_effect = RuntimeError("canary")
        try:
            wire = BlindResponses(_sdk(http), http, runner, receipt=events.append)
            wire.audit_failures(audit)
            wire.arm(
                Mock(),
                until=time.monotonic() + 150,
                task=task,
                contact=contact,
                slot=27 + offset,
            )
            if status == 200:
                assert wire.create(op, body, 120) == {}
                assert not rows and not classify.called and not seal.called
            else:
                with pytest.raises(ResponseStatus):
                    seconds = 0.5 if fault.startswith("timeout") else 120
                    wire.create(op, body, seconds)
                assert classify.await_count == 1
                assert len(rows) == int(fault not in {"duplicate", "missing", "seal"})
                assert seal.call_count == int(fault not in {"duplicate", "missing"})
                assert "first_reason=provider_status" in events[0]
                assert "first_stage=headers" in events[0]
                cleanup = {"close": "close_error", "timeout_close": "close_timeout"}
                expected_close = cleanup.get(fault, "-")
                assert f"cleanup={expected_close} " in events[0]
                assert "decoded_bytes=0" in events[0]
                if fault in ("classify", "unsafe"):
                    assert "error_state=unavailable" in events[0]
                elif fault.startswith("timeout"):
                    assert "error_state=interrupted" in events[0]
                elif fault not in ("oversize", "disconnect", "incomplete"):
                    assert (
                        "error_type=server_error error_code=server_error" in events[0]
                    )
            with pytest.raises(PermissionError):
                wire.create(op, body, 120)
        finally:
            runner.run(http.aclose())
    assert sent == closes == len(events) == 1
    assert reads == int(fault not in ("oversize", "classify", "unsafe"))
    if rows:
        (item,) = rows
        link = item.binding
        assert (link.ticket, link.operation, link.contact) == (task, op, contact)
        assert len(item.ciphertext) == 384 and b"canary" not in item.ciphertext
        assert key.decrypt(item.ciphertext, link.scheme()) == ref.encode()
        for wrong in (
            replace(link, contact=uuid4()),
            replace(link, operation=uuid4()),
            replace(link, ticket=uuid4()),
            replace(link, attempt="0" * 32),
        ):
            with pytest.raises(ValueError):
                key.decrypt(item.ciphertext, wrong.scheme())
    assert "canary" not in caplog.text + str(events) + repr(rows) + repr(audit)
    assert str(task) not in str(events)
    assert str(op) not in str(events)
