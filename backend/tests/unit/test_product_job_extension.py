"""Queued extensions preserve original integrity and the single attempt journal."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import DailyWindow, ProductAttempt
from game_market_intel.product_job_commands import (
    StoredProductCommand,
    StrategyJobCommand,
    TranslationJobCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import (
    ProductJobAccepted,
    ProductJobRejected,
    ProductJobStarted,
    PublicProductJob,
)
from game_market_intel.research_reports.joint_publication import (
    joint_run_metadata,
    normalize_joint_publication,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.product_extension_admission import ExtensionKind
from game_market_intel.services.product_job_claim import ProductJobClaim
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
)
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)
from tools.verification.postgresql_foundation import _report_projection
from tools.verification.strategy_fixtures import originals, request_for

if TYPE_CHECKING:
    from test_product_job_claim import WORKER, receipt
    from test_product_job_start import repository
    from test_strategy_core import NOW
    from test_strategy_provider import plan
else:
    from tests.unit.test_product_job_claim import WORKER, receipt
    from tests.unit.test_product_job_start import repository
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_provider import plan


@pytest.fixture(scope="module")
def saved() -> tuple[StoredAutomaticReportSnapshot, ...]:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    result = []
    for index, raw in enumerate(originals(NOW)):
        report = JointReportExport.model_validate_json(raw)
        candidate = normalize_joint_publication(
            AutomaticReportHistorySaveRequest(
                operation=report.descriptor.operation,
                rendered_markdown=report.markdown,
                json_export=report,
                run_metadata=joint_run_metadata(report),
                operation_metadata=JointOperationMetadata(
                    run_id=UUID(int=4300 + index),
                    manifest_id=UUID(int=171),
                    scope_sha256=report.descriptor.scope.sha256,
                ),
                regeneration_descriptor=report.descriptor,
            )
        )
        row = _report_projection(candidate, claim.context.owner_user_id, NOW)
        artifacts = tuple(
            dict(
                owner_user_id=claim.context.owner_user_id,
                report_id=candidate.report_id,
                artifact_kind=kind,
                media_type=media,
                content=content,
                byte_count=len(content),
                sha256=hashlib.sha256(content).hexdigest(),
                created_at=NOW,
            )
            for kind, media, content in (
                ("json", "application/json", candidate.report_json_bytes),
                (
                    "markdown",
                    "text/markdown; charset=utf-8",
                    candidate.report_markdown_bytes,
                ),
            )
        )
        result.append(
            StoredAutomaticReportSnapshot(row, artifacts, claim.context.owner_user_id)
        )
    return tuple(result)


@dataclass
class Case:
    service: OwnedProductJobService
    unit: MagicMock
    claim: ProductJobClaim
    started: ProductJobStarted


def setup(
    saved: tuple[StoredAutomaticReportSnapshot, ...], kind: ExtensionKind
) -> Case:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    details = tuple(row.validate() for row in saved)
    target = details[0]
    command = (
        TranslationJobCommand(
            report_id=target.report.report_id,
            original_sha256=target.json_sha256,
            language="zh-CN",
        )
        if kind == "translation"
        else StrategyJobCommand(
            request=request_for(tuple(d.report_json_bytes for d in details), NOW)
        )
    )
    stored = StoredProductCommand(command=command)
    unit = MagicMock()
    unit.owner_user_id = claim.context.owner_user_id
    unit.__enter__.return_value = unit
    unit.__exit__.return_value = False
    unit.product_jobs.read.return_value = None
    unit.daily_products.read.return_value = None
    by_id = {d.report.report_id: row for d, row in zip(details, saved, strict=True)}
    unit.automatic_reports.read_active_snapshot.side_effect = by_id.__getitem__
    strategy = plan().model_copy(update=dict(owner_user_id=claim.context.owner_user_id))
    unit.strategy.plan.return_value = strategy
    unit.report_translation.policy.return_value = strategy.cost.model_copy(
        update=dict(translation_output=512)
    )
    unit.daily_products.saved_verification_time.return_value = NOW
    visible = PublicProductJob(
        request_id=claim.context.attempt_id,
        kind=kind,
        state="queued",
        phase=None,
        revision=1,
        accepted_at=NOW,
        wait_deadline=NOW + timedelta(minutes=15),
        execution_started_at=None,
        execution_deadline=None,
        closed_at=None,
        cancellation_requested_at=None,
        report_id=None,
    )
    accepted = ProductJobAccepted(accepted=True, replayed=False, job=visible)
    unit.product_jobs.admit.return_value = accepted
    service = OwnedProductJobService(lambda _: unit)
    assert service.accept_extension(claim.context, stored) == accepted
    quote = unit.product_jobs.admit.call_args.args[2]
    assert isinstance(quote, ProductJobQuote)
    claim = replace(claim, stored=stored, quote=quote)
    attempt = ProductAttempt(
        owner_user_id=claim.context.owner_user_id,
        attempt_id=claim.context.attempt_id,
        request_sha256=claim.context.request_sha256,
        policy_version="synthetic-v1",
        kind=kind,
        window=DailyWindow.containing(NOW),
        created_at=NOW,
        stages=quote.stages,
    ).bind_original(target.report.report_id, target.json_sha256, NOW)
    started = ProductJobStarted(
        started=True,
        replayed=False,
        attempt=attempt,
        job=visible.model_copy(
            update=dict(
                state="processing",
                phase="preparation",
                revision=3,
                execution_started_at=NOW,
                execution_deadline=attempt.expires_at,
            )
        ),
    )
    unit.product_jobs.start.return_value = started
    unit.reset_mock()
    return Case(service, unit, claim, started)


@pytest.mark.parametrize("kind", ["translation", "strategy"])
def test_queue_accepts_only_after_all_originals_validate_outside_write_lock(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: ExtensionKind,
) -> None:
    case = setup(saved, kind)
    checked: list[str] = []
    validate = StoredAutomaticReportSnapshot.validate

    def observed(snapshot: StoredAutomaticReportSnapshot) -> OwnedAutomaticReportDetail:
        case.unit.daily_products.lock_execution.assert_not_called()
        case.unit.__exit__.assert_called_once()
        detail = validate(snapshot)
        checked.append(detail.report.report_id)
        return detail

    with patch.object(StoredAutomaticReportSnapshot, "validate", observed):
        result = case.service.accept_extension(case.claim.context, case.claim.stored)
    assert isinstance(result, ProductJobAccepted)
    assert len(checked) == (1 if kind == "translation" else 3)
    case.unit.commit.assert_called_once()
    case.unit.daily_products.reserve.assert_not_called()
    case.unit.daily_products.bind_original.assert_not_called()
    case.unit.product_jobs.start.assert_not_called()
    assert case.unit.product_jobs.admit.call_args.args[2] == case.claim.quote


@pytest.mark.parametrize("kind", ["translation", "strategy"])
def test_queue_replay_does_not_validate_again_or_read_new_policy(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: ExtensionKind,
) -> None:
    case = setup(saved, kind)
    prior = ProductJobAccepted(
        accepted=True, replayed=True, job=case.unit.product_jobs.admit.return_value.job
    )
    case.unit.product_jobs.read.return_value = prior.job
    case.unit.product_jobs.replay.return_value = prior
    assert case.service.accept_extension(case.claim.context, case.claim.stored) == prior
    case.unit.automatic_reports.read_active_snapshot.assert_not_called()
    case.unit.strategy.plan.assert_not_called()
    case.unit.report_translation.policy.assert_not_called()
    case.unit.commit.assert_not_called()


@pytest.mark.parametrize("index", range(3))
def test_every_selected_digest_is_checked_before_admission(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    index: int,
) -> None:
    case = setup(saved, "strategy")
    command = case.claim.stored.command
    assert isinstance(command, StrategyJobCommand)
    selections = list(command.request.selections)
    selections[index] = selections[index].model_copy(
        update=dict(original_sha256="f" * 64)
    )
    altered = StoredProductCommand(
        command=command.model_copy(
            update=dict(
                request=command.request.model_copy(
                    update=dict(selections=tuple(selections))
                )
            )
        )
    )
    with pytest.raises(PersistenceConflictError):
        case.service.accept_extension(case.claim.context, altered)
    case.unit.product_jobs.admit.assert_not_called()
    case.unit.commit.assert_not_called()


@pytest.mark.parametrize("kind", ["translation", "strategy"])
@pytest.mark.parametrize("stage", ["accept", "start"])
def test_changed_original_after_validation_prevents_write(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: ExtensionKind,
    stage: str,
) -> None:
    case = setup(saved, kind)
    selected = saved[:1] if kind == "translation" else saved
    case.unit.automatic_reports.read_active_snapshot.side_effect = [*selected, None]
    with pytest.raises(PersistenceConflictError):
        if stage == "accept":
            case.service.accept_extension(case.claim.context, case.claim.stored)
        else:
            case.service.start_extension(case.claim)
    case.unit.product_jobs.admit.assert_not_called()
    case.unit.product_jobs.start.assert_not_called()
    case.unit.commit.assert_not_called()


@pytest.mark.parametrize("kind", ["translation", "strategy"])
def test_start_commits_once_and_does_not_rereserve(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: ExtensionKind,
) -> None:
    case = setup(saved, kind)
    result = case.service.start_extension(case.claim)
    assert isinstance(result, ProductStart) and not result.replayed
    assert result.attempt.original == case.started.attempt.original
    assert (result.strategy_plan is None) == (kind == "translation")
    case.unit.commit.assert_called_once()
    case.unit.daily_products.reserve.assert_not_called()
    case.unit.product_jobs.start.assert_called_once_with(
        case.claim, started_at=NOW, plan=None
    )


@pytest.mark.parametrize("kind", ["translation", "strategy"])
def test_unknown_start_commit_never_returns_execution(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: ExtensionKind,
) -> None:
    case = setup(saved, kind)
    case.unit.commit.side_effect = PersistenceUnavailableError()
    with pytest.raises(PersistenceUnavailableError):
        case.service.start_extension(case.claim)
    case.unit.commit.assert_called_once()
    case.unit.product_jobs.start.assert_called_once()


def test_changed_translation_quote_stops_before_start_sql(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
) -> None:
    case = setup(saved, "translation")
    policy = case.unit.report_translation.policy.return_value
    case.unit.report_translation.policy.return_value = policy.model_copy(
        update=dict(version="changed-price-policy")
    )
    with pytest.raises(ValueError, match="differs"):
        case.service.start_extension(case.claim)
    case.unit.product_jobs.start.assert_not_called()
    case.unit.commit.assert_not_called()


@pytest.mark.parametrize("kind", ["translation", "strategy"])
@pytest.mark.parametrize("changed", [False, True])
def test_start_adapter_requires_the_exact_saved_original(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: ExtensionKind,
    changed: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.product_job_execution import product_job_execution_scope

    case = setup(saved, kind)
    repo, session = repository(monkeypatch)
    raw = case.started.model_dump(mode="json")
    if changed:
        raw["attempt"]["original"]["content_sha256"] = "f" * 64
    session.scalar.return_value = raw
    with product_job_execution_scope(
        case.claim.lease, case.claim.authorization, now=NOW
    ):
        if changed:
            with pytest.raises(PersistenceConflictError):
                repo.start(case.claim, started_at=NOW, plan=None)
        else:
            assert repo.start(case.claim, started_at=NOW, plan=None) == case.started
    session.commit.assert_not_called()


@pytest.mark.parametrize("kind", ["translation", "strategy"])
def test_completed_extension_resume_reuses_original_journal_without_new_authority(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: ExtensionKind,
) -> None:
    case = setup(saved, kind)
    attempt = case.started.attempt
    for stage in attempt.stages:
        attempt = attempt.dispatch(stage.stage, NOW).settle(stage.stage, 1, NOW)
    case.unit.daily_products.read.return_value = attempt
    case.unit.product_jobs.resume.return_value = case.started.model_copy(
        update=dict(replayed=True, attempt=attempt)
    )
    result = case.service.start_extension(case.claim)
    assert isinstance(result, ProductStart) and result.resumed and not result.replayed
    assert result.attempt == attempt
    assert result.strategy_plan is None and result.competition_authority is None
    case.unit.product_jobs.resume.assert_called_once_with(case.claim)
    case.unit.commit.assert_called_once()
    case.unit.automatic_reports.read_active_snapshot.assert_not_called()
    case.unit.strategy.plan.assert_not_called()
    case.unit.report_translation.policy.assert_not_called()
    case.unit.product_jobs.start.assert_not_called()
    case.unit.daily_products.reserve.assert_not_called()


@pytest.mark.parametrize("kind", ["translation", "strategy"])
@pytest.mark.parametrize("broken", ["unfinished", "original", "cost", "request"])
def test_completed_extension_resume_rejects_changed_or_unfinished_journal(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: ExtensionKind,
    broken: str,
) -> None:
    case = setup(saved, kind)
    attempt = case.started.attempt
    if broken != "unfinished":
        for stage in attempt.stages:
            attempt = attempt.dispatch(stage.stage, NOW).settle(stage.stage, 1, NOW)
    if broken == "original":
        assert attempt.original is not None
        attempt = attempt.model_copy(
            update=dict(
                original=attempt.original.model_copy(
                    update=dict(content_sha256="f" * 64)
                )
            )
        )
    if broken == "cost":
        stage = attempt.stages[0]
        attempt = attempt.model_copy(
            update=dict(
                stages=(
                    stage.model_copy(
                        update=dict(reserved_units=stage.reserved_units + 1)
                    ),
                    *attempt.stages[1:],
                )
            )
        )
    if broken == "unfinished":
        case.claim = replace(
            case.claim,
            lease=case.claim.lease.model_copy(
                update=dict(claimed_at=NOW + timedelta(seconds=1))
            ),
        )
    case.unit.daily_products.read.return_value = attempt
    resumed = (
        attempt.model_copy(update=dict(request_sha256="f" * 64))
        if broken == "request"
        else attempt
    )
    case.unit.product_jobs.resume.return_value = case.started.model_copy(
        update=dict(replayed=True, attempt=resumed)
    )
    with pytest.raises(PersistenceConflictError):
        case.service.start_extension(case.claim)
    case.unit.commit.assert_not_called()
    case.unit.product_jobs.start.assert_not_called()
    case.unit.strategy.plan.assert_not_called()
    case.unit.report_translation.policy.assert_not_called()


@pytest.mark.parametrize("kind", ["translation", "strategy"])
@pytest.mark.parametrize("changed", ["none", "not_replay", "attempt"])
def test_same_lease_confirms_unused_start_without_checkpoint_or_new_authority(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: ExtensionKind,
    changed: str,
) -> None:
    case = setup(saved, kind)
    prior = case.started.attempt
    case.unit.daily_products.read.return_value = prior
    confirmed = case.started.model_copy(update=dict(replayed=True))
    if changed == "not_replay":
        confirmed = case.started
    elif changed == "attempt":
        confirmed = confirmed.model_copy(
            update=dict(attempt=prior.model_copy(update=dict(request_sha256="f" * 64)))
        )
    case.unit.product_jobs.start.return_value = confirmed
    if changed == "none":
        result = case.service.start_extension(case.claim)
        assert isinstance(result, ProductStart) and result.replayed
        assert not result.resumed and result.attempt == prior
        assert result.strategy_plan is None and result.competition_authority is None
        case.unit.rollback.assert_called_once()
    else:
        with pytest.raises(PersistenceConflictError):
            case.service.start_extension(case.claim)
    case.unit.product_jobs.start.assert_called_once_with(
        case.claim, started_at=NOW, plan=None
    )
    case.unit.product_jobs.resume.assert_not_called()
    case.unit.strategy.plan.assert_not_called()
    case.unit.report_translation.policy.assert_not_called()
    case.unit.commit.assert_not_called()


def test_queue_full_does_not_commit_an_extension(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
) -> None:
    case = setup(saved, "translation")
    denied = ProductJobRejected(accepted=False, reason="queue_full")
    case.unit.product_jobs.admit.return_value = denied
    assert (
        case.service.accept_extension(case.claim.context, case.claim.stored) == denied
    )
    case.unit.commit.assert_not_called()
