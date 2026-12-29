"""No service or real account. Reconcile independently pinned synthetic costs."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from uuid import UUID

import pytest

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_blocks as blocks,
)
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_review_budget import (
    ReviewHistory,
)
from game_market_intel.services import experiment_review_charges as charges

START = datetime(2026, 9, 1, tzinfo=UTC)
TICKET = Ticket(
    ticket=UUID(int=122),
    binding=digest("panel"),
    lane=0,
    opens=START,
    deadline=START + timedelta(hours=3),
    stopped=None,
)
IDS = tuple(UUID(int=i) for i in range(1, 60))
HISTORY = ReviewHistory(IDS[:45], IDS[45:53], IDS[53:])
REG = digest("registration")
UNIT = 255_076_000
LABELS = {
    "D0": "SourceDiscoveryExample",
    "D1": "ScopedCheckExample",
    "V": "IssueReviewExample",
}


def _request(
    unit: int, role: str, purpose: str, ticket: Ticket = TICKET
) -> tuple[charges.Check, bytes]:
    # Minimal schema for accounting, no semantic or provider compatibility claim.
    check = charges.Check.model_validate(
        dict(
            unit=unit,
            purpose=purpose,
            role=role,
            context=digest(["private", unit, role]),
            body=digest("placeholder"),
        )
    )
    form = blocks.template()
    form["input"] = encoded({"language": ("en", "zh-CN", "zh-TW")[unit % 3]})
    form["text"] = {
        "format": {
            "type": "json_schema",
            "name": LABELS[role],
            "strict": True,
            "schema": {"type": "object"},
        }
    }
    form["metadata"] = {
        "gml_operation_id": str(check.operation(ticket)),
        "gml_stage": "synthesis",
        "gml_request_sha256": digest(form),
    }
    wire = blind_wire.request_body(form)
    return check.model_copy(update={"body": sha256(wire).hexdigest()}), wire


def _case(*plan: tuple[int, str, str]) -> dict[str, Any]:
    data = tuple(_request(*p) for p in plan)
    checks = tuple(c for c, _ in data)
    pin = charges.plan_pin(TICKET, HISTORY.commitment, REG, checks)
    return dict(
        synthetic=True,
        ticket=TICKET,
        history=HISTORY,
        registration=REG,
        expected=pin,
        checks=checks,
        wires=tuple(w for _, w in data),
        events=(),
        witness=pin,
    )


def _posting(paid: int | None) -> Posting:
    start = (0, 0, 1_530_456_000, 0)
    locked = (UNIT, 0, 1_530_456_000, 1)
    done = (0, paid or 0, 1_530_456_000, 0)
    before, after = (start, locked) if paid is None else (locked, done)
    return Posting(
        reason="reserve" if paid is None else "settle",
        account_day=START.date(),
        held_change=UNIT if paid is None else -UNIT,
        spent_change=paid or 0,
        prior=(before, before, before[:3]),
        balances=(after, after, after[:3]),
    )


def _settle(send: charges.Event, at: datetime) -> charges.Event:
    bill = {
        "model": "gpt-6-luna",
        "service_tier": "default",
        "usage": {
            "input_tokens": 10,
            "output_tokens": 5,
            "total_tokens": 15,
            "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    }
    return charges.Event(
        operation=send.operation,
        kind="settle",
        at=at,
        body=send.body,
        response=digest("response"),
        bill=bill,
        posting=_posting(3500),
    )


def _prefix(data: dict[str, Any], *events: charges.Event) -> dict[str, Any]:
    head = data["expected"]
    for item in events:
        head = item.advance(head)
    return dict(data, events=events, witness=head)


def test_readback_and_recovery() -> None:
    args = _case((1, "D1", "zh.first"), (1, "V", "separate"))
    audit = charges.audit_checks
    row = args["checks"][0]
    with pytest.raises(PermissionError, match="Synthetic checks only"):
        audit(**dict(args, synthetic=False))
    assert audit(**args).state == "pending"
    reserve = charges.Event(
        operation=row.operation(TICKET),
        kind="reserve",
        at=START,
        body=row.body,
        posting=_posting(None),
    )
    r = audit(**_prefix(args, reserve))
    assert (r.state, r.held_nano, r.spent_nano) == ("reserved", UNIT, 0)
    send = reserve.model_copy(update={"kind": "dispatch", "posting": None})
    saved = _prefix(args, reserve, send)
    restored = tuple(
        charges.Event.model_validate_json(e.model_dump_json()) for e in saved["events"]
    )
    r = audit(**dict(saved, events=restored))
    assert (r.state, r.held_nano, r.spent_nano) == ("unknown", UNIT, 0)
    assert r.worst["zh.first"] == (9, 1_809_790_855)
    assert r.worst["batch"] == (94, 10_693_107_490)
    assert "zh.first" in r.over and "hard" not in r.over
    with pytest.raises(ValueError, match="Different check prefix"):
        audit(**dict(saved, events=(reserve,)))
    with pytest.raises(ValueError, match="Unexpected check transition"):
        audit(**_prefix(args, reserve, send, send))
    done = _settle(send, START + timedelta(seconds=1))
    resumed = _prefix(args, *restored, done)
    settled = audit(**resumed)
    assert settled.settled == 1 and settled.spent_nano == 3500
    assert settled.held_nano == 0 and settled.worst == r.worst
    assert audit(**resumed) == settled
    with pytest.raises(ValueError, match="Unexpected check transition"):
        audit(**_prefix(args, reserve, send, done, done))
    with pytest.raises(ValueError, match="Posting differs"):
        wrong = done.model_copy(update={"posting": _posting(3501)})
        audit(**_prefix(args, reserve, send, wrong))
    with pytest.raises(ValueError, match="Unconfirmed check settlement"):
        audit(**_prefix(args, reserve, send, done.model_copy(update={"bill": None})))
    with pytest.raises(ValueError, match="Unconfirmed check settlement"):
        audit(
            **_prefix(
                args, reserve, send, done.model_copy(update={"response": "0" * 64})
            )
        )
    check = args["checks"][1]
    other = {"operation": check.operation(TICKET), "body": check.body, "at": done.at}
    extra = [e.model_copy(update=other) for e in (reserve, send, done)]
    with pytest.raises(ValueError, match="Unconfirmed check settlement"):
        audit(**_prefix(args, reserve, send, done, *extra))
    extra[-1] = extra[-1].model_copy(update={"response": digest("second")})
    result = audit(**_prefix(args, reserve, send, done, *extra))
    assert result.state == "complete" and result.spent_nano == 7000
    assert result.over == r.over and result.worst == r.worst


def _late_prefix(reason: str) -> dict[str, Any]:
    args = _case((1, "D1", "zh.first"), (1, "V", "separate"))
    stop = None if reason == "expired" else START + timedelta(minutes=1)
    ticket = TICKET.model_copy(update={"stopped": stop})
    args["ticket"] = ticket
    row = args["checks"][0]
    reserve = charges.Event(
        operation=row.operation(ticket),
        kind="reserve",
        at=START,
        body=row.body,
        posting=_posting(None),
    )
    send = reserve.model_copy(
        update={"kind": "dispatch", "posting": None, "at": START + timedelta(seconds=2)}
    )
    return _prefix(args, reserve, send)


def _late_receipt(
    saved: dict[str, Any], bill: charges.Event, reason: str, received: datetime
) -> charges.LateReceipt:
    send = saved["events"][-1]
    pin = digest(
        [
            "late-check-bill-v1",
            saved["ticket"].model_dump(mode="json"),
            saved["witness"],
            reason,
            received.isoformat(),
            str(send.operation),
            send.body,
            bill.response,
            bill.bill,
        ]
    )
    return charges.LateReceipt.model_validate(
        dict(reason=reason, received=received, pin=pin)
    )


@pytest.mark.parametrize("reason", ("stopped", "revoked", "expired"))
def test_late_bill_is_terminal_and_accounting_only(reason: str) -> None:
    audit = charges.audit_checks
    saved = _late_prefix(reason)
    ticket = saved["ticket"]
    end = ticket.stopped or ticket.deadline
    reserve, send = saved["events"]
    following = saved["checks"][1]
    unknown = audit(**saved)
    assert (unknown.state, unknown.held_nano, unknown.settled) == ("unknown", UNIT, 0)
    done = _settle(send, START + timedelta(days=1))
    proof = _late_receipt(saved, done, reason, START + timedelta(seconds=3))
    closed = _prefix(saved, reserve, send, done)
    result = audit(**closed, late=proof)
    assert (result.state, result.settled, result.spent_nano) == ("reconciled", 1, 3500)
    assert result.held_nano == 0
    assert (result.worst, result.over) == (unknown.worst, unknown.over)
    assert result.worst["zh.first"] == (9, 1_809_790_855)
    assert result.worst["batch"] == (94, 10_693_107_490)
    restored = charges.LateReceipt.model_validate_json(proof.model_dump_json())
    assert audit(**closed, late=restored) == result
    with pytest.raises(ValueError, match="Unexpected check transition"):
        audit(**closed)
    with pytest.raises(ValueError, match="Unexpected check transition"):
        audit(**saved, late=proof)
    tick = timedelta(microseconds=1)
    for when in (send.at, end - tick, end, end + tick, done.at):
        assert audit(**closed, late=_late_receipt(saved, done, reason, when)) == result
    for when in (send.at - tick, done.at + tick):
        with pytest.raises(ValueError, match="Unverified late check bill"):
            audit(**closed, late=_late_receipt(saved, done, reason, when))
    with pytest.raises(ValueError, match="Unverified late check bill"):
        audit(**closed, late=proof.model_copy(update={"received": end}))
    at_stop = _prefix(saved, reserve, send, _settle(send, end))
    assert audit(**at_stop, late=proof) == result
    with pytest.raises(ValueError, match="Unexpected check transition"):
        audit(**_prefix(saved, reserve, send, _settle(send, end - tick)), late=proof)
    changes: tuple[dict[str, Any], ...] = (
        {"operation": following.operation(ticket)},
        {"body": following.body},
        {"response": digest("other")},
        {"bill": None},
    )
    for change in changes:
        altered = done.model_copy(update=change)
        with pytest.raises(ValueError, match="Unverified late check bill"):
            audit(**_prefix(saved, reserve, send, altered), late=proof)
    changed = send.model_copy(update={"at": START + timedelta(seconds=1)})
    with pytest.raises(ValueError, match="Unverified late check bill"):
        audit(**_prefix(saved, reserve, changed, done), late=proof)
    wrong_day = _posting(3500).model_copy(update={"account_day": done.at.date()})
    for posting in (wrong_day, _posting(3501)):
        wrong = done.model_copy(update={"posting": posting})
        with pytest.raises(ValueError, match="Posting differs"):
            audit(**_prefix(saved, reserve, send, wrong), late=proof)
    next_reserve = reserve.model_copy(
        update={
            "operation": following.operation(ticket),
            "body": following.body,
            "at": done.at,
        }
    )
    for extra in (done, send, next_reserve):
        with pytest.raises(ValueError, match="Unexpected check transition"):
            audit(**_prefix(saved, reserve, send, done, extra), late=proof)
    assert audit(**saved) == unknown


def test_budget_scope_and_binding() -> None:
    audit = charges.audit_checks
    original = audit(**_case())
    assert not original.over and original.worst["batch"] == (92, 10_182_955_490)
    args = _case((1, "D1", "separate"), (1, "V", "separate"))
    assert audit(**args).worst["zh.first"] == (8, 1_554_714_855)
    with pytest.raises(ValueError, match="Changed check request"):
        audit(**dict(args, wires=args["wires"][::-1]))
    with pytest.raises(ValueError, match="Unregistered check plan"):
        audit(**dict(args, registration=digest("other")))
    with pytest.raises(ValueError, match="Unregistered check plan"):
        audit(**dict(args, checks=args["checks"][::-1]))
    with pytest.raises(ValueError, match="Invalid check order"):
        audit(**_case((1, "V", "separate")))
    with pytest.raises(ValueError, match="Wrong same-purpose unit"):
        audit(**_case((2, "D1", "zh.first")))
    held = charges.Event(
        operation=args["checks"][0].operation(TICKET),
        kind="reserve",
        at=TICKET.deadline,
        body=args["checks"][0].body,
        posting=_posting(None),
    )
    with pytest.raises(ValueError, match="Unexpected check transition"):
        audit(**_prefix(args, held))
    stop = TICKET.model_copy(update={"stopped": START})
    with pytest.raises(ValueError, match="Unexpected check transition"):
        audit(**_prefix(dict(args, ticket=stop), held.model_copy(update={"at": START})))


@pytest.mark.parametrize("n", (14, 15, 20, 21, 33))
def test_maximum(n: int) -> None:
    plan = [(i, "D0", "separate") for i in range(1, 12)] + [
        (i, r, "separate") for i in range(1, 12) for r in ("D1", "V")
    ]
    q = charges.audit_checks(**_case(*plan[:n]))
    assert q.worst["batch"] == (92 + n, 10_182_955_490 + n * UNIT)
    assert q.worst["panel"] == (47 + n, 10_045_237_170 + n * UNIT)
    assert ("hard" in q.over) == (n > 14)
    assert ("time" in q.over) == (n > 20)
    assert q.seconds == 7045 + 180 * n
    assert "batch" in q.over and "panel" in q.over
