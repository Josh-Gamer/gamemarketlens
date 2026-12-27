"""One successor after a restored SC170 suspension, without a second upgrade."""

from __future__ import annotations

import asyncio
import hashlib
import json
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_hosting import Verified
from tools.database_migration import Coordinator, Observation
from tools.database_panel_quiescence import PanelQuiescenceReturn
from tools.database_panel_return import PanelReturn
from tools.database_plan import Authority, Purpose, digest

if TYPE_CHECKING:
    import test_database_panel_return as sample
    import test_database_plan as plans
else:
    from tests.unit import test_database_panel_return as sample
    from tests.unit import test_database_plan as plans

prior_case = sample.returned
_OLD_EVENT = str(UUID(int=1, version=4))


def _closed(role: bytes) -> bytes:
    return (
        b"read boundary ('callback', 'verified_closed', 'attempts', 6, 'returned', "
        b"6, 'rollback', 'idle_confirmed', 'observations', "
        b"'cursor_only_not_delivery_proof')\n"
        b"fresh closed " + role + b" wait=30s verified SQLSTATE=- "
        b"stage_sql_hint=True stage=rollback cause=verified synthetic\n"
    )


_TRACE = (
    b"".join(
        _closed(role)
        for role in (b"Owner", b"Migration", b"Owner", b"Operator", b"Owner")
    )
    + b"enter_write_fence ('pause', 'synthetic')\n"
    b"write status ('Operator', 'commit_acknowledged_readback_required', "
    b"'commit_acknowledged_readback_required Operator wait=30s driver_ack "
    b"SQLSTATE=- stage_sql_hint=True stage=commit cause=driver_ack synthetic')\n"
    + _closed(b"Owner")
    + b"pre_return_failure ('Owner', 'connect', 'no_business_sql', 'no_commit')\n"
    b"dial evidence ('Owner', 'connect', 'remaining_us', 70000001, "
    b"'last_completed', 'credential_access', 'observed_cursor_calls', 0, "
    b"'first=sqlalchemy orig=operational,conn=BAD,sqlstate=missing,hints=closed')\n"
    b"read boundary ('callback', 'not_entered', 'attempts', 0, 'returned', 0, "
    b"'rollback', 'not_called', 'observations', 'cursor_only_not_delivery_proof')\n"
    b"failure boundary ('driver_sql', 'not_connected', 'identity', 'not_entered', "
    b"'business', 'not_entered', 'commit', 'not_called', 'driver_completed', 0)\n"
    b"outcome Owner wait=30s unknown SQLSTATE=- stage_sql_hint=False "
    b"stage=connect cause=unknown\n"
)
_SITE = ["100", "200", str(4 * UNIT), 1]
_LEDGER = dict(
    by_owner=["owner", *_SITE],
    by_day=[2, "100", "200", str(4 * UNIT), 1, 0],
    site=_SITE,
    queue=[],
)


class _Hold(sample._Panel):
    async def observe(self, role: Role, until: datetime) -> Observation:
        _, step = self.auth.in_flight(plans.TARGET, role, until)
        if step == "quiescent":
            ticket = self.auth.issue(
                plans.TARGET, role, Purpose.MIGRATE, until, "audit_read"
            )
            self.auth.finish(ticket, Outcome.DENIED)
            raise Denied
        return await super().observe(role, until)

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> Verified | None:
        return await super().change(action, ticket, previous, until)


def _event(key: str) -> str:
    return hashlib.sha256(key.encode("ascii")).hexdigest()


