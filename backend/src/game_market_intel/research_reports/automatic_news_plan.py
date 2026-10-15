"""Derive C calls from guarded originals and the bound B discovery inventory.

No lookup, dispatch, persistence or account admission occurs here. The durable
owner must persist/recheck the exact binding before creating source receipts or
releasing unused reservations. These values are never browser-supplied plans.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    SavedProductOriginal,
    VerifiedNewsAbsence,
)
from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.execution_wait_budget import (
    QUEUE_WAIT_SECONDS,
    remaining_execution_seconds,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.news_plan import (
    NewsExecutionPlan,
    PlannedNewsSource,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, Key, fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import SteamNewsRequest


class NewsIdentityOmission(Closed):
    subject_id: Key
    identity: str = Field(min_length=1, max_length=240)
    reason: Literal[
        "missing_steam_identity",
        "inherited_base_identity",
        "competitive_profile_has_no_steam_binding",
    ]


class AutomaticNewsBinding(Closed):
    version: Literal["automatic-news-binding-v1"] = "automatic-news-binding-v1"
    execution_sha256: Hash
    original: SavedProductOriginal
    collection_binding_sha256: Hash
    target_receipts_sha256: Hash
    created_at: datetime
    plan: NewsExecutionPlan | None
    omissions: tuple[NewsIdentityOmission, ...] = Field(max_length=6)
    _utc = field_validator("created_at")(utc)

    @model_validator(mode="after")
    def exact_scope(self) -> Self:
        subjects = tuple(row.subject_id for row in self.omissions)
        if (
            self.created_at < self.original.bound_at
            or len(set(subjects)) != len(subjects)
            or (self.plan is None and (not subjects or subjects[0] != "subject-0"))
            or (
                self.plan is not None
                and (
                    self.plan.parent_execution_sha256 != self.execution_sha256
                    or self.plan.created_at != self.created_at
                    or any(
                        row.request.subject_id in subjects for row in self.plan.sources
                    )
                )
            )
        ):
            raise ValueError("Automatic news identity disposition is inconsistent.")
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))


def _require_attempt(
    execution: AutomaticResearchPlan, attempt: ProductAttempt, now: datetime
) -> SavedProductOriginal:
    utc(now)
    if (
        execution.policy.news is None
        or attempt.owner_user_id != execution.owner_user_id
        or attempt.attempt_id != execution.attempt_id
        or attempt.request_sha256 != execution.request_sha256
        or attempt.created_at != execution.created_at
        or attempt.execution_budget != execution.budget
        or attempt.closed_at is not None
        or attempt.original is None
        or not attempt.original.bound_at <= now < execution.deadline_at
        or tuple((s.stage, s.reserved_units, s.cost_policy) for s in attempt.stages)
        != tuple((s.stage, s.reserved_units, s.cost_policy) for s in execution.stages)
        or any(s.state != "planned" for s in attempt.stages[2:])
    ):
        raise ValueError(
            "Automatic news requires the owned, untouched stage inventory."
        )
    return attempt.original


def bind_automatic_news(
    execution: AutomaticResearchPlan,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    attempt: ProductAttempt,
    original_bytes: bytes,
    target_receipts: tuple[CollectionReceipt, ...],
    discovery: RetainedCompetitiveProfile | None,
    *,
    now: datetime,
) -> AutomaticNewsBinding:
    """Use exact saved Steam bindings; do not guess comparator IDs from titles.

    Target receipts are the complete pre-expansion B journal (history remains
    reserved). Candidate expansion is independently recomputed using its retained
    discovery. This plans C only; it neither completes nor releases B collection.
    Current competitive profiles have no retained Steam cross-ID, so their news
    gaps remain explicit. Supporting those subjects needs a reviewed projection.
    """
    execution.require_bound(context, current_policy, now)
    saved = _require_attempt(execution, attempt, now)
    target = bind_target_collection(
        execution,
        context,
        current_policy,
        report_id=saved.report_id,
        original_sha256=saved.content_sha256,
        original_bytes=original_bytes,
        now=now,
    )
    candidate, _ = append_candidate_receipts(
        execution, context, current_policy, target, target_receipts, discovery, now=now
    )
    original = JointReportExport.model_validate_json(original_bytes)
    scope = original.descriptor.scope
    steam = next((row for row in scope.bindings if row.stream == "steam_store"), None)
    omissions: list[NewsIdentityOmission] = []
    inherited = steam is not None and scope.base_for("steam_store") is not None
    if steam is None or inherited:
        omissions.append(
            NewsIdentityOmission(
                subject_id="subject-0",
                identity=(
                    f"{scope.research_object.canonical_source}:"
                    f"{scope.research_object.canonical_source_id}"
                ),
                reason="inherited_base_identity"
                if inherited
                else "missing_steam_identity",
            )
        )
    if candidate.plan is not None:
        initial_ids = (
            {row.igdb_id for row in target.plan.profiles} if target.plan else set()
        )
        omissions.extend(
            NewsIdentityOmission(
                subject_id=f"igdb-{row.igdb_id}",
                identity=f"IGDB:{row.igdb_id}",
                reason="competitive_profile_has_no_steam_binding",
            )
            for row in candidate.plan.profiles
            if row.igdb_id not in initial_ids
        )
    policy = execution.policy.news
    assert policy is not None  # Checked by _require_attempt, not caller input.
    plan = None
    if steam is not None and not inherited:
        permission = (
            policy.permission.for_execution(execution.deadline_at)
            if execution.policy.continuing
            else policy.permission
        )
        identity_sha256 = fingerprint(
            {
                "original_sha256": saved.content_sha256,
                "selected_object_sha256": execution.selected_object_sha256,
                "steam_binding": steam.model_dump(mode="json"),
            }
        )
        plan = NewsExecutionPlan(
            owner_user_id=execution.owner_user_id,
            attempt_id=execution.attempt_id,
            request_sha256=execution.request_sha256,
            parent_execution_sha256=execution.sha256,
            policy_sha256=execution.policy.sha256,
            authorization_reference=execution.policy.authorization_reference,
            created_at=now,
            product_deadline_at=execution.deadline_at,
            cost=policy.cost,
            sources=(
                PlannedNewsSource(
                    request=SteamNewsRequest(
                        subject_id="subject-0",
                        steam_app_id=int(steam.provider_id),
                        window_start=now - timedelta(days=policy.lookback_days),
                        window_end=now,
                        count=policy.maximum_items,
                    ),
                    identity_sha256=identity_sha256,
                    permission=permission,
                    feed_names=policy.feed_names,
                    source_charge=policy.source_charge,
                ),
            ),
        )
        # Preserve the later strategy and optional translation queues/operations.
        # A valid news lease alone must not consume the whole product deadline.
        later_seconds = QUEUE_WAIT_SECONDS + remaining_execution_seconds(
            attempt, "strategy"
        )
        if plan.deadline_at + timedelta(seconds=later_seconds) > execution.deadline_at:
            raise ValueError("News collection leaves insufficient later-stage budget.")
    return AutomaticNewsBinding(
        execution_sha256=execution.sha256,
        original=saved,
        collection_binding_sha256=candidate.sha256,
        target_receipts_sha256=fingerprint(
            [row.model_dump(mode="json") for row in target_receipts]
        ),
        created_at=now,
        plan=plan,
        omissions=tuple(omissions),
    )


def verify_unplanned_news_absence(
    execution: AutomaticResearchPlan,
    binding: AutomaticNewsBinding,
    attempt: ProductAttempt,
    *,
    now: datetime,
) -> VerifiedNewsAbsence:
    """After rederivation, prove zero eligible identities, never a missing journal.

    The database owner must compare the persisted/rederived binding and confirm
    no C source journal exists under the same lock as accepting this receipt.
    This does not waive unresolved B calls, permissions, sessions or fees.
    """
    saved = _require_attempt(execution, attempt, now)
    if (
        binding.execution_sha256 != execution.sha256
        or binding.original != saved
        or not execution.created_at <= binding.created_at <= now
        or binding.plan is not None
    ):
        raise ValueError("News identity absence differs from the automatic execution.")
    proof = VerifiedNewsAbsence(
        owner_user_id=execution.owner_user_id,
        attempt_id=execution.attempt_id,
        request_sha256=execution.request_sha256,
        execution_sha256=execution.sha256,
        news_plan_sha256=binding.sha256,
        collection_sha256=fingerprint([]),
        original=saved,
        reason="no_verified_news_identity",
        verified_at=now,
    )
    attempt.accept_news_absence(proof)
    return proof
