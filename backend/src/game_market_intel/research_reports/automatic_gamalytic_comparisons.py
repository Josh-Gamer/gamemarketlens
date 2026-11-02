"""Commercial comparison preview from the same retained B custody as news.

No identity search, provider request or persistence occurs here. The durable
phase owner must recapture the inputs and compare this exact preview under
current account, worker, session and allowance guards before dispatch.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_checkpoint import (
    ProductJobCheckpoint,
    ProductPhaseClock,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_plan import (
    competitor_identity_dispositions,
)
from game_market_intel.research_reports.competition_bundle import (
    automatic_candidate_decision,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.gamalytic_detail import GamalyticDetailRequest
from game_market_intel.sources.itad_projection import Closed

type ComparisonOmission = Literal[
    "profile_unavailable",
    "unqualified_comparison",
    "missing_steam_identity",
    "ambiguous_steam_identity",
    "non_base_game_identity",
    "duplicate_steam_identity",
    "commercial_subject_limit",
]


class GamalyticComparisonSubject(Closed):
    igdb_id: int = Field(gt=0, le=2_147_483_647)
    identity_sha256: Hash | None
    collection: GamalyticCollectionBinding | None
    omission: ComparisonOmission | None

    @model_validator(mode="after")
    def exact_subject(self) -> Self:
        if (self.collection is None) == (self.omission is None) or (
            self.collection is not None
            and (
                self.identity_sha256 != self.collection.identity_sha256
                or self.collection.request.subject_id != f"igdb-{self.igdb_id}"
            )
        ):
            raise ValueError("Commercial comparison disposition differs.")
        return self


class AutomaticGamalyticComparisons(Closed):
    version: Literal["automatic-gamalytic-comparisons-v1"] = (
        "automatic-gamalytic-comparisons-v1"
    )
    execution_sha256: Hash
    original_sha256: Hash
    collection_binding_sha256: Hash
    collection_run_id: UUID
    bundle_sha256: Hash
    phase: ProductPhaseClock
    operation_id: UUID
    maximum_calls: int = Field(ge=1, le=5)
    subjects: tuple[GamalyticComparisonSubject, ...] = Field(max_length=5)
    discovery_unavailable: bool

    @model_validator(mode="after")
    def exact_phase(self) -> Self:
        calls = tuple(s.collection for s in self.subjects if s.collection is not None)
        if (
            not self.operation_id.int
            or not self.collection_run_id.int
            or self.phase.phase != "commercial_comparisons"
            or self.phase.deadline_at - self.phase.started_at
            != timedelta(seconds=120 * self.maximum_calls + 30)
            or len({s.igdb_id for s in self.subjects}) != len(self.subjects)
            or len(calls) > self.maximum_calls
            or len({c.request.steam_app_id for c in calls}) != len(calls)
            or len({c.operation_id for c in calls}) != len(calls)
            or (self.discovery_unavailable and self.subjects)
            or any(
                c.parent_execution_sha256 != self.execution_sha256
                or c.created_at != self.phase.started_at
                or c.deadline_at != self.phase.deadline_at - timedelta(seconds=30)
                for c in calls
            )
        ):
            raise ValueError("Commercial comparisons exceed their saved phase.")
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))


def bind_gamalytic_comparisons(
    saved: AutomaticNewsInput,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    *,
    authorization: BusinessSessionAuthorization | None,
    now: datetime,
) -> AutomaticGamalyticComparisons:
    """Reuse complete B evidence, independently of the smaller news subject cap.

    Ordinary missing/failed profiles are recorded omissions. Missing or changed
    custody is a hard stop, not permission to recollect or spend another request.
    All calls share the original phase deadline; the source owner must also
    enforce each call's 90-second wait plus 30-second service ceiling.
    """
    execution, attempt = saved.execution, saved.attempt
    execution.require_bound(context, current_policy, now)
    checkpoint.require_bound(context, quote, execution, attempt)
    phase, commercial = checkpoint.current, execution.policy.gamalytic
    if (
        execution.version
        not in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
        or commercial is None
        or phase is None
        or phase.phase != "commercial_comparisons"
        or not phase.started_at <= now < phase.deadline_at
        or attempt.closed_at is not None
        or attempt.result is not None
        or any(s.state != "planned" for s in attempt.stages[2:])
    ):
        raise ValueError("Commercial comparison phase is not current and untouched.")
    if (
        authorization is None
        or authorization.owner != context.owner_user_id
        or authorization.admission_deadline < phase.deadline_at
    ):
        raise SessionAuthorizationRequired()
    target, candidate = saved.require_collection(
        context, current_policy, now=now, started_at=phase.started_at
    )
    receipt, bundle = saved.collection, saved.bundle
    completed = next(
        (p for p in checkpoint.completed if p.phase == "competition_collection"), None
    )
    if (
        candidate is None
        or candidate.plan is None
        or target.plan is None
        or receipt is None
        or bundle is None
        or bundle.news_identities is None
        or saved.prior_receipts is None
        or completed is None
        or completed.reference.kind != "collection"
        or completed.reference.operation_id != receipt.run_id
        or completed.reference.content_sha256 != bundle.sha256
        or receipt.bundle_sha256 != bundle.sha256
        or receipt.closed_at is None
        or receipt.created_at < completed.started_at
        or receipt.deadline_at > completed.deadline_at
        or receipt.closed_at > completed.completed_at
    ):
        raise ValueError("Commercial comparison needs its exact completed B receipt.")
    target_ids = {p.igdb_id for p in target.plan.profiles}
    retained = tuple(
        row for row in bundle.news_identities if row.content.igdb_id not in target_ids
    )
    identities = competitor_identity_dispositions(
        execution,
        candidate,
        saved.prior_receipts,
        receipt.collection_receipts,
        retained,
        now=now,
    )
    original = JointReportExport.model_validate_json(saved.original_bytes)
    target_apps = {
        int(b.provider_id)
        for b in original.descriptor.scope.bindings
        if b.stream == "steam_store"
    }
    duplicates = Counter(i.steam_app_id for i in identities.values())
    profiles = {p.content.profile.source_game_id: p for p in bundle.profiles}
    permission = execution.collection_permission("gamalytic")
    if permission is None:
        raise ValueError("Commercial comparison independent permission is missing.")
    operation = uuid5(
        execution.attempt_id, "gamalytic:commercial_comparisons:" + execution.sha256
    )
    subjects: list[GamalyticComparisonSubject] = []
    count = 0
    for use in candidate.plan.profiles:
        number = use.igdb_id
        if number in target_ids:
            continue
        identity, profile = identities.get(number), profiles.get(number)
        reason: ComparisonOmission | None = None
        if identity is None or profile is None:
            reason = "profile_unavailable"
        elif (
            bundle.discovery is None
            or automatic_candidate_decision(bundle.discovery, profile).role is None
        ):
            reason = "unqualified_comparison"
        elif identity.reason != "verified_direct_identity":
            reason = identity.reason
        elif (
            identity.steam_app_id in target_apps
            or duplicates[identity.steam_app_id] > 1
        ):
            reason = "duplicate_steam_identity"
        elif count >= commercial.maximum_comparison_details:
            reason = "commercial_subject_limit"
        call = None
        if reason is None:
            assert identity is not None and identity.steam_app_id is not None
            call = GamalyticCollectionBinding(
                owner_user_id=context.owner_user_id,
                attempt_id=context.attempt_id,
                request_sha256=context.request_sha256,
                parent_execution_sha256=execution.sha256,
                policy_sha256=execution.policy.sha256,
                operation_id=uuid5(operation, f"igdb-{number}"),
                identity_sha256=identity.identity_sha256,
                request=GamalyticDetailRequest(
                    version="gamalytic-detail-request-v2"
                    if commercial.detail_contract == "gamalytic-detail-v2"
                    else "gamalytic-detail-request-v1",
                    subject_id=f"igdb-{number}",
                    steam_app_id=identity.steam_app_id,
                ),
                permission=permission,
                supplier_allowance_sha256=commercial.supplier_allowance_sha256,
                source_charge=commercial.source_charge,
                created_at=phase.started_at,
                deadline_at=phase.deadline_at - timedelta(seconds=30),
            )
            count += 1
        subjects.append(
            GamalyticComparisonSubject(
                igdb_id=number,
                identity_sha256=identity.identity_sha256 if identity else None,
                collection=call,
                omission=reason,
            )
        )
    return AutomaticGamalyticComparisons(
        execution_sha256=execution.sha256,
        original_sha256=target.original_sha256,
        collection_binding_sha256=candidate.sha256,
        collection_run_id=receipt.run_id,
        bundle_sha256=bundle.sha256,
        phase=phase,
        operation_id=operation,
        maximum_calls=commercial.maximum_comparison_details,
        subjects=tuple(subjects),
        discovery_unavailable=bundle.discovery is None,
    )
