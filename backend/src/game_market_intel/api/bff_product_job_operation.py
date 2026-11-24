"""Run one committed task through existing research and saved-report owners.

The worker supplies a database-validated scope, never a synthetic HTTP session.
No operation here repeats admission, retries a provider call or settles a fee.
"""

from __future__ import annotations

import hashlib
from functools import partial
from threading import Event
from uuid import UUID

from game_market_intel.api.bff_direct_research_models import JointResult
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    PreparedDirectReport,
)
from game_market_intel.api.bff_http_common import await_owned, await_worker
from game_market_intel.api.bff_initial_strategy import (
    execute_initial_product_strategy,
    initial_competition_request,
)
from game_market_intel.api.bff_product_job_artwork import prepare_product_artwork
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
)
from game_market_intel.api.bff_root_publication_recovery import (
    LookupFactory,
    recover_prepared_root,
)
from game_market_intel.api.request_diagnostics import diagnostic_provider_response
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StrategyJobCommand,
    TranslationJobCommand,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_jobs import ProductJobPhase
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import JointDescriptor
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.translation_revision import TranslationMode
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.owned_product_report_phases import (
    OwnedProductReportPhases,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.services.report_regeneration_intents import (
    RegenerationIntentBinding,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.report_history_records import (
    OwnedAutomaticReportDetail,
    OwnedAutomaticReportPublicationResult,
)


class BffProductJobOperation:
    def __init__(
        self,
        runtime: BffDirectResearchRuntime,
        continuation: BffReportContinuationRuntime | None = None,
        *,
        report_phases: OwnedProductReportPhases | None = None,
        response_lookup: LookupFactory | None = None,
    ) -> None:
        self._runtime = runtime
        self._continuation = continuation
        self._report_phases = report_phases
        self._response_lookup = response_lookup

    def __repr__(self) -> str:
        return "BffProductJobOperation()"

    @staticmethod
    def _check(claim: ProductJobClaim, product: ProductStart, cancelled: Event) -> None:
        scoped = current_product_job_execution(claim.context.owner_user_id)
        if (
            cancelled.is_set()
            or product.replayed
            or product.context != claim.context
            or product.attempt.kind != claim.stored.command.kind
            or product.attempt.closed_at is not None
            or scoped is None
            or scoped.worker_id != claim.lease.worker_id
            or scoped.fence != claim.lease.fence
            or scoped.authorization != claim.authorization
        ):
            raise ResearchCostUnavailable()

    async def _checkpoint(
        self,
        claim: ProductJobClaim,
        phase: ProductJobPhase,
        report_id: str | None = None,
    ) -> None:
        products = self._runtime.history.products
        if products is None or products.jobs is None:
            raise ResearchCostUnavailable()
        await await_worker(
            partial(products.jobs.checkpoint, claim.context, phase, report_id)
        )

    async def __call__(
        self, claim: ProductJobClaim, product: ProductStart, cancelled: Event
    ) -> ProductPhaseProgress | ProductAccountingPause | None:
        self._check(claim, product, cancelled)
        command = claim.stored.command
        if product.automatic_plan is not None and product.automatic_plan.version in {
            "automatic-research-plan-v5",
            "automatic-research-plan-v6",
            "automatic-research-plan-v7",
        }:
            return await self._phased_report(claim, product, cancelled)
        language: ReportLanguage | None = None
        if isinstance(command, ReportJobCommand):
            if product.resumed:
                report_id, original_sha256 = await await_worker(
                    partial(self._saved_original, claim, product)
                )
            else:
                await self._checkpoint(claim, "sources")
                report_id, original_sha256 = await self._report(
                    claim, product, cancelled
                )
            self._check(claim, product, cancelled)
            await self._checkpoint(claim, "publication", report_id)
            await await_worker(
                partial(
                    prepare_product_artwork,
                    self._runtime.history,
                    claim.context.owner_user_id,
                    report_id,
                    original_sha256,
                    cancelled,
                    partial(self._check, claim, product, cancelled),
                ),
                on_cancel=cancelled.set,
            )
            self._check(claim, product, cancelled)
            if product.strategy_plan is not None and self._needs_stage(
                product, "strategic_synthesis"
            ):
                await self._checkpoint(claim, "strategy")
                await execute_initial_product_strategy(
                    self._runtime.history,
                    product,
                    report_id,
                    cancelled=cancelled.is_set,
                )
            if command.report_language is not None:
                language = command.report_language
                self._check(claim, product, cancelled)
                if self._needs_stage(product, "language"):
                    await self._checkpoint(claim, "translation")
                    await await_worker(
                        partial(
                            self._translate,
                            claim.context.owner_user_id,
                            report_id,
                            original_sha256,
                            language,
                            None,
                            "add",
                            cancelled,
                            initial=True,
                        ),
                        on_cancel=cancelled.set,
                    )
        elif product.resumed and product.collection_run_id is not None:
            if (
                not isinstance(command, StrategyJobCommand)
                or tuple(s.stage for s in product.attempt.stages)
                != ("strategic_synthesis", "strategic_review")
                or any(s.state != "planned" for s in product.attempt.stages)
                or product.strategy_plan is None
                or product.competition_authority is None
                or product.automatic_plan is not None
            ):
                raise ResearchCostUnavailable()
            await self._checkpoint(claim, "strategy")
            await self._strategy(command, product, cancelled)
        elif product.resumed:
            expected = (
                ("language",)
                if isinstance(command, TranslationJobCommand)
                else ("strategic_synthesis", "strategic_review")
            )
            if (
                tuple(s.stage for s in product.attempt.stages) != expected
                or any(
                    s.state != "settled"
                    and not (s.stage == "language" and s.state == "native_language")
                    for s in product.attempt.stages
                )
                or product.strategy_plan is not None
                or product.competition_authority is not None
                or product.automatic_plan is not None
                or product.collection_run_id is not None
            ):
                raise ResearchCostUnavailable()
            language = (
                command.language if isinstance(command, TranslationJobCommand) else None
            )
            # Completion independently validates the saved artifacts and exact
            # operation receipts; this branch has no source/model invocation.
        elif isinstance(command, TranslationJobCommand):
            await self._checkpoint(claim, "translation")
            language = command.language
            await await_worker(
                partial(
                    self._translate,
                    claim.context.owner_user_id,
                    command.report_id,
                    command.original_sha256,
                    language,
                    command.prior_attempt,
                    command.mode,
                    cancelled,
                ),
                on_cancel=cancelled.set,
            )
        else:
            await self._checkpoint(claim, "strategy")
            await self._strategy(command, product, cancelled)
        self._check(claim, product, cancelled)
        await self._checkpoint(claim, "publication")
        products = self._runtime.history.products
        if products is None:
            raise ResearchCostUnavailable()
        # Reopens and validates exact saved stages before any complete-success count.
        await await_worker(partial(products.completion.finish, claim.context, language))
        return None

    async def _phased_report(
        self, claim: ProductJobClaim, product: ProductStart, cancelled: Event
    ) -> ProductPhaseProgress | ProductAccountingPause | None:
        phases, strategy = self._report_phases, self._runtime.history.strategy
        command = claim.stored.command
        if (
            phases is None
            or strategy is None
            or not isinstance(command, ReportJobCommand)
        ):
            # A C plan must never silently use the old A/B sequence.
            raise ResearchCostUnavailable()

        async def saved(current: ProductStart) -> None:
            report, digest = await await_worker(
                partial(self._saved_original, claim, current)
            )
            self._check(claim, current, cancelled)
            await await_worker(
                partial(
                    prepare_product_artwork,
                    self._runtime.history,
                    claim.context.owner_user_id,
                    report,
                    digest,
                    cancelled,
                    partial(self._check, claim, current, cancelled),
                ),
                on_cancel=cancelled.set,
            )

        async def translate(report: str, digest: str) -> None:
            language = command.report_language
            if language is None:
                raise ResearchCostUnavailable()
            await await_worker(
                partial(
                    self._translate,
                    claim.context.owner_user_id,
                    report,
                    digest,
                    language,
                    None,
                    "add",
                    cancelled,
                    initial=True,
                ),
                on_cancel=cancelled.set,
            )

        return await phases.execute(
            claim,
            product,
            generate_original=partial(self._report, claim, product, cancelled),
            recover_original=partial(
                self._report, claim, product, cancelled, recover=True
            ),
            request_for=partial(initial_competition_request, self._runtime.history),
            prepare_saved=saved,
            translate=translate,
            client_factory=strategy.client_factory,
            cancelled=cancelled.is_set,
            check=partial(self._check, claim, product, cancelled),
            on_response=diagnostic_provider_response,
        )

    @staticmethod
    def _needs_stage(product: ProductStart, stage: str) -> bool:
        if not product.resumed:
            return True
        charge = next((s for s in product.attempt.stages if s.stage == stage), None)
        if charge is None or charge.state not in {
            "planned",
            "settled",
            "native_language",
        }:
            raise ResearchCostUnavailable()
        return charge.state == "planned"

    def _saved_original(
        self, claim: ProductJobClaim, product: ProductStart
    ) -> tuple[str, str]:
        command, original = claim.stored.command, product.attempt.original
        if (
            not isinstance(command, ReportJobCommand)
            or not product.resumed
            or product.automatic_plan is None
            or original is None
            or {s.stage for s in product.attempt.stages if s.state == "settled"}
            & {"extraction", "synthesis"}
            != {"extraction", "synthesis"}
        ):
            raise ResearchCostUnavailable()
        reopened = self._runtime.history.reports.read(
            claim.context.owner_user_id, original.report_id
        )
        if (
            reopened.json_sha256 != original.content_sha256
            or hashlib.sha256(reopened.report_json_bytes).hexdigest()
            != original.content_sha256
            or reopened.report.report_family != "joint_game_evidence"
            or reopened.report.research_object_id
            != command.identity.scope.research_object.research_object_id
        ):
            raise PersistenceConflictError()
        return original.report_id, original.content_sha256

    async def _report(
        self,
        claim: ProductJobClaim,
        product: ProductStart,
        cancelled: Event,
        *,
        recover: bool = False,
    ) -> tuple[str, str]:
        command, trial = claim.stored.command, self._runtime._trial
        if not isinstance(command, ReportJobCommand) or trial is None:
            raise ResearchCostUnavailable()
        parent = None
        report_language: ReportLanguage | None = command.report_language
        if command.parent is not None:
            self._require_regeneration_available()
            binding, parent = await await_worker(
                partial(self._regeneration_parent, claim)
            )
            descriptor = binding.regeneration_descriptor
            assert isinstance(descriptor, JointDescriptor)
            report_language = descriptor.report_language
        selected = selection_for_scope(command.identity.scope)
        projection = claim.stored.steam_projection
        previous = projection.provenance.previous_report_id if projection else None
        if previous is not None:
            prior = await await_worker(
                partial(
                    self._runtime.history.reports.read,
                    claim.context.owner_user_id,
                    previous,
                )
            )
            if (
                prior.report.report_family != "joint_game_evidence"
                or prior.report.research_object_id
                != command.identity.scope.research_object.research_object_id
            ):
                raise PersistenceConflictError()
        self._check(claim, product, cancelled)
        child = await trial.direct(
            claim.context.owner_user_id, selected, expected_identity=command.identity
        )
        try:
            self._check(claim, product, cancelled)
            from game_market_intel.research_reports.root_extraction_material import (
                queued_root_command,
            )

            with queued_root_command(
                claim.stored, product.context, product.attempt.expires_at, parent=parent
            ):
                if not recover:
                    prepared = await child.generate(
                        "joint_game_evidence",
                        selected,
                        owner=claim.context.owner_user_id,
                        steam_supplement=projection.prepared() if projection else None,
                        steam_access_decision=command.steam_access_decision,
                        report_language=report_language,
                    )
                else:
                    if self._response_lookup is None:
                        raise ResearchCostUnavailable()
                    child.require_available()
                    prepared = await await_worker(
                        partial(
                            recover_prepared_root,
                            child,
                            claim,
                            product,
                            parent,
                            report_language,
                            self._response_lookup,
                            partial(self._check, claim, product, cancelled),
                        ),
                        on_cancel=cancelled.set,
                    )
        finally:
            await await_owned(
                lambda: child.aclose(clear_supplements=False), check_cancelled=False
            )
        # Evidence refusal and required Steam access are not successful reports.
        if not isinstance(prepared, PreparedDirectReport) or not isinstance(
            prepared.result, JointResult
        ):
            raise ResearchCostUnavailable()
        if (
            prepared.result.json_export.descriptor.scope != command.identity.scope
            or prepared.result.json_export.descriptor.report_language
            != command.report_language
            or prepared.result.json_export.descriptor.steam_supplement
            != (projection.provenance if projection else None)
            or prepared.save_request.json_export != prepared.result.json_export
            or prepared.save_request.rendered_markdown
            != prepared.result.rendered_markdown
        ):
            raise PersistenceConflictError()
        self._check(claim, product, cancelled)
        if command.parent is not None:
            self._require_regeneration_available()
        return await await_worker(
            partial(self._publish, claim.context.owner_user_id, prepared, claim),
            on_cancel=cancelled.set,
        )

    def _require_regeneration_available(self) -> None:
        # Runtime ownership is loop-bound; parent storage checks run in a worker.
        runtime = self._continuation
        if runtime is None or runtime.direct is not self._runtime:
            raise ResearchCostUnavailable()
        runtime.require_available()

    def _regeneration_parent(
        self, claim: ProductJobClaim
    ) -> tuple[RegenerationIntentBinding, OwnedAutomaticReportDetail]:
        command, runtime = claim.stored.command, self._continuation
        if (
            not isinstance(command, ReportJobCommand)
            or command.parent is None
            or runtime is None
            or runtime.direct is not self._runtime
        ):
            raise ResearchCostUnavailable()
        owner = claim.context.owner_user_id
        binding, summary = runtime.read_parent(owner, command.parent.report_id)
        descriptor = binding.regeneration_descriptor
        original = self._runtime.history.reports.read(owner, command.parent.report_id)
        if (
            not isinstance(descriptor, JointDescriptor)
            or descriptor.scope != command.identity.scope
            or descriptor.report_language != command.report_language
            or descriptor.steam_supplement is not None
            or original.report != summary
            or original.json_sha256 != command.parent.original_sha256
        ):
            raise PersistenceConflictError()
        runtime.check_parent_access(owner, claim.authorization.session, binding)
        return binding, original

    def _publish(
        self, owner: UUID, prepared: PreparedDirectReport, claim: ProductJobClaim
    ) -> tuple[str, str]:
        lineage = prepared.save_request.lineage
        if (
            lineage.refinement_kind != "initial"
            or lineage.parent_report_id is not None
            or lineage.refinement_note is not None
        ):
            raise PersistenceConflictError()
        parent = None
        command = claim.stored.command
        if isinstance(command, ReportJobCommand) and command.parent is not None:
            # Re-read the unchanged parent after external work and before saving.
            binding, detail = self._regeneration_parent(claim)
            parent = detail.report
            prepared = BffReportContinuationRuntime.prepare_child(prepared, binding)
        expected = prepare_automatic_report_publication(prepared.save_request)
        published = self._runtime.history.reports.publish(owner, prepared.save_request)
        if (
            type(published) is not OwnedAutomaticReportPublicationResult
            or not published.committed
            or published.outcome not in {"created", "replayed"}
            or published.report.owner_user_id != owner
            or published.report.report_id != expected.report_id
            or published.report.operation != expected.operation
            or published.report.report_family != expected.report_family
            or published.report.generated_at != expected.generated_at
            or published.report.parent_report_id
            != (parent.report_id if parent else None)
            or published.report.generation_number
            != (parent.generation_number + 1 if parent else 0)
            or published.report.root_report_id
            != (parent.root_report_id if parent else expected.report_id)
        ):
            raise PersistenceConflictError()
        reopened = self._runtime.history.reports.read(owner, expected.report_id)
        if (
            reopened.report != published.report
            or reopened.report_json_bytes != expected.report_json_bytes
            or reopened.report_markdown_bytes != expected.report_markdown_bytes
        ):
            raise PersistenceConflictError()
        return expected.report_id, reopened.json_sha256

    def _translate(
        self,
        owner: UUID,
        report_id: str,
        original_sha256: str,
        language: ReportLanguage,
        prior: UUID | None,
        mode: TranslationMode | None,
        cancelled: Event,
        *,
        initial: bool = False,
    ) -> None:
        translation = self._runtime.history.translation
        if (
            translation is None
            or not translation.language_versions
            or cancelled.is_set()
        ):
            raise ResearchCostUnavailable()
        before = translation.read(owner, report_id, language=language)
        if hashlib.sha256(before.original).hexdigest() != original_sha256:
            raise PersistenceConflictError()
        if initial and (
            before.saved is not None
            or before.attempt is not None
            or before.blocking_attempt is not None
        ):
            # A published original never grants an automatic retry of a prior stage.
            return
        after = translation.execute(
            owner,
            report_id,
            prior_attempt=prior,
            cancelled=cancelled.is_set,
            language=language,
            mode=mode,
        )
        if after.original != before.original:
            raise PersistenceConflictError()

    async def _strategy(
        self, command: StrategyJobCommand, product: ProductStart, cancelled: Event
    ) -> None:
        strategy, plan = self._runtime.history.strategy, product.strategy_plan
        if strategy is None or plan is None or cancelled.is_set():
            raise ResearchCostUnavailable()
        target = command.request.selections[0]
        if product.competition_authority is not None:
            if strategy.competition is None:
                raise ResearchCostUnavailable()
            latest = await await_worker(
                partial(
                    strategy.service.read,
                    product.context.owner_user_id,
                    target.report_id,
                )
            )
            previous = latest.latest_attempt
            if (
                hashlib.sha256(latest.original).hexdigest() != target.original_sha256
                or (previous.run_id if previous else None) != command.prior_attempt
                or (
                    previous is not None
                    and previous.state not in {"completed", "failed"}
                )
            ):
                raise ResearchCostUnavailable()
            competitive = (
                command.request
                if isinstance(command.request, CompetitionRequest)
                else CompetitionRequest.model_validate(
                    {
                        **command.request.model_dump(),
                        "version": "strategic-competition-request-v1",
                    }
                )
            )
            result = await strategy.competition.execute(
                product,
                target.report_id,
                competitive,
                client_factory=strategy.client_factory,
                prior=command.prior_attempt,
                cancelled=cancelled.is_set,
                on_response=diagnostic_provider_response,
            )
            if result.model_receipt.plan != plan:
                raise PersistenceConflictError()
        else:
            if isinstance(command.request, CompetitionRequest):
                # An explicit competitive input cannot fall back to saved-only A.
                raise ResearchCostUnavailable()
            view = await await_worker(
                partial(
                    strategy.execute,
                    product.context.owner_user_id,
                    target.report_id,
                    command.request,
                    prior=command.prior_attempt,
                    cancelled=cancelled.is_set,
                    expected_plan_sha256=plan.sha256,
                ),
                on_cancel=cancelled.set,
            )
            if hashlib.sha256(view.original).hexdigest() != target.original_sha256:
                raise PersistenceConflictError()
