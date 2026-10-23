"""Normal-flow C identity derivation without lookups, model calls or SQL."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_news_plan import (
    AutomaticNewsBinding,
    bind_automatic_news,
    verify_unplanned_news_absence,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionReceipt,
)
from game_market_intel.research_reports.joint_contract import JointBinding, JointScope
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.news_collection_completion import (
    verify_news_absence,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_news_planning import attempt, news_policy, usage
    from test_automatic_research_planning import compile, context, discovery, target
    from test_edition_base_report import Fixtures, admission
    from test_news_collection_completion import projected
    from test_private_source_failures import run
    from test_strategy_core import NOW
else:
    # Runtime imports use the test package; mypy resolves explicit fixture files.
    from tests.unit.test_automatic_news_planning import attempt, news_policy, usage
    from tests.unit.test_automatic_research_planning import (
        compile,
        context,
        discovery,
        target,
    )
    from tests.unit.test_edition_base_report import Fixtures, admission
    from tests.unit.test_news_collection_completion import projected
    from tests.unit.test_private_source_failures import run
    from tests.unit.test_strategy_core import NOW

# A bound root is saved before this deterministic source planning instant.
READY = NOW + timedelta(seconds=2)


def saved(execution: AutomaticResearchPlan, raw: bytes) -> ProductAttempt:
    value = attempt(execution)
    for name in ("extraction", "synthesis"):
        assert name == "extraction" or name == "synthesis"
        value = value.dispatch(name, NOW).settle(name, 1, NOW)
    original = JointReportExport.model_validate_json(raw)
    return value.bind_original(
        original.report.report_id, hashlib.sha256(raw).hexdigest(), NOW
    )


def initial(
    execution: AutomaticResearchPlan, raw: bytes
) -> tuple[tuple[CollectionReceipt, ...], RetainedCompetitiveProfile | None]:
    binding = target(execution, raw)
    rows = (
        tuple(
            CollectionReceipt(call=call)
            if call.stage == "history"
            else CollectionReceipt(
                call=call,
                state="settled",
                observation=CollectionObservation(
                    status_code=200, received_bytes=16, body_complete=True, elapsed_ms=1
                ),
                spent_usd_nano=0,
            )
            for call in binding.plan.calls
        )
        if binding.plan
        else ()
    )
    return rows, discovery(binding) if binding.plan and binding.plan.profiles else None


def derive(
    execution: AutomaticResearchPlan,
    raw: bytes,
    *,
    current: ProductAttempt | None = None,
    ctx: ProductExecutionContext | None = None,
    policy: UniformResearchPolicy | None = None,
    changes: dict[str, Any] | None = None,
) -> AutomaticNewsBinding:
    rows, profile = initial(execution, raw)
    args: dict[str, Any] = dict(target_receipts=rows, discovery=profile, now=READY)
    args.update(changes or {})
    # This target-only fixture explicitly releases every unattempted competitor
    # call. An absent candidate journal cannot prove a safe omission.
    candidate, expanded = append_candidate_receipts(
        execution,
        context(execution.owner_user_id.int),
        execution.policy,
        target(execution, raw),
        args["target_receipts"],
        args["discovery"],
        now=READY,
    )
    initial_ids = {row.call.call_id for row in rows}
    if (
        "candidate_receipts" not in args
        and candidate.plan
        and any(row.call.call_id not in initial_ids for row in expanded)
    ):
        args["candidate_receipts"] = tuple(
            row
            if row.call.call_id in initial_ids
            else CollectionReceipt(call=row.call, state="released")
            for row in expanded
        )
    return bind_automatic_news(
        execution,
        ctx or context(execution.owner_user_id.int),
        policy or execution.policy,
        current or saved(execution, raw),
        raw,
        **args,
    )


@pytest.mark.parametrize("owner,game", [(1, 0), (2, 1), (3, 0), (100000, 1)])
@pytest.mark.parametrize("ongoing", [False, True])
def test_normal_saved_identity_automatically_binds_eligible_accounts(
    owner: int, game: int, ongoing: bool
) -> None:
    execution = compile(
        news_policy(ongoing=ongoing), owner=owner, game=game, translate=True
    )
    raw = originals(NOW)[game]
    binding = derive(execution, raw)
    plan = binding.plan
    assert plan and execution.policy.news
    assert plan.owner_user_id == UUID(int=owner)
    assert plan.attempt_id == execution.attempt_id
    assert plan.request_sha256 == execution.request_sha256
    assert plan.parent_execution_sha256 == execution.sha256
    assert plan.sources[0].request.subject_id == "subject-0"
    assert plan.sources[0].request.steam_app_id == 1000 + game
    assert plan.sources[0].request.count == execution.policy.news.maximum_items
    assert plan.sources[0].request.window_start == READY - timedelta(days=30)
    assert plan.sources[0].permission.model_metrics is False
    assert plan.sources[0].feed_names == ("synthetic-news-feed",)
    assert (
        plan.sources[0].permission.retention_until
        == execution.policy.news.permission.retention_until
    )
    assert plan.sources[0].permission.expires_at == (
        execution.deadline_at
        if ongoing
        else execution.policy.news.permission.expires_at
    )
    assert plan.source_calls == 1 and plan.model_calls == 2
    assert tuple(o.subject_id for o in binding.omissions) == (
        ("igdb-101", "igdb-102", "igdb-103") if game == 0 else ()
    )
    assert all(
        o.reason == "competitive_profile_has_no_steam_binding"
        for o in binding.omissions
    )
    assert (
        AutomaticNewsBinding.model_validate_json(binding.model_dump_json()) == binding
    )
    assert derive(execution, raw) == binding
    # Identity-only bindings select calls; they are not newly collected news evidence.
    assert plan.sources[0].identity_sha256 == fingerprint(
        {
            "original_sha256": hashlib.sha256(raw).hexdigest(),
            "selected_object_sha256": execution.selected_object_sha256,
            "steam_binding": next(
                b
                for b in JointReportExport.model_validate_json(
                    raw
                ).descriptor.scope.bindings
                if b.stream == "steam_store"
            ).model_dump(mode="json"),
        }
    )


@pytest.mark.parametrize("version", [4, 7])
def test_zero_verified_identities_release_only_unused_news_and_preserve_root(
    version: int,
) -> None:
    execution = compile(
        news_policy(version=f"uniform-research-policy-v{version}"), translate=True
    )
    raw = originals(NOW, prices=False, steam_identity=False)[0]
    value = saved(execution, raw)
    binding = derive(execution, raw, current=value)
    assert binding.plan is None
    assert binding.omissions[0].reason == "missing_steam_identity"
    assert len(binding.omissions) == 4
    proof = verify_unplanned_news_absence(execution, binding, value, now=READY)
    updated = value.accept_news_absence(proof)
    assert proof.reason == "no_verified_news_identity"
    assert proof.collection_sha256 == fingerprint([])
    assert updated.original == value.original
    assert updated.stages[:2] == value.stages[:2]
    assert updated.stages[4:] == value.stages[4:]
    assert all(s.state == "no_evidence" for s in updated.stages[2:4])
    assert usage(updated).spent_units == usage(value).spent_units == 2
    assert usage(updated).paid_attempts == 1 and usage(updated).successful_reports == 0
    assert updated.held_units == value.held_units - sum(
        s.reserved_units for s in value.stages[2:4]
    )
    assert updated.accept_news_absence(proof) == updated


def test_missing_b_discovery_keeps_target_news() -> None:
    execution = compile(news_policy())
    raw = originals(NOW)[0]
    rows, _ = initial(execution, raw)
    failed = tuple(
        CollectionReceipt(call=row.call, state="released")
        if row.call.stage != "history"
        else row
        for row in rows
    )
    binding = derive(
        execution, raw, changes={"target_receipts": failed, "discovery": None}
    )
    assert binding.plan and binding.plan.source_calls == 1
    assert binding.omissions == ()
    assert binding.target_receipts_sha256 == fingerprint(
        [r.model_dump(mode="json") for r in failed]
    )


def test_no_auxiliary_policy_needs_no_fabricated_b_receipt() -> None:
    data = news_policy().model_dump()
    data.update(
        profile_permission=None,
        history_permission=None,
        source_charge=None,
        maximum_comparisons=0,
    )
    data["news"]["maximum_subjects"] = 1
    execution = compile(UniformResearchPolicy.model_validate(data))
    raw = originals(NOW)[0]
    binding = derive(execution, raw)
    assert binding.plan and binding.plan.source_calls == 1
    assert binding.omissions == () and binding.target_receipts_sha256 == fingerprint([])


@pytest.mark.parametrize("case", ["owner", "attempt", "request", "policy", "expired"])
def test_changed_authority_cannot_reuse_saved_identity(case: str) -> None:
    execution = compile(news_policy())
    raw = originals(NOW)[0]
    ctx = (
        context(2)
        if case == "owner"
        else context(attempt=101)
        if case == "attempt"
        else context()
    )
    if case == "request":
        ctx = ProductExecutionContext(ctx.owner_user_id, ctx.attempt_id, "c" * 64)
    with pytest.raises(ValueError):
        derive(
            execution,
            raw,
            ctx=ctx,
            policy=news_policy(revision=2) if case == "policy" else None,
            changes={"now": execution.deadline_at} if case == "expired" else None,
        )


@pytest.mark.parametrize(
    "case", ["absent", "changed", "unresolved", "cleanup", "foreign_discovery"]
)
def test_b_discovery_requires_known_target_calls(case: str) -> None:
    execution = compile(news_policy())
    raw = originals(NOW)[0]
    rows, profile = initial(execution, raw)
    if case == "absent":
        rows = ()
    elif case == "changed":
        rows = rows[1:]
    elif case == "unresolved":
        rows = (CollectionReceipt(call=rows[0].call, state="dispatched"), *rows[1:])
    elif case == "cleanup":
        rows = tuple(
            CollectionReceipt(call=r.call, state="released")
            if r.call.stage == "revoke"
            else r
            for r in rows
        )
    else:
        assert profile
        profile = profile.model_copy(
            update={
                "use": profile.use.model_copy(
                    update={"authorization_reference": "foreign-purpose"}
                )
            }
        )
    with pytest.raises(ValueError):
        derive(execution, raw, changes={"target_receipts": rows, "discovery": profile})


@pytest.mark.parametrize(
    "case", ["news_dispatched", "original", "closed", "foreign_attempt", "no_news"]
)
def test_zero_subject_omission_preserves_execution_fences(case: str) -> None:
    execution = compile(news_policy())
    raw = originals(NOW, prices=False, steam_identity=False)[0]
    value = saved(execution, raw)
    binding = derive(execution, raw, current=value)
    if case == "news_dispatched":
        value = value.dispatch("news_research", READY)
    elif case == "original":
        value = saved(execution, originals(NOW)[0])
    elif case == "closed":
        value = value.fail_after_fencing(READY)
    elif case == "foreign_attempt":
        value = value.model_copy(update={"attempt_id": UUID(int=900)})
    else:
        data = execution.model_dump()
        data["policy"].pop("news")
        data["policy"]["version"] = "uniform-research-policy-v1"
        data["version"] = "automatic-research-plan-v1"
        execution = AutomaticResearchPlan.model_validate(data)
    with pytest.raises(ValueError):
        verify_unplanned_news_absence(execution, binding, value, now=READY)


def test_available_identity_is_not_an_empty_source_result() -> None:
    execution = compile(news_policy())
    raw = originals(NOW)[0]
    binding = derive(execution, raw)
    with pytest.raises(ValueError):
        verify_unplanned_news_absence(
            execution, binding, saved(execution, raw), now=READY
        )


@pytest.mark.parametrize("translate", [False, True])
def test_news_preserves_later_stage_time(translate: bool) -> None:
    execution = compile(news_policy(), translate=translate)
    raw = originals(NOW)[0]
    # News alone fits 728 seconds, but the following strategy queue/operation does not.
    late = execution.deadline_at - timedelta(seconds=800)
    with pytest.raises(ValueError, match="later-stage budget"):
        derive(execution, raw, changes={"now": late})


def test_original_hash_and_selected_game_are_both_checked() -> None:
    execution = compile(news_policy())
    raw = originals(NOW)[0]
    value = saved(execution, raw)
    rows, profile = initial(execution, raw)
    with pytest.raises(ValueError):
        bind_automatic_news(
            execution,
            context(),
            execution.policy,
            value,
            raw + b" ",
            rows,
            profile,
            now=READY,
        )
    with pytest.raises(ValueError):
        derive(execution, originals(NOW)[1], ctx=context())


def test_inherited_base_steam_identity_never_becomes_selected_edition_news() -> None:
    admitted = admission()
    base = admitted.scope.edition_base
    assert base
    base = base.model_copy(update={"inherited_streams": ("steam_store",)})
    scope = admitted.scope.model_dump()
    scope["edition_base"] = base
    scope["bindings"] = (
        *admitted.scope.bindings,
        JointBinding(
            stream="steam_store",
            provider_id="123456",
            method="official_cross_id",
            selected_title=base.title,
            evidence_references=base.evidence_references,
            game_type="base_game",
            platform="Windows",
            region="US",
        ),
    )
    admitted.scope = JointScope.model_validate(scope)
    original, _, _ = run(Fixtures(), admitted)
    assert isinstance(original, JointReportExport)
    data = compile(news_policy()).model_dump()
    data["selected_object_sha256"] = fingerprint(
        original.descriptor.scope.research_object.model_dump(mode="json")
    )
    execution = AutomaticResearchPlan.model_validate(data)
    raw = original.model_dump_json().encode()
    binding = derive(execution, raw)
    assert binding.plan is None
    assert binding.omissions[0].reason == "inherited_base_identity"
    assert binding.omissions[0].identity == "IGDB:200"
    proof = verify_unplanned_news_absence(
        execution, binding, saved(execution, raw), now=READY
    )
    assert (proof.reason, binding.plan) == ("no_verified_news_identity", None)


@pytest.mark.parametrize("feed", [None, "synthetic-news-feed", "unapproved-feed"])
def test_derived_call_and_observed_news_share_the_same_product_fee_scope(
    feed: str | None,
) -> None:
    execution = compile(news_policy(), translate=True)
    raw = originals(NOW)[0]
    value = saved(execution, raw)
    binding = derive(execution, raw, current=value)
    assert binding.plan
    plan = binding.plan
    receipt = projected(plan.sources[0], feed=feed)
    completed = READY + timedelta(seconds=1)
    if feed == "synthetic-news-feed":
        with pytest.raises(ValueError, match="known source inventory"):
            verify_news_absence(execution, plan, value, (receipt,), now=completed)
        assert all(s.state == "planned" for s in value.stages[2:])
    else:
        proof = verify_news_absence(execution, plan, value, (receipt,), now=completed)
        result = value.accept_news_absence(proof)
        assert proof.reason == "no_usable_news_evidence"
        assert result.original == value.original
        assert result.stages[4:] == value.stages[4:]
        assert usage(result).paid_attempts == 1
