"""Immutable report-owned C bytes; internal validation, never runtime authority.

A durable owner must capture the evidence below under authentication and recapture
it before final success. Neither caller-built records nor settlement alone prove
source execution or a readable model result. No old joint/B bytes are rewritten.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    SavedProductOriginal,
    VerifiedNewsAbsence,
)
from game_market_intel.research_reports.automatic_news_plan import (
    AutomaticNewsBinding,
    bind_automatic_news,
    verify_unplanned_news_absence,
)
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
)
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsProjectionOutcome,
    verify_news_absence,
)
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.igdb_news_identity import RetainedNewsIdentity
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import SteamNewsSnapshot

MAX_SAVED_NEWS_BYTES = 1_048_576


class ReviewedSavedNews(Closed):
    kind: Literal["reviewed"] = "reviewed"
    model: NewsModelBinding
    artifact: NewsEventArtifact

    @field_validator("artifact")
    @classmethod
    def legacy_collection_only(cls, value: NewsEventArtifact) -> NewsEventArtifact:
        # v1 custody proves Steam collection only. Mixed artifacts require their
        # own durable web collection seals, not merely a wider parser.
        if value.schema_version != "news-event-artifact-v1":
            raise ValueError("Saved news v1 cannot prove webpage collection custody.")
        return value

    @property
    def records(self) -> tuple[RetainedNewsExcerpt, ...]:
        result: list[RetainedNewsExcerpt] = []
        for record in self.artifact.records:
            if not isinstance(record, RetainedNewsExcerpt):
                raise ValueError("Saved news v1 requires its Steam source inventory.")
            result.append(record)
        return tuple(result)


class AbsentSavedNews(Closed):
    kind: Literal["no_evidence"] = "no_evidence"
    proof: VerifiedNewsAbsence


class NewsModelCompletion(Closed):
    """Required durable output seal, not reconstructed from a fee total.

    The future runtime owner must seal the exact validated artifact digest after
    both completed responses. This type performs no write and grants no dispatch.
    """

    binding: NewsModelBinding
    observations: tuple[ModelExecutionObservation, ModelExecutionObservation]
    artifact_sha256: Hash
    spent_usd_nano: tuple[Annotated[int, Field(ge=0)], Annotated[int, Field(ge=0)]]
    completed_at: datetime
    _utc = field_validator("completed_at")(utc)

    @model_validator(mode="after")
    def completed_pair(self) -> Self:
        if (
            tuple(row.binding.stage for row in self.observations)
            != ("extraction", "synthesis")
            or len({row.response_id for row in self.observations}) != 2
            or self.spent_usd_nano[0] > self.binding.cost.reserve("extraction")
            or self.spent_usd_nano[1] > self.binding.cost.reserve("synthesis")
            or not (
                self.binding.created_at <= self.completed_at < self.binding.deadline_at
            )
            or any(
                row.status != "completed"
                or row.binding.operation_id != self.binding.operation_id
                or row.binding.model != self.binding.cost.model
                for row in self.observations
            )
        ):
            raise ValueError("News model completion lacks an exact completed pair.")
        return self


def validate_news_model_completion(
    model: NewsModelBinding,
    artifact: NewsEventArtifact,
    completed_at: datetime,
    after: ProductAttempt,
    completion: NewsModelCompletion | None,
) -> None:
    """Check the same exact settled pair for legacy and mixed saved outcomes."""
    if (
        completion is None
        or completion.binding != model
        or completion.artifact_sha256 != fingerprint(artifact.model_dump(mode="json"))
        or completion.completed_at != completed_at
        or after.news_absence is not None
    ):
        raise ValueError("Settled news is not proof of a sealed readable artifact.")
    completion = NewsModelCompletion.model_validate_json(completion.model_dump_json())
    for charge, observation, spent in zip(
        after.stages[2:4],
        completion.observations,
        completion.spent_usd_nano,
        strict=True,
    ):
        if (
            charge.state != "settled"
            or charge.execution is None
            or charge.execution.kind != "news"
            or charge.execution.request != observation.binding
            or charge.cost_policy != model.cost
            or charge.actual_units != spent
            or charge.claimed_at is None
            or charge.settled_at is None
            or not model.created_at
            <= charge.claimed_at
            <= charge.settled_at
            <= completed_at
        ):
            raise ValueError("News role lacks exact bound dispatch and settlement.")


@dataclass(frozen=True, slots=True, repr=False)
class NewsSaveEvidence:
    """Exact separately captured runtime evidence, never browser input.

    Pre-C attempt is the actual pre-dispatch snapshot, not a reset final attempt.
    Projections may be transient complete responses or the permission-filtered
    representation independently read from the durable source owner. This pure
    value does not authenticate that capture or reconstruct withheld prose. The
    final publication owner must recapture the same journal/projection seals.
    Creation without projections/output seals fails closed. Normal saved reads
    use a separately captured journal seal, not discarded unpermitted prose.
    """

    execution: AutomaticResearchPlan
    context: ProductExecutionContext
    before: ProductAttempt
    after: ProductAttempt
    target_receipts: tuple[CollectionReceipt, ...]
    discovery: RetainedCompetitiveProfile | None
    candidate_receipts: tuple[CollectionReceipt, ...] | None
    competitor_identities: tuple[RetainedNewsIdentity, ...]
    collection: tuple[NewsCollectionReceipt, ...]
    projections: tuple[SteamNewsSnapshot | RetainedNewsProjection, ...]
    model_completion: NewsModelCompletion | None


class SavedNewsOutcome(Closed):
    """C outcome linked to an unchanged owned original and automatic request."""

    schema_version: Literal["saved-news-outcome-v1"] = "saved-news-outcome-v1"
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    original: SavedProductOriginal
    binding: AutomaticNewsBinding
    collection: tuple[NewsCollectionReceipt, ...] = Field(max_length=6)
    completed_at: datetime
    outcome: Annotated[ReviewedSavedNews | AbsentSavedNews, Field(discriminator="kind")]
    _utc = field_validator("completed_at")(utc)

    @property
    def context(self) -> ProductExecutionContext:
        return ProductExecutionContext(
            self.owner_user_id, self.attempt_id, self.request_sha256
        )

    @property
    def sha256(self) -> Hash:
        return hashlib.sha256(self.to_bytes()).hexdigest()

    def to_bytes(self) -> bytes:
        payload = self.model_dump_json().encode("utf-8")
        if len(payload) > MAX_SAVED_NEWS_BYTES:
            raise ValueError("Saved news exceeds its bounded byte limit.")
        return payload

    @model_validator(mode="after")
    def exact_envelope(self) -> Self:
        self.context
        if (
            self.original != self.binding.original
            or self.completed_at < self.binding.created_at
        ):
            raise ValueError("Saved news original or completion time differs.")
        plan = self.binding.plan
        sources = plan.sources if plan else ()
        if len(self.collection) != len(sources) or any(
            row.source_sha256 != fingerprint(source.model_dump(mode="json"))
            or row.state not in {"settled", "released"}
            or row.outcome is None
            or not self.binding.created_at <= row.updated_at <= self.completed_at
            for source, row in zip(sources, self.collection, strict=True)
        ):
            raise ValueError("Saved news requires the complete known source inventory.")
        if plan is not None and (
            plan.context != self.context or self.completed_at >= plan.deadline_at
        ):
            raise ValueError("Saved news differs from the automatic request horizon.")
        if isinstance(self.outcome, ReviewedSavedNews):
            model, artifact = self.outcome.model, self.outcome.artifact
            if (
                plan is None
                or model.context != self.context
                or artifact.owner_user_id != str(self.owner_user_id)
                or artifact.product_request_id != str(self.attempt_id)
                or artifact.analysis_id != "news-" + model.operation_id.hex
                or artifact.synthetic != model.cost.synthetic
                or not model.created_at <= artifact.generated_at <= self.completed_at
                or self.completed_at >= model.deadline_at
                or any(row.updated_at > model.created_at for row in self.collection)
                or model.execution_sha256 != plan.sha256
                or model.cost != plan.cost
                or model.authorization_reference != plan.authorization_reference
                or model.records_sha256
                != fingerprint(
                    [
                        row.model_dump(mode="json")
                        for row in sorted(artifact.records, key=lambda row: row.sha256)
                    ]
                )
            ):
                raise ValueError("Reviewed news differs from its exact model binding.")
        else:
            proof = self.outcome.proof
            if (
                (proof.owner_user_id, proof.attempt_id, proof.request_sha256)
                != (self.owner_user_id, self.attempt_id, self.request_sha256)
                or proof.original != self.original
                or proof.execution_sha256 != self.binding.execution_sha256
                or proof.news_plan_sha256
                != (plan.sha256 if plan else self.binding.sha256)
                or proof.collection_sha256
                != fingerprint([row.model_dump(mode="json") for row in self.collection])
                or proof.verified_at != self.completed_at
            ):
                raise ValueError("News absence receipt differs from the saved outcome.")
        return self

    def validate_creation(
        self, canonical: bytes, evidence: NewsSaveEvidence
    ) -> NewsJournalSeal:
        """Recompute deterministic bindings; never infer missing runtime records.

        The returned seal is only a validated value. The storage owner must save
        it atomically with these exact bytes/journals before read acceptance.
        """
        # Reparse even typed values: model_copy/model_construct cannot skip guards.
        saved = self.model_validate_json(self.to_bytes())
        parent = evidence.execution
        before, after = evidence.before, evidence.after
        original = JointReportExport.model_validate_json(canonical)
        if (
            evidence.context != saved.context
            or hashlib.sha256(canonical).hexdigest() != saved.original.content_sha256
            or original.report.report_id != saved.original.report_id
            or before.original != saved.original
            or saved.collection != evidence.collection
            or after.owner_user_id != saved.owner_user_id
            or after.attempt_id != saved.attempt_id
            or after.request_sha256 != saved.request_sha256
            or after.original != saved.original
            or after.execution_budget != parent.budget
            or after.created_at != before.created_at
            or after.policy_version != before.policy_version
            or after.window != before.window
            or after.stages[:2] != before.stages[:2]
            or tuple((s.stage, s.reserved_units, s.cost_policy) for s in after.stages)
            != tuple((s.stage, s.reserved_units, s.cost_policy) for s in parent.stages)
        ):
            raise ValueError(
                "Saved news differs from independently captured ownership."
            )
        derived = bind_automatic_news(
            parent,
            evidence.context,
            parent.policy,
            before,
            canonical,
            evidence.target_receipts,
            evidence.discovery,
            now=saved.binding.created_at,
            candidate_receipts=evidence.candidate_receipts,
            competitor_identities=evidence.competitor_identities,
        )
        if derived != saved.binding:
            raise ValueError("Saved C binding does not match automatic derivation.")
        saved._validate_projections(evidence.projections)
        if isinstance(saved.outcome, AbsentSavedNews):
            plan = saved.binding.plan
            proof = (
                verify_news_absence(
                    parent, plan, before, saved.collection, now=saved.completed_at
                )
                if plan is not None
                else verify_unplanned_news_absence(
                    parent, saved.binding, before, now=saved.completed_at
                )
            )
            expected = before.accept_news_absence(proof)
            if (
                evidence.model_completion is not None
                or proof != saved.outcome.proof
                or after.news_absence != proof
                or after.stages[2:4] != expected.stages[2:4]
            ):
                raise ValueError("Absent news lacks exact unused-stage closure.")
        else:
            plan = saved.binding.plan
            assert plan is not None
            model = saved.outcome.model
            if (
                plan.model_binding(
                    model.operation_id,
                    saved.outcome.records,
                    now=model.created_at,
                )
                != model
            ):
                raise ValueError("Creation differs from the current exact model input.")
            saved._validate_model(evidence.after, evidence.model_completion)
        return saved._journal_seal(evidence.model_completion)

    def _validate_projections(
        self, projections: tuple[SteamNewsSnapshot | RetainedNewsProjection, ...]
    ) -> None:
        plan = self.binding.plan
        if len(projections) != sum(
            isinstance(row.outcome, NewsProjectionOutcome) for row in self.collection
        ):
            raise ValueError(
                "Saved news lacks the exact complete projection inventory."
            )
        remaining = iter(projections)
        records = (
            self.outcome.records if isinstance(self.outcome, ReviewedSavedNews) else ()
        )
        eligible: set[tuple[str, str]] = set()
        matched: set[str] = set()
        for source, receipt in zip(
            plan.sources if plan else (), self.collection, strict=True
        ):
            if not isinstance(receipt.outcome, NewsProjectionOutcome):
                continue
            captured = next(remaining)
            projection = (
                RetainedNewsProjection.capture(source, captured, now=receipt.updated_at)
                if isinstance(captured, SteamNewsSnapshot)
                else RetainedNewsProjection.model_validate_json(
                    captured.model_dump_json()
                )
            )
            if projection.snapshot_sha256 != receipt.outcome.snapshot_sha256:
                raise ValueError(
                    "Saved news lacks the exact complete projection inventory."
                )
            unclassified = NewsCollectionReceipt.model_validate(
                {**receipt.model_dump(), "outcome": None}
            )
            if (
                projection.classify(unclassified, source, now=receipt.updated_at)
                != receipt
            ):
                raise ValueError(
                    "Saved source outcome cannot be independently reproduced."
                )
            for item in projection.items:
                if source.permission.model_text and item.feed_name in source.feed_names:
                    eligible.add((source.request.subject_id, item.gid))
            for record in records:
                if record.request.subject_id != source.request.subject_id:
                    continue
                if (
                    record.request != projection.request
                    or record.item not in projection.items
                    or record.response_sha256 != projection.response_sha256
                    or record.response_bytes != projection.response_bytes
                    or record.retrieved_at != projection.retrieved_at
                ):
                    raise ValueError(
                        "Retained news differs from its collected projection."
                    )
                matched.add(record.sha256)
        if matched != {row.sha256 for row in records}:
            raise ValueError("Retained news lacks a successful collected projection.")
        retained = {
            (row.request.subject_id, row.item.gid)
            for row in records
            if row.use.model_text
        }
        if isinstance(self.outcome, ReviewedSavedNews) and retained != eligible:
            raise ValueError("Reviewed news omits or invents model-permitted evidence.")

    def _validate_model(
        self, after: ProductAttempt, completion: NewsModelCompletion | None
    ) -> None:
        outcome = self.outcome
        assert isinstance(outcome, ReviewedSavedNews)
        validate_news_model_completion(
            outcome.model, outcome.artifact, self.completed_at, after, completion
        )

    def _journal_seal(self, completion: NewsModelCompletion | None) -> NewsJournalSeal:
        return NewsJournalSeal(
            owner_user_id=self.owner_user_id,
            attempt_id=self.attempt_id,
            request_sha256=self.request_sha256,
            original=self.original,
            outcome_sha256=self.sha256,
            automatic_binding_sha256=self.binding.sha256,
            collection_sha256=fingerprint(
                [row.model_dump(mode="json") for row in self.collection]
            ),
            model_completion_sha256=(
                fingerprint(completion.model_dump(mode="json"))
                if completion is not None
                else None
            ),
            completed_at=self.completed_at,
        )

    def validate_read(
        self,
        canonical: bytes,
        *,
        context: ProductExecutionContext,
        seal: NewsJournalSeal,
        attempt: ProductAttempt,
        model_completion: NewsModelCompletion | None,
        now: datetime,
    ) -> Self:
        """Validate captured bytes against the owner-sealed journal, not a replay.

        The caller must independently fetch the seal and ledgers through owned
        storage. Constructing these public types cannot establish that custody.
        Execution expiry is historical; retained excerpts keep their own limits.
        Current account/read/revocation checks remain a mandatory caller duty.
        """
        utc(now)
        saved = self.model_validate_json(self.to_bytes())
        original = JointReportExport.model_validate_json(canonical)
        if (
            context != saved.context
            or seal != saved._journal_seal(model_completion)
            or original.report.report_id != saved.original.report_id
            or hashlib.sha256(canonical).hexdigest() != saved.original.content_sha256
            or attempt.original != saved.original
            or not isinstance(attempt.execution_budget, AutomaticProductBudget)
            or attempt.execution_budget.plan_sha256 != saved.binding.execution_sha256
            or (attempt.owner_user_id, attempt.attempt_id, attempt.request_sha256)
            != (saved.owner_user_id, saved.attempt_id, saved.request_sha256)
            or now < saved.completed_at
        ):
            raise ValueError(
                "Saved news does not match its independently captured seal."
            )
        if isinstance(saved.outcome, ReviewedSavedNews):
            saved._validate_model(attempt, model_completion)
            for record in saved.outcome.artifact.records:
                record.require_retained(str(saved.owner_user_id), now)
        elif (
            model_completion is not None
            or attempt.news_absence != saved.outcome.proof
            or tuple((row.stage, row.state) for row in attempt.stages[2:4])
            != (("news_research", "no_evidence"), ("news_review", "no_evidence"))
        ):
            raise ValueError("Saved news absence differs from its captured ledger.")
        return saved


class NewsJournalSeal(Closed):
    """Exact creation proof to seal in the same protected storage transaction.

    The type itself is not durable evidence. A future restricted owner must write
    and independently recapture this record with outcome, collection and model
    ledgers. It retains hashes only, never unpermitted source prose/raw responses.
    """

    version: Literal["news-journal-seal-v1"] = "news-journal-seal-v1"
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    original: SavedProductOriginal
    outcome_sha256: Hash
    automatic_binding_sha256: Hash
    collection_sha256: Hash
    model_completion_sha256: Hash | None
    completed_at: datetime
    _utc = field_validator("completed_at")(utc)