@pytest.fixture
def receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> PanelQuiescenceReturn:
    # Exercise both spent slots through their real coordinator paths.
    original = sample._image

    def image(restored: bool, end: str) -> dict[str, Any]:
        state = original(restored, end)
        state["events"][0]["queue"]["revision"] = 327
        state["control"]["queue"]["revision"] = 327 + restored
        if restored:
            state["events"][-1]["id"] = _event(_OLD_EVENT)
        state["tables"]["product_job_events"][1] = digest(state["events"])
        state["checks"] = dict(busy_days=2)
        state["interruption"]["closed"] = digest("closure")
        state["supplement"] = digest("frozen")
        state["ledger"] = dict(
            _LEDGER,
            site=[*_SITE, restored],
            queue=[327 + restored, restored, restored],
        )
        return state

    monkeypatch.setattr(plans, "FEES", digest(_LEDGER))
    monkeypatch.setattr(sample, "_image", image)
    prior: PanelReturn = request.getfixturevalue("prior_case")
    writer = _Hold()
    plan = replace(sample._plan(writer), recovery=digest(asdict(prior)))
    start = datetime.now(UTC) - timedelta(minutes=3)
    scope = replace(
        writer.bind(tmp_path / "synthetic.jsonl", plan).scope,
        valid_from=start,
        valid_until=start + timedelta(hours=1),
    )
    path = tmp_path / f"{scope.key}.audit.jsonl"
    writer.auth = Authority(scope, path)
    flow = Coordinator(
        plans.TARGET,
        writer.auth,
        plan,
        writer,
        scope_pin=scope.key,
        reconciliation=prior,
    )
    with pytest.raises(Denied):
        asyncio.run(flow.run())
    assert writer.auth.revoked and writer.writes == ["pause", "suspend"]
    assert not writer.auth.panel_blocks_bound

    def at(seconds: float) -> str:
        return (start + timedelta(seconds=seconds)).isoformat()

    def record(name: str, data: object) -> str:
        return sample._seal(tmp_path / f"{name}.json", json.dumps(data).encode())

    def journal(file: Path, rows: list[dict[str, Any]], offset: int) -> str:
        return sample._seal(
            file,
            b"".join(
                json.dumps(dict(row, utc=at(i))).encode() + b"\n"
                for i, row in enumerate(rows, offset)
            ),
        )

    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert len(rows) == 20 and not any(r["operation"] == "upgrade" for r in rows)
    body = asdict(plan)
    body["preview"]["cutoff"] = plan.preview.cutoff.isoformat()
    for field in ("owner", "study", "task"):
        body["preview"][field] = str(body["preview"][field])
    assert digest(body) == scope.safety_receipt
    # Propagate event faults through all later images, permits and digests.
    fault: str = getattr(request, "param", "")
    pause = _OLD_EVENT if fault == "reuse_pause" else str(uuid4())
    resume = _OLD_EVENT if fault == "reuse_return" else str(uuid4())
    pause_time = {"early": -240, "late": 14}.get(fault, 11)
    total = {"reversed": 1, "skip": 4}.get(fault, 3)
    history = dict(
        plan=body,
        scope=scope.key,
        from_utc=at(0),
        until=scope.valid_until.isoformat(),
        control_receipt_keys=[pause, str(uuid4())],
    )
    previous = image(True, at(0))
    drain = image(False, at(13))
    drain["control"]["queue"]["revision"] = 329
    drain["ledger"]["queue"][0] = 329
    drain["peers"] = previous["peers"]
    drain["events"][0].update(id=_event(pause), date=at(pause_time))
    drain["event_history"] = previous["tables"]["product_job_events"]
    drain["tables"]["product_job_events"] = [total, digest(drain["events"])]
    returned = dict(drain, end=at(26.5))
    result = deepcopy(drain)
    result["end"] = at(30.5)
    result["control"] = previous["control"]
    resumed = result["control"]["queue"]
    resumed["revision"] = 330
    result["ledger"]["queue"] = [330, True, True]
    result["ledger"]["site"][-1] = True
    result["events"].append(dict(id=_event(resume), queue=resumed, date=at(29.5)))
    result["tables"] = previous["tables"].copy()
    result["tables"]["product_job_events"] = [total + 1, digest(result["events"])]
    key = digest("return authorization")
    read_start = start + timedelta(seconds=25)
    read = replace(
        scope,
        purpose=Purpose.READ,
        roles=(Role.OWNER, Role.OPERATOR),
        valid_from=read_start,
        valid_until=read_start + timedelta(minutes=12),
        safety_receipt=key,
    )
    reads = []
    for i in range(5):
        ticket = uuid4().hex
        for outcome in ("issued", "verified"):
            reads.append(
                dict(
                    scope=read.key,
                    operation="readback",
                    ticket=ticket,
                    role=read.roles[i % 2],
                    result=outcome,
                )
            )
    cut = record(f"{key}-returned", returned)
    permit = dict(
        scope=key,
        prior=scope.key,
        ticket=str(uuid4()),
        event=resume,
        read=cut,
        old=digest(drain["control"]),
        desired=digest(result["control"]),
        deadline=at(129),
    )
    ack = dict(
        ack=True, when=at(29.5), state="commit_acknowledged_readback_required", xid="2"
    )
    return PanelQuiescenceReturn(
        prior=prior,
        previous=scope.key,
        plan=record(f"{scope.key}-plan", history),
        journal=journal(path, rows, 0),
        drain=record(f"{scope.key}-drain", drain),
        restoration=key,
        readback=cut,
        attempt=record(f"{key}-attempt", ack),
        result=record(f"{key}-result", result),
        final=record(f"{key}-final", dict(result, end=at(34.5))),
        restore_start=at(25),
        restore_journal=journal(tmp_path / f"{read.key}.audit.jsonl", reads, 26),
        restore_permit=record(
            digest([scope.key, "single-return-to-328-settings"]), permit
        ),
        decision=digest("next decision"),
        evidence=digest("observed return"),
        recovery=digest("new launcher"),
        transport=hashlib.sha256(_TRACE).hexdigest(),
        transcript=_TRACE,
    )


