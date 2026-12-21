"""Exercise the bounded streaming adapter against a synthetic Responses interface."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import httpx
import pytest
from openai import OpenAI
from pydantic import BaseModel

from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import wire
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    charges,
    output_caps,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Reply,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Proposal,
    compare,
)
from game_market_intel.services.experiment_observation import Match, Observation
from game_market_intel.services.experiment_transmission import (
    Confirmation,
    Responses,
    run,
)
from tools.verification.experiment_admission_probe import registration
from tools.verification.experiment_journal_audit import fixture

if TYPE_CHECKING:
    from test_experiment_accounting import balances
    from test_experiment_progress import POLICY, Storage
else:
    from tests.unit.test_experiment_accounting import balances
    from tests.unit.test_experiment_progress import POLICY, Storage


class _Value(BaseModel):
    received: int


class Server:
    """Project only the first reservation. Build replies in the HTTP handler."""

    def __init__(self, fault: str = "") -> None:
        terms = registration(datetime(2026, 11, 1, 10, tzinfo=UTC)).order
        self.s = Storage(terms, 1, "b" * 64)
        self.s.ticket = self.s.ticket.model_copy(
            update={"deadline": self.s.now + timedelta(hours=3)}
        )
        self.s.append("collection", 0, b"data", "a" * 64)
        op = uuid4()
        packet = wire("synthetic", str(op), _Value, output_caps()[0])
        self.request = Request.research(packet, op, 1)
        p = Proposal(
            op, terms.selections[0].sample, 1, 1, "a" * 64, self.request, packet
        )
        self.s.append("request", 1, p.content, p.proof)
        due = charges()[0]
        self.s.rows.append(
            Record(
                study=terms.rules.study,
                owner=terms.owner,
                approval=terms.approval,
                sample=p.sample,
                operation=op,
                slot=1,
                pin=p.proof,
                request=p.checksum,
                issued=self.s.now,
                dispatched=None,
                response=None,
                state=None,
                consumed=None,
                evidence=None,
                bill=None,
                postings=(
                    Posting(
                        reason="reserve",
                        account_day=self.s.now.date(),
                        held_change=due,
                        spent_change=0,
                        prior=balances(0, 0, 0),
                        balances=balances(due, 0, 1),
                    ),
                ),
            )
        )
        self.action = Action("reserved", self.s.tip, p)
        self.fault = fault
        self.calls: list[str] = []
        self.issued: list[UUID] = []
        self.observed: list[ModelExecutionObservation] = []
        self.grants = 0

    def read(self) -> Journal:
        return self.s.recover()

    def authorize(self) -> None:
        self.grants += 1
        if self.fault == "revoked" and self.grants >= 4:
            raise ValueError("stop")

    def issue(self, action: Action, attempt: int, identifier: UUID) -> str:
        if attempt != len(self.issued) or attempt != len(self.observed):
            raise ValueError("unresolved operation")
        self.issued.append(identifier)
        if attempt == 0:
            p = action.proposal
            self.s.append(
                "dispatch", 1, p.operation.bytes + sha256(p.content).digest(), p.proof
            )
            self.s.rows[0] = self.s.rows[0].model_copy(
                update={"dispatched": self.s.now}
            )
        if self.fault == "commit":
            raise TimeoutError
        return self.s.tip

    def confirm(self, action: Action, attempt: int, identifier: UUID) -> Confirmation:
        stamp = self.s.rows[0].dispatched
        assert stamp
        return Confirmation(
            operation=action.proposal.operation,
            ordinal=attempt,
            contact=identifier if self.fault != "authority" else uuid4(),
            head=self.s.tip,
            request=action.proposal.checksum or "",
            response_id=(self.observed[-1].response_id if attempt else None),
            checked=self.s.now,
            deadline=stamp + timedelta(seconds=240),
        )

    def seen(
        self, action: Action, identifier: UUID, remote: ModelExecutionObservation
    ) -> None:
        assert self.issued[-1] == identifier
        self.observed.append(remote)
        self.s.rows[0] = self.s.rows[0].model_copy(
            update={"response": sha256(remote.response_id.encode()).hexdigest()}
        )
        if self.fault == "seen":
            raise TimeoutError

    def receipt(
        self, identifier: UUID, result: Observation, final: str | None
    ) -> Journal | Match:
        if self.fault not in {
            "closed",
            "different",
            "wrong_cost",
            "wrong_contact",
            "lost_proof",
        }:
            return self.read()
        assert self.issued[-1] == identifier and self.observed[-1] == result.remote
        if self.fault == "lost_proof":
            raise TimeoutError
        row = self.s.rows[0]
        proof = result.proof(final)
        assert proof["request"] == row.request and proof["response"] == row.response
        if final is None:
            assert not row.state and proof["settlement"] is None
            if self.fault == "different":
                proof["request"] = "c" * 64
        else:
            assert proof["settlement"] == dict(
                head=self.s.tip,
                state=row.state,
                amount=row.consumed,
                evidence=row.evidence,
            )
            if self.fault == "wrong_cost":
                proof["settlement"]["amount"] += 1
        return Match(
            "a" * 64 if self.fault == "wrong_contact" else result.action.head, proof
        )

    def complete(
        self, action: Action, identifier: UUID, bill: Row, document: bytes
    ) -> str:
        assert self.observed[-1].terminal and self.issued[-1] == identifier
        assert self.observed[-1] == Reply.model_validate_json(document).remote
        self.s.append("response", 1, document, bill["evidence"])
        row = self.s.rows[0]
        (reserve,) = row.postings
        settled = Posting(
            reason="settle",
            account_day=reserve.account_day,
            held_change=-reserve.held_change,
            spent_change=15000,
            prior=reserve.balances,
            balances=balances(0, 15000, 0),
        )
        self.s.rows[0] = row.model_copy(
            update=dict(
                postings=(reserve, settled),
                bill=bill["bill"],
                state=bill["state"],
                consumed=15000,
                evidence=bill["evidence"],
            )
        )
        if self.fault == "settle":
            raise TimeoutError
        return self.s.tip

    base_url = "https://api.openai.com/v1/"
    max_retries = 0

    @property
    def responses(self) -> Server:
        return self

    @property
    def with_streaming_response(self) -> Server:
        return self

    @contextmanager
    def create(
        self, *, extra_headers: dict[str, str], timeout: float, **wire_data: object
    ) -> Iterator[httpx.Response]:
        assert 0 < timeout <= 30
        reply = self.handle(
            httpx.Request(
                "POST",
                self.base_url + "responses",
                headers=extra_headers,
                json=wire_data,
            )
        )
        if reply.status_code != 200:
            raise RuntimeError("Provider unavailable")
        yield reply

    @contextmanager
    def retrieve(
        self, rid: str, *, stream: bool, extra_headers: dict[str, str], timeout: float
    ) -> Iterator[httpx.Response]:
        assert stream is False and 0 < timeout <= 5
        yield self.handle(
            httpx.Request(
                "GET", self.base_url + "responses/" + rid, headers=extra_headers
            )
        )

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request.method)
        assert request.url.host == "api.openai.com"
        if self.fault == "timeout":
            raise httpx.ReadTimeout("synthetic private error")
        if self.fault == "busy":
            return httpx.Response(503)
        if request.method == "POST":
            assert request.url.path == "/v1/responses"
            assert json.loads(request.content) == self.request.envelope
            assert (
                request.headers["X-Client-Request-Id"]
                == f"gml-study-{self.action.proposal.operation}"
            )
        else:
            assert (
                request.method == "GET"
                and request.url.path == "/v1/responses/resp_synthetic"
            )
            assert (
                request.headers["X-Client-Request-Id"]
                == f"gml-recovery-{self.issued[-1]}"
            )
        pending = self.fault in {"pending", "foreign"} and request.method == "POST"
        return httpx.Response(
            200,
            json={
                **fixture(1)[1].bill,
                "id": "resp_other"
                if self.fault == "foreign" and not pending
                else "resp_synthetic",
                "status": "queued" if pending else "completed",
                "metadata": self.request.envelope["metadata"],
                "output": []
                if pending or self.fault == "malformed"
                else [
                    dict(
                        type="message",
                        status="completed",
                        content=[
                            dict(
                                type="output_text",
                                text=json.dumps({"received": len(self.calls)}),
                            )
                        ],
                    )
                ],
            },
        )

    def invoke(self, action: Action, attempt: int = 0) -> str:
        client = cast(OpenAI, self)
        return run(
            self,
            Responses(client),
            action,
            attempt,
            POLICY,
            panel=None,
            authorize=self.authorize,
            clock=lambda: (
                self.s.now + timedelta(seconds=6 if self.fault == "stale" else 0)
            ),
        )


def test_stage_diagnostics_for_refusal_do_not_record_the_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.services.experiment_timing import Sample, monitor

    server = Server("")
    evidence: list[tuple[Sample, ...]] = []

    def refuse(*args: object) -> None:
        raise PermissionError("sensitive-example")

    monkeypatch.setattr(server, "issue", refuse)
    with monitor(evidence.append):
        assert server.invoke(server.action) == "unknown"
    assert server.calls == []
    assert len(evidence) == 1
    assert "sensitive-example" not in str(evidence)
    failures = [event[1] for event in evidence[0] if event[3] == "failed"]
    assert failures == ["model_issue", "model_turn"]


@pytest.mark.parametrize("fault", ["", "malformed", "settle"])
def test_single_charge_readback_after_ambiguous_settlement(fault: str) -> None:
    api = Server(fault)
    expected = "invalid" if fault == "malformed" else "answered"
    assert api.invoke(api.action) == ("unknown" if fault == "settle" else expected)
    step = api.read().steps[0]
    assert step.ledger.state == expected and step.ledger.consumed == 15000
    assert api.invoke(api.action) == "unknown"
    assert api.calls == ["POST"]


@pytest.mark.parametrize(
    "fault", ["closed", "different", "wrong_cost", "wrong_contact", "lost_proof"]
)
def test_closed_study_requires_independent_exact_contact_proofs(fault: str) -> None:
    api = Server(fault)
    assert api.invoke(api.action) == ("answered" if fault == "closed" else "unknown")
    record = api.read().steps[0].ledger
    paid = fault in {"closed", "wrong_cost"}
    assert record.consumed == (15000 if paid else None)
    assert len(record.postings) == (2 if paid else 1)
    assert api.invoke(api.action) == "unknown"
    assert api.calls == ["POST"]


@pytest.mark.parametrize("fault", ["pending", "foreign"])
def test_post_then_pending_read_in_a_new_client(fault: str) -> None:
    api = Server(fault)
    assert api.invoke(api.action) == "pending"
    assert api.invoke(api.action) == "unknown"
    step = compare(api.read(), api.action.proposal, POLICY)
    assert isinstance(step, Action) and step.kind == "bound"
    api.s.now += timedelta(seconds=3)
    assert api.invoke(step, 0) == "unknown"
    assert api.invoke(step, 31) == "unknown"
    assert api.invoke(step, 1) == ("unknown" if fault == "foreign" else "answered")
    assert api.invoke(step, 1) == "unknown"
    assert api.calls == ["POST", "GET"]
    last = api.read().steps[0]
    if fault == "foreign":
        assert last.state == "bound" and len(last.ledger.postings) == 1
    else:
        assert last.reply and last.reply.value == {"received": 2}


@pytest.mark.parametrize(
    "fault", ["commit", "authority", "revoked", "stale", "timeout", "busy", "seen"]
)
def test_recover_without_resend_or_silent_release(
    fault: str, capsys: pytest.CaptureFixture[str]
) -> None:
    api = Server(fault)
    assert api.invoke(api.action) == "unknown"
    assert api.invoke(api.action) == "unknown"
    assert api.calls == (["POST"] if fault in {"timeout", "busy", "seen"} else [])
    unresolved = api.read().steps[0]
    assert unresolved.state == ("bound" if fault == "seen" else "unknown")
    assert len(unresolved.ledger.postings) == 1
    assert unresolved.ledger.postings[0].held_change == charges()[0]
    assert "synthetic private error" not in str(capsys.readouterr())
