"""Synthetic stop, restoration and one SC174 successor claim. No live adapter."""

import json
from contextlib import nullcontext
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from test_database_panel_return import _seal
from test_database_plan import FEES, TARGET, Transition, hosted, scope
from test_followon_coordinator import _AFTER
from test_panel_retirement import AFTER as BEFORE

from game_market_intel.storage.postgresql.standing_followon_upgrade import History
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_followon_return import FollowOnReturn
from tools.database_migration import Coordinator, StandingFollowOnUpgrade, adapter_pin
from tools.database_plan import Authority, Purpose, digest
from tools.database_reconciliation import Reconciliation


def _register(
    root: Path,
    proof: FollowOnReturn | Reconciliation | None = None,
    *,
    reject: bool = False,
) -> Authority:
    writer = Transition()
    plan = _plan(writer)
    if proof is not None:
        plan = replace(plan, recovery=digest(asdict(proof)))
    start = datetime.now(UTC) - timedelta(minutes=1 if proof else 6)
    selected = replace(
        scope(),
        goal="GameMarketLens/Goal-3",
        environment="neon-production",
        revision=BEFORE.revision,
        contract=BEFORE.contract,
        safety_receipt=plan.receipt(),
        fee_receipt=FEES if proof else digest("original fee"),
        valid_from=start,
        valid_until=start + timedelta(hours=1),
    )
    auth = Authority(selected, root / f"{selected.key}.audit.jsonl")
    writer.auth = auth
    plan.validate(auth)
    expected = pytest.raises(Denied) if reject else nullcontext()
    with expected:
        Coordinator(
            TARGET, auth, plan, writer, scope_pin=selected.key, reconciliation=proof
        )
    assert not auth.events and not writer.reads and not writer.writes
    return auth


def _plan(writer: Transition) -> StandingFollowOnUpgrade:
    base = hosted(BEFORE, _AFTER, adapter_pin(writer))
    history = History(
        digest("sources"),
        digest("journal"),
        digest("original"),
        digest("predecessor"),
        digest("decision"),
        digest("evidence"),
    )
    return StandingFollowOnUpgrade(**vars(base), history=history)


def _prechecks(auth: Authority) -> None:
    until = auth.scope.valid_until
    for step in ("baseline", "precheck", "controls"):
        role = auth.upgrade_roles[step]
        ticket = auth.issue(TARGET, role, Purpose.MIGRATE, until, step)
        if role is not Role.OWNER:
            audit = auth.issue(TARGET, Role.OWNER, Purpose.MIGRATE, until, "audit_read")
            auth.finish(audit, Outcome.OK)
        auth.finish(ticket, Outcome.OK)


def _prior(root: Path, fault: str = "") -> FollowOnReturn:
    """Alter synthetic records before sealing to exercise semantic checks."""
    prior = _register(root)
    _prechecks(prior)
    prior.claim_upgrade(TARGET, _AFTER.revision)
    original = prior.scope
    key, until = original.key, original.valid_until
    for step, result in (("pause", Outcome.ACK), ("drain", Outcome.DENIED)):
        ticket = prior.issue(
            TARGET, prior.upgrade_roles[step], Purpose.MIGRATE, until, step
        )
        prior.finish(ticket, result)
    prior.revoke()

    def at(offset: float) -> str:
        return (original.valid_from + timedelta(seconds=offset)).isoformat()

    def save(name: str, data: object) -> str:
        return _seal(root / f"{name}.json", json.dumps(data).encode())

    def log(name: str, rows: list[dict[str, object]], start: int) -> str:
        raw = b"".join(
            json.dumps(dict(row, utc=at(i))).encode() + b"\n"
            for i, row in enumerate(rows, start)
        )
        return _seal(root / f"{name}.audit.jsonl", raw)

    def reads(name: str, roles: str, start: int) -> str:
        rows: list[dict[str, object]] = []
        for role in roles.split():
            token = uuid4().hex
            for outcome in ("issued", "verified"):
                rows.append(
                    dict[str, object](
                        scope=name,
                        role=role,
                        operation="readback",
                        ticket=token,
                        result=outcome,
                    )
                )
        return log(name, rows, start)

    old = root / f"{key}.audit.jsonl"
    rows = [json.loads(line) for line in old.read_bytes().splitlines()]
    assert len(rows) == 14
    if fault == "truncated":
        rows.pop()
    if fault == "appended":
        rows.extend(rows[:2])
    journal = log(key, rows, 1)
    check, back = digest("stop cut"), digest("return cut")
    original_decision = digest("first authorization")
    events = [str(uuid4()), str(uuid4())]
    if fault == "duplicate_event":
        events[1] = events[0]
    plan = dict(
        scope=key,
        from_utc=at(0),
        until=at(3600),
        plan_receipt=original.safety_receipt,
        fee=original.fee_receipt,
        decision=original_decision,
        predecessor=original.revision,
        successor=original.successor,
        control_receipt_keys=events,
    )
    if fault == "wrong_plan":
        plan["plan_receipt"] = digest("unrelated plan")
    pins = [digest("pause event"), digest("return event")]
    held = dict(
        end=at(20),
        catalog=original.revision,
        fee=original.fee_receipt,
        online=True,
        eligible=False,
        upgrade_absent=True,
        n=1,
        revision=337,
        control=digest("paused"),
        book=digest("accounting"),
        preserved=digest("history"),
        event_pins=pins[:1],
    )
    if fault == "repeated_pin":
        pins[1] = pins[0]
    restored = dict(
        held,
        end=at(34),
        n=2,
        revision=338,
        event_pins=pins,
        control=held["control"] if fault == "same_control" else digest("restored"),
    )
    last = dict(restored, end=at(38))
    if fault == "ledger":
        last["book"] = digest("changed ledger")
    stopped = dict(
        old=key,
        scope=check,
        prior=journal,
        receipt=reads(check, "Owner", 20),
        result=held,
    )
    release = digest("release")
    prefix = f"return-{key}"
    status = dict(held, end=at(30))
    ready = save(f"{prefix}-ready", dict(scope=back, status=status, release=release))
    permit = save(
        prefix,
        dict(
            action="restore",
            role="Operator",
            scope=key,
            decision=original_decision,
            event=digest(events[0 if fault == "wrong_event" else 1]),
            release=release,
            ticket=rows[0]["ticket"] if fault == "reused_ticket" else uuid4().hex,
            read=ready,
            old=held["control"],
            new=restored["control"],
            end=at(45),
        ),
    )
    state = "commit_acknowledged_readback_required"
    if fault == "lost_ack":
        state = "unknown"
    stamp = at(34 if fault == "late_ack" else 33.5)
    attempt = dict(scope=back, state=state, when=stamp)
    final = dict(
        scope=back,
        journal=reads(back, "Owner Operator Owner Operator Owner", 30),
        prior=permit,
        read=digest(restored),
        final=last,
    )
    return FollowOnReturn(
        previous=key,
        plan=save(f"{key}-plan", plan),
        journal=journal,
        stop=save(f"stopped-{key}", stopped),
        ready=ready,
        permit=permit,
        attempt=save(f"{prefix}-attempt", attempt),
        confirmed=save(f"{prefix}-confirmed", restored),
        final=save(f"{prefix}-final", final),
        original_decision=original_decision,
        successor_decision=digest("successor authorization"),
        history=digest(asdict(_plan(Transition()).history)),
        current_fee=FEES,
        audit=digest("three fresh reads"),
    )


