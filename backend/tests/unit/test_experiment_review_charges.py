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
    assert "batch" in q.over
    assert "panel" in q.over


def _v_pin(data: dict[str, Any], limit: int | None) -> dict[str, Any]:
    pin = charges.plan_pin(
        TICKET, HISTORY.commitment, REG, data["checks"], v_limit=limit
    )
    return dict(data, expected=pin, witness=pin, v_limit=limit)


def _sized_check(data: dict[str, Any], index: int, size: int) -> dict[str, Any]:
    import json
    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from test_experiment_panel_bytes import _sdk_body
    else:
        from tests.unit.test_experiment_panel_bytes import _sdk_body

    checks, wires = list(data["checks"]), list(data["wires"])
    form = json.loads(wires[index])
    form["instructions"] += ' \u4e2d\u6587 \u8a9e\u8a00 "quoted" \\ \n\U0001f9ea'
    pad = size - len(blind_wire.request_body(form))
    assert pad >= 0
    form["instructions"] += "x" * pad
    form["metadata"]["gml_request_sha256"] = digest(
        {k: v for k, v in form.items() if k != "metadata"}
    )
    body = _sdk_body(form)
    assert len(body) == size
    if size <= blind_wire.POLICY.limit:
        assert body == blind_wire.request_body(form)
    else:
        with pytest.raises(blind_wire.BlindWireError, match="^request_size$") as caught:
            blind_wire.request_body(form)
        assert caught.value.size == size
    assert "\u4e2d\u6587".encode() in body
    assert len(json.dumps(form, ensure_ascii=True).encode()) > size + 1
    checks[index] = checks[index].model_copy(update={"body": sha256(body).hexdigest()})
    wires[index] = body
    return dict(data, checks=tuple(checks), wires=tuple(wires))


def _projection(role: str, purpose: str, size: int) -> dict[str, Any]:
    import json
    from uuid import uuid5

    from game_market_intel.research_reports.controlled_research import (
        calibrated_cost_policy,
    )

    namespace = uuid5(TICKET.ticket, "measure-only/sample")
    context = digest(["size-11586", str(namespace), 1, role])
    check, wire = _request(
        1, role, purpose, TICKET.model_copy(update={"ticket": namespace})
    )
    packet = dict(
        language="zh-CN",
        subject="example",
        focal=digest([context, "subject", "subject-0"])[:8],
        sources=[{"id": "source"}],
    )
    if role != "D0":
        packet.update(
            rubric=[{}], reports=[{}], tasks=[{}], check="check", alternative="other"
        )
    form = json.loads(wire)
    form["input"] = encoded(packet)
    data = _sized_check(
        dict(
            checks=(check.model_copy(update={"context": context}),),
            wires=(blind_wire.request_body(form),),
        ),
        0,
        size,
    )
    return dict(
        namespace=namespace,
        check=data["checks"][0],
        wire=data["wires"][0],
        policy=calibrated_cost_policy().model_copy(update={"synthesis_output": 32_768}),
        sdk_limits=charges.CheckLimits(version="v4"),
    )


@pytest.mark.parametrize(
    ("role", "purpose", "limit"),
    [
        ("D0", "separate", 262_144),
        ("D1", "zh.first", 262_144),
        ("V", "separate", 524_288),
        ("V", "zh.first", 524_288),
        ("V", "zh.second", 524_288),
    ],
)
def test_quote_projection_boundaries(role: str, purpose: str, limit: int) -> None:
    for size in (limit - 1, limit):
        args = _projection(role, purpose, size)
        quote = charges.quote_projection(**args)
        assert (quote.sdk_bytes, quote.maximum_nano) == (size, UNIT)
        assert quote.scopes == args["check"].scopes()
        assert set(quote.scopes) & {"zh.first", "zh.second"} == (
            set() if purpose == "separate" else {purpose}
        )
    tighter = args["sdk_limits"].model_copy(update={role.lower(): limit - 1})
    with pytest.raises(ValueError, match="Changed review"):
        charges.quote_projection(**dict(args, sdk_limits=tighter))
    with pytest.raises(ValueError, match="Changed review"):
        charges.quote_projection(**_projection(role, purpose, limit + 1))


