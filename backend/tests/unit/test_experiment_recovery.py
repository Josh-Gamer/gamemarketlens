"""Evidence for safety boundaries in supervised rescheduling and backoff."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_recovery as guard
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.storage.postgresql.evaluation_store import (
    EvaluationStore,
    Frame,
    Scope,
)

if TYPE_CHECKING:
    from test_experiment_bridge import service
    from test_experiment_deployment import setup
else:
    from tests.unit.test_experiment_bridge import service
    from tests.unit.test_experiment_deployment import setup


def renewal(reg: Registration) -> guard.Recovery:
    order = reg.order
    prior = guard.Closure(
        lineage=guard.lineage(reg),
        study=uuid4(),
        seal=digest("old seal"),
        readback=digest("independent closure"),
        opened=order.opens - timedelta(hours=2),
        stopped=order.opens - timedelta(minutes=1),
        withdrawn=True,
        fault="deterministic",
        usage=guard.Contacts(groups=1, business=1, verification=0, total=4),
        retained=1,
        dispatches=0,
        posted=0,
        reserved=0,
        assessed=0,
        unknown=0,
        reusable=False,
        completed_inputs=0,
    )
    n = len(reg.targets)
    groups = 1 + n * (3 + order.rules.maximum_comparisons)
    business = groups + 9 * n
    return guard.Recovery(
        version="paired-recovery-v1",
        seal=reg.seal,
        decision=order.approval,
        history=(prior,),
        ledger=guard.Recovery.inventory((prior,)),
        maximum=guard.Contacts(
            groups=groups,
            business=business,
            verification=0,
            total=groups * 3 + business,
        ),
        correction=digest("fix"),
        validation=digest("regression"),
        verification=0,
        read_seconds=15,
        window_seconds=32400,
        lane_seconds=10800,
    )


def test_host_requires_matching_recovery_manifest() -> None:
    runtime, manifest, reg, queries = setup()
    recovery = renewal(reg)
    assert recovery.require(reg) == recovery.maximum
    updated = manifest.model_copy(update={"recovery": recovery})
    data = updated.model_dump_json().encode()
    with pytest.raises(ValueError):
        runtime.bind(data, reg.pack())
    approved = replace(runtime, approved=lambda: sha256(data).hexdigest())
    study = approved.bind(data, reg.pack())
    assert study.bridge.observation_seconds == 15
    assert not queries
    legacy = runtime.bind(manifest.model_dump_json().encode(), reg.pack())
    assert legacy.bridge.observation_seconds == 0
    assert "recovery" not in manifest.model_dump()


def test_new_approval_reuses_pinned_qualification_without_charging_it_twice() -> None:
    from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
    from game_market_intel.research_reports.quality_pair.experiment_release import (
        ReleaseNotice,
    )

    _, _, reg, _ = setup()
    t = reg.targets[0]
    order = reg.order
    notice = ReleaseNotice(
        version="official-windows-release-v1",
        subject=ReleaseNotice.binding(
            order.owner, order.rules.study, order.approval, t.sample, t.title, t.steam
        ),
        receipt=digest("existing evidence"),
        issuer="publisher",
        verification_count=2,
        edition="main-game",
        platform="Windows",
        status="full-release",
        released=order.opens.date() - timedelta(days=60),
        checked=order.opens - timedelta(hours=3),
        expires=order.closes + timedelta(hours=1),
    )
    subject = t.model_copy(update={"notice": notice})
    approval = order.selections[0].model_copy(update={"target": subject.key})
    order = order.model_copy(update={"selections": (approval, *order.selections[1:])})
    reg = reg.model_copy(
        update={
            "order": order,
            "scope": order.key,
            "targets": (subject, *reg.targets[1:]),
            "budget": Budget.quoted(order, daily=reg.budget.daily),
        }
    )
    plan = renewal(reg)
    cap = plan.maximum
    limit = cap.model_copy(update={"verification": 2, "total": cap.total + 2})
    usage = guard.Contacts(groups=1, business=1, verification=2, total=6)
    prior = plan.history[0].model_copy(
        update={"verified": (notice.receipt,), "usage": usage}
    )
    same = plan.model_copy(
        update={
            "history": (prior,),
            "ledger": guard.Recovery.inventory((prior,)),
            "maximum": limit,
        }
    )
    assert same.require(reg) == limit
    with pytest.raises(ValueError):
        same.model_copy(update={"verification": 2}).require(reg)
    with pytest.raises(ValueError):
        plan.model_copy(update={"verification": 2}).require(reg)
    assert (
        plan.model_copy(update={"verification": 2, "maximum": limit}).require(reg)
        == limit
    )


@pytest.mark.parametrize(
    "change",
    [
        "lineage",
        "approval",
        "window",
        "lane",
        "withdrawn",
        "overlap",
        "duplicate",
        "reusable",
        "completed_inputs",
        "unknown",
        "reserved",
        "assessed",
        "posted",
        "dispatches",
        "permission",
        "integrity",
        "missing",
        "validation",
        "correction",
        "budget",
        "seal",
        "quota",
        "verification",
        "study",
    ],
)
def test_reject_unsafe_reschedule(change: str) -> None:
    runtime, manifest, reg, queries = setup()
    plan = renewal(reg)
    prior = plan.history[0]
    partial = plan.maximum
    top: dict[str, dict[str, object]] = {
        "approval": {"decision": digest("wrong")},
        "seal": {"seal": prior.seal},
        "missing": {"history": ()},
        "validation": {"validation": None},
        "correction": {"correction": None},
        "verification": {"verification": 1},
        "window": {"window_seconds": 1},
        "lane": {"lane_seconds": 1},
        "quota": {
            "maximum": partial.model_copy(
                update={"business": partial.business - 1, "total": partial.total - 1}
            )
        },
    }
    if change == "budget":
        reg = reg.model_copy(
            update={"budget": reg.budget.model_copy(update={"total": 1})}
        )
        with pytest.raises(ValueError):
            plan.model_copy(update={"seal": reg.seal}).require(reg)
        return
    if change in top:
        plan = plan.model_copy(update=top[change])
    else:
        fields: dict[str, dict[str, object]] = {
            "lineage": {"lineage": digest("different cohort")},
            "study": {"study": reg.order.rules.study},
            "withdrawn": {"withdrawn": False},
            "overlap": {"stopped": reg.order.opens + timedelta(seconds=1)},
            "permission": {"fault": "permission"},
            "integrity": {"fault": "integrity"},
            "reusable": {"reusable": True},
        }
        history = (
            (prior, prior)
            if change == "duplicate"
            else (prior.model_copy(update=fields.get(change, {change: 1})),)
        )
        plan = plan.model_copy(
            update={"history": history, "ledger": guard.Recovery.inventory(history)}
        )
    data = manifest.model_copy(update={"recovery": plan}).model_dump_json().encode()
    with pytest.raises(ValueError):
        replace(runtime, approved=lambda: sha256(data).hexdigest()).bind(
            data, reg.pack()
        )
    assert not queries


def test_snapshot_backoff_fresh_reads_no_repeated_writes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wire, sessions, transactions = service()
    bridge = replace(wire, observation_seconds=15)
    bridge.register()
    saved = EvaluationStore.frames
    delays: list[float] = []

    def unstable(store: EvaluationStore, scope: Scope) -> tuple[Frame, ...]:
        if len(delays) < 6:
            raise ConnectionResetError("simulated")
        return saved(store, scope)

    monkeypatch.setattr(guard, "sleep", delays.append)
    monkeypatch.setattr(EvaluationStore, "frames", unstable)
    bridge.snapshot()
    assert delays == [0.25, 0.5, 1.0, 2.0, 4.0, 4.0]
    assert len(sessions) == 8
    assert [tx.commit.call_count for tx in transactions] == [1] + [0] * 7


def test_timeout_revocation_and_unknown_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    delays: list[float] = []
    monkeypatch.setattr(guard, "sleep", delays.append)
    monkeypatch.setattr(guard, "monotonic", lambda: sum(delays))
    read = Mock(side_effect=TimeoutError())
    check = Mock()
    with pytest.raises(TimeoutError):
        guard.observe(read, check, lambda: 8, 1)
    assert read.call_count == 3 and delays == [0.25, 0.5]
    check.side_effect = [None, PermissionError()]
    with pytest.raises(PermissionError):
        guard.observe(read, check, lambda: 8, 1)
    assert read.call_count == 4
    for fault in (ValueError(), PermissionError(), RuntimeError()):
        read.side_effect = fault
        with pytest.raises(type(fault)):
            guard.observe(read, Mock(), lambda: 8, 1)
    assert read.call_count == 7
    for code, label in (
        ("08006", "transient"),
        ("08007", "unknown"),
        ("42501", "permission"),
        ("23505", "integrity"),
    ):
        driver = Mock(sqlstate=code)
        error = OperationalError("redacted", {}, driver)
        assert guard.classify(error, read_only=True) == label
        if code == "08006":
            assert guard.classify(error, read_only=False) == "unknown"
    wire, _, txs = service()
    monkeypatch.setattr(EvaluationStore, "apply", Mock(side_effect=TimeoutError()))
    with pytest.raises(TimeoutError):
        replace(wire, observation_seconds=15).register()
    assert len(txs) == 1
