"""Test the same dependency policy for different services and scopes."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.services.research_risk import (
    Acceptance,
    Dependency,
    Exposure,
    Hazard,
    Mode,
    Proposed,
    classify,
    require_acceptance,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)
ACTOR = uuid4()
SAMPLE = Dependency(resource="sample", identity=pin("sample"))
BILLING = Dependency(resource="account", identity=pin("account"))
SOURCE = Dependency(resource="provider", identity=pin("provider"))
OPERATION = Dependency(resource="operation", identity=pin("never repeat"))


def problem(kind: Hazard = "credential-grant") -> Exposure:
    return Exposure(
        event=pin(kind),
        kind=kind,
        impacted=(SAMPLE, SOURCE, BILLING, OPERATION),
        resolution="unresolved",
        finding=None,
        evidence=pin("closed journal"),
        likelihood="possible",
        consequence="bounded",
        reversible=False,
        sensitive=False,
        maximum_nano=0,
        controlled=True,
        isolation=pin("fence"),
    )


def propose(mode: Mode = "associate", name: str = "link") -> Proposed:
    return Proposed(
        action=pin(name),
        mode=mode,
        origin=pin("approved origin"),
        dependencies=(SAMPLE,),
        separation=pin("proven independent of credential"),
        authority=pin("separate permit"),
        limits=pin("same charges"),
        monitoring=pin("continuous"),
        until=NOW + timedelta(hours=1),
    )


def approve(reg: tuple[Exposure, ...], *steps: Proposed) -> Acceptance:
    return Acceptance(
        version="research-risk-v1",
        register_digest=pin([e.model_dump(mode="json") for e in reg]),
        evaluations=tuple(classify(e, a, NOW).key for e in reg for a in steps),
        prohibited=pin("outside plan"),
        alternatives=pin("hold"),
        controls=pin("compensation"),
        executor=ACTOR,
        reviewer=uuid4(),
        accountable=uuid4(),
        review=pin("review"),
        decision=pin("decision"),
        valid_from=NOW,
        expires=NOW + timedelta(minutes=1),
    )


@pytest.mark.parametrize(
    "kind",
    [
        "credential-grant",
        "unpriced-source",
        "paid-call",
        "commit",
        "evidence",
        "access",
        "duplicate",
    ],
)
def test_all_risk_families_and_independent_work(kind: Hazard) -> None:
    event = problem(kind)
    work = propose()
    grade = "review" if kind in ("unpriced-source", "credential-grant") else "hold"
    assert classify(event, work, NOW).grade == grade
    for step in ("dispatch", "write", "process"):
        assert (
            classify(event, work.model_copy(update={"mode": step}), NOW).grade == "hold"
        )
    for edge in (OPERATION, SOURCE):
        assert (
            classify(
                event, work.model_copy(update={"dependencies": (edge,)}), NOW
            ).grade
            == "hold"
        )
    independent = propose("inspect").model_copy(
        update={
            "dependencies": (
                Dependency(resource="feature", identity=pin("separate telemetry")),
            )
        }
    )
    assert (
        require_acceptance(
            (event,),
            independent,
            now=NOW,
            actual=independent.permit(ACTOR),
            accepted=None,
            approval=None,
            actor=ACTOR,
        )
        == "independent"
    )
    assert (
        classify(event, independent.model_copy(update={"separation": None}), NOW).grade
        == "hold"
    )
    assert (
        classify(event, work.model_copy(update={"origin": event.event}), NOW).grade
        == "hold"
    )
    with pytest.raises(PermissionError):
        require_acceptance(
            (event,),
            independent,
            now=NOW,
            actual=pin("no access"),
            accepted=None,
            approval=None,
            actor=ACTOR,
        )


def test_independent_approval_exact_set_and_monotone_new_evidence() -> None:
    items = (problem(), problem("unpriced-source"))
    a, b = propose(), propose("inspect", "inspect")
    yes = approve(items, a, b)
    for op in (a, b):
        assert (
            require_acceptance(
                items,
                op,
                now=NOW,
                actual=op.permit(ACTOR),
                actor=ACTOR,
                accepted=yes,
                approval=yes.key,
            )
            == "review"
        )
    for who in (yes.accountable, yes.reviewer, uuid4()):
        with pytest.raises(PermissionError):
            require_acceptance(
                items,
                a,
                now=NOW,
                actual=a.permit(who),
                actor=who,
                accepted=yes,
                approval=yes.key,
            )
    for register, task, decision, at in (
        (items, a, None, NOW),
        (items, a, yes.key, yes.expires),
        (items, propose("associate", "third"), yes.key, NOW),
        (items, a.model_copy(update={"limits": pin("different")}), yes.key, NOW),
        (items[::-1], a, yes.key, NOW),
        ((*items, problem("paid-call")), a, yes.key, NOW),
        (items[:1], a, yes.key, NOW),
        ((*items, items[0]), a, yes.key, NOW),
        (
            (items[0].model_copy(update={"evidence": pin("new")}), items[1]),
            a,
            yes.key,
            NOW,
        ),
    ):
        with pytest.raises(PermissionError):
            require_acceptance(
                register,
                task,
                now=at,
                actual=task.permit(ACTOR),
                actor=ACTOR,
                accepted=yes,
                approval=decision,
            )
    for bad in (
        yes.model_copy(update={"reviewer": ACTOR}),
        yes.model_copy(update={"accountable": ACTOR}),
        yes.model_copy(update={"decision": yes.review}),
    ):
        with pytest.raises(PermissionError):
            require_acceptance(
                items,
                a,
                now=NOW,
                actual=a.permit(ACTOR),
                actor=ACTOR,
                accepted=bad,
                approval=bad.key,
            )
    assert all(e.resolution == "unresolved" and e.finding is None for e in items)


def test_unbounded_unknown_not_acceptable_even_at_zero_charge() -> None:
    event = problem()
    for change in (
        dict(consequence="unbounded"),
        dict(likelihood="unknown"),
        dict(controlled=False),
        dict(isolation=None),
        dict(sensitive=True),
        dict(maximum_nano=None),
        dict(maximum_nano=1),
    ):
        adverse = event.model_copy(update=change)
        decision = approve((adverse,), propose())
        with pytest.raises(PermissionError):
            require_acceptance(
                (adverse,),
                propose(),
                now=NOW,
                actual=propose().permit(ACTOR),
                actor=ACTOR,
                accepted=decision,
                approval=decision.key,
            )
    for resolution in ("not-occurred", "contained"):
        updated = event.model_copy(update=dict(resolution=resolution))
        with pytest.raises(PermissionError):
            classify(updated, propose(), NOW)
        observed = updated.model_copy(update=dict(finding=pin("independent record")))
        assert classify(observed, propose(), NOW).reason == "resolved"
        assert event.resolution == "unresolved"