def test_one_fixed_followon_claim(tmp_path: Path) -> None:
    proof = _prior(tmp_path)
    (old,) = tmp_path.glob("*.upgrade")
    slot = old.with_suffix(".reconciled-upgrade")
    other = replace(proof, successor_decision=digest("competing authorization"))
    first = _register(tmp_path, proof)
    second = _register(tmp_path, other)
    assert first.scope.key != second.scope.key
    for candidate in (first, second):
        _prechecks(candidate)
    assert not slot.exists()
    first.claim_upgrade(TARGET, _AFTER.revision)
    for candidate in (first, second):
        with pytest.raises(Denied):
            candidate.claim_upgrade(TARGET, _AFTER.revision)
    _register(tmp_path, other, reject=True)
    assert slot.read_bytes() == first.scope.key.encode()
    assert old.read_bytes() == proof.previous.encode()


@pytest.mark.parametrize(
    "fault",
    [
        "wrong_plan",
        "wrong_decision",
        "wrong_event",
        "late_ack",
        "truncated",
        "appended",
        "duplicate_event",
        "repeated_pin",
        "same_control",
        "reused_ticket",
        "lost_ack",
        "ledger",
        "unconfirmed",
        "wrong_history",
        "wrong_fee",
        "completed",
    ],
)
def test_followon_rejects_invalid_restoration(tmp_path: Path, fault: str) -> None:
    proof = _prior(tmp_path, fault)
    if fault == "wrong_decision":
        proof = replace(proof, original_decision=digest("other decision"))
    if fault == "unconfirmed":
        (tmp_path / f"return-{proof.previous}-confirmed.json").unlink()
    if fault == "wrong_history":
        proof = replace(proof, history=digest("unrelated history"))
    if fault == "wrong_fee":
        proof = replace(proof, current_fee=digest("other fee"))
    if fault == "completed":
        (tmp_path / f"{proof.previous}-verified.json").write_bytes(b"{}")
    _register(tmp_path, proof, reject=True)
    assert not list(tmp_path.glob("*.reconciled-upgrade"))
    (old,) = tmp_path.glob("*.upgrade")
    assert old.read_bytes() == proof.previous.encode()


def test_followon_rejects_generic_recovery_before_read(tmp_path: Path) -> None:
    proof = _prior(tmp_path)
    wrong = Reconciliation(
        proof.previous,
        proof.journal,
        proof.stop,
        proof.ready,
        proof.permit,
        proof.final,
        proof.successor_decision,
        proof.audit,
    )
    _register(tmp_path, wrong, reject=True)
    assert not list(tmp_path.glob("*.reconciled-upgrade"))


def test_followon_rechecks_original_after_registration(tmp_path: Path) -> None:
    proof = _prior(tmp_path)
    auth = _register(tmp_path, proof)
    _prechecks(auth)
    path = tmp_path / f"{proof.previous}.audit.jsonl"
    with path.open("ab") as stream:
        stream.write(b"{}\n")
    with pytest.raises(Denied):
        auth.claim_upgrade(TARGET, _AFTER.revision)
    assert not list(tmp_path.glob("*.reconciled-upgrade"))
    assert not auth.followon_bound
