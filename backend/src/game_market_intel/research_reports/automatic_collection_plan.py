"""Bind exact B calls from a selected original and retained discovery evidence.

Planning is deterministic and performs no network or persistence operation.
The runtime must persist each append-only binding and exact call receipts before
dispatch. Missing auxiliary evidence leaves an explicit bounded A/B limitation.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_plan import (
    CompetitionPlan,
    PlannedHistory,
)
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.models import ReportId
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.itad_history_contract import HistoryRequest
from game_market_intel.sources.itad_projection import Closed


class AutomaticCollectionBinding(Closed):
    version: Literal["automatic-collection-binding-v1"] = (
        "automatic-collection-binding-v1"
    )
    execution_sha256: Hash
    original_report_id: ReportId
    original_sha256: Hash
    phase: Literal["target", "candidates"]
    parent_sha256: Hash | None = None
    discovery_sha256: Hash | None = None
    plan: CompetitionPlan | None
    limitations: tuple[str, ...] = Field(max_length=8)

    @model_validator(mode="after")
    def phase_links(self) -> Self:
        if (
            (self.phase == "target" and (self.parent_sha256 or self.discovery_sha256))
            or (self.phase == "candidates" and self.parent_sha256 is None)
            or (self.discovery_sha256 and (self.plan is None or not self.plan.profiles))
        ):
            raise ValueError("Automatic collection phase links are inconsistent.")
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))


def _plan(
    execution: AutomaticResearchPlan,
    profiles: tuple[CompetitiveProfileUse, ...],
    histories: tuple[PlannedHistory, ...],
) -> CompetitionPlan | None:
    policy = execution.policy
    profile_permission = execution.collection_permission("profile")
    history_permission = execution.collection_permission("history")
    if not profiles and not histories:
        return None
    if (
        len(profiles) > policy.maximum_profiles
        or len(histories) > policy.maximum_histories
        or policy.source_charge is None
        or any(
            profile_permission is None or use != profile_permission.profile(use.igdb_id)
            for use in profiles
        )
        or any(
            history_permission is None
            or row.use != history_permission.history(row.request)
            or row.request.window_end != execution.created_at
            or row.request.window_start
            != execution.created_at - timedelta(days=policy.history_days)
            or row.request.baseline_lookback_days != policy.baseline_lookback_days
            for row in histories
        )
    ):
        raise ValueError("Automatic collection exceeds the frozen execution budget.")
    return CompetitionPlan(
        version="strategic-competition-plan-v9"
        if policy.language_profile == "igdb-language-profile-request-v2"
        else "strategic-competition-plan-v8"
        if policy.language_profile is not None
        else "strategic-competition-plan-v7"
        if policy.version
        in {
            "uniform-research-policy-v7",
            "uniform-research-policy-v8",
            "uniform-research-policy-v9",
        }
        else "strategic-competition-plan-v6"
        if execution.model_plan.version == "strategic-plan-v3"
        else "strategic-competition-plan-v5"
        if execution.model_plan.version == "strategic-plan-v2"
        else "strategic-competition-plan-v4"
        if policy.news is not None
        else "strategic-competition-plan-v3"
        if any(use.retention_until is None for use in profiles)
        or any(row.use.retention_until is None for row in histories)
        else "strategic-competition-plan-v2",
        model_plan=execution.model_plan,
        collection_authorization_reference=policy.authorization_reference,
        source_charge=policy.source_charge,
        profiles=profiles,
        histories=histories,
        deadline_seconds=CompetitionBudget(
            len(profiles), len(histories), execution.model_plan.deadline_seconds
        ).strategy_seconds,
    )


def read_bound_original(
    execution: AutomaticResearchPlan,
    *,
    report_id: str,
    original_sha256: str,
    original_bytes: bytes,
    now: datetime,
) -> JointReportExport:
    """Verify the saved bytes and selected subject before deriving source inputs."""
    if (
        not 1 <= len(original_bytes) <= 1_048_576
        or hashlib.sha256(original_bytes).hexdigest() != original_sha256
    ):
        raise ValueError("Automatic collection original is absent or changed.")
    original = JointReportExport.model_validate_json(original_bytes)
    scope = original.descriptor.scope
    if (
        original.report.report_id != report_id
        or fingerprint(scope.research_object.model_dump(mode="json"))
        != execution.selected_object_sha256
        or original.report.generated_at > now
        or any(
            source.synthetic != execution.model_plan.cost.synthetic
            for source in original.report.source_records
        )
    ):
        raise ValueError("Automatic collection target differs from the request.")
    return original


def bind_target_collection(
    execution: AutomaticResearchPlan,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    *,
    report_id: str,
    original_sha256: str,
    original_bytes: bytes,
    now: datetime,
) -> AutomaticCollectionBinding:
    """The caller supplies the current owner's guarded immutable original."""
    execution.require_bound(context, current_policy, now)
    original = read_bound_original(
        execution,
        report_id=report_id,
        original_sha256=original_sha256,
        original_bytes=original_bytes,
        now=now,
    )
    scope = original.descriptor.scope
    profiles: tuple[CompetitiveProfileUse, ...] = ()
    histories: tuple[PlannedHistory, ...] = ()
    limitations: list[str] = []
    policy = execution.policy
    profile_permission = execution.collection_permission("profile")
    history_permission = execution.collection_permission("history")
    binding = next((b for b in scope.bindings if b.stream == "igdb"), None)
    if profile_permission:
        if (
            binding is not None
            and scope.base_for("igdb") is None
            and int(binding.provider_id) <= 2_147_483_647
        ):
            profiles = (profile_permission.profile(int(binding.provider_id)),)
        else:
            limitations.append("No independently bound IGDB target for discovery.")
    if history_permission:
        pricing = original.pricing
        if pricing is not None and scope.base_for("itad") is None:
            request = HistoryRequest(
                binding=pricing.binding,
                window_start=execution.created_at - timedelta(days=policy.history_days),
                window_end=execution.created_at,
                baseline_lookback_days=policy.baseline_lookback_days,
            )
            histories = (
                PlannedHistory(
                    request=request, use=history_permission.history(request)
                ),
            )
        else:
            limitations.append("No independently bound target price-history product.")
    return AutomaticCollectionBinding(
        execution_sha256=execution.sha256,
        original_report_id=report_id,
        original_sha256=original_sha256,
        phase="target",
        plan=_plan(execution, profiles, histories),
        limitations=tuple(limitations),
    )


