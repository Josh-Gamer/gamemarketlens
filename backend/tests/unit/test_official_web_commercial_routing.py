"""Web-plan commercial routing; simulated SQL/HTTP, no native or live claim."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_commands import ReportJobCommand
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import ProductJobStarted
from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_gamalytic_input import (
    AutomaticGamalyticTargetInput,
)
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.expired_commercial_input import (
    reconstruct_expired_commercial_scope,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    import test_gamalytic_collection_accounting as accounting_fixture
    import test_owned_commercial_phase as coordinator_fixture
    from test_automatic_gamalytic_comparisons import Case, case, changed_identity
    from test_automatic_gamalytic_input import snapshot
    from test_automatic_gamalytic_target import Inputs, inputs
    from test_automatic_official_web_planning import product, web_policy
    from test_automatic_research_planning import compile, context, target
    from test_commercial_product_phases import checkpoint
    from test_product_job_start import repository, service, visible
    from test_strategy_core import NOW
else:
    from tests.unit import test_gamalytic_collection_accounting as accounting_fixture
    from tests.unit import test_owned_commercial_phase as coordinator_fixture
    from tests.unit.test_automatic_gamalytic_comparisons import (
        Case,
        case,
        changed_identity,
    )
    from tests.unit.test_automatic_gamalytic_input import snapshot
    from tests.unit.test_automatic_gamalytic_target import Inputs, inputs
    from tests.unit.test_automatic_official_web_planning import product, web_policy
    from tests.unit.test_automatic_research_planning import compile, context, target
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_product_job_start import repository, service, visible
    from tests.unit.test_strategy_core import NOW

type Kind = Literal["target", "comparisons"]


def extended_policy(old: UniformResearchPolicy) -> UniformResearchPolicy:
    web = web_policy().official_web
    assert web is not None
    return UniformResearchPolicy.model_validate(
        {
            **old.model_dump(),
            "version": "uniform-research-policy-v9",
            "official_web": web.model_dump(),
        }
    )


def web_target() -> Inputs:
    old = inputs()
    assert isinstance(old.stored.command, ReportJobCommand)
    policy = extended_policy(old.current_policy)
    execution = compile_research_plan(
        policy,
        old.context,
        old.stored.command.identity.scope.research_object,
        old.execution.root_cost,
        translation_cost=None,
        authorization=old.authorization,
        now=NOW,
    )
    return replace(
        old,
        execution=execution,
        current_policy=policy,
        attempt=product(execution),
        quote=ProductJobQuote.automatic(execution),
        checkpoint=checkpoint(execution),
    )


def web_comparisons() -> Case:
    old = case()
    source = old.source
    assert source.prior_receipts and source.collection and source.bundle
    plan = compile(extended_policy(source.execution.policy))
    first = target(plan, source.original_bytes)
    assert first.plan and source.discovery
    # Rebuild synthetic acquisition custody for the new plan's permissions.
    # This never rebinds production evidence or renews a saved source grant.
    prior = tuple(
        row.model_copy(update={"call": call})
        for row, call in zip(source.prior_receipts, first.plan.calls, strict=True)
    )
    discovery = source.discovery.model_copy(update={"use": first.plan.profiles[0]})
    candidate, _ = append_candidate_receipts(
        plan,
        context(),
        plan.policy,
        first,
        prior,
        discovery,
        now=NOW + timedelta(seconds=30),
    )
    assert candidate.plan and source.bundle.news_identities
    uses = {row.igdb_id: row for row in candidate.plan.profiles}
    profiles = {
        row.content.profile.source_game_id: row.model_copy(
            update={"use": uses[row.content.profile.source_game_id]}
        )
        for row in source.bundle.profiles
    }
    all_profiles = {**profiles, discovery.content.profile.source_game_id: discovery}
    bundle = type(source.bundle).model_validate(
        {
            **source.bundle.model_dump(),
            "discovery": discovery,
            "profiles": tuple(profiles.values()),
            "news_identities": tuple(
                row.model_copy(update={"profile": all_profiles[row.content.igdb_id]})
                for row in source.bundle.news_identities
            ),
        }
    )
    rows = tuple(
        row.model_copy(update={"call": call})
        for row, call in zip(
            source.collection.collection_receipts, candidate.plan.calls, strict=True
        )
    )
    collection = AutomaticCollectionRun.model_validate(
        {
            **source.collection.model_dump(),
            "binding_sha256": candidate.sha256,
            "plan": candidate.plan,
            "automatic_budget": plan.budget,
            "collection_receipts": rows,
            "bundle_sha256": bundle.sha256,
        }
    )
    attempt = ProductAttempt.model_validate(
        {
            **source.attempt.model_dump(),
            "execution_budget": plan.budget,
            "source_charges": plan.source_charges,
        }
    )
    cp = checkpoint(plan, prefix=3)
    cp = cp.model_copy(
        update={
            "completed": (
                cp.completed[0],
                old.checkpoint.completed[1],
                old.checkpoint.completed[2].model_copy(
                    update={
                        "reference": old.checkpoint.completed[2].reference.model_copy(
                            update={"content_sha256": bundle.sha256}
                        )
                    }
                ),
            )
        }
    )
    return replace(
        old,
        source=replace(
            source,
            execution=plan,
            attempt=attempt,
            target=first,
            candidate=candidate,
            prior_receipts=prior,
            discovery=discovery,
            collection=collection,
            bundle=bundle,
        ),
        checkpoint=cp,
    )


def probe(
    monkeypatch: pytest.MonkeyPatch, kind: Kind
) -> coordinator_fixture.CoordinatorProbe:
    selected, comparison = web_target(), web_comparisons()
    phases = {
        "target": GamalyticPhaseBinding.bind(selected.execution, selected.bind()),
        "comparisons": GamalyticPhaseBinding.bind(
            comparison.source.execution, comparison.bind()
        ),
    }
    monkeypatch.setattr(accounting_fixture, "phase", lambda value: phases[value])
    monkeypatch.setattr(coordinator_fixture, "inputs", lambda: selected)
    monkeypatch.setattr(coordinator_fixture, "case", lambda: comparison)
    return coordinator_fixture.CoordinatorProbe(kind)


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("status", [200, 503, "timeout"])
def test_web_plan_runs_owned_commercial_stage_and_reuses_seal(
    monkeypatch: pytest.MonkeyPatch, kind: Kind, status: int | str
) -> None:
    value = probe(monkeypatch, kind)
    value.responses = [status] * len(value.records)
    before = value.progress.attempt.model_dump_json()

    async def run() -> None:
        with value.scope():
            result = await value.run_owned()
            repeated = await value.run_owned()
        assert result == repeated == value.persisted
        assert value.requests == len(value.phase.calls)
        assert len(result.snapshots) == (value.requests if status == 200 else 0)
        assert value.progress.attempt.model_dump_json() == before
        assert (
            value.progress.attempt.source_charges
            == value.progress.execution.source_charges
        )
        assert not value.progress.attempt.successful_report
        assert value.scheduler.state.active == value.scheduler.state.waiting == 0
        assert all(
            row.binding.parent_execution_sha256 == value.progress.execution.sha256
            and row.binding.owner_user_id == value.claim.context.owner_user_id
            and row.binding.request_sha256 == value.claim.context.request_sha256
            for row in result.records
        )

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["bind", "reserve", "observe", "publish", "seal"])
def test_web_plan_unknown_commit_does_not_release_or_retry(
    monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    value = probe(monkeypatch, "target")
    value.fail_commit = failure

    async def run() -> None:
        with value.scope(), pytest.raises(ResearchCostUncertain):
            await value.run_owned()
        assert value.actions.count(failure) == 1
        assert value.requests == (0 if failure in {"bind", "reserve"} else 1)
        assert all(
            row.receipt is None
            and row.cancelled_at is None
            and row.held_units == row.reservation.reserved_units
            for row in value.progress.attempt.source_charges
        )
        assert value.progress.attempt.result is None

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["session", "cancelled", "worker", "quote"])
def test_web_plan_commercial_protections_refuse_before_dispatch(
    monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    value = probe(monkeypatch, "target")

    async def run() -> None:
        with value.scope():
            if failure == "session":
                value.now = value.proof.admission_deadline
            elif failure == "worker":
                value.claim = replace(
                    value.claim,
                    lease=value.claim.lease.model_copy(
                        update={"worker_id": UUID(int=999)}
                    ),
                )
            elif failure == "quote":
                value.claim = replace(value.claim, quote=inputs().quote)
            with pytest.raises((SessionAuthorizationRequired, ResearchCostUnavailable)):
                await value.coordinator.execute(
                    value.claim,
                    value.progress,
                    cancelled=lambda: failure == "cancelled",
                    check=value.check,
                )
        assert value.requests == 0 and not value.actions

    asyncio.run(run())


def test_web_comparison_omission_preserves_other_owned_sources() -> None:
    value = changed_identity(web_comparisons(), "ambiguous")
    result = value.bind()
    assert result.subjects[0].omission == "ambiguous_steam_identity"
    assert [
        row.collection.request.steam_app_id for row in result.subjects if row.collection
    ] == [2102, 2103]
    assert value.source.execution.policy.news
    assert value.source.execution.policy.news.maximum_subjects == 1
    assert value.source.attempt.original is not None


def test_expired_web_target_reconstructs_original_clock_only() -> None:
    selected = web_target()
    phase = selected.checkpoint.current
    assert phase is not None
    now = phase.deadline_at + timedelta(seconds=1)
    before = selected.attempt.model_dump_json()
    recovered = reconstruct_expired_commercial_scope(
        snapshot(selected),
        selected.execution,
        selected.attempt,
        selected.checkpoint,
        selected.context,
        selected.quote,
        selected.stored,
        selected.current_policy,
        authorization=selected.authorization,
        now=now,
    )
    assert recovered == GamalyticPhaseBinding.bind(selected.execution, selected.bind())
    assert all(call.deadline_at < now for call in recovered.calls)
    assert selected.attempt.model_dump_json() == before
    with pytest.raises(ValueError):
        selected.bind(at=now)
    captured = AutomaticGamalyticTargetInput.capture(snapshot(selected))
    assert captured.attempt.source_charges == selected.execution.source_charges


@pytest.mark.parametrize("failure", [None, "custody", "commit", "plan"])
def test_web_pre_root_resume_uses_restricted_command_and_same_reservations(
    failure: str | None,
) -> None:
    owner, work, prior, _ = service()
    selected = web_target()
    claim = replace(
        prior,
        lease=prior.lease.model_copy(
            update={
                "owner_user_id": selected.execution.owner_user_id,
                "request_id": selected.execution.attempt_id,
                "request_sha256": selected.execution.request_sha256,
            }
        ),
        stored=selected.stored,
        quote=selected.quote,
        authorization=replace(
            prior.authorization, owner=selected.execution.owner_user_id
        ),
    )
    receipt = ProductJobStarted(
        started=True,
        replayed=True,
        job=visible(claim, started=True),
        attempt=selected.attempt,
    )
    work.owner_user_id = selected.execution.owner_user_id
    work.daily_products.read.return_value = receipt.attempt
    work.product_jobs.resume.return_value = receipt
    work.strategy.read_automatic_plan_bytes.return_value = canonical(selected.execution)
    if failure == "custody":
        work.product_jobs.resume.side_effect = PersistenceConflictError()
    elif failure == "commit":
        work.commit.side_effect = PersistenceUnavailableError()
    elif failure == "plan":
        work.strategy.read_automatic_plan_bytes.return_value = None
    if failure is None:
        result = owner.start_report(claim)
        assert isinstance(result, ProductStart)
        assert result.resumed and not result.replayed
        assert result.attempt == selected.attempt
        assert result.automatic_plan == selected.execution
        assert result.attempt.held_units == selected.quote.risk_units
        work.commit.assert_called_once_with()
    else:
        with pytest.raises((PersistenceConflictError, PersistenceUnavailableError)):
            owner.start_report(claim)
    work.product_jobs.resume.assert_called_once_with(claim)
    work.product_jobs.start.assert_not_called()
    work.daily_products.prepare_automatic.assert_not_called()
    work.daily_products.reserve_automatic.assert_not_called()


@pytest.mark.parametrize(
    "failure", [None, "old_quote", "old_budget", "dispatched", "owner"]
)
def test_web_repository_resume_requires_exact_pair_and_untouched_root(
    monkeypatch: pytest.MonkeyPatch, failure: str | None
) -> None:
    repo, session = repository(monkeypatch)
    _, _, prior, _ = service()
    selected = web_target()
    claim = replace(
        prior,
        lease=prior.lease.model_copy(
            update={
                "owner_user_id": selected.execution.owner_user_id,
                "request_id": selected.execution.attempt_id,
                "request_sha256": selected.execution.request_sha256,
            }
        ),
        stored=selected.stored,
        quote=selected.quote,
    )
    attempt = selected.attempt
    if failure == "old_quote":
        claim = replace(claim, quote=inputs().quote)
    elif failure == "old_budget":
        attempt = inputs().attempt
    elif failure == "dispatched":
        attempt = attempt.dispatch("extraction", NOW)
    elif failure == "owner":
        attempt = attempt.model_copy(update={"owner_user_id": UUID(int=2)})
    receipt = ProductJobStarted(
        started=True,
        replayed=True,
        job=visible(claim, started=True).model_copy(
            update={"execution_deadline": attempt.expires_at}
        ),
        attempt=attempt,
    )
    session.scalar.return_value = receipt.model_dump(mode="json")
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        if failure is None:
            assert repo.resume(claim) == receipt
        else:
            with pytest.raises(PersistenceConflictError):
                repo.resume(claim)
    session.commit.assert_not_called()