def _run(root: Path, proof: PanelQuiescenceReturn) -> str:
    writer = sample._Panel()
    plan = replace(sample._plan(writer), recovery=digest(asdict(proof)))
    auth = writer.bind(root / f"{uuid4()}.jsonl", plan)
    try:
        runner = Coordinator(
            plans.TARGET,
            auth,
            plan,
            writer,
            scope_pin=auth.scope.key,
            reconciliation=proof,
        )
        asyncio.run(runner.run())
    except Denied:
        assert not writer.writes and not auth.panel_blocks_bound
        raise
    assert writer.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
    assert auth.panel_blocks_bound and auth.revoked
    return auth.scope.key


def test_successor_only_once(tmp_path: Path, receipt: PanelQuiescenceReturn) -> None:
    (claim,) = tmp_path.glob("*.upgrade")
    second = claim.with_suffix(".reconciled-upgrade")
    new = claim.with_suffix(f".after-{receipt.previous}")
    assert not new.exists()
    key = _run(tmp_path, receipt)
    for decision in (receipt.decision, digest("other authorization")):
        with pytest.raises(Denied):
            _run(tmp_path, replace(receipt, decision=decision, transcript=_TRACE))
    assert claim.read_bytes() == receipt.prior.previous.encode()
    assert second.read_bytes() == receipt.previous.encode()
    assert new.read_bytes() == key.encode()


@pytest.mark.parametrize(
    "receipt",
    ["early", "late", "reversed", "skip", "reuse_pause", "reuse_return"],
    indirect=True,
)
def test_reject_inconsistent_event_chain(
    tmp_path: Path, receipt: PanelQuiescenceReturn
) -> None:
    with pytest.raises(Denied):
        _run(tmp_path, receipt)
    assert not list(tmp_path.glob("*.after-*"))


def test_conflicting_trace_even_when_repinned(receipt: PanelQuiescenceReturn) -> None:
    rows = _TRACE.splitlines(keepends=True)
    assert len(rows) == 19 and rows[10].startswith(b"enter_write_fence ")
    dial, boundary = rows[15], rows[17]
    assert dial.startswith(b"dial evidence ") and boundary.startswith(b"failure ")
    attempted, completed = b"'observed_cursor_calls', 0", b"'driver_completed', 0"
    for altered in (
        _TRACE.replace(dial, b""),
        _TRACE.replace(boundary, b""),
        _TRACE.replace(dial, dial * 2),
        _TRACE.replace(boundary, boundary * 2),
        _TRACE.replace(dial, b"") + dial,
        _TRACE.replace(b"dial evidence ('Owner'", b"dial evidence ('Operator'"),
        _TRACE.replace(b"'credential_access'", b"'unknown'"),
        _TRACE.replace(attempted, b""),
        _TRACE.replace(completed, b""),
        _TRACE.replace(attempted, b"'observed_cursor_calls', 'unknown'"),
        _TRACE.replace(completed, b"'driver_completed', None"),
        _TRACE.replace(attempted, b"'observed_cursor_calls', 1"),
        _TRACE.replace(completed, b"'driver_completed', 1"),
        _TRACE.replace(attempted, attempted + b", " + attempted),
        _TRACE.replace(completed, completed + b", " + completed),
        _TRACE.replace(b"'attempts', 0", b"'attempts', 1"),
        _TRACE.replace(b"'returned', 0", b"'returned', 1"),
        _TRACE + b"outcome Owner wait=30s verified\n",
        _TRACE + b"failure boundary ('driver_sql', 'connected')\n",
        _TRACE + b"enter_write_fence ('upgrade', 'synthetic')\n",
        _TRACE + _closed(b"Owner"),
        _TRACE.replace(b"'not_connected'", b"'connected'"),
        _TRACE.replace(b"'commit', 'not_called'", b"'commit', 'driver_ack'"),
        _TRACE.replace(b"'returned', 6", b"'returned', 5", 1),
        b"".join(rows[:10] + [rows[11], rows[10]] + rows[12:]),
        b"".join(rows[2:]),
        b"".join(rows[:-2] + [rows[-1], rows[-2]]),
    ):
        assert altered != _TRACE
        with pytest.raises(Denied):
            replace(
                receipt,
                transcript=altered,
                transport=hashlib.sha256(altered).hexdigest(),
            )


