"""Derive one pre-report commercial call from the owned selected-game input.

This pure preview is not dispatch authority. The database owner must read the
same command, quote, plan, attempt and first-entry checkpoint independently,
compare the exact preview and reserve its fixed operation only once. Neither
an identity hash nor a new session can reset a used supplier request.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID, uuid5

from pydantic import model_validator

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import (
    ProductJobCheckpoint,
    ProductPhaseClock,
)
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.joint_contract import JointScope, utc
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.gamalytic_detail import GamalyticDetailRequest
from game_market_intel.sources.itad_projection import Closed

type TargetOmission = Literal[
    "missing_steam_identity",
    "inherited_base_identity",
    "selected_edition_identity",
    "non_game_identity",
    "unqualified_steam_identity",
]


class AutomaticGamalyticTarget(Closed):
    """A fixed source disposition, including zero-call identity omissions."""

    version: Literal["automatic-gamalytic-target-v1"] = "automatic-gamalytic-target-v1"
    execution_sha256: Hash
    command_sha256: Hash
    identity_sha256: Hash
    phase: ProductPhaseClock
    operation_id: UUID
    metric_scope: Literal["steam_game"] = "steam_game"
    purchase_option_not_measured: bool
    collection: GamalyticCollectionBinding | None
    omission: TargetOmission | None

    @model_validator(mode="after")
    def exact_target(self) -> Self:
        call = self.collection
        if (
            not self.operation_id.int
            or self.phase.phase != "commercial_target"
            or self.phase.deadline_at - self.phase.started_at != timedelta(seconds=150)
            or (call is None) == (self.omission is None)
            or (
                call is not None
                and (
                    call.operation_id != self.operation_id
                    or call.parent_execution_sha256 != self.execution_sha256
                    or call.identity_sha256 != self.identity_sha256
                    or call.request.subject_id != "subject-0"
                    or call.created_at != self.phase.started_at
                    or call.deadline_at
                    != self.phase.deadline_at - timedelta(seconds=30)
                )
            )
        ):
            raise ValueError("Commercial target disposition differs from its phase.")
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))


def _identity_omission(scope: JointScope) -> TargetOmission | None:
    steam = next((b for b in scope.bindings if b.stream == "steam_store"), None)
    if steam is None:
        return "missing_steam_identity"
    if scope.base_for("steam_store") is not None:
        return "inherited_base_identity"
    if scope.steam_edition is not None or (
        scope.canonical_binding.edition == "selected_edition"
        or scope.canonical_binding.game_type == "version"
    ):
        return "selected_edition_identity"
    catalog_game = _catalog_game(scope)
    if (
        scope.canonical_binding.game_type
        not in {"base_game", "remake", "remaster", "port"}
        and not catalog_game
    ):
        # Neutral IGDB taxonomy alone is not proof of a Steam game. Reuse only
        # the exact independently verified catalog chain, never a title guess.
        return "non_game_identity"
    if steam.edition != "base_game" or (
        steam.game_type != "base_game" and not catalog_game
    ):
        return "unqualified_steam_identity"
    return None


def _catalog_game(scope: JointScope) -> bool:
    """Use the saved preparation proof without reclassifying the IGDB subject.

    discover_bindings accepts an ITAD game only after exact AppID, game type
    and lookup/detail title checks. That immutable manifest already binds this
    proof; no new request, inherited edition or provider permission is borrowed.
    The commercial response must still independently confirm its Steam game.
    """
    canonical = scope.canonical_binding
    steam = next((b for b in scope.bindings if b.stream == "steam_store"), None)
    catalog = next((b for b in scope.bindings if b.stream == "itad"), None)
    return (
        canonical.stream == "igdb"
        and canonical.method == "canonical_igdb"
        and canonical.game_type
        in {"base_game", "unknown", "remake", "remaster", "port"}
        and canonical.edition == "base_game"
        and canonical.evidence_references == (f"igdb:{canonical.provider_id}",)
        and scope.edition_base is None
        and scope.steam_edition is None
        and "itad" in scope.requested_streams
        and not any(
            b.stream in {"steam_store", "itad"} for b in scope.binding_exclusions
        )
        and steam is not None
        and steam.method == "official_cross_id"
        and steam.game_type in {"base_game", "unknown"}
        and steam.edition == "base_game"
        and steam.evidence_references
        == (f"igdb:{canonical.provider_id}/steam:{steam.provider_id}",)
        and catalog is not None
        and catalog.method == "official_cross_id"
        and catalog.game_type == "base_game"
        and catalog.edition == "base_game"
        and catalog.evidence_references
        == (f"steam:{steam.provider_id}/itad:{catalog.provider_id}",)
    )


def bind_gamalytic_target(
    execution: AutomaticResearchPlan,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    attempt: ProductAttempt,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    stored: StoredProductCommand,
    *,
    authorization: BusinessSessionAuthorization | None,
    now: datetime,
) -> AutomaticGamalyticTarget:
    """Recompute a preview without collecting or borrowing another source grant.

    The first-entry phase clock is mandatory even for a zero-call omission.
    A later invocation with the same saved inputs gives the same operation and
    deadlines; publication/replay still depends on its durable journal. Identity,
    session and product failures propagate rather than becoming source omissions.
    """
    utc(now)
    execution.require_bound(context, current_policy, now)
    checkpoint.require_bound(context, quote, execution, attempt)
    quote.require_command(stored, now)
    command, phase = stored.command, checkpoint.current
    commercial = execution.policy.gamalytic
    if (
        (execution.version, execution.policy.version, execution.budget.version)
        not in {
            (
                "automatic-research-plan-v6",
                "uniform-research-policy-v8",
                "automatic-product-v5",
            ),
            (
                "automatic-research-plan-v7",
                "uniform-research-policy-v9",
                "automatic-product-v6",
            ),
        }
        or commercial is None
        or not isinstance(command, ReportJobCommand)
        # Parent custody is checked by the SQL capture before any source claim.
        # A child still owns a new attempt, fixed phase clock and fresh allowance.
        or phase is None
        or phase.phase != "commercial_target"
        or checkpoint.completed
        or attempt.original is not None
        or attempt.result is not None
        or attempt.closed_at is not None
        or any(stage.state != "planned" for stage in attempt.stages)
        or not phase.started_at <= now < phase.deadline_at
    ):
        raise ValueError("Commercial target needs the untouched owned first phase.")
    manifest = command.identity
    # A current parsed command does not prove it matches the stored command.
    # The SQL owner must independently compare command bytes and current grants.
    manifest.require_current(now)
    if (
        not manifest.verified_at <= phase.started_at
        or manifest.expires_at < phase.deadline_at
        or fingerprint(manifest.scope.research_object.model_dump(mode="json"))
        != execution.selected_object_sha256
    ):
        raise ValueError("Commercial target identity differs or expires during phase.")
    if (
        authorization is None
        or authorization.owner != context.owner_user_id
        or authorization.admission_deadline < phase.deadline_at
    ):
        raise SessionAuthorizationRequired()
    scope = manifest.scope
    steam = next((b for b in scope.bindings if b.stream == "steam_store"), None)
    identity_sha256 = fingerprint(
        {
            "manifest": manifest.model_dump(mode="json"),
            "selected_object_sha256": execution.selected_object_sha256,
            "steam_binding": steam.model_dump(mode="json") if steam else None,
            "metric_scope": "steam_game",
            "purchase_option_not_measured": scope.purchase_selection is not None,
        }
    )
    operation_id = uuid5(
        execution.attempt_id,
        "gamalytic:commercial_target:" + execution.sha256,
    )
    omission = _identity_omission(scope)
    collection = None
    if omission is None:
        permission = execution.collection_permission("gamalytic")
        if permission is None or steam is None:
            raise ValueError("Commercial target independent permission is unavailable.")
        collection = GamalyticCollectionBinding(
            owner_user_id=context.owner_user_id,
            attempt_id=context.attempt_id,
            request_sha256=context.request_sha256,
            parent_execution_sha256=execution.sha256,
            policy_sha256=execution.policy.sha256,
            operation_id=operation_id,
            identity_sha256=identity_sha256,
            request=GamalyticDetailRequest(
                version="gamalytic-detail-request-v2"
                if commercial.detail_contract == "gamalytic-detail-v2"
                else "gamalytic-detail-request-v1",
                subject_id="subject-0",
                steam_app_id=int(steam.provider_id),
            ),
            permission=permission,
            supplier_allowance_sha256=commercial.supplier_allowance_sha256,
            source_charge=commercial.source_charge,
            created_at=phase.started_at,
            deadline_at=phase.deadline_at - timedelta(seconds=30),
        )
    return AutomaticGamalyticTarget(
        execution_sha256=execution.sha256,
        command_sha256=stored.sha256,
        identity_sha256=identity_sha256,
        phase=phase,
        operation_id=operation_id,
        purchase_option_not_measured=scope.purchase_selection is not None,
        collection=collection,
        omission=omission,
    )