def test_quote_uses_exact_projection_and_cannot_enable_dispatch() -> None:
    import json

    from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

    args = _projection("V", "zh.first", 8192)
    policy, wire, check = args["policy"], args["wire"], args["check"]
    for changes in (
        dict(policy=policy.model_copy(update={"synthetic": True})),
        dict(policy=policy.model_copy(update={"output_rate": 1})),
        dict(sdk_limits=charges.CheckLimits()),
        dict(namespace=TICKET.ticket),
        dict(check=check.model_copy(update={"role": "D0"})),
        dict(check=check.model_copy(update={"context": digest("other")})),
        dict(wire=wire[:-1] + b" "),
    ):
        with pytest.raises(ValueError):
            charges.quote_projection(**dict(args, **changes))
    form = json.loads(wire)
    for flags in ({}, {"review_sdk": True}, {"review_v": True}):
        with pytest.raises(ResearchCostUnavailable):
            policy.check_blind_request(form, **flags)
    with pytest.raises(PermissionError):
        charges.audit_checks(**dict(_case((1, "D1", "separate")), synthetic=False))

    def rebind(changed: bytes) -> charges.ReviewQuote:
        altered = check.model_copy(update={"body": sha256(changed).hexdigest()})
        return charges.quote_projection(**dict(args, check=altered, wire=changed))

    with pytest.raises(ResearchCostUnavailable):
        rebind(b"{ " + wire[1:])
    with pytest.raises(ResearchCostUnavailable):
        rebind(blind_wire.request_body(dict(form, instructions="changed")))
    form["metadata"]["gml_operation_id"] = str(TICKET.ticket)
    with pytest.raises(ValueError, match="Wrong review projection binding"):
        rebind(blind_wire.request_body(form))
    for key in ("language", "focal"):
        form = json.loads(wire)
        form["input"] = encoded(dict(json.loads(form["input"]), **{key: "other"}))
        form["metadata"]["gml_request_sha256"] = digest(
            {k: v for k, v in form.items() if k != "metadata"}
        )
        with pytest.raises(ValueError, match="Wrong review projection binding"):
            rebind(blind_wire.request_body(form))


def _sdk_plan(data: dict[str, Any], limits: charges.CheckLimits) -> dict[str, Any]:
    pin = charges.plan_pin(
        TICKET, HISTORY.commitment, REG, data["checks"], sdk_limits=limits
    )
    return dict(data, expected=pin, witness=pin, sdk_limits=limits)


@pytest.mark.parametrize(("index", "limit"), ((0, 262_144), (1, 262_144), (2, 524_288)))
@pytest.mark.parametrize(
    "limits", [charges.CheckLimits(), charges.CheckLimits(version="v4")]
)
def test_check_sdk_limits(index: int, limit: int, limits: charges.CheckLimits) -> None:
    data = _case((1, "D0", "separate"), (1, "D1", "separate"), (1, "V", "separate"))
    audit = charges.audit_checks
    quote = audit(**data)
    assert quote.worst["batch"] == (95, 10_948_183_490)
    assert quote.worst["panel"] == (50, 10_810_465_170)
    assert quote.worst["zh.first"] == (8, 1_554_714_855)
    assert "batch" in quote.over and "panel" in quote.over
    for size in (limit - 1, limit, limit + 1):
        sized = _sized_check(data, index, size)
        bound = _sdk_plan(sized, limits)
        if size > limit:
            with pytest.raises(ValueError, match=r"^Changed check request\.$"):
                audit(**bound)
        else:
            assert audit(**bound) == quote
    exact = _sized_check(data, index, limit)
    field = ("d0", "d1", "v")[index]
    tighter = limits.model_copy(update={field: limit - 1})
    bound = _sdk_plan(exact, limits)
    with pytest.raises(ValueError, match=r"^Unregistered check plan\.$"):
        audit(**dict(bound, sdk_limits=tighter))
    with pytest.raises(ValueError, match=r"^Changed check request\.$"):
        audit(**_sdk_plan(exact, tighter))
    with pytest.raises(ValueError, match=r"^Invalid SDK limits\.$"):
        audit(**dict(bound, v_limit=282_624))
    with pytest.raises(PermissionError, match="Synthetic checks only"):
        audit(**dict(bound, synthetic=False))
    with pytest.raises(ValueError):
        _sdk_plan(exact, limits.model_copy(update={field: limit + 1}))


