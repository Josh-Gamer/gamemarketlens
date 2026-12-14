"""Exercise both plans with the same collector and permission failures."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import JointMissing, JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ReleaseNotice,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.services import experiment_capabilities as cap
from game_market_intel.services.joint_game_evidence import ordinary_source_failure
from game_market_intel.services.research_risk import Dependency, Exposure
from game_market_intel.sources.itad_prices import ItadSourceError

START = datetime(2026, 9, 24, 6, tzinfo=UTC)
PROFILES: tuple[cap.Profile, ...] = ("joint-profile-v1", "steam-originals-v1")


def declare(
    profile: cap.Profile,
    *,
    owner: UUID = UUID(int=41),
    run: UUID = UUID(int=44),
    steam: int = 123456,
    title: str = "Clockwork Orchard",
    sample: UUID = UUID(int=42),
) -> cap.Plan:
    approval = digest(["reviewed", profile, title, steam])
    study = UUID(int=43)
    notice = ReleaseNotice(
        version="official-windows-release-v1",
        subject=ReleaseNotice.binding(owner, study, approval, sample, title, steam),
        receipt=digest(["announcement", steam]),
        issuer="publisher",
        verification_count=1,
        edition="main-game",
        platform="Windows",
        status="full-release",
        released=START.date(),
        checked=START,
        expires=START + timedelta(days=1),
    )
    sources = []
    for step, provider in cap.providers(profile).items():
        protected = provider in ("igdb", "itad")
        sources.append(
            cap.Source(
                capability=step,
                provider=provider,
                application=digest(["app", provider]) if protected else None,
                credential=digest(["credential", provider]) if protected else None,
                grant=digest(["grant", step]),
                contract=digest(["authority", step]),
                separation=digest(["independence", step]),
                expires=notice.expires,
                additional=(),
            )
        )
    return cap.Plan(
        version=profile,
        batch=digest(["batch", approval]),
        study=study,
        owner=owner,
        run=run,
        target=Target(
            version="paired-target-v1",
            sample=sample,
            title=title,
            steam=steam,
            notice=notice if profile == PROFILES[1] else None,
        ),
        approval=approval,
        opens=START,
        closes=START + timedelta(minutes=5),
        sources=tuple(sources),
    )


def entry(
    plan: cap.Plan,
    step: cap.Capability,
    state: Literal["started", "unknown", "saved"],
    material: str | None = None,
    at: datetime = START,
) -> cap.Entry:
    return cap.Entry(
        step=step, operation=plan.operation(step), state=state, at=at, material=material
    )


def snapshot(
    plan: cap.Plan, material: dict[cap.Capability, str], at: datetime = START
) -> cap.Register:
    events: list[cap.Entry] = []
    for step, pin in material.items():
        events.extend(
            (entry(plan, step, "started", at=at), entry(plan, step, "saved", pin, at))
        )
    return cap.Register(
        plan=plan.key,
        active=tuple(s.grant for s in plan.sources),
        risks=(),
        entries=tuple(events),
    )


def base(plan: cap.Plan) -> cap.Register:
    return snapshot(
        plan,
        {
            "identity": digest("identity"),
            "release": digest("release"),
            "store": digest("store"),
        },
    )


def replay(plan: cap.Plan, book: cap.Register) -> dict[cap.Capability, cap.Decision]:
    saved = cap.Register.model_validate_json(book.model_dump_json())
    return {
        d.step: d
        for d in cap.evaluate(
            plan, saved, approved=plan.key, current=book.key, at=START
        )
    }


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (ItadSourceError("itad_permission"), "provider_permission"),
        (ItadSourceError("itad_rate_limited"), "transient_rate_limit"),
        (ItadSourceError("itad_upstream"), "upstream_unavailable"),
        (ItadSourceError("itad_response_invalid"), "invalid_upstream_response"),
        (ItadSourceError("itad_identity_mismatch"), "identity_conflict"),
        (httpx.ConnectError("synthetic"), "upstream_unavailable"),
        (TimeoutError(), "timeout"),
        (JointMissing("provider_quota"), "provider_quota"),
    ],
)
def test_same_outcomes_keep_independent_work(
    profile: cap.Profile, failure: Exception, reason: str
) -> None:
    plan = declare(profile)
    book = base(plan)
    failed = cap.rejected(plan, "price", START, failure)
    assert (
        failed.reason
        == reason
        == ordinary_source_failure(failure, auxiliary=True, provider_failures=True)
    )
    rows = (*book.entries, entry(plan, "price", "started"), failed)
    progress = replay(plan, book.model_copy(update={"entries": rows}))
    assert progress["price"].block == "unresolved"
    assert progress["history"].block == "dependency"
    assert progress["reviews"].status == progress["comparisons"].status == "ready"
    assert progress["store"].material == digest("store")
    with pytest.raises(JointStop):
        cap.rejected(plan, "identity", START, ItadSourceError("itad_identity_mismatch"))
    with pytest.raises(JointStop):
        cap.rejected(plan, "price", START, JointStop("dispatch_unknown"))


def exposure(*affected: Dependency) -> Exposure:
    return Exposure(
        event=digest("unknown grant"),
        kind="credential-grant",
        impacted=affected,
        resolution="unresolved",
        finding=None,
        evidence=digest("attempt"),
        likelihood="unknown",
        consequence="unbounded",
        reversible=False,
        sensitive=True,
        controlled=False,
        isolation=digest("independent audit"),
    )


@pytest.mark.parametrize("profile", PROFILES)
def test_risk_and_interrupted_commit(profile: cap.Profile) -> None:
    plan = declare(profile)
    book = base(plan)
    issued = entry(plan, "price", "started")
    rows = (*book.entries, issued, entry(plan, "price", "unknown"))
    pending = book.model_copy(update={"entries": rows})
    assert not any(x.status == "ready" for x in replay(plan, pending).values())
    event = exposure(
        Dependency(resource="operation", identity=issued.operation),
        Dependency(resource="application", identity=digest(["app", "itad"])),
    )
    held = pending.model_copy(update={"risks": (event,)})
    assert replay(plan, held)["reviews"].status == "ready"
    assert replay(plan, held)["price"].status == "blocked"
    with pytest.raises(ValueError):
        replay(plan, held.model_copy(update={"entries": (*rows, issued)}))
    with pytest.raises(PermissionError):
        cap.evaluate(plan, book, approved=plan.key, current=held.key, at=START)
    with pytest.raises(PermissionError):
        cap.evaluate(plan, held, approved=plan.key, current=held.key, at=plan.closes)
    with pytest.raises(ValueError):
        replay(
            plan,
            held.model_copy(
                update={
                    "entries": (
                        *rows,
                        entry(plan, "price", "saved", digest("invented")),
                    )
                }
            ),
        )
    assert (
        replay(plan, held.model_copy(update={"active": book.active[1:]}))[
            "reviews"
        ].block
        == "dependency"
    )


@pytest.mark.parametrize("resource", ["application", "credential", "source"])
def test_same_resource_across_providers(
    resource: Literal["application", "credential", "source"],
) -> None:
    plan = declare(PROFILES[1])
    shared = Dependency(resource=resource, identity=digest("historical application"))
    incident = exposure(shared)
    reviews = plan.sources[3].model_copy(update={"additional": (shared,)})
    changed = plan.model_copy(
        update={"sources": (*plan.sources[:3], reviews, *plan.sources[4:])}
    )
    for route in (plan, changed):
        book = base(route).model_copy(update={"risks": (incident,)})
        status = replay(route, book)
        assert status["price"].status == "ready"
        assert status["reviews"].block == ("risk" if route == changed else None)
    with pytest.raises(ValueError):
        changed.check(plan.key)


def test_missing_permission_identity_and_no_implicit_fallback() -> None:
    plan = declare(PROFILES[1])
    for updates in (
        {"provider": "igdb"},
        {"grant": "0" * 64},
        {"credential": digest("other")},
    ):
        bad = plan.model_copy(
            update={
                "sources": (
                    plan.sources[0].model_copy(update=updates),
                    *plan.sources[1:],
                )
            }
        )
        with pytest.raises(ValueError):
            bad.check(bad.key)
    stale = plan.sources[-1].model_copy(update={"expires": plan.closes})
    changed = plan.model_copy(update={"sources": (*plan.sources[:-1], stale)})
    assert replay(changed, base(changed))["comparisons"].block == "expired"
    with pytest.raises(ValueError):
        replay(
            plan.model_copy(
                update={"target": plan.target.model_copy(update={"steam": 551122})}
            ),
            base(plan),  # The saved scope must still match the Steam identity.
        )


@pytest.mark.parametrize("profile", PROFILES)
def test_store_outage_keeps_independently_verified_steam_id(
    profile: cap.Profile,
) -> None:
    plan = declare(profile)
    prior = snapshot(plan, {"identity": digest("verified"), "release": digest("full")})
    failed = cap.rejected(plan, "store", START, TimeoutError())
    steps = (*prior.entries, entry(plan, "store", "started"), failed)
    state = replay(plan, prior.model_copy(update={"entries": steps}))
    assert state["store"].status == "blocked"
    assert state["reviews"].status == state["price"].status == "ready"
    assert state["comparisons"].status == "ready"
    assert state["history"].status == "blocked"


def test_no_switch_after_first_contact_or_fee_and_no_implicit_substitution() -> None:
    joint = declare(PROFILES[0])
    native = declare(PROFILES[1]).model_copy(update={"batch": joint.batch})
    allowed = cap.Alternatives(
        version="study-sources-v1",
        plans=(joint, native),
        review=digest("reviewed before execution"),
        rubric=digest("unchanged criteria"),
        limits=digest("independent permission and cost caps"),
        expires=joint.closes,
    )
    failure = exposure(Dependency(resource="provider", identity=digest("igdb")))
    views = tuple(
        snapshot(p, {}).model_copy(update={"risks": (failure,)}) for p in allowed.plans
    )

    def choose(
        key: str,
        books: tuple[cap.Register, ...] = views,
        *,
        prior: str | None = None,
        cost: int = 0,
    ) -> cap.Plan:
        return allowed.choose(
            key,
            books,
            expected=allowed.key,
            current=tuple(b.key for b in books),
            at=START,
            prior=prior,
            occupied=cost,
        )

    assert choose(native.key) == native
    with pytest.raises(PermissionError):
        choose(joint.key)
    with pytest.raises(PermissionError):
        choose(native.key, prior=joint.key)
    with pytest.raises(PermissionError):
        choose(native.key, cost=1)
    with pytest.raises(PermissionError):
        choose(native.key, (base(joint), views[1]))
    with pytest.raises(ValueError):
        choose(native.key, (views[0], snapshot(native, {})))
    with pytest.raises(PermissionError):
        choose(digest("unreviewed"))
    clean = tuple(snapshot(p, {}) for p in allowed.plans)
    assert choose(joint.key, clean) == joint
    assert choose(native.key, clean) == native
