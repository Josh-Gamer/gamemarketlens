"""Worker handoff via the pinned SDK resource and a synthetic transaction."""

from __future__ import annotations

import asyncio
import gzip
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4, uuid5

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.quality_pair import experiment_panel_blocks
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.services.experiment_bridge import Transaction
from game_market_intel.services.experiment_panel_audit import Binding
from game_market_intel.services.experiment_panel_channel import audited_client
from game_market_intel.services.experiment_panel_queue import Pickup
from game_market_intel.services.experiment_panel_runtime import PanelGrant
from game_market_intel.services.experiment_panel_wire import (
    BlindResponses,
    ResponseStatus,
)

if TYPE_CHECKING:
    import test_experiment_panel_audit as audit
    import test_experiment_panel_citation_equivalence as samples
    from test_experiment_panel_bytes import _bind
    from test_experiment_panel_http import _sdk
    from test_experiment_panel_queue import _Panel
    from test_experiment_panel_runtime import _grant, _registration, _with_receipt
else:
    from tests.unit import test_experiment_panel_audit as audit
    from tests.unit import test_experiment_panel_citation_equivalence as samples
    from tests.unit.test_experiment_panel_bytes import _bind
    from tests.unit.test_experiment_panel_http import _sdk
    from tests.unit.test_experiment_panel_queue import _Panel
    from tests.unit.test_experiment_panel_runtime import (
        _grant,
        _registration,
        _with_receipt,
    )

game = samples.game
key = audit.key


def _ready(key: rsa.RSAPrivateKey) -> tuple[_Panel, PanelGrant, Pickup]:
    job = _Panel(linked=CHOICE)
    proposal = _grant(job).model_copy(
        update=dict(
            version="independent-panel-v6e",
            execution="3" * 64,
            receipt=None,
            audit_public=audit._encode(key),
        )
    )
    grant = PanelGrant.model_validate_json(_with_receipt(proposal).model_dump_json())
    queue = grant.queue(_registration(job), job.release)
    item = queue.wake(job.engine, job.packet, job.release, job.clock)
    assert item and not item.verification_required
    return job, grant, item


def test_channel_identity_and_scope_before_transport(key: rsa.RSAPrivateKey) -> None:
    job, grant, item = _ready(key)
    client = Mock(return_value=nullcontext(Mock()))
    for change in (
        dict(version="independent-panel-v6d"),
        dict(receipt=None),
        dict(preview=True),
        dict(audit_public=None),
        dict(audit_public=audit._encode(rsa.generate_private_key(65537, 3072))),
        dict(ticket=uuid4()),
        dict(study=uuid4()),
        dict(owner=uuid4()),
        dict(seal="0" * 64),
        dict(release="0" * 40),
    ):
        with pytest.raises(PermissionError):
            audited_client(
                client,
                job.bridge,
                grant.model_copy(update=change),
                item,
                stopped=lambda: False,
            )
    start = item.start
    for other in (
        replace(start, registration="0" * 64),
        replace(start, release="0" * 40),
        replace(start, ticket=uuid4()),
        replace(start, proof=replace(start.proof, owner=uuid4())),
    ):
        with pytest.raises(PermissionError):
            audited_client(
                client,
                job.bridge,
                grant,
                replace(item, start=other),
                stopped=lambda: False,
            )

    bound = audited_client(client, job.bridge, grant, item, stopped=lambda: False)
    live = replace(start.proof, idle_deadline=start.until)
    for invalid in (
        None,
        replace(live, owner=uuid4()),
        replace(live, session=uuid4()),
        replace(live, credential_digest=b"x" * 32),
        replace(live, idle_deadline=start.until - timedelta(microseconds=1)),
    ):
        with authorization_scope(invalid), pytest.raises(PermissionError), bound():
            pytest.fail("Foreign session entered the transport.")
    job.now = start.until
    with authorization_scope(live), pytest.raises(PermissionError), bound():
        pytest.fail("Expired session entered the transport.")
    client.assert_not_called()
    job.now = start.accepted
    with authorization_scope(live), pytest.raises(PermissionError), bound():
        pytest.fail("A generic client was accepted.")
    client.assert_called_once()
    assert not job.sessions and not job.committed.called


@pytest.fixture(scope="module", params=[0, 2], ids=["initial", "arbitration"])
def request_case(
    game: samples._Game, request: pytest.FixtureRequest
) -> tuple[int, Row]:
    offset = int(request.param)
    packet = samples._packet(game, "zh-CN", "first_visible", offset, empty=False)
    return offset, _bind(experiment_panel_blocks.payload(packet.body))