def bind_discovered_candidates(
    execution: AutomaticResearchPlan,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    target: AutomaticCollectionBinding,
    discovery: RetainedCompetitiveProfile | None,
    *,
    now: datetime,
) -> AutomaticCollectionBinding:
    """Freeze at most the approved number of discovered profile attempts.

    Provider order is deterministic. This is a bounded acquisition list, not a
    claim that these games are qualified competitors. Existing comparison rules
    still decide which returned profiles can enter the report. No recursion,
    replacement search or automatic retry extends this list.
    """
    execution.require_bound(context, current_policy, now)
    if target.execution_sha256 != execution.sha256 or target.phase != "target":
        raise ValueError("Candidate expansion differs from the initial execution.")
    initial = target.plan
    profiles = initial.profiles if initial else ()
    histories = initial.histories if initial else ()
    permission = execution.collection_permission("profile")
    if initial and (
        initial.model_plan != execution.model_plan
        or len(profiles) > 1
        or initial != _plan(execution, profiles, histories)
    ):
        raise ValueError("Initial collection plan is not the frozen target binding.")
    limitations = target.limitations
    if discovery is not None:
        if (
            permission is None
            or len(profiles) != 1
            or discovery.use != profiles[0]
            or not execution.created_at <= discovery.content.retrieved_at <= now
        ):
            raise ValueError("Discovery does not belong to this target execution.")
        discovery.require_retained(now)
        profiles += tuple(
            permission.profile(candidate.igdb_id)
            for candidate in discovery.content.candidates[
                : execution.policy.maximum_comparisons
            ]
        )
        if len(discovery.content.candidates) > execution.policy.maximum_comparisons:
            limitations += ("Candidate acquisition stopped at the policy limit.",)
    elif profiles:
        limitations += ("Target discovery was unavailable; no candidates were added.",)
    return AutomaticCollectionBinding(
        execution_sha256=execution.sha256,
        original_report_id=target.original_report_id,
        original_sha256=target.original_sha256,
        phase="candidates",
        parent_sha256=target.sha256,
        discovery_sha256=discovery.content_sha256 if discovery else None,
        plan=_plan(execution, profiles, histories),
        limitations=limitations,
    )


def append_candidate_receipts(
    execution: AutomaticResearchPlan,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    target: AutomaticCollectionBinding,
    receipts: tuple[CollectionReceipt, ...],
    discovery: RetainedCompetitiveProfile | None,
    *,
    now: datetime,
) -> tuple[AutomaticCollectionBinding, tuple[CollectionReceipt, ...]]:
    """Derive the only candidate append permitted by this target observation.

    The repository must supply the locked target binding and current receipts,
    and atomically persist the result before any added call is dispatched.
    This pure calculation neither acknowledges a commit nor grants dispatch.
    Previously dispatched calls retain their exact observations and charges.
    """
    calls = target.plan.calls if target.plan else ()
    if (
        tuple(row.call for row in receipts) != calls
        or collection_unresolved(receipts)
        or any(
            row.state != "reserved"
            if row.call.stage == "history"
            else row.state not in {"settled", "released"}
            for row in receipts
        )
    ):
        raise ValueError("Target collection is unresolved or its inventory differs.")
    if discovery is not None and any(
        row.state != "settled"
        or row.observation is None
        or row.observation.status_code != 200
        or not row.observation.body_complete
        for row in receipts
        if row.call.stage != "history"
    ):
        raise ValueError("Discovery lacks successful, complete target receipts.")
    candidate = bind_discovered_candidates(
        execution, context, current_policy, target, discovery, now=now
    )
    known = {row.call.call_id: row for row in receipts}
    candidate_calls = candidate.plan.calls if candidate.plan else ()
    if any(
        known[call.call_id].call != call
        for call in candidate_calls
        if call.call_id in known
    ):
        raise ValueError("Candidate expansion changed an existing call.")
    revised = tuple(
        known[call.call_id] if call.call_id in known else CollectionReceipt(call=call)
        for call in candidate_calls
    )
    return candidate, revised
