"""Exercise SC187 interrupted maintenance using only local synthetic evidence."""

import hashlib
import json
from contextlib import nullcontext
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from test_database_panel_return import _seal
from test_database_plan import FEES, TARGET, Transition, scope
from test_followon_return import _prechecks
from test_standing_successions_control import _AFTER, _plan

from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_migration import Coordinator
from tools.database_plan import Authority, Purpose, digest
from tools.database_reconciliation import Reconciliation
from tools.database_succession_return import SuccessionReturn


def _register(
    root: Path,
    proof: SuccessionReturn | Reconciliation | None = None,
    *,
    reject: bool = False,
    offset: int = 0,
) -> Authority:
    writer = Transition()
    plan = _plan(writer)
    if proof is not None:
        plan = replace(plan, recovery=digest(asdict(proof)))
    start = datetime.now(UTC) - timedelta(minutes=1 if proof else 6, seconds=offset)
    selected = replace(
        scope(),
        goal="GameMarketLens/Goal-3",
        environment="neon-production",
        revision=plan.before.revision,
        contract=plan.before.contract,
        safety_receipt=plan.receipt(),
        fee_receipt=FEES if proof else digest("prior fees"),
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


def _interrupted(root: Path) -> Authority:
    auth = _register(root)
    _prechecks(auth)
    auth.claim_upgrade(TARGET, _AFTER.revision)
    until = auth.scope.valid_until
    for step, outcome in (
        ("pause", Outcome.ACK),
        ("drain", Outcome.OK),
        ("suspend", Outcome.ACK),
        ("quiescent", Outcome.OK),
        ("upgrade", Outcome.UNKNOWN),
        ("reconcile", Outcome.DENIED),
    ):
        ticket = auth.issue(
            TARGET, auth.upgrade_roles[step], Purpose.MIGRATE, until, step
        )
        if step == "quiescent":
            audit = auth.issue(TARGET, Role.OWNER, Purpose.MIGRATE, until, "audit_read")
            auth.finish(audit, Outcome.OK)
        auth.finish(ticket, outcome)
    auth.revoke()
    return auth


def _prior(root: Path, fault: str = "") -> SuccessionReturn:
    """Alter individual facts before sealing so bad evidence has matching hashes."""
    original = _interrupted(root).scope
    key = original.key
    prefix = f"sc187-intake-only-{key}"
    offline, back, fresh = map(digest, ("conservation", "return", "new preflight"))
    history = asdict(_plan(Transition()).history)
    decision = digest("original decision")
    ids = [str(uuid4()), str(uuid4())]
    events = [hashlib.sha256(v.encode("ascii")).hexdigest() for v in ids]

    def at(seconds: float) -> str:
        return (original.valid_from + timedelta(seconds=seconds)).isoformat()

    def save(name: str, data: object) -> str:
        raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
        return _seal(root / f"{name}.json", raw)

    def log(name: str, rows: list[dict[str, Any]], start: int) -> str:
        raw = b"".join(
            json.dumps(dict(row, utc=at(i))).encode() + b"\n"
            for i, row in enumerate(rows, start)
        )
        return _seal(root / f"{name}.audit.jsonl", raw)

    def reads(name: str, roles: str, start: int) -> str:
        records: list[dict[str, Any]] = []
        for role in roles.split():
            token = uuid4().hex
            for result in ("issued", "verified"):
                records.append(
                    dict(
                        scope=name,
                        role=role,
                        ticket=token,
                        operation="readback",
                        result=result,
                    )
                )
        return log(name, records, start)

    path = root / f"{key}.audit.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert len(rows) == 24
    assert [rows[i]["result"] for i in (21, 23)] == ["unknown", "denied"]
    if fault == "prior_ack":
        rows[21]["result"] = "driver_ack"
    journal = log(key, rows, 1)
    plan = dict(
        scope=key,
        decision=decision,
        predecessor=original.revision,
        successor=original.successor,
        plan_receipt=original.safety_receipt,
        preflight=digest("previous preflight"),
        from_utc=at(0),
        until=at(3600),
        fee=original.fee_receipt,
        control_receipt_keys=ids,
    )
    catalog = dict(revision=original.revision, contract=original.contract)

    def state(revision: int) -> dict[str, Any]:
        on = revision == 366
        count = 2 if on else 1
        return dict(
            catalog=catalog,
            control=dict(
                queue=dict(revision=revision, accepting=on, claiming=on),
                cost=dict(enabled=on, active_count=0, held_units=0),
            ),
            ledger=dict(queue=[revision, on, on], site=["1851736875", on]),
            events=[dict(id=v) for v in events[:count]],
        )

    stopped = state(365)
    restored = state(366)
    common = dict(
        fees=original.fee_receipt,
        books=digest("books"),
        history=digest("closed history"),
        journal=history["journal"],
        complete=history["journal"],
        baseline=digest("preserved"),
    )
    abort = save(
        f"{key}-observation-reconcile",
        dict(
            **common,
            step="reconcile",
            action="upgrade",
            scope=key,
            authority=original.safety_receipt,
            transaction="in progress" if fault == "transaction" else "aborted",
            disposition="stop",
            corroboration="unknown" if fault == "unconfirmed" else "abort_and_preimage",
            state=stopped,
            end=at(22.5),
        ),
    )
    confirmations = [digest(label) for label in ("first", "ready", "final")]

    def cut(step: str, start: int, image: dict[str, Any]) -> dict[str, Any]:
        return dict(
            **common,
            scope=offline if step == "conservation" else back,
            step=step,
            state=image,
            start=at(start + 0.1),
            end=at(start + 0.8),
            connection_pin=digest(["connection", step]),
            new_charge_nano=0,
            unresolved_nano=1_530_456_000,
        )

    held = cut("conservation", 30, stopped)
    held.update(
        previous=abort,
        journal_pin=reads(offline, "Owner", 30),
        read_pin=confirmations[0],
    )
    conservation = save(f"{prefix}-conservation", held)
    ready = cut("readiness", 40, stopped)
    ready.update(previous=conservation, read_pin=confirmations[1])
    ready_pin = save(f"{prefix}-ready", ready)
    token = rows[0]["ticket"] if fault == "reused_ticket" else uuid4().hex
    permit = save(
        prefix,
        dict(
            scope=back,
            parent=key,
            action="restore",
            role="Operator",
            revision=original.revision,
            read=ready_pin,
            decision=decision,
            event=events[0 if fault == "wrong_event" else 1],
            ticket=token,
            end=at(70),
            old=digest(stopped["control"]),
            new=digest(restored["control"]),
        ),
    )
    ack = "commit_acknowledged_readback_required"
    attempt = save(
        f"{prefix}-attempt",
        dict(
            scope=back,
            claim=permit,
            state="unknown" if fault == "lost_ack" else ack,
            ticket_pin=digest(UUID(token).hex),
            when=at(44 if fault == "late_ack" else 43.5),
        ),
    )
    switches = cut("switches", 46, restored)
    switches.update(previous=ready_pin, attempt=attempt)
    if fault == "charge":
        switches["new_charge_nano"] = 1
    switch_pin = save(f"{prefix}-switches", switches)
    final = cut("final", 48, restored)
    final.update(
        previous=switch_pin,
        previous_audit=journal,
        claim=permit,
        closed=at(50),
        readbacks=confirmations,
        read_pin=confirmations[2],
        journal_pin=reads(back, "Owner Operator Operator Owner Owner", 40),
    )
    if fault == "missing_readback":
        final["readbacks"] = confirmations[:2]
    if fault == "shared_connection":
        final["connection_pin"] = held["connection_pin"]
    final_pin = save(f"{prefix}-final", final)
    roles = "Owner Owner Migration Operator"
    if fault == "roles":
        roles = "Owner Owner Operator Migration"
    audit = reads(fresh, roles, 60)
    snapshot = save(
        f"preflight-{fresh}",
        dict(
            read_only=True,
            scope=fresh,
            tickets=audit,
            before=at(48.8 if fault == "stale_cut" else 60.5),
            after=at(62.5),
            catalog=catalog,
            history=history,
            operator=restored["control"],
            ledger=stopped["ledger"] if fault == "old_ledger" else restored["ledger"],
            assessed=0 if fault == "lost_risk" else 1_530_456_000,
            held=0,
        ),
    )
    return SuccessionReturn(
        previous=key,
        plan=save(f"{key}-plan", plan),
        journal=journal,
        aborted=abort,
        conservation=conservation,
        ready=ready_pin,
        permit=permit,
        attempt=attempt,
        switches=switch_pin,
        final=final_pin,
        original_decision=decision,
        successor_decision=digest("single successor"),
        history=digest(history),
        current_fee=FEES,
        preflight=fresh,
        snapshot=snapshot,
        audit=audit,
    )


def test_only_one_successor_preserves_the_unknown_upgrade(tmp_path: Path) -> None:
    proof = _prior(tmp_path)
    (claim,) = tmp_path.glob("*.upgrade")
    slot = claim.with_suffix(".reconciled-upgrade")
    journal = tmp_path / f"{proof.previous}.audit.jsonl"
    original = journal.read_bytes()
    first = _register(tmp_path, proof)
    second = _register(tmp_path, proof, offset=5)
    assert first.scope.key != second.scope.key
    for auth in (first, second):
        _prechecks(auth)
    assert not slot.exists()
    first.claim_upgrade(TARGET, _AFTER.revision)
    for auth in (first, second):
        with pytest.raises(Denied):
            auth.claim_upgrade(TARGET, _AFTER.revision)
    _register(tmp_path, proof, reject=True, offset=10)
    assert slot.read_bytes() == first.scope.key.encode()
    assert claim.read_bytes() == proof.previous.encode()
    assert journal.read_bytes() == original


@pytest.mark.parametrize(
    "fault",
    [
        "prior_ack",
        "transaction",
        "unconfirmed",
        "reused_ticket",
        "wrong_event",
        "lost_ack",
        "late_ack",
        "charge",
        "shared_connection",
        "missing_readback",
        "roles",
        "stale_cut",
        "old_ledger",
        "lost_risk",
    ],
)
def test_rejects_inconsistent_evidence_before_reads(tmp_path: Path, fault: str) -> None:
    proof = _prior(tmp_path, fault)
    _register(tmp_path, proof, reject=True)
    assert not list(tmp_path.glob("*.reconciled-upgrade"))


def test_rejects_generic_recovery_and_mismatched_history(tmp_path: Path) -> None:
    proof = _prior(tmp_path)
    other = Reconciliation(
        proof.previous,
        proof.journal,
        proof.aborted,
        proof.ready,
        proof.permit,
        proof.final,
        proof.successor_decision,
        proof.audit,
    )
    _register(tmp_path, other, reject=True)
    _register(tmp_path, replace(proof, history=digest("unrelated")), reject=True)
    wrong_fee = replace(proof, current_fee=digest("other fees"))
    _register(tmp_path, wrong_fee, reject=True)
    assert not list(tmp_path.glob("*.reconciled-upgrade"))


def test_rechecks_fresh_audit_before_pause(tmp_path: Path) -> None:
    proof = _prior(tmp_path)
    auth = _register(tmp_path, proof)
    _prechecks(auth)
    path = tmp_path / f"{proof.preflight}.audit.jsonl"
    with path.open("ab") as stream:
        stream.write(b"{}\n")
    with pytest.raises(Denied):
        auth.claim_upgrade(TARGET, _AFTER.revision)
    assert not list(tmp_path.glob("*.reconciled-upgrade"))
    assert not auth.standing_successions_bound
