"""Offline execution adapters preserve identity, publication and cancellation."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from threading import Event
from typing import TYPE_CHECKING, Literal
from unittest.mock import AsyncMock, Mock, patch
from uuid import UUID

import pytest

from game_market_intel.api.bff_direct_research_models import JointResult
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    PreparedDirectReport,
)
from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
)
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.daily_product_usage import ProductStage
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import (
    QueuedReportParent,
    QueuedSteamProjection,
    ReportJobCommand,
    StoredProductCommand,
    StrategyJobCommand,
)
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.publication.artwork_status import ArtworkStatus
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import STREAMS, digest
from game_market_intel.research_reports.joint_publication import joint_run_metadata
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    regeneration_scope_sha256,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.research_reports.report_language import (
    ReportLanguage,
)
from game_market_intel.research_reports.steam_supplement import SteamSupplement
from game_market_intel.services.joint_steam_supplement import PreparedSteamSupplement
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_report_translation import (
    TranslationExecutionFailed,
    TranslationView,
)
from game_market_intel.services.report_regeneration_intents import (
    RegenerationIntentBinding,
)
from game_market_intel.sources.steam_store_html import project_steam_store_html
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCommitUncertainError,
    OwnedAutomaticReportDetail,
    OwnedAutomaticReportPublicationResult,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)

if TYPE_CHECKING:
    from test_joint_steam_supplement import PAGE
    from test_owned_competition_product import ProductOwner
    from test_product_job_extension import saved as saved
    from test_product_job_extension import setup as extension_setup
    from test_product_job_start import prepared, start_receipt
    from test_strategy_core import NOW
else:
    from tests.unit.test_joint_steam_supplement import PAGE
    from tests.unit.test_owned_competition_product import ProductOwner
    from tests.unit.test_product_job_extension import (
        saved as saved,
    )
    from tests.unit.test_product_job_extension import (
        setup as extension_setup,
    )
    from tests.unit.test_product_job_start import prepared, start_receipt
    from tests.unit.test_strategy_core import NOW


@dataclass
class Case:
    operation: BffProductJobOperation
    runtime: Mock
    child: Mock
    claim: ProductJobClaim
    product: ProductStart
    prepared: PreparedDirectReport
    detail: OwnedAutomaticReportDetail


def report_case(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    language: ReportLanguage | None = None,
) -> Case:
    detail = saved[0].validate()
    original = JointReportExport.model_validate_json(detail.report_json_bytes)
    claim, old_plan = prepared()
    previous = claim.stored.command
    assert isinstance(previous, ReportJobCommand)
    command = ReportJobCommand(
        identity=previous.identity.model_copy(
            update=dict(scope=original.descriptor.scope)
        ),
        report_language=language,
    )
    plan = compile_research_plan(
        old_plan.policy,
        claim.context,
        command.identity.scope.research_object,
        old_plan.root_cost,
        translation_cost=(
            old_plan.root_cost.model_copy(update=dict(translation_output=512))
            if language is not None
            else None
        ),
        authorization=claim.authorization,
        now=NOW,
    )
    claim = replace(
        claim,
        stored=StoredProductCommand(command=command),
        quote=ProductJobQuote.automatic(plan),
    )
    start = ProductStart(
        start_receipt(claim, plan).attempt, False, plan.model_plan, automatic_plan=plan
    )
    original = original.model_copy(
        update=dict(
            descriptor=original.descriptor.model_copy(
                update=dict(report_language=language)
            )
        )
    )
    request = AutomaticReportHistorySaveRequest(
        operation=original.descriptor.operation,
        rendered_markdown=original.markdown,
        json_export=original,
        run_metadata=joint_run_metadata(original),
        operation_metadata=JointOperationMetadata(
            run_id=UUID(int=4300),
            manifest_id=UUID(int=171),
            scope_sha256=original.descriptor.scope.sha256,
        ),
        regeneration_descriptor=original.descriptor,
    )
    result = JointResult(
        operation=original.descriptor.operation,
        rendered_markdown=original.markdown,
        json_export=original,
        run_metadata=joint_run_metadata(original),
    )
    published = PreparedDirectReport(result, request, ())
    normalized = prepare_automatic_report_publication(request)
    detail = replace(
        detail,
        regeneration_descriptor_json=normalized.regeneration_descriptor_json,
        report_json_bytes=normalized.report_json_bytes,
        report_markdown_bytes=normalized.report_markdown_bytes,
        json_sha256=normalized.json_sha256,
        markdown_sha256=normalized.markdown_sha256,
    )
    runtime = Mock(spec=BffDirectResearchRuntime)
    history = Mock(spec=BffReportHistoryRuntime)
    runtime.history = history
    runtime._trial = Mock(spec=BffTrialResearch)
    child = Mock(spec=BffDirectResearchRuntime)
    child.generate = AsyncMock(return_value=published)
    child.aclose = AsyncMock()
    runtime._trial.direct = AsyncMock(return_value=child)
    history.reports.publish.return_value = OwnedAutomaticReportPublicationResult(
        "created", detail.report, None, True
    )
    history.reports.read.return_value = detail
    return Case(
        BffProductJobOperation(runtime), runtime, child, claim, start, published, detail
    )


@pytest.mark.parametrize("stop", ["none", "cancelled", "scope", "replay"])
def test_requires_exact_scope_before_any_source_or_model(
    saved: tuple[StoredAutomaticReportSnapshot, ...], stop: str
) -> None:
    async def run() -> None:
        case = report_case(saved)
        cancel = Event()
        if stop == "cancelled":
            cancel.set()
        product = (
            replace(case.product, replayed=True) if stop == "replay" else case.product
        )
        with product_job_execution_scope(
            case.claim.lease, case.claim.authorization, now=NOW
        ):
            if stop == "scope":
                product = replace(
                    product,
                    attempt=product.attempt.model_copy(
                        update=dict(request_sha256="b" * 64)
                    ),
                )
            if stop != "none":
                with pytest.raises(ResearchCostUnavailable):
                    await case.operation(case.claim, product, cancel)
                case.runtime._trial.direct.assert_not_called()
            else:
                with patch(
                    "game_market_intel.api.bff_product_job_operation.execute_initial_product_strategy",
                    new_callable=AsyncMock,
                ) as strategy:
                    await case.operation(case.claim, product, cancel)
                strategy.assert_awaited_once()
                assert strategy.call_args.kwargs["cancelled"]() is False
                case.runtime.history.products.completion.finish.assert_called_once_with(
                    case.claim.context, None
                )
        case.runtime.history.authentication.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("fail", [False, True])
def test_explicit_report_language_uses_its_reserved_stage_before_completion(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    language: ReportLanguage,
    fail: bool,
) -> None:
    async def run() -> None:
        case = report_case(saved, language)
        translation = case.runtime.history.translation
        translation.language_versions = True
        translation.read.return_value = TranslationView(
            case.detail.report_json_bytes,
            JointReportExport.model_validate_json(case.detail.report_json_bytes),
            None,
            None,
        )
        translation.execute.return_value = translation.read.return_value
        if fail:
            translation.execute.side_effect = TranslationExecutionFailed(None)
        with product_job_execution_scope(
            case.claim.lease, case.claim.authorization, now=NOW
        ):
            with patch(
                "game_market_intel.api.bff_product_job_operation.execute_initial_product_strategy",
                new_callable=AsyncMock,
            ):
                if fail:
                    with pytest.raises(TranslationExecutionFailed):
                        await case.operation(case.claim, case.product, Event())
                else:
                    await case.operation(case.claim, case.product, Event())
        phases = [
            call.args[1]
            for call in case.runtime.history.products.jobs.checkpoint.call_args_list
        ]
        assert phases == ["sources", "publication", "strategy", "translation"] + (
            [] if fail else ["publication"]
        )
        translation.execute.assert_called_once()
        assert translation.execute.call_args.kwargs["language"] == language
        case.runtime.history.reports.publish.assert_called_once()
        if fail:
            case.runtime.history.products.completion.finish.assert_not_called()
        else:
            case.runtime.history.products.completion.finish.assert_called_once_with(
                case.claim.context, language
            )

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["translation", "strategy"])
@pytest.mark.parametrize("unfinished", [False, True])
def test_resumed_extension_only_validates_saved_outputs(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: Literal["translation", "strategy"],
    unfinished: bool,
) -> None:
    async def run() -> None:
        extension = extension_setup(saved, kind)
        attempt = extension.started.attempt
        if not unfinished:
            for stage in attempt.stages:
                attempt = attempt.dispatch(stage.stage, NOW).settle(stage.stage, 1, NOW)
        product = ProductStart(attempt, False, None, resumed=True)
        case = report_case(saved)
        with (
            product_job_execution_scope(
                extension.claim.lease, extension.claim.authorization, now=NOW
            ),
            patch.object(case.operation, "_translate") as translation,
            patch.object(
                case.operation, "_strategy", new_callable=AsyncMock
            ) as strategy,
        ):
            if unfinished:
                with pytest.raises(ResearchCostUnavailable):
                    await case.operation(extension.claim, product, Event())
                case.runtime.history.products.completion.finish.assert_not_called()
            else:
                await case.operation(extension.claim, product, Event())
                case.runtime.history.products.completion.finish.assert_called_once_with(
                    extension.claim.context, "zh-CN" if kind == "translation" else None
                )
            translation.assert_not_called()
            strategy.assert_not_called()
        case.runtime._trial.direct.assert_not_called()
        case.runtime.history.reports.publish.assert_not_called()
        phases = [
            call.args[1]
            for call in case.runtime.history.products.jobs.checkpoint.call_args_list
        ]
        assert phases == ([] if unfinished else ["publication"])

    asyncio.run(run())


@pytest.mark.parametrize("checkpoint", ["original", "strategy", "language"])
def test_resuming_saved_stages_never_repeats_them(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    checkpoint: str,
) -> None:
    async def run() -> None:
        case = report_case(saved, "zh-CN")
        attempt = case.product.attempt
        stages: tuple[ProductStage, ...] = ("extraction", "synthesis")
        if checkpoint in {"strategy", "language"}:
            stages += ("strategic_synthesis", "strategic_review")
        if checkpoint == "language":
            stages += ("language",)
        for stage in stages:
            attempt = attempt.dispatch(stage, NOW).settle(stage, 1, NOW)
        attempt = attempt.bind_original(
            case.detail.report.report_id, case.detail.json_sha256, NOW
        )
        product = replace(case.product, attempt=attempt, resumed=True)
        translation = case.runtime.history.translation
        translation.language_versions = True
        translation.read.return_value = TranslationView(
            case.detail.report_json_bytes,
            JointReportExport.model_validate_json(case.detail.report_json_bytes),
            None,
            None,
        )
        translation.execute.return_value = translation.read.return_value
        with (
            product_job_execution_scope(
                case.claim.lease, case.claim.authorization, now=NOW
            ),
            patch(
                "game_market_intel.api.bff_product_job_operation.execute_initial_product_strategy",
                new_callable=AsyncMock,
            ) as strategy,
        ):
            await case.operation(case.claim, product, Event())
        case.runtime._trial.direct.assert_not_called()
        case.runtime.history.reports.publish.assert_not_called()
        assert strategy.await_count == int(checkpoint == "original")
        assert translation.execute.call_count == int(checkpoint != "language")
        case.runtime.history.products.completion.finish.assert_called_once_with(
            case.claim.context, "zh-CN"
        )
        phases = [
            call.args[1]
            for call in case.runtime.history.products.jobs.checkpoint.call_args_list
        ]
        assert "sources" not in phases

    asyncio.run(run())


@pytest.mark.parametrize(
    "web_state", ["not_started", "ready", "unknown", "fetch_failed"]
)
def test_saved_original_resume_prepares_only_unused_artwork_without_browser(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    web_state: Literal["not_started", "ready", "unknown", "fetch_failed"],
) -> None:
    """Adapter resume proof; fake image IO, not process-kill/restart acceptance."""

    async def run() -> None:
        case = report_case(saved)
        attempt = case.product.attempt
        for charge in attempt.stages:
            attempt = attempt.dispatch(charge.stage, NOW).settle(charge.stage, 1, NOW)
        attempt = attempt.bind_original(
            case.detail.report.report_id, case.detail.json_sha256, NOW
        )
        product = replace(case.product, attempt=attempt, resumed=True)
        admission, credentials = Mock(), Mock(side_effect=AssertionError("No provider"))
        admission.artwork_status.side_effect = [
            ArtworkStatus(state=web_state, can_prepare=False),
            ArtworkStatus(state="not_started", can_prepare=False),
        ]
        # Disable only the unrelated cleanup thread and image IO. The actual
        # operation and prepare_product_artwork execute with the saved checkpoint.
        with patch(
            "game_market_intel.publication.private_saved_visual.PrivateVisualExpiry"
        ):
            delivery = PrivateSavedVisualDelivery(
                admission, credentials, lambda: NOW, Mock(), durable_artwork=True
            )
        case.runtime.history.saved_visual = delivery
        cancelled = Event()
        try:
            with (
                product_job_execution_scope(
                    case.claim.lease, case.claim.authorization, now=NOW
                ),
                patch.object(delivery, "lease") as lease,
                patch(
                    "game_market_intel.api.bff_product_job_operation.execute_initial_product_strategy",
                    new_callable=AsyncMock,
                ) as strategy,
            ):
                await case.operation(case.claim, product, cancelled)
                expected = (["web"] if web_state == "not_started" else []) + ["pdf"]
                assert [call.args[0] for call in lease.call_args_list] == expected
                assert (
                    lease.return_value.__enter__.return_value.prepare.call_count
                    == len(expected)
                )
                for call in lease.call_args_list:
                    assert call.args[1:3] == (
                        case.detail.report.report_id,
                        case.detail.json_sha256,
                    )
                    assert call.args[4:] == (
                        case.claim.context.owner_user_id,
                        cancelled,
                    )
                strategy.assert_not_called()
            assert admission.artwork_status.call_count == 2
            assert case.runtime.history.reports.read.call_count == 2
            case.runtime._trial.direct.assert_not_called()
            case.child.generate.assert_not_called()
            case.runtime.history.reports.publish.assert_not_called()
            case.runtime.history.translation.execute.assert_not_called()
            case.runtime.history.products.requests.begin.assert_not_called()
            case.runtime.history.products.completion.finish.assert_called_once_with(
                case.claim.context, None
            )
            credentials.assert_not_called()
        finally:
            delivery.close()

    asyncio.run(run())


@pytest.mark.parametrize("broken", ["original", "root_stage", "unknown_stage"])
def test_resume_rejects_changed_saved_bytes_or_unconfirmed_stage(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    broken: str,
) -> None:
    async def run() -> None:
        case = report_case(saved)
        attempt = case.product.attempt
        for stage in ("extraction", "synthesis"):
            attempt = attempt.dispatch(stage, NOW).settle(stage, 1, NOW)
        if broken == "unknown_stage":
            attempt = attempt.dispatch("strategic_synthesis", NOW)
        attempt = attempt.bind_original(
            case.detail.report.report_id,
            "a" * 64 if broken == "original" else case.detail.json_sha256,
            NOW,
        )
        if broken == "root_stage":
            # Deliberately bypass the model's normal binding guard to exercise
            # the operation's independent rejection of a corrupt checkpoint.
            attempt = attempt.model_copy(update={"stages": case.product.attempt.stages})
        product = replace(case.product, attempt=attempt, resumed=True)
        with (
            product_job_execution_scope(
                case.claim.lease, case.claim.authorization, now=NOW
            ),
            patch(
                "game_market_intel.api.bff_product_job_operation.execute_initial_product_strategy",
                new_callable=AsyncMock,
            ) as strategy,
        ):
            with pytest.raises((ResearchCostUnavailable, PersistenceConflictError)):
                await case.operation(case.claim, product, Event())
        strategy.assert_not_called()
        case.runtime._trial.direct.assert_not_called()
        case.runtime.history.reports.publish.assert_not_called()
        case.runtime.history.products.completion.finish.assert_not_called()

    asyncio.run(run())


def test_operation_without_worker_scope_does_not_start(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
) -> None:
    case = report_case(saved)
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(case.operation(case.claim, case.product, Event()))
    case.runtime._trial.direct.assert_not_called()


@pytest.mark.parametrize(
    "failure", ["identity", "source", "refusal", "changed_scope", "commit", "readback"]
)
def test_incomplete_base_never_starts_later_stages_or_complete_count(
    saved: tuple[StoredAutomaticReportSnapshot, ...], failure: str
) -> None:
    async def run() -> None:
        case = report_case(saved)
        if failure == "identity":
            case.runtime._trial.direct.side_effect = ResearchCostUnavailable()
        elif failure == "source":
            case.child.generate.side_effect = ResearchCostUnavailable()
        elif failure == "refusal":
            case.child.generate.return_value = object()
        elif failure == "changed_scope":
            command = case.claim.stored.command
            assert isinstance(command, ReportJobCommand)
            case.claim = replace(
                case.claim,
                stored=StoredProductCommand(
                    command=command.model_copy(update=dict(report_language="zh-TW"))
                ),
            )
        elif failure == "commit":
            case.runtime.history.reports.publish.side_effect = (
                AutomaticReportCommitUncertainError()
            )
        else:
            case.runtime.history.reports.read.return_value = replace(
                case.detail, report_json_bytes=b"different original"
            )
        with product_job_execution_scope(
            case.claim.lease, case.claim.authorization, now=NOW
        ):
            with patch(
                "game_market_intel.api.bff_product_job_operation.execute_initial_product_strategy",
                new_callable=AsyncMock,
            ) as strategy:
                with pytest.raises(
                    (
                        ResearchCostUnavailable,
                        PersistenceConflictError,
                        AutomaticReportCommitUncertainError,
                    )
                ):
                    await case.operation(case.claim, case.product, Event())
        strategy.assert_not_called()
        case.runtime.history.products.completion.finish.assert_not_called()
        case.runtime.history.translation.execute.assert_not_called()
        if failure == "identity":
            case.child.aclose.assert_not_called()
        else:
            case.child.aclose.assert_awaited_once_with(clear_supplements=False)
        assert case.runtime.history.reports.publish.call_count <= 1

    asyncio.run(run())


def test_exact_identity_passes_to_existing_child_and_drains_before_publication(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
) -> None:
    async def run() -> None:
        case = report_case(saved)
        command = case.claim.stored.command
        assert isinstance(command, ReportJobCommand)
        order: list[str] = []

        async def generated(*args: object, **kwargs: object) -> PreparedDirectReport:
            order.append("generate")
            assert kwargs["owner"] == case.claim.context.owner_user_id
            assert kwargs["report_language"] is None
            return case.prepared

        async def closed(**kwargs: object) -> None:
            order.append("drained")

        def publish(*args: object) -> OwnedAutomaticReportPublicationResult:
            order.append("publish")
            assert order[:2] == ["generate", "drained"]
            return OwnedAutomaticReportPublicationResult(
                "created", case.detail.report, None, True
            )

        case.child.generate.side_effect = generated
        case.child.aclose.side_effect = closed
        case.runtime.history.reports.publish.side_effect = publish
        with product_job_execution_scope(
            case.claim.lease, case.claim.authorization, now=NOW
        ):
            result = await case.operation._report(case.claim, case.product, Event())
        assert result == (case.detail.report.report_id, case.detail.json_sha256)
        assert order == ["generate", "drained", "publish"]
        case.runtime._trial.direct.assert_awaited_once_with(
            case.claim.context.owner_user_id,
            selection_for_scope(command.identity.scope),
            expected_identity=command.identity,
        )

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["translation", "strategy"])
@pytest.mark.parametrize("fail", [False, True])
def test_saved_extension_uses_existing_owner_without_cookie_or_second_reservation(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    kind: Literal["translation", "strategy"],
    fail: bool,
) -> None:
    async def run() -> None:
        fixture = extension_setup(saved, kind)
        start = fixture.service.start_extension(fixture.claim)
        assert isinstance(start, ProductStart)
        case = report_case(saved)
        detail = saved[0].validate()
        original = JointReportExport.model_validate_json(detail.report_json_bytes)
        translation = case.runtime.history.translation
        translation.language_versions = True
        translation.read.return_value = TranslationView(
            detail.report_json_bytes, original, None, None
        )
        translation.execute.return_value = translation.read.return_value
        strategy = case.runtime.history.strategy
        strategy.execute.return_value = Mock(original=detail.report_json_bytes)
        execute = translation.execute if kind == "translation" else strategy.execute
        if fail:
            execute.side_effect = (
                TranslationExecutionFailed(None)
                if kind == "translation"
                else ResearchCostUnavailable()
            )
        with product_job_execution_scope(
            fixture.claim.lease, fixture.claim.authorization, now=NOW
        ):
            if fail:
                with pytest.raises(
                    (TranslationExecutionFailed, ResearchCostUnavailable)
                ):
                    await case.operation(fixture.claim, start, Event())
            else:
                await case.operation(fixture.claim, start, Event())
        execute.assert_called_once()
        args, kwargs = execute.call_args
        assert args[:2] == (
            fixture.claim.context.owner_user_id,
            detail.report.report_id,
        )
        assert kwargs["cancelled"]() is False
        if kind == "translation":
            assert kwargs["language"] == "zh-CN" and kwargs["prior_attempt"] is None
        else:
            assert start.strategy_plan is not None
            assert kwargs["expected_plan_sha256"] == start.strategy_plan.sha256
        case.runtime._trial.direct.assert_not_called()
        case.runtime.history.products.requests.begin.assert_not_called()
        if fail:
            case.runtime.history.products.completion.finish.assert_not_called()
        else:
            case.runtime.history.products.completion.finish.assert_called_once_with(
                fixture.claim.context, "zh-CN" if kind == "translation" else None
            )

    asyncio.run(run())


@pytest.mark.parametrize("existing", ["attempt", "blocking_attempt", "saved"])
def test_initial_translation_never_automatically_retries_a_prior_stage(
    saved: tuple[StoredAutomaticReportSnapshot, ...], existing: str
) -> None:
    case = report_case(saved)
    translation = case.runtime.history.translation
    translation.language_versions = True
    translation.read.return_value = Mock(
        original=case.detail.report_json_bytes,
        saved=None,
        attempt=None,
        blocking_attempt=None,
    )
    setattr(translation.read.return_value, existing, Mock())
    case.operation._translate(
        case.claim.context.owner_user_id,
        case.detail.report.report_id,
        case.detail.json_sha256,
        "zh-CN",
        None,
        "add",
        Event(),
        initial=True,
    )
    assert translation.execute.call_count == 0


@pytest.mark.parametrize("change", ["identity", "scope", "revoked"])
def test_trial_does_not_replace_accepted_manifest_while_job_waits(
    saved: tuple[StoredAutomaticReportSnapshot, ...], change: str
) -> None:
    from game_market_intel.research_reports.joint_contract import JointStop

    case = report_case(saved)
    command = case.claim.stored.command
    assert isinstance(command, ReportJobCommand)
    identity = command.identity
    current = identity.model_copy(
        update=(
            {"manifest_id": UUID(int=999)}
            if change == "identity"
            else {"revoked": True}
            if change == "revoked"
            else {"scope": identity.scope.model_copy(update=dict(locale="zh-TW"))}
        )
    )
    trial = Mock(spec=BffTrialResearch)
    trial.configuration = Mock()
    trial.admission = Mock()
    trial.admission.manifest.return_value = current
    trial.admission.manifest_selection.return_value = current
    trial._selection_authority.side_effect = lambda owner, selected: (
        BffTrialResearch._selection_authority(trial, owner, selected)
    )
    with pytest.raises(JointStop, match="identity_admission"):
        BffTrialResearch.controlled_for_selection(
            trial,
            case.claim.context.owner_user_id,
            selection_for_scope(identity.scope),
            expected_identity=identity,
        )
    trial.require_owner.assert_called_once_with(case.claim.context.owner_user_id)
    trial.admission.window.assert_called_once_with(case.claim.context.owner_user_id)


def test_cancellation_between_base_and_strategy_retains_base_without_complete_count(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
) -> None:
    async def run() -> None:
        case, cancelled = report_case(saved), Event()

        def publish(*args: object) -> OwnedAutomaticReportPublicationResult:
            cancelled.set()
            return OwnedAutomaticReportPublicationResult(
                "created", case.detail.report, None, True
            )

        case.runtime.history.reports.publish.side_effect = publish
        with product_job_execution_scope(
            case.claim.lease, case.claim.authorization, now=NOW
        ):
            with patch(
                "game_market_intel.api.bff_product_job_operation.execute_initial_product_strategy",
                new_callable=AsyncMock,
            ) as strategy:
                with pytest.raises(ResearchCostUnavailable):
                    await case.operation(case.claim, case.product, cancelled)
        strategy.assert_not_called()
        case.runtime.history.reports.publish.assert_called_once()
        assert case.runtime.history.products.completion.finish.call_count == 0

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault", ["none", "original", "prior", "running", "missing_runtime"]
)
def test_strategy_uses_admitted_b_even_for_saved_only_request_shape(
    saved: tuple[StoredAutomaticReportSnapshot, ...], fault: str
) -> None:
    from game_market_intel.research_reports.competition_inputs import CompetitionRequest
    from game_market_intel.research_reports.strategy_inputs import StrategyRequest

    async def run() -> None:
        db, case = ProductOwner(), report_case(saved)
        request = StrategyRequest.model_validate(
            db.request.model_dump(exclude={"version", "choices", "maximum_comparisons"})
        )
        command = StrategyJobCommand(request=request)
        strategy = case.runtime.history.strategy
        view = Mock(original=db.originals[db.current.report_id], latest_attempt=None)
        if fault == "original":
            view.original = b"changed original"
        if fault in {"prior", "running"}:
            view.latest_attempt = Mock(
                run_id=UUID(int=100),
                state="running" if fault == "running" else "failed",
            )
            if fault == "running":
                command = command.model_copy(update=dict(prior_attempt=UUID(int=100)))
        strategy.service.read.return_value = view
        competition = Mock()
        competition.execute = AsyncMock(
            return_value=Mock(model_receipt=Mock(plan=db.start.strategy_plan))
        )
        strategy.competition = None if fault == "missing_runtime" else competition
        if fault == "none":
            await case.operation._strategy(command, db.start, Event())
            competition.execute.assert_awaited_once()
            args, kwargs = competition.execute.call_args
            assert args[:2] == (db.start, db.current.report_id)
            assert isinstance(args[2], CompetitionRequest)
            assert args[2].selections == request.selections
            assert kwargs["prior"] is None and not kwargs["cancelled"]()
        else:
            with pytest.raises(ResearchCostUnavailable):
                await case.operation._strategy(command, db.start, Event())
            competition.execute.assert_not_called()
        strategy.execute.assert_not_called()
        strategy.client_factory.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "failure",
    ["deleted_previous", "foreign_previous", "lost_provenance", "changed_save"],
)
def test_queued_supplement_rechecks_previous_and_exact_published_provenance(
    saved: tuple[StoredAutomaticReportSnapshot, ...], failure: str
) -> None:
    async def run() -> None:
        case = report_case(saved)
        command = case.claim.stored.command
        assert isinstance(command, ReportJobCommand)
        scope = command.identity.scope
        binding = next(row for row in scope.bindings if row.stream == "steam_store")
        title = scope.research_object.title
        app = int(binding.provider_id)
        scope = type(scope).model_validate(
            {
                **scope.model_dump(),
                "requested_streams": tuple(
                    stream
                    for stream in STREAMS
                    if stream in (*scope.requested_streams, "steam_store")
                ),
                "use_versions": tuple(
                    sorted(
                        (
                            *scope.use_versions,
                            scope.use_versions[0].model_copy(
                                update={"stream": "steam_store"}
                            ),
                        ),
                        key=lambda row: STREAMS.index(row.stream),
                    )
                ),
            }
        )
        page = PAGE.replace("Clockwork Orchard", title).replace("123456", str(app))
        projected = project_steam_store_html(
            page, steam_app_id=app, expected_title=title, retrieved_at=NOW
        )
        provenance = SteamSupplement(
            steam_app_id=app,
            page_url=projected.canonical_source_url,
            received_at=NOW,
            content_sha256=digest(projected.canonical_dict()),
            previous_report_id=case.detail.report.report_id,
        )
        projection = QueuedSteamProjection.from_prepared(
            PreparedSteamSupplement(provenance, projected)
        )
        command = command.model_copy(
            update={
                "identity": command.identity.model_copy(update={"scope": scope}),
                "steam_projection_sha256": digest(projection.model_dump(mode="json")),
            }
        )
        case.claim = replace(
            case.claim,
            stored=StoredProductCommand(command=command, steam_projection=projection),
        )
        if failure == "deleted_previous":
            case.runtime.history.reports.read.side_effect = PersistenceNotFoundError()
        elif failure == "foreign_previous":
            case.runtime.history.reports.read.return_value = replace(
                case.detail,
                report=replace(case.detail.report, research_object_id="other-game"),
            )
        else:
            assert isinstance(case.prepared.result, JointResult)
            original = case.prepared.result.json_export
            changed = original.model_copy(
                update={
                    "descriptor": original.descriptor.model_copy(
                        update={
                            "scope": scope,
                            "steam_supplement": None
                            if failure == "lost_provenance"
                            else provenance,
                        }
                    )
                }
            )
            result = case.prepared.result.model_copy(update={"json_export": changed})
            case.child.generate.return_value = replace(case.prepared, result=result)
        with product_job_execution_scope(
            case.claim.lease, case.claim.authorization, now=NOW
        ):
            with pytest.raises((PersistenceConflictError, PersistenceNotFoundError)):
                await case.operation._report(case.claim, case.product, Event())
        if failure in {"deleted_previous", "foreign_previous"}:
            case.runtime._trial.direct.assert_not_called()
            case.child.generate.assert_not_called()
        else:
            case.child.generate.assert_awaited_once()
            case.child.aclose.assert_awaited_once_with(clear_supplements=False)
        case.runtime.history.reports.publish.assert_not_called()
        case.runtime.history.products.completion.finish.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "missing_runtime",
        "deleted",
        "changed_hash",
        "changed_language",
        "closed_before_work",
        "closed_after_work",
        "deleted_after_work",
        "wrong_child_lineage",
    ],
)
def test_queued_regeneration_retains_parent_and_does_not_publish_an_initial_root(
    saved: tuple[StoredAutomaticReportSnapshot, ...], fault: str
) -> None:
    async def run() -> None:
        case = report_case(saved)
        assert isinstance(case.prepared.result, JointResult)
        descriptor = case.prepared.result.json_export.descriptor
        parent_id = "report-111111111111"
        parent = replace(
            case.detail,
            report=replace(
                case.detail.report,
                report_id=parent_id,
                root_report_id="report-222222222222",
                generation_number=2,
                parent_report_id="report-333333333333",
            ),
        )
        command = case.claim.stored.command
        assert isinstance(command, ReportJobCommand)
        command = command.model_copy(
            update={
                "parent": QueuedReportParent(
                    report_id=parent_id,
                    original_sha256=parent.json_sha256,
                )
            }
        )
        case.claim = replace(case.claim, stored=StoredProductCommand(command=command))
        binding = RegenerationIntentBinding(
            parent_id,
            parent.report.research_object_id,
            parent.report.research_object_title,
            descriptor.operation,
            descriptor.report_family,
            descriptor,
            regeneration_scope_sha256(descriptor),
            "direct",
            None,
        )
        continuation = Mock(spec=BffReportContinuationRuntime)
        continuation.direct = case.runtime
        owner_loop = asyncio.get_running_loop()
        availability_checks = 0

        def require_available() -> None:
            nonlocal availability_checks
            assert asyncio.get_running_loop() is owner_loop
            availability_checks += 1
            if fault == "closed_before_work" or (
                fault == "closed_after_work" and availability_checks == 2
            ):
                raise RuntimeError("Continuation runtime is unavailable.")

        continuation.require_available.side_effect = require_available
        continuation.read_parent.return_value = binding, parent.report
        case.operation = BffProductJobOperation(
            case.runtime, None if fault == "missing_runtime" else continuation
        )
        child = BffReportContinuationRuntime.prepare_child(case.prepared, binding)
        publication = prepare_automatic_report_publication(child.save_request)
        reopened = replace(
            case.detail,
            report=replace(
                case.detail.report,
                parent_report_id=parent_id,
                root_report_id=parent.report.root_report_id,
                generation_number=3,
            ),
            refinement_kind="rerun_same_scope",
            report_json_bytes=publication.report_json_bytes,
            report_markdown_bytes=publication.report_markdown_bytes,
            json_sha256=publication.json_sha256,
            markdown_sha256=publication.markdown_sha256,
        )
        case.runtime.history.reports.read.side_effect = [parent, parent, reopened]
        case.runtime.history.reports.publish.return_value = (
            OwnedAutomaticReportPublicationResult(
                "created", reopened.report, None, True
            )
        )
        if fault == "deleted":
            continuation.read_parent.side_effect = PersistenceNotFoundError()
        elif fault == "changed_hash":
            case.runtime.history.reports.read.side_effect = [
                replace(parent, json_sha256="a" * 64)
            ]
        elif fault == "changed_language":
            continuation.read_parent.return_value = (
                replace(
                    binding,
                    regeneration_descriptor=descriptor.model_copy(
                        update={"report_language": "zh-TW"}
                    ),
                ),
                parent.report,
            )
        elif fault == "deleted_after_work":
            continuation.read_parent.side_effect = [
                (binding, parent.report),
                PersistenceNotFoundError(),
            ]
        elif fault == "wrong_child_lineage":
            case.runtime.history.reports.publish.return_value = (
                OwnedAutomaticReportPublicationResult(
                    "created", case.detail.report, None, True
                )
            )
        with product_job_execution_scope(
            case.claim.lease, case.claim.authorization, now=NOW
        ):
            with patch(
                "game_market_intel.api.bff_product_job_operation.execute_initial_product_strategy",
                new_callable=AsyncMock,
            ) as strategy:
                if fault == "none":
                    await case.operation(case.claim, case.product, Event())
                    request = case.runtime.history.reports.publish.call_args.args[1]
                    assert request == child.save_request
                    assert request.lineage.parent_report_id == parent_id
                    strategy.assert_awaited_once()
                    case.runtime.history.products.completion.finish.assert_called_once_with(
                        case.claim.context, None
                    )
                else:
                    expected_error = (
                        (RuntimeError,)
                        if fault in {"closed_before_work", "closed_after_work"}
                        else (
                            PersistenceNotFoundError,
                            PersistenceConflictError,
                            ResearchCostUnavailable,
                        )
                    )
                    with pytest.raises(expected_error):
                        await case.operation(case.claim, case.product, Event())
                    strategy.assert_not_called()
                    case.runtime.history.products.completion.finish.assert_not_called()
        if fault in {
            "missing_runtime",
            "deleted",
            "changed_hash",
            "changed_language",
            "closed_before_work",
        }:
            case.child.generate.assert_not_called()
        else:
            case.child.generate.assert_awaited_once()
            case.child.aclose.assert_awaited_once_with(clear_supplements=False)
        if fault not in {"none", "wrong_child_lineage"}:
            case.runtime.history.reports.publish.assert_not_called()
        if fault == "none":
            assert availability_checks == 2
            assert continuation.check_parent_access.call_count == 2
            continuation.check_parent_access.assert_called_with(
                case.claim.context.owner_user_id,
                case.claim.authorization.session,
                binding,
            )
            assert case.runtime.history.reports.read.call_count == 3
        case.runtime.history.products.requests.begin.assert_not_called()

    asyncio.run(run())