def test_sdk_limits_do_not_reprice_or_reauthorize_prior_plans() -> None:
    from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

    data = _case((1, "D1", "separate"), (1, "V", "separate"))
    legacy = _v_pin(data, 282_624)
    assert legacy["expected"] == digest(
        ["synthetic-v-sdk-v2", data["expected"], 282_624]
    )
    limits = charges.CheckLimits()
    current = _sdk_plan(data, limits)
    assert len({data["expected"], legacy["expected"], current["expected"]}) == 3
    audit = charges.audit_checks
    assert audit(**current) == audit(**legacy)
    for old in (legacy, data):
        with pytest.raises(ValueError, match=r"^Unregistered check plan\.$"):
            audit(**dict(current, expected=old["expected"]))
    for role in ("D0", "D1"):
        d = _sized_check(_case((1, role, "separate")), 0, 262_144)
        assert audit(**_sdk_plan(d, limits)).state == "pending"
        with pytest.raises(ResearchCostUnavailable):
            audit(**_v_pin(d, None))
    for purpose in ("zh.first", "zh.second"):
        plan = _case((1, "D1", "separate"), (1, "V", purpose))
        at = _sdk_plan(_sized_check(plan, 1, 262_144), limits)
        assert purpose in audit(**at).over
        with pytest.raises(ValueError, match=r"^Changed check request\.$"):
            audit(**_sdk_plan(_sized_check(plan, 1, 262_145), limits))


@pytest.mark.parametrize("purpose", ("zh.first", "zh.second"))
def test_v4_size_change_preserves_purpose_and_old_pins(purpose: str) -> None:
    audit = charges.audit_checks
    data = _case((1, "D1", "separate"), (1, "V", purpose))
    prior = charges.CheckLimits()
    current = charges.CheckLimits(version="v4")
    fields = {"d0": 262_144, "d1": 262_144, "v": 524_288}
    assert charges.CheckLimits.model_validate(fields) == prior
    old, new = _sdk_plan(data, prior), _sdk_plan(data, current)
    assert old["expected"] == digest(
        ["synthetic-check-sdk-v3", data["expected"], fields]
    )
    assert new["expected"] == digest(
        ["synthetic-check-sdk-v4", data["expected"], dict(fields, version="v4")]
    )
    assert audit(**old) == audit(**new)
    for plan, swapped in ((old, current), (new, prior)):
        with pytest.raises(ValueError, match="Unregistered check plan"):
            audit(**dict(plan, sdk_limits=swapped))
    other = _case((1, "D1", "separate"), (1, "V", "separate"))
    with pytest.raises(ValueError, match="Unregistered check plan"):
        audit(**dict(new, checks=other["checks"]))
    with pytest.raises(ValueError, match="Wrong same-purpose unit"):
        audit(**_sdk_plan(_case((2, "D1", "separate"), (2, "V", purpose)), current))
    for size in (262_145, 524_287, 524_288):
        sized = _sized_check(data, 1, size)
        quote = audit(**_sdk_plan(sized, current))
        assert quote == audit(**old)
        assert purpose in quote.over
        assert quote.worst["zh.first"] == (
            (9, 1_809_790_855) if purpose == "zh.first" else (8, 1_554_714_855)
        )
        assert quote.worst["zh.second"] == (
            (3, 521_055_930) if purpose == "zh.second" else (2, 265_979_930)
        )
        for limits in (prior, charges.CheckLimits(version="v4", v=262_144)):
            with pytest.raises(ValueError, match="Changed check request"):
                audit(**_sdk_plan(sized, limits))
    with pytest.raises(ValueError, match="Changed check request"):
        audit(**_sdk_plan(_sized_check(data, 1, 524_289), current))


