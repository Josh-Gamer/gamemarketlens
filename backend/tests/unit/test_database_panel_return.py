"""Synthetic, file-backed SC171 recovery through the real one-shot claim path."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_hosting import Verified
from tools.database_migration import (
    Coordinator,
    Observation,
    PanelBlocksUpgrade,
    adapter_pin,
)
from tools.database_panel_return import PanelReturn
from tools.database_plan import Authority, Purpose, digest

if TYPE_CHECKING:
    import test_database_plan as plans
else:
    from tests.unit import test_database_plan as plans


_TRACE = (
    b"write once pause synthetic\n"
    b"outcome Migration wait=30s unknown SQLSTATE=- sql_started=False "
    b"stage=connect cause=unknown preflight=3ms dns=1ms preflight=11ms connect=99ms\n"
    b"independent observation only unknown no further actions\n"
)
_COST = dict(enabled=False, active_count=1, held_units=4 * UNIT)
_PAUSED = dict(accepting=False, claiming=False)


class _Panel(plans.Transition):
    async def observe(self, role: Role, until: datetime) -> Observation:
        _, step = self.auth.in_flight(plans.TARGET, role, until)
        if step == "quiescent":
            ticket = self.auth.issue(
                plans.TARGET, Role.OWNER, Purpose.MIGRATE, until, "audit_read"
            )
            self.auth.finish(ticket, Outcome.OK)
        if step == "reconcile" and self.fault == "dial":
            raise Denied
        return await super().observe(role, until)

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> Verified | None:
        if action == "upgrade":
            if self.fault == "dial":
                raise ConnectionResetError("synthetic dial failure")
            self.auth.bind_panel_blocks(plans.TARGET, ticket, until)
        result = await super().change(action, ticket, previous, until)
        if action == "pause":
            self.row = replace(self.row, controls=digest([_COST, _PAUSED]))
        return result


def _plan(writer: _Panel) -> PanelBlocksUpgrade:
    base = plans.hosted(plans.PANEL_INLINE, plans.PANEL_BLOCKS, adapter_pin(writer))
    plan = plans._panel_plan(base, "SC171", digest("seal"), digest("closure"))
    assert isinstance(plan, PanelBlocksUpgrade)
    preview = replace(plan.preview, owner=UUID(int=1))
    if writer.fault != "dial":
        fresh = uuid4().hex
        preview = replace(
            preview,
            seal=digest(["seal", fresh]),
            release=digest(["release", fresh])[:40],
            history=digest(["history", fresh]),
            projection=digest(["projection", fresh]),
        )
    return replace(plan, paused_controls=digest([_COST, _PAUSED]), preview=preview)


def _image(restored: bool, end: str) -> dict[str, Any]:
    held = dict(_PAUSED, revision=7)
    queue = dict(revision=8, accepting=True, claiming=True) if restored else held
    events = [dict(queue=held, id=digest("pause"))]
    if restored:
        events.append(dict(queue=queue, id=digest("restore")))
    tables = {
        k: [1, digest([k, restored])]
        for k in ("product_queue_control", "research_cost_control")
    }
    tables["product_job_events"] = [len(events), digest(events)]
    stable = (
        "acl roles grants data history checks proof studies lookup "
        "provider stopped event_history scanner_policy cycle meter"
    )
    return dict(
        **{k: digest(k) for k in stable.split()},
        schedule="2026-01-01T00:00:00+00:00",
        end=end,
        catalog=asdict(plans.PANEL_INLINE),
        interruption=dict(panel=dict(evaluation_panel_isolations=[3, digest("held")])),
        previews=dict(new=None),
        control=dict(queue=queue, cost=dict(_COST, enabled=restored)),
        ledger=dict(
            queue=[queue["revision"], restored, restored],
            site=[_COST["held_units"], restored],
        ),
        events=events,
        tables=tables,
        peers=[
            dict(peers=int(restored), changes=0, in_tx=0, new_connections=0, not_idle=0)
        ]
        * 2,
        fee_enabled=True,
    )


def _seal(path: Path, data: bytes) -> str:
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def returned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> PanelReturn:
    if hasattr(request, "param"):
        monkeypatch.setitem(_COST, "held_units", request.param)
    writer = _Panel("dial")
    plan = _plan(writer)
    start = datetime.now(UTC) - timedelta(minutes=5)
    prior = replace(
        plans.scope(),
        goal="GameMarketLens/Goal-3",
        environment="neon-production",
        revision=plan.before.revision,
        contract=plan.before.contract,
        safety_receipt=plan.receipt(),
        valid_from=start,
        valid_until=start + timedelta(hours=1),
    )
    original = tmp_path / "first.jsonl"
    writer.row = replace(writer.row, catalog=plan.before)
    writer.auth = Authority(prior, original)
    run = Coordinator(plans.TARGET, writer.auth, plan, writer, scope_pin=prior.key)
    with pytest.raises(Denied):
        asyncio.run(run.run())
    assert writer.auth.revoked and writer.writes == ["pause", "suspend"]
    assert run.uncertain == "upgrade" and not writer.auth.panel_blocks_bound

    def at(second: int) -> str:
        return (start + timedelta(seconds=second)).isoformat()

    def record(key: str, label: str, data: object) -> str:
        return _seal(tmp_path / f"{key}-{label}.json", json.dumps(data).encode())

    # Replay the actual nested journal on the synthetic evidence clock.
    rows = [json.loads(line) for line in original.read_bytes().splitlines()]
    assert len(rows) == 24
    journal = b"".join(
        json.dumps(dict(row, utc=at(i))).encode() + b"\n" for i, row in enumerate(rows)
    )
    payload = asdict(plan)
    payload["preview"]["cutoff"] = plan.preview.cutoff.isoformat()
    for key in ("owner", "study", "task"):
        payload["preview"][key] = str(payload["preview"][key])
    assert digest(payload) == prior.safety_receipt
    old = prior.key
    restored = digest("separate restoration scope")
    previous = dict(
        scope=old, plan=payload, from_utc=at(0), until=prior.valid_until.isoformat()
    )
    ack = dict(
        ack=True, when=at(30), state="commit_acknowledged_readback_required", xid="123"
    )
    return PanelReturn(
        previous=old,
        plan=record(old, "plan", previous),
        journal=_seal(tmp_path / f"{old}.audit.jsonl", journal),
        quiescent=record(old, "quiescent", _image(False, at(19))),
        readback=record(old, "reconcile", _image(False, at(23))),
        restoration=restored,
        attempt=record(restored, "attempt", ack),
        result=record(restored, "result", _image(True, at(31))),
        final=record(restored, "final", _image(True, at(32))),
        decision=digest("separate approval"),
        evidence=digest("independent observations"),
        recovery=plan.recovery,
        transport=hashlib.sha256(_TRACE).hexdigest(),
        transcript=_TRACE,
    )


def _run(root: Path, proof: PanelReturn, *, pin: PanelReturn | None = None) -> str:
    writer = _Panel()
    plan = replace(_plan(writer), recovery=digest(asdict(pin or proof)))
    auth = writer.bind(root / f"{uuid4()}.jsonl", plan)
    try:
        flow = Coordinator(
            plans.TARGET,
            auth,
            plan,
            writer,
            scope_pin=auth.scope.key,
            reconciliation=proof,
        )
        result = asyncio.run(flow.run())
    except Denied:
        assert not writer.writes and not auth.panel_blocks_bound
        raise
    assert result.connections == 10 and auth.revoked and auth.panel_blocks_bound
    assert writer.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
    assert writer.row.catalog == plans.PANEL_BLOCKS
    return auth.scope.key


def test_one_successor_across_plans(tmp_path: Path, returned: PanelReturn) -> None:
    (original,) = tmp_path.glob("*.upgrade")
    assert original.read_bytes() == returned.previous.encode()
    changed = replace(returned, decision=digest("other approval"), transcript=_TRACE)
    with pytest.raises(Denied):
        _run(tmp_path, changed, pin=returned)
    slot = original.with_suffix(".reconciled-upgrade")
    assert not slot.exists()
    successor = _run(tmp_path, returned)
    for proof in (returned, changed):
        with pytest.raises(Denied):
            _run(tmp_path, proof)
    assert slot.read_bytes() == successor.encode()
    assert original.read_bytes() == returned.previous.encode()


@pytest.mark.parametrize("returned", [3 * UNIT, 5 * UNIT], indirect=True)
def test_wrong_hold_despite_consistent_controls(
    tmp_path: Path, returned: PanelReturn
) -> None:
    # Plan, paused controls and both restored images agree on the wrong amount.
    with pytest.raises(Denied):
        _run(tmp_path, returned)
    assert not list(tmp_path.glob("*.reconciled-upgrade"))


@pytest.mark.parametrize(
    ("field", "source"),
    [
        ("predecessor_seal", ""),
        ("closure_decision", ""),
        ("owner", ""),
        ("ledger", ""),
        ("study", "study"),
        ("task", "task"),
        ("task", "study"),
        ("study", "task"),
        ("release", "release"),
        *(
            (key, old)
            for key in ("seal", "history", "projection")
            for old in ("seal", "history", "projection")
        ),
    ],
)
def test_misbound_transfer_rejected_before_first_read(
    tmp_path: Path, returned: PanelReturn, field: str, source: str
) -> None:
    writer = _Panel()
    plan = replace(_plan(writer), recovery=digest(asdict(returned)))
    previous = json.loads((tmp_path / f"{returned.previous}-plan.json").read_bytes())
    if field in {"predecessor_seal", "closure_decision"}:
        altered: dict[str, Any] = {field: digest("wrong binding")}
        plan = replace(plan, **altered)
    else:
        if source:
            value = previous["plan"]["preview"][source]
            if field in {"study", "task"}:
                value = UUID(value)
        else:
            value = uuid4() if field == "owner" else digest("wrong ledger")
        assert value != getattr(plan.preview, field)
        plan = replace(plan, preview=replace(plan.preview, **{field: value}))
    auth = writer.bind(tmp_path / "misbound.jsonl", plan)
    # Each candidate is valid in isolation. The transfer must still fail.
    plan.validate(auth)
    with pytest.raises(Denied):
        Coordinator(
            plans.TARGET,
            auth,
            plan,
            writer,
            scope_pin=auth.scope.key,
            reconciliation=returned,
        )
    assert not auth.events and not writer.reads and not writer.writes
    assert not list(tmp_path.glob("*.reconciled-upgrade"))
    (original,) = tmp_path.glob("*.upgrade")
    assert original.read_bytes() == returned.previous.encode()


@pytest.mark.parametrize(
    "field",
    ["previous", "journal", "plan", "final", "restoration"],
)
def test_reject_misbound_proof(
    tmp_path: Path, returned: PanelReturn, field: str
) -> None:
    updates: dict[str, Any] = {field: digest("other")}
    bad = replace(returned, **updates, transcript=_TRACE)
    with pytest.raises(Denied):
        _run(tmp_path, bad)
    assert not list(tmp_path.glob("*.reconciled-upgrade"))


@pytest.mark.parametrize(
    "trace",
    [
        _TRACE.replace(b"sql_started=False", b"sql_started=True"),
        _TRACE.replace(b"stage=connect", b"stage=upgrade"),
        _TRACE.replace(b"SQLSTATE=-", b"SQLSTATE=57014"),
        _TRACE + b"write once upgrade synthetic\n",
        _TRACE + _TRACE,
        _TRACE.split(b"independent")[0],
    ],
)
def test_dial_failure_must_be_unambiguous(returned: PanelReturn, trace: bytes) -> None:
    with pytest.raises(Denied):
        replace(returned, transport=hashlib.sha256(trace).hexdigest(), transcript=trace)


@pytest.mark.parametrize(
    "fault",
    [
        "journal",
        "active_peer",
        "new_hold",
        "ack",
        "stale",
        "repeat_event",
        "changed_queue",
        "history",
        "isolation",
        "preview",
    ],
)
def test_reject_inconsistent_even_with_fresh_pins(
    tmp_path: Path, returned: PanelReturn, fault: str
) -> None:
    updates: dict[str, Any] = {}
    if fault == "journal":
        journal = tmp_path / f"{returned.previous}.audit.jsonl"
        raw = journal.read_bytes()
        assert raw.count(b"unknown") == 1
        updates["journal"] = _seal(journal, raw.replace(b"unknown", b"verified"))
    else:
        if fault in {"isolation", "preview"}:
            files = ["quiescent", "readback", "result", "final"]
        elif fault == "active_peer":
            files = ["readback"]
        elif fault == "ack":
            files = ["attempt"]
        else:
            files = ["final"]
        for field in files:
            prior = field in {"readback", "quiescent"}
            scope = returned.previous if prior else returned.restoration
            label = "reconcile" if field == "readback" else field
            path = tmp_path / f"{scope}-{label}.json"
            row = json.loads(path.read_bytes())
            match fault:
                case "active_peer":
                    row["peers"][1]["peers"] = 1
                case "new_hold":
                    row["control"]["cost"]["held_units"] += 1
                case "ack":
                    row["ack"] = False
                case "stale":
                    row["end"] = "2020-01-01T00:00:00+00:00"
                case "repeat_event":
                    row["events"][1]["id"] = row["events"][0]["id"]
                case "changed_queue":
                    row["control"]["queue"]["claiming"] = False
                case "history":
                    row["history"] = digest("different history")
                case "isolation":
                    row["interruption"]["panel"]["evaluation_panel_isolations"][0] += 1
                case "preview":
                    row["previews"]["new"] = digest("unexpected preview")
                case _:
                    pytest.fail("missing mutation")
            updates[field] = _seal(path, json.dumps(row).encode())
    bad = replace(returned, **updates, transcript=_TRACE)
    assert bad != returned
    with pytest.raises(Denied):
        _run(tmp_path, bad)
    (original,) = tmp_path.glob("*.upgrade")
    assert not original.with_suffix(".reconciled-upgrade").exists()
    assert original.read_bytes() == returned.previous.encode()
