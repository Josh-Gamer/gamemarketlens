"""Approved custody against actual source adapters in an isolated fixture."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    Order,
    source_limits,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Root,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.research_reports.standing_source_permission import (
    StandingSourcePermission,
)
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.services.experiment_acquisition import Acquisition
from game_market_intel.services.experiment_comparison import compare
from game_market_intel.services.experiment_custody import Attestation, Custodian
from game_market_intel.services.experiment_permissions import (
    PROVIDERS,
    REQUIRED,
    License,
    Terms,
)
from game_market_intel.services.experiment_supply import Supply
from game_market_intel.services.experiment_timing import Sample, Timing, monitor
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.sources.itad_projection import ItadBinding
from game_market_intel.storage.postgresql.joint_registry import JointPermissionSnapshot
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceAllowance,
    TrialSourceUse,
)

if TYPE_CHECKING:
    from test_automatic_research_planning import policy
    from test_experiment_acquisition import Sources, setup
    from test_experiment_comparison import Comparisons, upstream
else:
    from tests.unit.test_automatic_research_planning import policy
    from tests.unit.test_experiment_acquisition import Sources, setup
    from tests.unit.test_experiment_comparison import Comparisons, upstream


def terms(order: Order) -> Terms:
    streams = tuple(
        TrialSourceUse(
            stream=k,
            version="synthetic:use-v1",
            model_text=True,
            model_metrics=True,
            display=True,
            export=True,
            storage=True,
        )
        for k in REQUIRED
    )
    grants = tuple(
        StandingSourcePermission(
            version="strategic-source-permission-v2",
            stream=k,
            original_use_version="synthetic:use-v1",
            authorization_reference="private-test",
            model_text=True,
            model_metrics=True,
            display=True,
            export=True,
            storage=True,
            synthetic=True,
            expires_at=None,
        )
        for k in REQUIRED
    )
    profile = CollectionPermission(
        authorization_reference="comparison-test",
        expires_at=None,
        retention_until=None,
        model_text=True,
        model_metrics=True,
        display=True,
        export=True,
        synthetic=True,
    )
    uniform = policy(
        version="uniform-research-policy-v3",
        starts_at=order.opens,
        expires_at=None,
        source_grants=grants,
        profile_permission=profile,
        history_permission=profile.model_copy(update={"model_text": False}),
        maximum_comparisons=5,
    )
    caps = source_limits()
    sources = tuple(
        TrialSourceAllowance(
            provider=p,
            account_reference="not_applicable" if p == "steam" else "synthetic",
            permission_snapshot=JointPermissionSnapshot(
                entitlement="public_no_account" if p == "steam" else "free_allowance",
                plan="not_applicable" if p == "steam" else "synthetic",
                approval_reference="synthetic",
                incremental_spend_ceiling=0,
                overage_exposure=False,
                use_versions={k: "original:v1" for k in REQUIRED if k.startswith(p)},
            ),
            request_limit=len(caps[p]) * len(order.selections),
            byte_limit=sum(caps[p]) * len(order.selections),
        )
        for p in PROVIDERS
    )
    return Terms(uniform, streams, "until_manual_deletion", sources)


class Consent:
    rights: License
    data: Terms

    def __init__(self, fault: str = "") -> None:
        self.fault = fault
        self.trial = uuid4()

    def __call__(self, target: Target, order: Order) -> str:
        v = terms(order)
        p = v.policy
        if self.fault == "permission":
            v = replace(
                v,
                private=(
                    v.private[0].model_copy(update={"export": False}),
                    *v.private[1:],
                ),
            )
        if self.fault == "ceiling":
            v = replace(
                v,
                allowances=(
                    v.allowances[0].model_copy(update={"request_limit": 1}),
                    *v.allowances[1:],
                ),
            )
        if self.fault == "expiry":
            v = replace(
                v,
                policy=p.model_copy(
                    update={
                        "source_grants": (
                            p.source_grants[0].model_copy(
                                update={"expires_at": order.closes}
                            ),
                            *p.source_grants[1:],
                        )
                    }
                ),
            )
        if self.fault == "history":
            v = replace(
                v,
                policy=p.model_copy(
                    update={"history_permission": p.profile_permission}
                ),
            )
        if self.fault == "profile":
            v = replace(v, policy=p.model_copy(update={"maximum_comparisons": 4}))
        self.data = v
        self.rights = License(
            version="study-source-license-v1",
            owner=order.owner,
            trial=self.trial,
            study=order.rules.study,
            target=target.key,
            decision=order.approval,
            unseen=order.selections[0].unseen,
            main_game=digest("main game review"),
            holder=digest("holder grant"),
            profile_and_history=digest("separate approval"),
            source_terms=v.key,
            purposes="both-arms-blind-adjudication-restricted-display-export-retention-v1",
            valid_from=order.opens,
            valid_until=order.closes + timedelta(days=1),
            synthetic=True,
            references=(uuid4(), uuid4(), uuid4()),
        )
        return self.rights.key


def ready(
    monkeypatch: pytest.MonkeyPatch, fault: str = "", *, maximum: int = 5
) -> tuple[Acquisition, Custodian, Sources, list[int]]:
    consent = Consent(fault)
    run, lookup, provider, issued = setup(
        monkeypatch, authorize=consent, maximum=maximum
    )
    reg = run.worker.bridge.registration
    target = reg.targets[0]
    if fault == "target":
        target = target.model_copy(update={"sample": uuid4()})
    rights = consent.rights
    if fault == "swapped":
        rights = rights.model_copy(update={"references": (uuid4(), uuid4(), uuid4())})
    permissions = consent.data.bind(
        rights,
        target,
        reg.order,
        trial=uuid4() if fault == "trial" else consent.trial,
        expected_order=reg.scope,
        synthetic=fault != "live",
    )
    scope = Attestation(target, lookup, permissions)

    def active() -> Attestation:
        if provider.revoked:
            raise PermissionError("withdrawn")
        return scope

    guard = Custodian(scope, run.worker.bridge.clock, active)
    run.custody = guard
    return run, guard, provider, issued


@pytest.mark.parametrize(
    "fault",
    [
        "permission",
        "ceiling",
        "expiry",
        "history",
        "profile",
        "trial",
        "swapped",
        "live",
        "target",
    ],
)
def test_source_rights_must_intersect(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    with pytest.raises(
        ValueError, match="Unrelated license|Insufficient|Missing|Invalid comparison"
    ):
        ready(monkeypatch, fault)


def test_profile_limit_is_part_of_the_mandate(monkeypatch: pytest.MonkeyPatch) -> None:
    run, _, _, issued = ready(monkeypatch, "profile", maximum=4)
    order = run.worker.bridge.registration.order.validate_caps()
    assert not issued and order.rules.maximum_comparisons == 4
    legacy = order.rules.model_dump(mode="json")
    assert legacy.pop("maximum_comparisons") == 4
    native = order.rules.model_dump(exclude={"maximum_comparisons"})
    rules = type(order.rules).model_validate(native)
    assert rules.maximum_comparisons == 5 and rules.key == digest(legacy)
    assert rules.model_dump(mode="json") == legacy
    assert order.model_copy(update={"rules": rules}).key != order.key
    for bad in (True, 0, -1, 6, 5.0, "3"):
        with pytest.raises(ValueError):
            type(rules).model_validate({**native, "maximum_comparisons": bad})


def test_complete_binding_and_recovery(monkeypatch: pytest.MonkeyPatch) -> None:
    run, guard, provider, issued = ready(monkeypatch)
    root = asyncio.run(run.root(guard.scope.lookup, ()))
    assert len(issued) == 16
    scope = root.intake.manifest.scope
    assert len(scope.bindings) == 4
    assert not scope.use_versions[-1].model_text
    assert (
        scope.review_strata
        == "english_schinese_positive_negative_first20_keep4_web_api_v1"
    )
    assert [r for r in provider.data.requests if r[0] == "steam_reviews"] == [
        ("steam_reviews", "GET", "/IUserReviewsService/GetAppReviews/v1/")
    ] * 4
    assert provider.data.store.review_arrivals == [
        f"steam.reviews.{language}.{polarity}"
        for language in ("english", "schinese")
        for polarity in ("positive", "negative")
    ]
    saved = Root.model_validate_json(root.model_dump_json())
    restored = Custodian(guard.scope, guard.clock, guard.active)
    assert restored.scope.restore(saved).steam_app_id == guard.scope.target.steam
    run.head = digest("after joint synthesis")
    run.worker = replace(
        run.worker, lease=run.worker.lease.model_copy(update={"head": run.head})
    )
    mock = Comparisons(provider)
    run.resources = replace(run.resources, transport_factory=mock.transport)
    run.custody = restored
    result = asyncio.run(
        compare(
            run, Need("strategy", run.head, upstream(saved)[2]), saved, (), restored
        )
    )
    assert len(result.trace.receipts) == 25 and len(set(issued)) == 41
    assert result.data.grants == guard.scope.permissions.grants
    request = result.data.captured.histories[0].snapshot.request
    numbers = tuple(mock.ids)
    individual = (
        restored.grants(saved),
        restored.history(saved, request),
        tuple(restored.profile(saved, n) for n in numbers),
    )
    original = Attestation.restore
    rebuilt = 0

    def track(attestation: Attestation, data: Root) -> ItadBinding:
        nonlocal rebuilt
        rebuilt += 1
        return original(attestation, data)

    monkeypatch.setattr(Attestation, "restore", track)
    assert restored.comparison_rights(saved, request, numbers) == individual
    assert rebuilt == 1
    assert restored.comparison_rights(saved, request, numbers) == individual
    assert rebuilt == 2
    with pytest.raises(ValueError, match="Different history"):
        restored.history(
            saved, request.model_copy(update={"baseline_lookback_days": 1})
        )

    def withdraw_after_validation(attestation: Attestation, data: Root) -> ItadBinding:
        verified = original(attestation, data)
        provider.revoked = True
        return verified

    monkeypatch.setattr(Attestation, "restore", withdraw_after_validation)
    with pytest.raises(PermissionError):
        restored.comparison_rights(saved, request, numbers)
    assert provider.revoked
    with pytest.raises(PermissionError):
        restored.grants(saved)
    assert len(issued) == 41


def test_independent_review_and_grant_binding(monkeypatch: pytest.MonkeyPatch) -> None:
    run, guard, provider, issued = ready(monkeypatch)
    root = asyncio.run(run.root(guard.scope.lookup, ()))
    intake = root.intake
    proof = intake.decision.model_copy(
        update={"main_game_basis": digest("unrelated evidence")}
    )
    other = intake.model_copy(
        update={"decision": proof, "approved_decision": proof.key}
    )
    with pytest.raises(ValueError, match="Missing observed acquisition"):
        guard.seal(other)
    with pytest.raises(ValueError, match="Intake differs"):
        guard.scope.restore(root.model_copy(update={"intake": other}))
    data = root.collection
    first = data.outcomes[0].model_copy(update={"use_grant_reference": str(uuid4())})
    wrong = data.model_copy(update={"outcomes": (first, *data.outcomes[1:])})
    with pytest.raises(ValueError, match="Unexpected source grants"):
        guard.scope.restore(root.model_copy(update={"collection": wrong}))
    with pytest.raises(ValueError, match="Selection already"):
        guard.select(intake.lookup, intake.target, root.trace, intake.found)
    assert len(issued) == 16


def test_legacy_identity_readback_cannot_issue_a_fresh_grant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, guard, provider, issued = ready(monkeypatch)
    root = asyncio.run(run.root(guard.scope.lookup, ()))
    intake = root.intake
    assert not intake.historical_release
    item = intake.found.candidates[0]
    context = item.release_context.model_copy(update={"assessment": None})
    legacy = item.model_copy(update={"release_context": context})
    old = intake.found.model_copy(update={"candidates": (legacy,)})
    first = root.trace.model_copy(update={"receipts": root.trace.receipts[:4]})
    before = list(provider.data.requests)
    proof, restored = guard.scope.resolve(
        first, old, intake.decision.at, _archived=True
    )
    assert restored == legacy
    assert proof.observation == digest(old.model_dump(mode="json"))
    assert proof.key != intake.decision.key
    with pytest.raises(ValueError, match="Unconfirmed game release"):
        guard.scope.resolve(first, old, intake.decision.at)
    archived = intake.model_copy(update={"found": old, "decision": proof})
    assert archived.historical_release
    with pytest.raises(ValueError, match="read-only"):
        guard.grants(root.model_copy(update={"intake": archived}))
    assert len(issued) == 16 and provider.data.requests == before


def test_legacy_review_root_restores_but_cannot_be_sealed_as_new(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, guard, provider, issued = ready(monkeypatch)
    with monkeypatch.context() as old:
        old.setattr(
            "game_market_intel.services.experiment_custody._CURRENT_REVIEWS",
            "english_schinese_positive_negative_first20_keep4_v1",
        )
        root = asyncio.run(run.root(guard.scope.lookup, ()))
    saved = Root.model_validate_json(root.model_dump_json())
    assert [r for r in provider.data.requests if r[0] == "steam_reviews"] == [
        ("steam_reviews", "GET", f"/appreviews/{guard.scope.target.steam}")
    ] * 4
    before = list(provider.data.requests)
    assert guard.scope.restore(saved).steam_app_id == guard.scope.target.steam
    with pytest.raises(ValueError, match="Intake differs"):
        guard.seal(saved.intake)
    assert len(issued) == 16 and provider.data.requests == before


def test_review_redirect_stops_before_second_contact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, guard, provider, issued = ready(monkeypatch)
    provider.data.failures["steam_reviews"] = 302
    with pytest.raises(ValueError, match="Unconfirmed or repeated source step"):
        asyncio.run(run.root(guard.scope.lookup, ()))
    assert issued == [1, 2, 3, 4, 14, 15, 16, *range(5, 11)]
    assert [r for r in provider.data.requests if r[0] == "steam_reviews"] == [
        ("steam_reviews", "GET", "/IUserReviewsService/GetAppReviews/v1/")
    ]


@pytest.mark.parametrize("delay_ms", (100, 250))
def test_last_profile_permission_latency_preserves_cleanup(
    monkeypatch: pytest.MonkeyPatch, delay_ms: int
) -> None:
    run, guard, provider, issued = ready(monkeypatch, maximum=3)
    root = asyncio.run(run.root(guard.scope.lookup, ()))
    assert len(issued) == 16
    run.head = digest("after joint synthesis")
    run.worker = replace(
        run.worker, lease=run.worker.lease.model_copy(update={"head": run.head})
    )
    mock = Comparisons(provider)
    run.resources = replace(run.resources, transport_factory=mock.transport)
    original, authority = Supply.__post_init__, guard.active
    turns: list[Timing] = []
    checks = 0

    def track(supply: Supply) -> None:
        original(supply)
        if supply.first == 29:
            timer = supply.timing
            turns.append(timer)
            # Only add time to the inner budget. Keep real checks, network and
            # lease deadlines in place. No supplier, sleep or permit shortcut.
            base = timer.clock()
            timer.clock = lambda: base + checks * delay_ms / 1000

    def active() -> Attestation:
        nonlocal checks
        current = authority()
        if turns and turns[-1].slot == 30:
            checks += 1
        return current

    monkeypatch.setattr(Supply, "__post_init__", track)
    monkeypatch.setattr(guard, "active", active)
    observed: list[Sample] = []
    step = Need("strategy", run.head, upstream(root)[2])
    with monitor(observed.extend):
        if delay_ms == 100:
            asyncio.run(compare(run, step, root, (), guard))
            assert len(set(issued)) == len(issued) == 33
            assert len(mock.ids) == 4
            assert issued.count(31) == issued.count(41) == 1
        else:
            with pytest.raises(IgdbGameProfileSourceError) as error:
                asyncio.run(compare(run, step, root, (), guard))
            assert error.value.category == "source_timeout"
            assert 31 not in issued and 41 not in issued
            assert not any(n == 30 and p == "network" for n, p, _, _ in observed)
            assert (30, "withheld", 0, "timeout") in observed
    assert checks == 6
    assert issued.count(29) == issued.count(30) == issued.count(32) == 1
    assert (
        sum(n == 32 and p == "network" and out == "ok" for n, p, _, out in observed)
        == 1
    )


def test_early_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    """Revocation or ambiguous binding must stop before dependent calls."""
    run, guard, provider, issued = ready(monkeypatch)
    provider.revoked = True
    with pytest.raises(PermissionError):
        asyncio.run(run.root(guard.scope.lookup, ()))
    assert not issued
    provider.revoked = False
    provider.ambiguous = True
    with pytest.raises(ValueError, match="Ambiguous"):
        asyncio.run(run.root(guard.scope.lookup, ()))
    assert issued == [1, 2, 3, 4]
    assert provider.revoke == 1
