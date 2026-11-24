"""Recover a bound root operation before its original publication deadline."""

from collections.abc import Callable
from contextlib import ExitStack
from datetime import datetime

from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    PreparedDirectReport,
)
from game_market_intel.api.bff_joint_runtime import BffJointResearch
from game_market_intel.api.request_diagnostics import diagnostic_provider_response
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import ReportJobCommand
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    RecoveryLease,
    ResponseLookup,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.root_provider import RootCostClient
from game_market_intel.research_reports.root_response_replay import (
    RootResponseReplay,
    recoverable_root_stages,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.storage.postgresql.joint_sources import JointRun
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail

LookupFactory = Callable[[], tuple[ResponseLookup, Callable[[], None]]]


def _already_settled(_: RecoveryLease, __: RecoveryCheck) -> ProductAttempt:
    raise ResearchCostUnavailable()


def recover_prepared_root(
    child: BffDirectResearchRuntime,
    claim: ProductJobClaim,
    product: ProductStart,
    parent: OwnedAutomaticReportDetail | None,
    language: ReportLanguage | None,
    factory: LookupFactory,
    check: Callable[[], None],
) -> PreparedDirectReport:
    command, plan = claim.stored.command, product.automatic_plan
    gate, admission = child.controlled_research, child._cost_admission
    owner = claim.context.owner_user_id
    check()
    if (
        not product.resumed
        or not isinstance(command, ReportJobCommand)
        or plan is None
        or gate is None
        or admission is None
        or child._client is None
        or child._joint is None
    ):
        raise ResearchCostUnavailable()
    execution = gate.select(
        owner, "joint_game_evidence", selection_for_scope(command.identity.scope)
    )
    scoped = admission.for_execution(execution)
    stages = recoverable_root_stages(product.attempt, claim.stored)
    if stages is None or stages[0].execution is None:
        raise ResearchCostUnavailable()
    binding = stages[0].execution.request
    attempt, saved, operation = scoped.read_registered_root(
        claim.context, plan.sha256, binding
    )
    if (
        recoverable_root_stages(attempt, claim.stored) != stages
        or (stages[1].state == "planned") != saved.funded_handoff
        or (saved.synthesis_observation is None) != saved.funded_handoff
        or saved.material.publication_reference is None
        or child._settings.research_report_openai_model != binding.model
    ):
        raise ResearchCostUnavailable()

    def read_current() -> tuple[ProductAttempt, datetime]:
        check()
        current, restored, op = scoped.read_registered_root(
            claim.context, plan.sha256, binding
        )
        pair = recoverable_root_stages(current, claim.stored)
        if (
            pair is None
            or restored.material != saved.material
            or restored.window != saved.window
            or op.policy != operation.policy
            or restored.observation.binding != binding
            or restored.observation.response_id != saved.observation.response_id
            or restored.worker_expires_at is None
            or (pair[1].state == "planned" and not restored.funded_handoff)
            or (
                not saved.funded_handoff
                and (
                    pair != stages
                    or restored.synthesis_observation != saved.synthesis_observation
                )
            )
        ):
            raise ResearchCostUnavailable()
        return current, restored.worker_expires_at

    def read_attempt() -> ProductAttempt:
        return read_current()[0]

    def settle_extraction(
        lease: RecoveryLease, receipt: RecoveryCheck
    ) -> ProductAttempt:
        if (
            not saved.funded_handoff
            or operation.execution is None
            or lease.binding != binding
            or lease.response_id != saved.observation.response_id
            or receipt.observation is None
            or receipt.evidence is None
            or receipt.observation.binding != binding
            or receipt.evidence.response_id != lease.response_id
        ):
            raise ResearchCostUnavailable()
        read_attempt()
        operation.execution.observe(receipt.observation)
        scoped.settle(operation, "extraction", receipt.evidence.amount_usd_nano)
        return read_attempt()

    def authorize() -> None:
        read_attempt()

    leases = tuple(
        RecoveryLease(
            lease_id=claim.lease.worker_id,
            kind="research",
            binding=observed.binding,
            policy=operation.policy,
            response_id=observed.response_id,
            attempt=1,
            expires_at=claim.lease.expires_at,
            deadline=saved.window.deadline_at,
        )
        for observed in (saved.observation, saved.synthesis_observation)
        if observed is not None
    )
    run = JointRun(
        owner,
        binding.operation_id,
        command.identity.manifest_id,
        command.identity.scope.sha256,
    )
    with ExitStack() as cleanup:
        if saved.funded_handoff:
            cleanup.callback(scoped.close, operation)
            # A process can exit before the source run's normal finally block.
            if child._joint.admission.command(run, "close") != {"outcome": "closed"}:
                raise ResearchCostUnavailable()
        lookup, close = factory()
        cleanup.callback(close)
        replay = RootResponseReplay(
            saved.window,
            leases,
            lookup,
            read_attempt,
            settle_extraction if saved.funded_handoff else _already_settled,
            (lambda: read_current()[1]) if saved.funded_handoff else None,
        )
        client = RootCostClient(
            child._client,
            scoped,
            operation,
            on_response=diagnostic_provider_response,
            on_settlement=child._observation.settled if child._observation else None,
        )
        client.bind_execution(saved.window, check, replay=replay)
        value = client.recover_publication(
            claim.stored,
            saved,
            parent=parent,
            require_source_authority=authorize,
            synthetic_sources=child._joint.service.synthetic_sources,
        )
    return BffJointResearch.prepare_export(value, run, language)
