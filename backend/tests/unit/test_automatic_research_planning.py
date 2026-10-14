"""Offline policy derivation and exact staged planning, without live admission."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    VerifiedProductResult,
)
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.public_product_configuration import (
    APPROVED_STAGE_POLICIES,
    FULL_PRODUCT_RESERVE,
    PUBLIC_DAILY_LIMITS,
    PUBLIC_POLICY_VERSION,
)
from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    bind_discovered_candidates,
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
    compile_research_plan,
)
from game_market_intel.research_reports.competition_bindings import history_subject
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_inputs import (
    StrategySourceGrant,
    build_bundle,
)
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
    UniformResearchPolicy,
)
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from tools.verification.strategy_fixtures import originals, request_for

if TYPE_CHECKING:
    from test_competition_bundle import retained
    from test_research_cost_policy import synthetic_policy
    from test_strategy_core import NOW
    from test_strategy_inputs import grants
    from test_strategy_provider import plan as strategic
else:
    from tests.unit.test_competition_bundle import retained
    from tests.unit.test_research_cost_policy import synthetic_policy
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_inputs import grants
    from tests.unit.test_strategy_provider import plan as strategic


def policy(**changes: Any) -> UniformResearchPolicy:
    permission = CollectionPermission(
        authorization_reference="synthetic-new-purpose-policy",
        expires_at=NOW + timedelta(hours=2),
        retention_until=NOW + timedelta(days=1),
        model_text=True,
        model_metrics=True,
        display=True,
        export=True,
        synthetic=True,
    )
    values = dict(
        revision=1,
        authorization_reference="synthetic-uniform-policy",
        audience="all_admitted",
        starts_at=NOW,
        expires_at=NOW + timedelta(hours=2),
        strategy_cost=strategic().cost,
        source_grants=tuple(
            StrategySourceGrant.model_validate(
                {**g.model_dump(), "expires_at": NOW + timedelta(hours=2)}
            )
            for g in grants()
        ),
        profile_permission=permission,
        history_permission=permission,
        source_charge="explicitly-included-no-incremental-charge",
    )
    return UniformResearchPolicy.model_validate({**values, **changes})


def context(owner: int = 1, attempt: int = 100) -> ProductExecutionContext:
    return ProductExecutionContext(UUID(int=owner), UUID(int=attempt), "a" * 64)


def compile(
    selected_policy: UniformResearchPolicy,
    *,
    owner: int = 1,
    game: int = 0,
    translate: bool = False,
    session_seconds: int = 7200,
) -> AutomaticResearchPlan:
    selected = JointReportExport.model_validate_json(originals(NOW)[game])
    proof = BusinessSessionAuthorization(
        UUID(int=owner),
        UUID(int=700 + owner),
        b"s" * 32,
        NOW + timedelta(seconds=session_seconds),
    )
    return compile_research_plan(
        selected_policy,
        context(owner),
        selected.descriptor.scope.research_object,
        synthetic_policy(),
        translation_cost=(
            synthetic_policy(version="synthetic-language", translation_output=128)
            if translate
            else None
        ),
        authorization=proof,
        now=NOW,
    )


def target(
    execution: AutomaticResearchPlan, raw: bytes | None = None
) -> AutomaticCollectionBinding:
    raw = originals(NOW)[0] if raw is None else raw
    parsed = JointReportExport.model_validate_json(raw)
    return bind_target_collection(
        execution,
        context(execution.owner_user_id.int),
        execution.policy,
        report_id=parsed.report.report_id,
        original_sha256=hashlib.sha256(raw).hexdigest(),
        original_bytes=raw,
        now=NOW,
    )


def discovery(binding: AutomaticCollectionBinding) -> RetainedCompetitiveProfile:
    assert binding.plan and binding.plan.profiles
    profile = retained(binding.plan.profiles[0].igdb_id)
    return RetainedCompetitiveProfile(
        content=profile.content,
        content_sha256=profile.content_sha256,
        use=binding.plan.profiles[0],
    )


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("game", [0, 1])
def test_future_eligible_accounts_and_new_games_need_no_catalog_row(
    owner: int, game: int
) -> None:
    shared = policy()
    result = compile(shared, owner=owner, game=game)
    bound = target(result, originals(NOW)[game])
    assert result.policy == shared and result.policy.acceptance_owners == ()
    assert result.owner_user_id == UUID(int=owner)
    assert result.model_plan.owner_user_id == result.owner_user_id
    assert bound.execution_sha256 == result.sha256
    assert bound.plan and bound.plan.profiles[0].igdb_id == 100 + game
    assert result.sha256 != compile(shared, owner=owner + 1, game=game).sha256
    assert result.sha256 != compile(shared, owner=owner, game=(game + 1) % 2).sha256


def test_manual_retention_keeps_finite_execution_and_binding() -> None:
    finite = policy()
    assert finite.profile_permission and finite.history_permission
    manual = policy(
        version="uniform-research-policy-v2",
        profile_permission={
            **finite.profile_permission.model_dump(),
            "retention_until": None,
        },
        history_permission={
            **finite.history_permission.model_dump(),
            "retention_until": None,
        },
    )
    execution = compile(manual)
    first = target(execution)
    second = bind_discovered_candidates(
        execution, context(), manual, first, discovery(first), now=NOW
    )
    assert first.plan and second.plan
    assert second.plan.version == "strategic-competition-plan-v3"
    assert second.plan.source_calls == 17
    assert all(
        p.version == "strategic-igdb-profile-use-v2" for p in second.plan.profiles
    )
    assert all(p.retention_until is None for p in second.plan.profiles)
    assert second.plan.histories[0].use.version == "strategic-itad-history-use-v2"
    assert second.plan.histories[0].use.retention_until is None
    assert second.plan.model_plan.expires_at == finite.expires_at
    assert execution.reserved_usd_nano == compile(finite).reserved_usd_nano
    assert execution.deadline_seconds == compile(finite).deadline_seconds
    assert execution.sha256 != compile(finite).sha256
    with pytest.raises(ValueError):
        second.plan.require_current(UUID(int=1), finite.expires_at)
    with pytest.raises(ValueError):
        manual.model_plan(UUID(int=1), finite.expires_at)
    with pytest.raises(ValidationError):
        policy(profile_permission=manual.profile_permission)
    with pytest.raises(ValidationError):
        policy(version="uniform-research-policy-v2")
    with pytest.raises(ValidationError):
        type(second.plan).model_validate(
            {**second.plan.model_dump(), "version": "strategic-competition-plan-v2"}
        )


def test_acceptance_audience_is_explicit_and_cannot_masquerade_as_formal() -> None:
    limited = policy(audience="acceptance", acceptance_owners=(UUID(int=1),))
    compile(limited)
    with pytest.raises(ValueError, match="authority is unavailable"):
        compile(limited, owner=2)
    with pytest.raises(ValidationError):
        policy(acceptance_owners=(UUID(int=1),))
    with pytest.raises(ValidationError):
        policy(audience="acceptance")
    with pytest.raises(ValidationError):
        policy(audience="acceptance", acceptance_owners=(UUID(int=1), UUID(int=1)))


@pytest.mark.parametrize("translate", [False, True])
def test_budget_is_reserved_before_candidate_ids_are_known(translate: bool) -> None:
    result = compile(policy(), translate=translate)
    assert result.deadline_seconds == 2400
    assert result.policy.maximum_source_calls == 17
    assert result.model_calls == (5 if translate else 4)
    expected = (
        sum(synthetic_policy().reserve(s) for s in ("extraction", "synthesis"))
        + strategic().reservation_usd_nano
    )
    if translate:
        assert result.translation_cost is not None
        expected += result.translation_cost.reserve("translation")
    assert result.reserved_usd_nano == expected
    assert AutomaticResearchPlan.model_validate_json(result.model_dump_json()) == result
    assert "credential_digest" not in result.model_dump_json()


def test_target_and_discovery_form_bounded_immutable_request_chain() -> None:
    result = compile(policy(maximum_comparisons=2))
    first = target(result)
    before = first.model_dump_json()
    retained_source = discovery(first)
    second = bind_discovered_candidates(
        result, context(), result.policy, first, retained_source, now=NOW
    )
    assert first.model_dump_json() == before
    assert second.parent_sha256 == first.sha256
    assert second.discovery_sha256 == retained_source.content_sha256
    assert first.plan and second.plan
    assert [p.igdb_id for p in second.plan.profiles] == [100, 101, 102]
    assert second.plan.source_calls == 13
    assert first.plan.histories == second.plan.histories
    old = {c.call_id: c for c in first.plan.calls}
    new = {c.call_id: c for c in second.plan.calls}
    assert all(new[key] == value for key, value in old.items())
    assert any("policy limit" in note for note in second.limitations)
    assert result.sha256 == compile(policy(maximum_comparisons=2)).sha256
    with pytest.raises(ValueError, match="initial execution"):
        bind_discovered_candidates(
            result, context(), result.policy, second, retained_source, now=NOW
        )


def test_target_history_is_exact_saved_binding_not_inferred_comparator_price() -> None:
    result = compile(policy())
    first = target(result)
    assert first.plan
    history = first.plan.histories[0]
    raw = originals(NOW)
    request = request_for(raw, NOW)
    owned = {s.report_id: b for s, b in zip(request.selections, raw)}
    base = build_bundle(request, owned, result.model_plan.source_grants, now=NOW)
    assert history_subject(base, history.request, owned) == "subject-0"
    assert history.request.window_end == NOW
    assert history.request.window_start == NOW - timedelta(days=365)
    assert history.request.baseline_lookback_days == 30
    second = bind_discovered_candidates(
        result, context(), result.policy, first, discovery(first), now=NOW
    )
    assert second.plan and len(second.plan.histories) == 1


def test_missing_prices_and_failed_discovery_retain_available_target_plan() -> None:
    result = compile(policy())
    first = target(result, originals(NOW, prices=False)[0])
    assert first.plan and not first.plan.histories and len(first.plan.profiles) == 1
    second = bind_discovered_candidates(
        result, context(), result.policy, first, None, now=NOW
    )
    assert second.plan == first.plan
    assert second.discovery_sha256 is None
    assert len(second.limitations) == 2
    assert result.model_calls == 4


@pytest.mark.parametrize("case", ["owner", "request", "attempt", "policy", "expired"])
def test_changed_execution_context_never_inherits_a_prior_plan(case: str) -> None:
    result = compile(policy())
    ctx = (
        context(2)
        if case == "owner"
        else context(attempt=101)
        if case == "attempt"
        else context()
    )
    if case == "request":
        ctx = ProductExecutionContext(ctx.owner_user_id, ctx.attempt_id, "b" * 64)
    current = policy(revision=2) if case == "policy" else result.policy
    now = result.deadline_at if case == "expired" else NOW
    with pytest.raises(ValueError, match="binding"):
        result.require_bound(ctx, current, now)


@pytest.mark.parametrize("seconds", [1, 2399])
def test_policy_never_extends_session_to_fit_its_budget(seconds: int) -> None:
    with pytest.raises(SessionAuthorizationRequired):
        compile(policy(), session_seconds=seconds)


@pytest.mark.parametrize(
    "permission", ["source_grants", "profile_permission", "history_permission"]
)
def test_expiring_permission_stops_before_any_provider_dispatch(
    permission: str,
) -> None:
    data = policy().model_dump()
    if permission == "source_grants":
        data[permission][0]["expires_at"] = NOW + timedelta(minutes=39)
    else:
        data[permission]["expires_at"] = NOW + timedelta(minutes=39)
    with pytest.raises(ValueError):
        compile(UniformResearchPolicy.model_validate(data))


def test_different_game_or_discovery_cannot_retarget_execution() -> None:
    result = compile(policy())
    with pytest.raises(ValueError, match="target differs"):
        target(result, originals(NOW)[1])
    first = target(result)
    with pytest.raises(ValueError, match="target execution"):
        bind_discovered_candidates(
            result, context(), result.policy, first, retained(101), now=NOW
        )


def test_a_only_policy_has_no_implicit_source_acquisition() -> None:
    selected = policy(
        profile_permission=None,
        history_permission=None,
        source_charge=None,
        maximum_comparisons=0,
    )
    result = compile(selected)
    first = target(result)
    assert first.plan is None and result.policy.maximum_source_calls == 0
    assert result.deadline_seconds == 1800 and result.model_calls == 4


def frozen_real_plan() -> AutomaticResearchPlan:
    data = policy().model_dump()
    data["strategy_cost"] = APPROVED_STAGE_POLICIES["strategic_synthesis"]
    for grant in data["source_grants"]:
        grant["synthetic"] = False
    for key in ("profile_permission", "history_permission"):
        data[key]["synthetic"] = False
    real_policy = UniformResearchPolicy.model_validate(data)
    selected = JointReportExport.model_validate_json(originals(NOW)[0])
    result = compile_research_plan(
        real_policy,
        context(),
        selected.descriptor.scope.research_object,
        APPROVED_STAGE_POLICIES["extraction"],
        translation_cost=APPROVED_STAGE_POLICIES["language"],
        authorization=BusinessSessionAuthorization(
            UUID(int=1), UUID(int=701), b"s" * 32, NOW + timedelta(hours=2)
        ),
        now=NOW,
    )
    return result


def test_frozen_real_stage_limits_fit_existing_daily_risk_envelope() -> None:
    result = frozen_real_plan()
    assert result.reserved_usd_nano == FULL_PRODUCT_RESERVE == 1_203_188_000
    assert result.model_plan.reservation_usd_nano == 479_432_000
    assert result.policy.maximum_source_calls == 17
    # Valid budget arithmetic is not authority to mix synthetic source content.
    with pytest.raises(ValueError, match="target differs"):
        target(result)


@pytest.mark.parametrize("extra", ["settled_failure", "unknown_fee", "translation"])
def test_automatic_plan_daily_budget_preserves_five_successes_and_three_extras(
    extra: str,
) -> None:
    plan = frozen_real_plan()
    owner, day = plan.owner_user_id, DailyWindow.containing(NOW)
    account = AccountProductPolicy(owner, False)
    history: list[ProductAttempt] = []
    # This projects personal limits; cooldown and shared permits remain separate.
    for seed in range(1, 9):
        translating = seed <= 3 and extra == "translation"
        value = ProductAttempt(
            owner_user_id=owner,
            attempt_id=UUID(int=seed),
            request_sha256=f"{seed:064x}",
            policy_version=PUBLIC_POLICY_VERSION,
            kind="translation" if translating else "report",
            window=day,
            created_at=NOW,
            stages=plan.stages[-1:] if translating else plan.stages,
        )
        counted = DailyUsage.from_attempts(owner, day, history)
        assert counted.refusal(account, PUBLIC_DAILY_LIMITS, value) is None
        if seed == 8:
            pending = DailyUsage.from_attempts(owner, day, (*history, value))
            expected = 6_781_168_000 if extra == "translation" else 9_625_504_000
            assert pending.spent_units + pending.held_units == expected
            assert pending.reserved_reports == pending.reserved_attempts == 1
            assert pending.successful_reports == 4
            assert pending.paid_attempts == 7
        for stage in value.stages:
            value = value.dispatch(stage.stage, NOW)
            if seed <= 3 and extra == "unknown_fee" and stage.stage == "language":
                break
            value = value.settle(stage.stage, stage.reserved_units, NOW)
        if seed <= 3 and not translating:
            value = value.fail_after_fencing(NOW)
        else:
            result = VerifiedProductResult(
                owner_user_id=owner,
                attempt_id=value.attempt_id,
                report_id=f"report-{seed:012x}",
                content_sha256=f"{seed:064x}",
                verified_at=NOW,
            )
            value = value.bind_original(
                result.report_id, result.content_sha256, NOW
            ).complete(result, NOW)
        history.append(value)
    counted = DailyUsage.from_attempts(owner, day, history)
    assert counted.successful_reports == 5
    assert counted.paid_attempts == 8
    assert counted.reserved_reports == counted.reserved_attempts == 0
    assert counted.held_units == (765_228_000 if extra == "unknown_fee" else 0)
    assert counted.spent_units + counted.held_units <= PUBLIC_DAILY_LIMITS.risk_units
    ninth = ProductAttempt(
        owner_user_id=owner,
        attempt_id=UUID(int=9),
        request_sha256="9" * 64,
        policy_version=PUBLIC_POLICY_VERSION,
        kind="translation",
        window=day,
        created_at=NOW,
        stages=plan.stages[-1:],
    )
    assert counted.refusal(account, PUBLIC_DAILY_LIMITS, ninth) == "daily_attempts"


@pytest.mark.parametrize("proof_owner", [None, 2])
def test_missing_or_wrong_owner_authentication_cannot_compile(
    proof_owner: int | None,
) -> None:
    selected = JointReportExport.model_validate_json(originals(NOW)[0])
    proof = (
        BusinessSessionAuthorization(
            UUID(int=proof_owner), UUID(int=701), b"s" * 32, NOW + timedelta(hours=2)
        )
        if proof_owner
        else None
    )
    with pytest.raises(SessionAuthorizationRequired):
        compile_research_plan(
            policy(),
            context(),
            selected.descriptor.scope.research_object,
            synthetic_policy(),
            translation_cost=None,
            authorization=proof,
            now=NOW,
        )


@pytest.mark.parametrize("kind", ["profile", "history", "window"])
def test_mutated_intermediate_source_authority_is_rejected(kind: str) -> None:
    result = compile(policy())
    first = target(result)
    data = first.model_dump()
    if kind == "profile":
        data["plan"]["profiles"][0]["authorization_reference"] = "unapproved"
    elif kind == "history":
        data["plan"]["histories"][0]["use"]["authorization_reference"] = "unapproved"
    else:
        data["plan"]["histories"][0]["request"]["window_start"] -= timedelta(days=1)
    with pytest.raises(ValueError):
        changed = AutomaticCollectionBinding.model_validate(data)
        bind_discovered_candidates(
            result, context(), result.policy, changed, None, now=NOW
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"maximum_comparisons": 6},
        {"history_days": 731},
        {"baseline_lookback_days": 31},
        {"source_charge": None},
        {"profile_permission": None},
        {"game_ids": (100,)},
        {"audience": "administrator"},
    ],
)
def test_unknown_scope_or_larger_call_inventory_has_no_fallback(
    changes: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        policy(**changes)
