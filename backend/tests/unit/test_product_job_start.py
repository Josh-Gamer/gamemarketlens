"""Offline acceptance/start transactions; no HTTP or capacity claim."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import (
    DailyWindow,
    ProductAttempt,
    ProductStage,
)
from game_market_intel.product_job_commands import ReportJobCommand, canonical_json
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import (
    ProductJobAccepted,
    ProductJobRejected,
    ProductJobStarted,
    ProductJobStartRefused,
    PublicProductJob,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
    compile_research_plan,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.product_job_claim import ProductJobClaim
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql import daily_product
from game_market_intel.storage.postgresql import product_job_repository as module
from game_market_intel.storage.postgresql.product_queue_catalog import CONTRACT
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from test_automatic_product_admission import repository as daily_repository
    from test_automatic_research_planning import policy
    from test_product_job_claim import WORKER, receipt
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_product_admission import (
        repository as daily_repository,
    )
    from tests.unit.test_automatic_research_planning import policy
    from tests.unit.test_product_job_claim import WORKER, receipt
    from tests.unit.test_strategy_core import NOW


def prepared() -> tuple[ProductJobClaim, AutomaticResearchPlan]:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    command = claim.stored.command
    assert isinstance(command, ReportJobCommand)
    root = claim.quote.stages[0].cost_policy
    assert root is not None
    plan = compile_research_plan(
        policy(),
        claim.context,
        command.identity.scope.research_object,
        root,
        translation_cost=None,
        authorization=claim.authorization,
        now=NOW,
    )
    return claim, plan


def visible(claim: ProductJobClaim, *, started: bool = False) -> PublicProductJob:
    return PublicProductJob(
        request_id=claim.context.attempt_id,
        kind="report",
        state="processing" if started else "queued",
        phase="preparation" if started else None,
        revision=3 if started else 1,
        accepted_at=NOW,
        wait_deadline=NOW + timedelta(minutes=20),
        execution_started_at=NOW if started else None,
        execution_deadline=(NOW + timedelta(seconds=claim.quote.execution_seconds))
        if started
        else None,
        closed_at=None,
        cancellation_requested_at=None,
        report_id=None,
    )


def start_receipt(
    claim: ProductJobClaim, plan: AutomaticResearchPlan
) -> ProductJobStarted:
    return ProductJobStarted(
        started=True,
        replayed=False,
        job=visible(claim, started=True),
        attempt=ProductAttempt(
            owner_user_id=claim.context.owner_user_id,
            attempt_id=claim.context.attempt_id,
            request_sha256=claim.context.request_sha256,
            policy_version="synthetic-daily-v1",
            kind="report",
            window=DailyWindow.containing(NOW),
            created_at=NOW,
            stages=plan.stages,
            execution_budget=plan.budget,
        ),
    )


def refusal(claim: ProductJobClaim) -> ProductJobStartRefused:
    return ProductJobStartRefused(
        started=False,
        reason="daily_risk",
        job=visible(claim).model_copy(update={"state": "processing", "revision": 2}),
    )


def repository(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[module.PostgresqlProductJobRepository, MagicMock]:
    session = MagicMock(spec=Session)
    monkeypatch.setattr(module, "admit_product_transaction", lambda _s: CONTRACT)
    monkeypatch.setattr(module, "require_transaction_authorization", lambda *_: None)
    return module.PostgresqlProductJobRepository(
        session, UUID(int=1), lambda: None
    ), session


def service() -> tuple[
    OwnedProductJobService, MagicMock, ProductJobClaim, AutomaticResearchPlan
]:
    claim, plan = prepared()
    uow = MagicMock(spec=PostgresqlAuthenticatedPersistenceUnitOfWork)
    uow.owner_user_id = claim.context.owner_user_id
    uow.__enter__.return_value = uow
    uow.product_jobs.read.return_value = None
    uow.product_jobs.preflight.return_value = None
    uow.daily_products.read.return_value = None
    uow.daily_products.prepare_automatic.return_value = plan
    uow.research_cost.policy.return_value = plan.root_cost
    uow.product_jobs.admit.return_value = ProductJobAccepted(
        accepted=True, replayed=False, job=visible(claim)
    )
    uow.product_jobs.start.return_value = start_receipt(claim, plan)
    return OwnedProductJobService(lambda _: uow), uow, claim, plan


@pytest.mark.parametrize("outcome", ["committed", "absent", "unknown"])
def test_cancel_notifies_recovery_after_confirmed_commit_only(outcome: str) -> None:
    _, uow, claim, _ = service()
    status = visible(claim).model_copy(
        update={
            "state": "cancelled",
            "closed_at": NOW,
            "cancellation_requested_at": NOW,
        }
    )
    uow.product_jobs.cancel.return_value = None if outcome == "absent" else status
    observed: list[bool] = []

    def notify() -> None:
        uow.commit.assert_called_once_with()
        uow.__exit__.assert_called_once()
        observed.append(True)

    jobs = OwnedProductJobService(lambda _: uow, on_change=notify)
    if outcome == "unknown":
        uow.commit.side_effect = PersistenceUnavailableError()
        with pytest.raises(PersistenceUnavailableError):
            jobs.cancel(claim.context.owner_user_id, claim.context.attempt_id)
    else:
        result = jobs.cancel(claim.context.owner_user_id, claim.context.attempt_id)
        assert result == (None if outcome == "absent" else status)
    assert observed == ([True] if outcome == "committed" else [])
    uow.commit.assert_called_once_with()


def test_candidate_only_reads_policy_without_binding_reserving_or_maintenance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session, saved, bound = daily_repository(monkeypatch)
    monkeypatch.setattr(daily_product, "admit_product_transaction", lambda _s: CONTRACT)
    claim, expected = prepared()
    command = claim.stored.command
    assert isinstance(command, ReportJobCommand)
    with authorization_scope(claim.authorization):
        actual = repo.prepare_automatic(
            claim.context,
            command.identity.scope.research_object,
            expected.root_cost,
            None,
        )
    assert actual == expected
    assert not bound
    saved.assert_not_called()
    session.commit.assert_not_called()
    assert not any(
        "maintain_owned" in str(c) or "lock_" in str(c)
        for c in session.scalar.call_args_list
    )


def test_quote_acceptance_commits_once_without_issuing_execution() -> None:
    owner, uow, claim, plan = service()
    events: list[str] = []
    uow.commit.side_effect = lambda: events.append("commit")
    result = owner.accept_report(claim.context, claim.stored)
    assert isinstance(result, ProductJobAccepted) and events == ["commit"]
    assert uow.product_jobs.admit.call_args.args == (
        claim.context,
        claim.stored,
        claim.quote,
    )
    uow.daily_products.prepare_automatic.assert_called_once()
    uow.daily_products.lock_execution.assert_not_called()
    uow.daily_products.reserve_automatic.assert_not_called()
    uow.daily_products.reserve.assert_not_called()
    uow.product_jobs.start.assert_not_called()
    uow.report_translation.policy.assert_not_called()
    assert plan.created_at == claim.quote.quoted_at


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("method", ["accept", "start"])
def test_selected_language_keeps_translation_policy_in_acceptance_and_start(
    language: str, method: str
) -> None:
    owner, uow, claim, prior = service()
    command = claim.stored.command
    assert isinstance(command, ReportJobCommand)
    command = command.model_copy(update=dict(report_language=language))
    translation = prior.root_cost.model_copy(update=dict(translation_output=512))
    plan = compile_research_plan(
        prior.policy,
        claim.context,
        command.identity.scope.research_object,
        prior.root_cost,
        translation_cost=translation,
        authorization=claim.authorization,
        now=NOW,
    )
    claim = replace(
        claim,
        stored=claim.stored.model_copy(update=dict(command=command)),
        quote=ProductJobQuote.automatic(plan),
    )
    uow.report_translation.policy.return_value = translation
    uow.daily_products.prepare_automatic.return_value = plan
    uow.product_jobs.start.return_value = start_receipt(claim, plan)
    if method == "accept":
        assert isinstance(
            owner.accept_report(claim.context, claim.stored), ProductJobAccepted
        )
    else:
        assert isinstance(owner.start_report(claim), ProductStart)
    uow.report_translation.policy.assert_called_once_with()
    uow.daily_products.prepare_automatic.assert_called_once_with(
        claim.context,
        command.identity.scope.research_object,
        prior.root_cost,
        translation,
    )
    uow.commit.assert_called_once_with()


def test_existing_acceptance_is_readable_without_requoting_current_policy() -> None:
    owner, uow, claim, _ = service()
    prior = ProductJobAccepted(accepted=True, replayed=True, job=visible(claim))
    uow.product_jobs.read.return_value = prior.job
    uow.product_jobs.replay.return_value = prior
    assert owner.accept_report(claim.context, claim.stored) == prior
    uow.product_jobs.admit.assert_not_called()
    uow.research_cost.policy.assert_not_called()
    uow.daily_products.prepare_automatic.assert_not_called()
    uow.commit.assert_not_called()
    uow.rollback.assert_called_once()


@pytest.mark.parametrize("method", ["accept", "start"])
def test_commit_unknown_never_returns_acceptance_or_execution(method: str) -> None:
    owner, uow, claim, _ = service()
    uow.commit.side_effect = PersistenceUnavailableError()
    with pytest.raises(PersistenceUnavailableError):
        if method == "accept":
            owner.accept_report(claim.context, claim.stored)
        else:
            owner.start_report(claim)
    uow.commit.assert_called_once()
    assert uow.product_jobs.admit.call_count == int(method == "accept")
    assert uow.product_jobs.start.call_count == int(method == "start")
    uow.daily_products.reserve.assert_not_called()


def test_queue_refusal_is_not_committed_or_called_a_task() -> None:
    owner, uow, claim, _ = service()
    denied = ProductJobRejected(accepted=False, reason="queue_full")
    uow.product_jobs.admit.return_value = denied
    assert owner.accept_report(claim.context, claim.stored) == denied
    uow.commit.assert_not_called()
    uow.rollback.assert_called_once()


@pytest.mark.parametrize("mode", ["new", "replay", "refused"])
def test_start_returns_execution_only_after_new_commit(mode: str) -> None:
    owner, uow, claim, plan = service()
    if mode == "replay":
        uow.product_jobs.start.return_value = start_receipt(claim, plan).model_copy(
            update={"replayed": True}
        )
    elif mode == "refused":
        uow.product_jobs.start.return_value = refusal(claim)
    result = owner.start_report(claim)
    if mode == "refused":
        assert isinstance(result, ProductJobStartRefused)
    else:
        assert isinstance(result, ProductStart)
        assert result.replayed == (mode == "replay")
        assert result.automatic_plan == (plan if mode == "new" else None)
        assert result.strategy_plan == (plan.model_plan if mode == "new" else None)
    assert uow.commit.call_count == int(mode == "new")
    assert uow.rollback.call_count == int(mode != "new")
    uow.daily_products.reserve_automatic.assert_not_called()


@pytest.mark.parametrize("fault", ["none", "request", "owner", "dispatched"])
def test_existing_journal_is_not_restarted_without_saved_checkpoint(fault: str) -> None:
    owner, uow, claim, plan = service()
    attempt = start_receipt(claim, plan).attempt
    if fault == "request":
        attempt = attempt.model_copy(update={"request_sha256": "e" * 64})
        assert attempt.request_sha256 != claim.context.request_sha256
    elif fault == "owner":
        attempt = attempt.model_copy(update={"owner_user_id": UUID(int=89)})
    elif fault == "dispatched":
        attempt = attempt.dispatch("extraction", NOW)
    uow.daily_products.read.return_value = attempt
    if fault in {"request", "owner"}:
        with pytest.raises(PersistenceConflictError):
            owner.start_report(claim)
    else:
        result = owner.start_report(claim)
        assert isinstance(result, ProductStart) and result.replayed
        assert not result.resumed and result.automatic_plan is None
    uow.daily_products.prepare_automatic.assert_not_called()
    uow.product_jobs.start.assert_not_called()
    uow.product_jobs.resume.assert_not_called()
    uow.commit.assert_not_called()


@pytest.mark.parametrize("fault", ["none", "missing", "changed", "commit", "closed"])
def test_resume_reuses_original_plan_and_only_returns_after_commit(fault: str) -> None:
    owner, uow, claim, plan = service()
    prior = start_receipt(claim, plan)
    attempt = prior.attempt
    roots: tuple[ProductStage, ...] = ("extraction", "synthesis")
    for stage in roots:
        attempt = attempt.dispatch(stage, NOW).settle(stage, 1, NOW)
    attempt = attempt.bind_original("report-123456abcdef", "d" * 64, NOW)
    resumed = prior.model_copy(update={"replayed": True, "attempt": attempt})
    uow.daily_products.read.return_value = attempt
    uow.product_jobs.resume.return_value = resumed
    uow.strategy.read_automatic_plan_bytes.return_value = canonical_json(
        plan.model_dump(mode="json")
    )
    if fault == "missing":
        uow.strategy.read_automatic_plan_bytes.return_value = None
    elif fault == "changed":
        changed = plan.model_copy(update={"request_sha256": "f" * 64})
        uow.strategy.read_automatic_plan_bytes.return_value = canonical_json(
            changed.model_dump(mode="json")
        )
    elif fault == "commit":
        uow.commit.side_effect = PersistenceUnavailableError()
    elif fault == "closed":
        uow.product_jobs.resume.side_effect = PersistenceConflictError()
    if fault == "none":
        result = owner.start_report(claim)
        assert isinstance(result, ProductStart) and result.resumed
        assert not result.replayed and result.attempt == attempt
        assert result.automatic_plan == plan
        assert result.strategy_plan == plan.model_plan
        assert result.attempt.created_at == prior.attempt.created_at
        assert result.attempt.expires_at == prior.attempt.expires_at
        uow.commit.assert_called_once_with()
    else:
        with pytest.raises(
            (ValueError, PersistenceConflictError, PersistenceUnavailableError)
        ):
            owner.start_report(claim)
        assert uow.commit.call_count == int(fault == "commit")
    uow.product_jobs.resume.assert_called_once_with(claim)
    uow.daily_products.prepare_automatic.assert_not_called()
    uow.product_jobs.start.assert_not_called()
    uow.daily_products.reserve_automatic.assert_not_called()


def test_start_requires_exact_private_execution_scope_before_sql(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session = repository(monkeypatch)
    claim, plan = prepared()
    with pytest.raises(PersistenceValidationError):
        repo.start(claim, started_at=NOW, plan=plan)
    session.scalar.assert_not_called()


def test_start_decodes_bound_journal_without_committing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session = repository(monkeypatch)
    claim, plan = prepared()
    expected = start_receipt(claim, plan)
    session.scalar.return_value = expected.model_dump(mode="json")
    with product_job_execution_scope(claim.lease, claim.authorization, now=NOW):
        actual = repo.start(claim, started_at=NOW, plan=plan)
    assert actual == expected
    assert session.scalar.call_args.args[1] == dict(
        owner=claim.context.owner_user_id,
        request=claim.context.attempt_id,
        worker=WORKER,
        fence=claim.lease.fence,
        started=NOW,
        plan=canonical_json(plan.model_dump(mode="json")),
    )
    session.commit.assert_not_called()


@pytest.mark.parametrize(
    "case", ["owner", "request", "journal-hash", "phase", "clock", "boolean", "private"]
)
def test_inconsistent_start_receipt_cannot_authorize_work(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    repo, session = repository(monkeypatch)
    claim, plan = prepared()
    raw = start_receipt(claim, plan).model_dump(mode="json")
    if case == "owner":
        raw["attempt"]["owner_user_id"] = str(UUID(int=98))
    elif case == "request":
        raw["job"]["request_id"] = str(UUID(int=98))
    elif case == "journal-hash":
        raw["attempt"]["request_sha256"] = "f" * 64
    elif case == "phase":
        raw["job"]["phase"] = "sources"
    elif case == "clock":
        raw["job"]["execution_deadline"] = (
            plan.deadline_at + timedelta(seconds=1)
        ).isoformat()
    elif case == "boolean":
        raw["started"] = 1
    else:
        raw["private"] = "must-not-escape"
    session.scalar.return_value = raw
    with product_job_execution_scope(claim.lease, claim.authorization, now=NOW):
        with pytest.raises(
            (PersistenceValidationError, PersistenceConflictError)
        ) as error:
            repo.start(claim, started_at=NOW, plan=plan)
    assert "must-not-escape" not in str(error.value)
    session.commit.assert_not_called()


@pytest.mark.parametrize("fault", ["none", "lock", "authorization", "commit", "owner"])
def test_checkpoint_orders_locks_before_authorization_and_preserves_failures(
    fault: str,
) -> None:
    jobs, uow, claim, _ = service()
    status = visible(claim, started=True)
    events: list[str] = []

    def locked() -> None:
        events.append("lock")
        if fault == "lock":
            raise PersistenceUnavailableError()

    def checkpoint(*args: object) -> PublicProductJob:
        assert events == ["lock"]
        assert args == (claim.context, "preparation", None)
        events.append("authorized_checkpoint")
        if fault == "authorization":
            raise PersistenceValidationError()
        return status

    def committed() -> None:
        assert events == ["lock", "authorized_checkpoint"]
        events.append("commit")
        if fault == "commit":
            raise PersistenceUnavailableError()

    uow.daily_products.lock_execution.side_effect = locked
    uow.product_jobs.checkpoint.side_effect = checkpoint
    uow.commit.side_effect = committed
    if fault == "owner":
        uow.owner_user_id = UUID(int=999)
    if fault == "none":
        assert jobs.checkpoint(claim.context, "preparation") == status
    else:
        with pytest.raises((PersistenceUnavailableError, PersistenceValidationError)):
            jobs.checkpoint(claim.context, "preparation")
    expected = {
        "owner": [],
        "lock": ["lock"],
        "authorization": ["lock", "authorized_checkpoint"],
        "commit": ["lock", "authorized_checkpoint", "commit"],
        "none": ["lock", "authorized_checkpoint", "commit"],
    }
    assert events == expected[fault]
    uow.product_jobs.start.assert_not_called()
    uow.daily_products.reserve_automatic.assert_not_called()


@pytest.mark.parametrize("change", ["none", "request", "phase", "report", "cancelled"])
def test_checkpoint_verifies_current_worker_and_exact_public_response(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    repo, session = repository(monkeypatch)
    claim, _ = prepared()
    raw = visible(claim, started=True).model_dump(mode="json")
    raw.update(phase="publication", report_id="report-123456abcdef")
    if change == "request":
        raw["request_id"] = str(UUID(int=99))
    elif change == "phase":
        raw["phase"] = "sources"
    elif change == "report":
        raw["report_id"] = "report-abcdef123456"
    elif change == "cancelled":
        raw["cancellation_requested_at"] = NOW.isoformat()
    session.scalar.return_value = raw
    with pytest.raises(PersistenceValidationError):
        repo.checkpoint(claim.context, "publication", "report-123456abcdef")
    session.scalar.assert_not_called()
    with product_job_execution_scope(claim.lease, claim.authorization, now=NOW):
        if change == "none":
            job = repo.checkpoint(claim.context, "publication", "report-123456abcdef")
            assert job.phase == "publication"
        else:
            with pytest.raises(PersistenceConflictError):
                repo.checkpoint(claim.context, "publication", "report-123456abcdef")
    session.commit.assert_not_called()


def test_changed_plan_or_expired_lease_stops_before_start_sql(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session = repository(monkeypatch)
    claim, plan = prepared()
    with product_job_execution_scope(claim.lease, claim.authorization, now=NOW):
        with pytest.raises(ValueError):
            repo.start(
                claim,
                started_at=NOW,
                plan=plan.model_copy(update={"request_sha256": "c" * 64}),
            )
        with pytest.raises(ValueError):
            repo.start(claim, started_at=claim.lease.expires_at, plan=plan)
    session.scalar.assert_not_called()


def test_start_allowance_refusal_remains_unstarted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session = repository(monkeypatch)
    claim, plan = prepared()
    expected = refusal(claim)
    session.scalar.return_value = expected.model_dump(mode="json")
    with product_job_execution_scope(claim.lease, claim.authorization, now=NOW):
        actual = repo.start(claim, started_at=NOW, plan=plan)
    assert actual == expected and actual.job.execution_started_at is None
    session.commit.assert_not_called()