@pytest.mark.parametrize("slot", [".upgrade", ".reconciled-upgrade"])
def test_both_old_slots_required(
    tmp_path: Path, receipt: PanelQuiescenceReturn, slot: str
) -> None:
    (claim,) = tmp_path.glob("*.upgrade")
    claim.with_suffix(slot).write_bytes(digest("wrong scope").encode())
    with pytest.raises(Denied):
        _run(tmp_path, receipt)
    assert not receipt.after(claim).exists()


@pytest.mark.parametrize("source", ["study", "task", "history", "seal", "release"])
def test_transfer_rejects_reuse_before_first_read(
    tmp_path: Path, receipt: PanelQuiescenceReturn, source: str
) -> None:
    writer = sample._Panel()
    plan = replace(sample._plan(writer), recovery=digest(asdict(receipt)))
    path = tmp_path / f"{receipt.previous}-plan.json"
    reused = json.loads(path.read_bytes())["plan"]["preview"][source]
    target = source
    if source in {"study", "task"}:
        target, reused = "task", UUID(reused)
    elif source != "release":
        target = "projection"
    plan = replace(plan, preview=replace(plan.preview, **{target: reused}))
    auth = writer.bind(tmp_path / "mismatch.jsonl", plan)
    plan.validate(auth)
    with pytest.raises(Denied):
        Coordinator(
            plans.TARGET,
            auth,
            plan,
            writer,
            scope_pin=auth.scope.key,
            reconciliation=receipt,
        )
    assert not auth.events and not writer.reads and not writer.writes


@pytest.mark.parametrize(
    "fault",
    [
        "issued",
        "wrong_read_role",
        "ack",
        "restore_ticket",
        "queue",
        "duplicate",
        "day",
        "owner",
        "busy_days",
        "history",
        "preview",
        "active",
        "three",
        "five",
    ],
)
def test_reject_even_with_updated_pins(
    tmp_path: Path, receipt: PanelQuiescenceReturn, fault: str
) -> None:
    changes: dict[str, Any] = {}
    if fault in {"issued", "wrong_read_role"}:
        files = {
            hashlib.sha256(p.read_bytes()).hexdigest(): p
            for p in tmp_path.glob("*.audit.jsonl")
        }
        field = "journal" if fault == "issued" else "restore_journal"
        path = files[getattr(receipt, field)]
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        if fault == "issued":
            rows[-1]["operation"] = "upgrade"
        else:
            rows[-1]["role"] = "Operator"
        data = b"".join(json.dumps(r).encode() + b"\n" for r in rows)
        changes[field] = sample._seal(path, data)
    else:
        if fault == "ack":
            field = "attempt"
            path = tmp_path / f"{receipt.restoration}-attempt.json"
        elif fault == "restore_ticket":
            field = "restore_permit"
            key = digest([receipt.previous, "single-return-to-328-settings"])
            path = tmp_path / f"{key}.json"
        else:
            field = "final"
            path = tmp_path / f"{receipt.restoration}-final.json"
        state = json.loads(path.read_bytes())
        match fault:
            case "restore_ticket":
                state["prior"] = receipt.prior.previous
            case "ack":
                state["ack"] = False
            case "queue":
                state["control"]["queue"]["revision"] += 1
            case "duplicate":
                state["events"][-1]["id"] = state["events"][0]["id"]
            case "day":
                state["ledger"]["by_day"][3] = "0"
            case "owner":
                state["ledger"]["by_owner"][3] = "0"
            case "busy_days":
                state["checks"]["busy_days"] -= 1
            case "history":
                state["interruption"]["closed"] = digest("different closure")
            case "preview":
                state["previews"]["new"] = digest("unexpected preview")
            case "active":
                state["control"]["cost"]["active_count"] = 0
            case "three" | "five":
                count = 3 if fault == "three" else 5
                state["control"]["cost"]["held_units"] = count * UNIT
            case _:
                pytest.fail("unknown fixture")
        changes[field] = sample._seal(path, json.dumps(state).encode())
    bad = replace(receipt, **changes, transcript=_TRACE)
    assert bad != receipt
    with pytest.raises(Denied):
        _run(tmp_path, bad)
    assert not list(tmp_path.glob("*.after-*"))