@pytest.mark.parametrize(
    ("purpose", "limits"),
    [
        ("separate", charges.CheckLimits()),
        ("zh.first", charges.CheckLimits(version="v4")),
    ],
)
def test_sdk_plan_rejects_foreign_roles_and_tighter_wire(
    monkeypatch: pytest.MonkeyPatch, purpose: str, limits: charges.CheckLimits
) -> None:
    from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

    data = _case((1, "D1", "separate"), (1, "V", purpose))
    d1, v = data["checks"]
    for unit, role in ((2, "V"), (1, "D0")):
        foreign, wire = _request(unit, role, "separate")
        changed = dict(
            data,
            checks=(d1, v.model_copy(update={"body": foreign.body})),
            wires=(data["wires"][0], wire),
        )
        with pytest.raises(ValueError, match=r"^Wrong check binding\.$"):
            charges.audit_checks(**_sdk_plan(changed, limits))
    sized = _sdk_plan(_sized_check(data, 1, 524_288), limits)
    monkeypatch.setattr(blind_wire, "POLICY", blind_wire.BlindWirePolicy(524_287))
    with pytest.raises(ResearchCostUnavailable) as err:
        charges.audit_checks(**sized)
    cause = err.value.__cause__
    assert isinstance(cause, blind_wire.BlindWireError)
    assert (cause.code, cause.size, cause.limit) == ("request_size", 524_288, 524_287)


@pytest.mark.parametrize(
    ("purpose", "limits"),
    [
        ("separate", charges.CheckLimits()),
        ("zh.second", charges.CheckLimits(version="v4")),
    ],
)
def test_sized_v_preserves_reservation_and_operation_binding(
    purpose: str, limits: charges.CheckLimits
) -> None:
    audit = charges.audit_checks
    base = _case((1, "D1", "separate"), (1, "V", purpose))
    data = _sdk_plan(_sized_check(base, 1, 524_288), limits)
    d1, v = data["checks"]
    initial = charges.Event(
        operation=d1.operation(TICKET),
        kind="reserve",
        at=START,
        body=d1.body,
        posting=_posting(None),
    )
    sent = initial.model_copy(update={"kind": "dispatch", "posting": None})
    done = _settle(sent, START + timedelta(seconds=1))
    prefix = (initial, sent, done)
    assert done.posting is not None
    locked = (UNIT, 3500, 1_530_456_000, 1)
    hold = _posting(None).model_copy(
        update={
            "prior": done.posting.balances,
            "balances": (locked, locked, locked[:3]),
        }
    )
    extra = charges.Event(
        operation=v.operation(TICKET),
        kind="reserve",
        at=done.at,
        body=v.body,
        posting=hold,
    )
    saved = _prefix(data, *prefix, extra)
    result = audit(**saved)
    assert result.state == "reserved" and result.settled == 1
    assert (result.held_nano, result.spent_nano) == (255_076_000, 3500)
    assert result.worst["batch"] == (94, 10_693_107_490) and "batch" in result.over
    assert audit(**saved) == result
    with pytest.raises(ValueError, match="Unexpected check transition"):
        audit(**_prefix(data, *prefix, extra, extra))
    with pytest.raises(ValueError, match="Different check operation"):
        wrong = extra.model_copy(update={"operation": d1.operation(TICKET)})
        audit(**_prefix(data, *prefix, wrong))
    with pytest.raises(ValueError, match="Posting differs"):
        under = hold.model_copy(update={"held_change": UNIT - 1})
        audit(**_prefix(data, *prefix, extra.model_copy(update={"posting": under})))
    with pytest.raises(ValueError, match="Changed check request"):
        over = _sized_check(base, 1, 524_289)
        audit(**_prefix(_sdk_plan(over, limits), *prefix, extra))
    dispatch = extra.model_copy(update={"kind": "dispatch", "posting": None})
    pending = (*prefix, extra, dispatch)
    unknown = audit(**_prefix(data, *pending))
    assert (unknown.state, unknown.held_nano) == ("unknown", UNIT)
    cleared = (0, 7000, 1_530_456_000, 0)
    posting = _posting(3500).model_copy(
        update={
            "prior": hold.balances,
            "balances": (cleared, cleared, cleared[:3]),
        }
    )
    paid = _settle(dispatch, done.at + timedelta(seconds=1)).model_copy(
        update={"posting": posting, "response": digest("V response")}
    )
    completed = audit(**_prefix(data, *pending, paid))
    assert completed.state == "complete" and completed.worst == result.worst
    assert completed.settled == 2
    assert (completed.spent_nano, completed.held_nano) == (7000, 0)
    with pytest.raises(ValueError, match="Unexpected check transition"):
        audit(**_prefix(data, *pending, paid, paid))


