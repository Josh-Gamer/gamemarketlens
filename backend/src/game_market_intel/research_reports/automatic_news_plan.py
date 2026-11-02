"""Derive C calls from guarded originals and the bound B discovery inventory.

No lookup, dispatch, persistence or account admission occurs here. The durable
owner must persist/recheck the exact binding before creating source receipts or
releasing unused reservations. These values are never browser-supplied plans.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    SavedProductOriginal,
    VerifiedNewsAbsence,
)
from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    append_candidate_receipts,
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import (
    COLLECTION_TERMINAL,
    CollectionReceipt,
)
from game_market_intel.research_reports.competition_bundle import (
    automatic_candidate_decision,
)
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
from game_market_intel.sources.igdb_news_identity import (
    NewsIdentityDisposition,
    RetainedNewsIdentity,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import SteamNewsRequest


class NewsIdentityOmission(Closed):
    subject_id: Key
    identity: str = Field(min_length=1, max_length=240)
    reason: Literal[
        "missing_steam_identity",
        "inherited_base_identity",
        "competitive_profile_has_no_steam_binding",
        "ambiguous_steam_identity",
        "non_base_game_identity",
        "duplicate_steam_identity",
        "news_subject_limit",
        "unqualified_comparison",
    ]


class AutomaticNewsBinding(Closed):
    version: Literal["automatic-news-binding-v1", "automatic-news-binding-v2"] = (
        "automatic-news-binding-v1"
    )
    execution_sha256: Hash
    original: SavedProductOriginal
    collection_binding_sha256: Hash
    target_receipts_sha256: Hash
    candidate_receipts_sha256: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    candidate_identities_sha256: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    created_at: datetime
    plan: NewsExecutionPlan | None
    omissions: tuple[NewsIdentityOmission, ...] = Field(max_length=6)
    _utc = field_validator("created_at")(utc)

    @model_validator(mode="after")
    def exact_scope(self) -> Self:
        subjects = tuple(row.subject_id for row in self.omissions)
        if (
            (self.version == "automatic-news-binding-v2")
            != (self.candidate_receipts_sha256 is not None)
            or (self.candidate_receipts_sha256 is None)
            != (self.candidate_identities_sha256 is None)
            or self.created_at < self.original.bound_at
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


def competitor_identity_dispositions(
    execution: AutomaticResearchPlan,
    candidate: AutomaticCollectionBinding,
    target_receipts: tuple[CollectionReceipt, ...],
    receipts: tuple[CollectionReceipt, ...] | None,
    identities: tuple[RetainedNewsIdentity, ...],
    *,
    now: datetime,
) -> dict[int, NewsIdentityDisposition]:
    plan = candidate.plan
    target_ids = {
        int(row.call.call_id.split("-")[1])
        for row in target_receipts
        if row.call.stage == "games"
    }
    if receipts is None:
        if identities or (
            plan and any(row.igdb_id not in target_ids for row in plan.profiles)
        ):
            raise ValueError(
                "Planned competitor identities require the complete C query journal."
            )
        return {}
    if plan is None or not plan.supports_news_identity:
        raise ValueError("Competitor news requires its exact expanded query plan.")
    prior = {row.call.call_id: row for row in target_receipts}
    if (
        tuple(row.call for row in receipts) != plan.calls
        or any(
            row.state not in {"settled", "released"}
            if row.call.stage != "history"
            else row.state not in COLLECTION_TERMINAL | {"reserved"}
            for row in receipts
        )
        or any(
            row.call.stage != "history"
            and row.call.call_id in prior
            and row != prior[row.call.call_id]
            for row in receipts
        )
    ):
        raise ValueError("Competitor query journal differs or remains unresolved.")
    allowed = {
        row.igdb_id: row for row in plan.profiles if row.igdb_id not in target_ids
    }
    result: dict[int, NewsIdentityDisposition] = {}
    for identity in identities:
        number = identity.content.igdb_id
        if (
            number not in allowed
            or number in result
            or identity.profile.use != allowed[number]
            or not execution.created_at <= identity.profile.content.retrieved_at <= now
            or any(
                row.state != "settled"
                or row.observation is None
                or row.observation.status_code != 200
                or not row.observation.body_complete
                for row in receipts
                if row.call.call_id.startswith(f"igdb-{number}-")
            )
        ):
            raise ValueError(
                "Competitor identity lacks exact successful query custody."
            )
        result[number] = identity.disposition(now)
    return result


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
    candidate_receipts: tuple[CollectionReceipt, ...] | None = None,
    competitor_identities: tuple[RetainedNewsIdentity, ...] = (),
    started_at: datetime | None = None,
) -> AutomaticNewsBinding:
    """Use exact saved Steam bindings; do not guess comparator IDs from titles.

    Target receipts are the complete pre-expansion B journal (history remains
    reserved). Candidate expansion is independently recomputed using its retained
    discovery. This plans C only; it neither completes nor releases B collection.
    Competitor identities require the expanded query plan and complete matching
    receipts. Ordinary B profiles cannot establish those additional fields.
    Candidate acquisition alone does not select a news subject: the automatic B
    comparison rule is recomputed from the same retained profile and discovery.
    """
    execution.require_bound(context, current_policy, now)
    saved = _require_attempt(execution, attempt, now)
    started = utc(started_at) if started_at is not None else now
    if (
        not saved.bound_at <= started <= now
        or (discovery is not None and discovery.content.retrieved_at > started)
        or any(
            row.profile.content.retrieved_at > started for row in competitor_identities
        )
    ):
        raise ValueError("News start precedes its saved identity or is in the future.")
    # Current authority/custody is checked at now. A persisted phase start only
    # freezes the query window and waiting budget; it grants no renewed lease.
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
    identities = competitor_identity_dispositions(
        execution,
        candidate,
        target_receipts,
        candidate_receipts,
        competitor_identities,
        now=now,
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
    policy = execution.policy.news
    assert policy is not None  # Checked by _require_attempt, not caller input.
    selected: list[tuple[str, int, Hash]] = []
    if steam is not None and not inherited:
        selected.append(
            (
                "subject-0",
                int(steam.provider_id),
                fingerprint(
                    {
                        "original_sha256": saved.content_sha256,
                        "selected_object_sha256": execution.selected_object_sha256,
                        "steam_binding": steam.model_dump(mode="json"),
                    }
                ),
            )
        )
    qualified = {
        row.content.igdb_id
        for row in competitor_identities
        if discovery is not None
        and automatic_candidate_decision(discovery, row.profile).role is not None
    }
    repeated = Counter(
        row.steam_app_id
        for number, row in identities.items()
        if number in qualified and row.steam_app_id
    )
    initial_ids = (
        {row.igdb_id for row in target.plan.profiles} if target.plan else set()
    )
    for profile in candidate.plan.profiles if candidate.plan else ():
        if profile.igdb_id in initial_ids:
            continue
        subject_id = f"igdb-{profile.igdb_id}"
        identity = identities.get(profile.igdb_id)
        reason: str
        if identity is None:
            reason = "competitive_profile_has_no_steam_binding"
        elif identity.steam_app_id is None:
            reason = identity.reason
        elif profile.igdb_id not in qualified:
            reason = "unqualified_comparison"
        elif repeated[identity.steam_app_id] > 1 or any(
            row[1] == identity.steam_app_id for row in selected
        ):
            reason = "duplicate_steam_identity"
        elif len(selected) >= policy.maximum_subjects:
            reason = "news_subject_limit"
        else:
            selected.append(
                (subject_id, identity.steam_app_id, identity.identity_sha256)
            )
            continue
        omissions.append(
            NewsIdentityOmission.model_validate(
                {
                    "subject_id": subject_id,
                    "identity": f"IGDB:{profile.igdb_id}",
                    "reason": reason,
                }
            )
        )
    plan = None
    if selected:
        permission = (
            policy.permission.for_execution(execution.deadline_at)
            if execution.policy.continuing
            else policy.permission
        )
        per_subject, extra = divmod(policy.maximum_items, len(selected))
        plan = NewsExecutionPlan(
            owner_user_id=execution.owner_user_id,
            attempt_id=execution.attempt_id,
            request_sha256=execution.request_sha256,
            parent_execution_sha256=execution.sha256,
            policy_sha256=execution.policy.sha256,
            authorization_reference=execution.policy.authorization_reference,
            created_at=started,
            product_deadline_at=execution.deadline_at,
            cost=policy.cost,
            sources=tuple(
                PlannedNewsSource(
                    request=SteamNewsRequest(
                        subject_id=subject_id,
                        steam_app_id=app_id,
                        window_start=started - timedelta(days=policy.lookback_days),
                        window_end=started,
                        count=per_subject + int(index < extra),
                    ),
                    identity_sha256=digest,
                    permission=permission,
                    feed_names=policy.feed_names,
                    source_charge=policy.source_charge,
                )
                for index, (subject_id, app_id, digest) in enumerate(selected)
            ),
        )
        # Preserve the later strategy and optional translation queues/operations.
        # A valid news lease alone must not consume the whole product deadline.
        later_seconds = QUEUE_WAIT_SECONDS + remaining_execution_seconds(
            attempt, "strategy"
        )
        if (
            now >= plan.deadline_at
            or plan.deadline_at + timedelta(seconds=later_seconds)
            > execution.deadline_at
        ):
            raise ValueError("News collection leaves insufficient later-stage budget.")
    return AutomaticNewsBinding(
        version="automatic-news-binding-v2"
        if candidate_receipts is not None
        else "automatic-news-binding-v1",
        candidate_receipts_sha256=fingerprint(
            [row.model_dump(mode="json") for row in candidate_receipts]
        )
        if candidate_receipts is not None
        else None,
        candidate_identities_sha256=fingerprint(
            [row.sha256 for row in competitor_identities]
        )
        if candidate_receipts is not None
        else None,
        execution_sha256=execution.sha256,
        original=saved,
        collection_binding_sha256=candidate.sha256,
        target_receipts_sha256=fingerprint(
            [row.model_dump(mode="json") for row in target_receipts]
        ),
        created_at=started,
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