@pytest.mark.parametrize(
    ("fault", "state"),
    [
        ("success", "-"),
        ("valid", "parsed"),
        ("missing", "length_missing"),
        ("chunked", "length_invalid"),
        ("compressed", "encoding"),
        ("truncated", "incomplete"),
        ("negative", "length_invalid"),
        ("duplicate", "length_invalid"),
        ("short_length", "length_invalid"),
        ("oversize", "oversize"),
        ("revoked", "unavailable"),
        ("split", "parsed"),
        ("stop_mid_frame", "unavailable"),
        ("lost_token", "parsed"),
        ("write", "parsed"),
        ("refused", "parsed"),
        ("commit_unknown", "parsed"),
    ],
)
def test_worker_audits_only_a_bound_failure(
    request_case: tuple[int, Row],
    key: rsa.RSAPrivateKey,
    fault: str,
    state: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    job, grant, item = _ready(key)
    proof = replace(job.proof, idle_deadline=item.start.until)
    offset, wire = request_case
    op = uuid5(grant.ticket, f"blind-v1/{4 + offset}")
    contact = uuid4()
    body = {**wire, "metadata": {**wire["metadata"], "gml_operation_id": str(op)}}
    ref = "req_channel_canary"
    sent = reads = closed = 0
    events: list[str] = []
    payload = b'{"error":{"type":"api_error","code":"server_error","message":"canary"}}'
    if fault == "success":
        payload = b"{}"
    if fault == "compressed":
        payload = gzip.compress(payload)

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            nonlocal reads
            reads += 1
            if fault in {"split", "stop_mid_frame"}:
                await asyncio.sleep(0)
                yield payload[:8]
                reads += 1
                yield payload[8:]
            else:
                yield payload

        async def aclose(self) -> None:
            nonlocal closed
            closed += 1

    async def handle(request: httpx.Request) -> httpx.Response:
        nonlocal sent
        sent += 1
        assert request.method == "POST" and request.url.path == "/v1/responses"
        headers = [("Content-Type", "application/json"), ("x-request-id", ref)]
        if fault == "chunked":
            headers.append(("Transfer-Encoding", "chunked"))
        elif fault != "missing":
            length = {
                "oversize": 4097,
                "truncated": len(payload) + 1,
                "negative": -1,
                "short_length": len(payload) - 1,
            }.get(fault, len(payload))
            headers.append(("Content-Length", str(length)))
        if fault == "compressed":
            headers.append(("Content-Encoding", "gzip"))
        if fault == "duplicate":
            headers.append(("Content-Length", str(len(payload))))
        return httpx.Response(
            200 if fault == "success" else 500, headers=headers, stream=Stream()
        )

    def permit() -> None:
        # A full permit reads policy in another transaction. Never request
        # it from the HTTP hook or while holding the relay session lock.
        assert not job.sessions
        if sent and fault == "revoked":
            raise PermissionError("canary")

    @contextmanager
    def transaction(owner: UUID) -> Iterator[Transaction]:
        with job.unit(owner) as tx:
            if fault == "write":
                job.sessions[-1].execute.side_effect = ConnectionError("canary")
            if fault == "lost_token":
                with authorization_scope(replace(proof, credential_digest=b"x" * 32)):
                    yield tx
            else:
                yield tx

    bridge = replace(job.bridge, factory=transaction, permit=permit)
    if fault == "commit_unknown":
        job.committed.side_effect = ConnectionError("canary")
    if fault == "refused":
        job.value = False
    http = httpx.AsyncClient(transport=httpx.MockTransport(handle), trust_env=False)
    with asyncio.Runner() as loop:
        try:
            client = BlindResponses(_sdk(http), http, loop, receipt=events.append)
            bound = audited_client(
                lambda: nullcontext(client),
                bridge,
                grant,
                item,
                stopped=lambda: (
                    (bool(sent) and fault == "revoked")
                    or (bool(reads) and fault == "stop_mid_frame")
                ),
            )
            with authorization_scope(proof), bound() as transport:
                assert isinstance(transport, BlindResponses)
                transport.arm(
                    bridge.current,
                    until=time.monotonic() + 150,
                    task=grant.ticket,
                    contact=contact,
                    slot=27 + offset,
                )
                if fault == "success":
                    assert transport.create(op, body, 120) == {}
                else:
                    with pytest.raises(ResponseStatus):
                        transport.create(op, body, 120)
                with pytest.raises(PermissionError):
                    transport.create(op, body, 120)
        finally:
            loop.run(http.aclose())

    assert sent == closed == len(events) == 1
    expected_reads = int(
        fault in {"success", "truncated", "short_length", "stop_mid_frame"}
        or state == "parsed"
    )
    assert reads == expected_reads + int(fault == "split")
    report = events[0]
    if fault != "success":
        assert "first_stage=headers first_reason=provider_status" in report
        expected = (
            "api_error server_error" if state == "parsed" else "unavailable unavailable"
        )
        kind, code = expected.split()
        assert f"error_state={state} error_type={kind} error_code={code}" in report
    assert all(
        private not in caplog.text + report
        for private in (
            "canary",
            str(grant.ticket),
            str(op),
            str(contact),
            proof.credential_digest.hex(),
        )
    )
    if fault in {"success", "revoked", "stop_mid_frame"}:
        assert not job.sessions and not job.committed.called
        return
    (session,) = job.sessions
    session.execute.assert_called_once()
    statement, args = session.execute.call_args.args
    assert "study_panel_failure(" in str(statement)
    (
        owner,
        study,
        seal,
        release,
        ticket,
        binding,
        operation,
        sent_to,
        attempt,
        pin,
        blob,
    ) = args.values()
    assert (owner, study, seal, release) == (
        grant.owner,
        grant.study,
        grant.seal,
        grant.release,
    )
    assert (ticket, binding, operation, sent_to) == (
        grant.ticket,
        item.binding,
        op,
        contact,
    )
    assert pin == sha256(bytes.fromhex(audit._encode(key))).hexdigest()
    link = Binding(ticket, operation, contact, attempt, pin)
    assert f"attempt_tag={attempt}" in report
    assert len(blob) == 384 and key.decrypt(blob, link.scheme()) == ref.encode()
    assert job.committed.call_count == int(
        fault not in {"lost_token", "write", "refused"}
    )