@pytest.mark.parametrize("limit", (262_144, 282_624))
def test_separate_v_sdk_limit_and_legacy(limit: int) -> None:
    from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

    audit = charges.audit_checks
    data = _case((1, "D1", "separate"), (1, "V", "separate"))
    quote = audit(**data)
    assert quote.worst["batch"] == (94, 10_693_107_490) and "batch" in quote.over
    assert audit(**_v_pin(data, None)) == quote
    for size in (limit - 1, limit, limit + 1):
        sample = _sized_check(data, 1, size)
        bound = _v_pin(sample, limit)
        if size > limit:
            with pytest.raises(ValueError, match=r"^Changed check request\.$"):
                audit(**bound)
            continue
        assert audit(**bound) == quote
        legacy = _v_pin(sample, None)
        if size <= 262_144:
            with pytest.raises(ResearchCostUnavailable):
                audit(**legacy)
        else:
            with pytest.raises(ValueError, match=r"^Changed check request\.$"):
                audit(**legacy)


def test_v_limit_is_part_of_the_plan() -> None:
    data = _case((1, "D1", "separate"), (1, "V", "separate"))
    audit = charges.audit_checks
    legacy = digest(
        [
            "synthetic-review-checks-v1",
            blind_wire.SDK_VERSION,
            TICKET.model_dump(mode="json", exclude={"stopped"}),
            HISTORY.commitment,
            REG,
            [c.model_dump(mode="json") for c in data["checks"]],
        ]
    )
    assert data["expected"] == _v_pin(data, None)["expected"] == legacy
    for limit in (None, 262_144, 282_624):
        bound = _v_pin(data, limit)
        for other in (None, 262_144, 282_624):
            if other != limit:
                with pytest.raises(ValueError, match=r"^Unregistered check plan\.$"):
                    audit(**dict(bound, v_limit=other))
    for bad in (True, 0, -1, 282_625):
        with pytest.raises(ValueError, match=r"^Invalid V byte limit\.$"):
            _v_pin(data, bad)
    for sample in (
        _case((1, "D0", "separate"), (1, "D1", "separate")),
        _case((1, "D1", "separate"), (1, "V", "zh.first")),
        _case((1, "D1", "separate"), (1, "V", "zh.second")),
    ):
        with pytest.raises(ValueError, match=r"^Invalid V byte limit\.$"):
            _v_pin(sample, 282_624)
    foreign = _case((2, "D1", "separate"), (1, "V", "separate"))
    with pytest.raises(ValueError, match=r"^Invalid check order or reuse\.$"):
        audit(**_v_pin(foreign, 282_624))


def test_only_separate_v_uses_the_new_meter() -> None:
    from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

    data = _case(
        (1, "D0", "separate"),
        (1, "D1", "separate"),
        (1, "V", "zh.first"),
        (2, "D1", "separate"),
        (2, "V", "separate"),
    )
    audit = charges.audit_checks
    assert audit(**_v_pin(data, 282_624)) == audit(**data)
    for index in (0, 1, 2):
        at = _v_pin(_sized_check(data, index, 262_144), 282_624)
        over = _v_pin(_sized_check(data, index, 262_145), 282_624)
        with pytest.raises(ResearchCostUnavailable):
            audit(**at)
        with pytest.raises(ValueError, match=r"^Changed check request\.$"):
            audit(**over)


def test_v_wire_and_metadata_pins_are_independent() -> None:
    import json

    from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

    data = _case((1, "D1", "separate"), (1, "V", "separate"))
    first, last = data["wires"]
    row, check = data["checks"]
    form = json.loads(last)
    form["metadata"]["gml_request_sha256"] = "0" * 64
    broken = blind_wire.request_body(form)
    assert broken != last and len(broken) == len(last)
    data["wires"] = (first, broken)
    with pytest.raises(ValueError, match=r"^Changed check request\.$"):
        charges.audit_checks(**_v_pin(data, 282_624))
    altered = check.model_copy(update={"body": sha256(broken).hexdigest()})
    data["checks"] = (row, altered)
    with pytest.raises(ResearchCostUnavailable):
        charges.audit_checks(**_v_pin(data, 282_624))
    altered_wire = b"{ " + last[1:]
    assert json.loads(altered_wire) == json.loads(last)
    other = check.model_copy(update={"body": sha256(altered_wire).hexdigest()})
    changed = dict(data, checks=(row, other), wires=(first, altered_wire))
    with pytest.raises(blind_wire.BlindWireError, match="^sdk_body$"):
        charges.audit_checks(**_v_pin(changed, 282_624))
