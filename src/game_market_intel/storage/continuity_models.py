"""Strict private records for snapshot-scoped decision continuity."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from game_market_intel.storage.models import SafeAnalysisTrace, StorageId

CURRENT_SNAPSHOT_VERSION: Literal[1] = 1
CURRENT_DECISION_VERSION: Literal[1] = 1
DECISION_CONTEXT_PROJECTION_KIND: Literal["decision_context_v1"] = "decision_context_v1"
DecisionDisposition = Literal[
    "not_assessed",
    "advance",
    "hold",
    "no_current_follow_up",
]
DecisionItemKey = Annotated[
    str,
    Field(pattern=r"^(opportunity|risk|recommendation):(0|[1-9][0-9]*)$"),
]
CompetitorEvidenceId = Annotated[str, Field(pattern=r"^cmp-[0-9a-f]{12}$")]
FeedbackEvidenceId = Annotated[str, Field(pattern=r"^fb-[0-9a-f]{12}$")]

_SNAPSHOT_NAMESPACE = uuid.uuid5(
    uuid.NAMESPACE_URL,
    "https://github.com/Josh-Gamer/game-market-intelligence-agent/decision-context-snapshot",
)
_DECISION_NAMESPACE = uuid.uuid5(
    uuid.NAMESPACE_URL,
    "https://github.com/Josh-Gamer/game-market-intelligence-agent/decision-context-record",
)
_FAMILY_ORDER = {"opportunity": 0, "risk": 1, "recommendation": 2}


class PrivateStorageModel(BaseModel):
    """Strict immutable base for private sidecar records."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        str_strip_whitespace=False,
    )


def _require_timezone(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must include timezone information")
    return value


def utf16_code_unit_length(value: str) -> int:
    """Return JavaScript ``string.length`` parity for valid Unicode text."""

    return len(value.encode("utf-16-le")) // 2


def snapshot_id_for_run(run_id: str) -> str:
    """Derive the private snapshot ID from one storage-safe run ID."""

    derived = uuid.uuid5(_SNAPSHOT_NAMESPACE, run_id)
    return f"snapshot-{derived.hex}"


def decision_id_for_snapshot(snapshot_id: str) -> str:
    """Derive the private decision ID from one storage-safe snapshot ID."""

    derived = uuid.uuid5(_DECISION_NAMESPACE, snapshot_id)
    return f"decision-{derived.hex}"


def _item_key_parts(item_key: str) -> tuple[str, int]:
    family, raw_index = item_key.split(":", maxsplit=1)
    return family, int(raw_index)


class DecisionScopeSummary(PrivateStorageModel):
    project_name: str = Field(min_length=1)
    target_market: str = Field(min_length=1)
    platforms: tuple[str, ...] = Field(min_length=1)
    genre: str = Field(min_length=1)
    audience: str = Field(min_length=1)
    business_question: str = Field(min_length=1)
    competitor_count: int = Field(ge=1)
    feedback_count: int = Field(ge=1)
    game_source_label: str = Field(min_length=1)


class SnapshotFinding(PrivateStorageModel):
    item_key: DecisionItemKey
    family: Literal["opportunity", "risk"]
    original_index: int = Field(ge=0)
    title: str = Field(min_length=1)
    analysis: str = Field(min_length=1)
    evidence_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_identity(self) -> Self:
        family, index = _item_key_parts(self.item_key)
        if family != self.family or index != self.original_index:
            raise ValueError("finding item identity does not match family and index")
        return self


class SnapshotRecommendation(PrivateStorageModel):
    item_key: DecisionItemKey
    family: Literal["recommendation"] = "recommendation"
    original_index: int = Field(ge=0)
    title: str = Field(min_length=1)
    recommendation_type: Literal[
        "positioning_candidate",
        "product_focus_candidate",
        "risk_mitigation_candidate",
        "research_followup_candidate",
    ]
    rationale: str = Field(min_length=1)
    caveat: str = Field(min_length=1)
    supporting_evidence_ids: tuple[str, ...] = Field(min_length=1)
    derived_from: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_identity(self) -> Self:
        family, index = _item_key_parts(self.item_key)
        if family != self.family or index != self.original_index:
            raise ValueError("recommendation identity does not match family and index")
        return self


class SnapshotCompetitorEvidence(PrivateStorageModel):
    evidence_id: CompetitorEvidenceId
    name: str = Field(min_length=1)
    genre: str = Field(min_length=1)
    platforms: tuple[str, ...] = Field(min_length=1)
    positioning: str = Field(min_length=1)
    differentiators: tuple[str, ...] = Field(min_length=1)
    source_label: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    source_type: str | None = Field(default=None, min_length=1)


class SnapshotFeedbackEvidence(PrivateStorageModel):
    evidence_id: FeedbackEvidenceId
    text: str = Field(min_length=1)
    source_label: str = Field(min_length=1)
    source_url: str | None = Field(default=None, min_length=1)
    source_type: str | None = Field(default=None, min_length=1)


class ResultSnapshot(PrivateStorageModel):
    snapshot_version: Literal[1] = CURRENT_SNAPSHOT_VERSION
    snapshot_id: StorageId
    project_id: StorageId
    run_id: StorageId
    projection_kind: Literal["decision_context_v1"] = DECISION_CONTEXT_PROJECTION_KIND
    captured_at: datetime
    analysis_generated_at: datetime
    source_public_json_schema_version: Literal["3c.3"]
    safe_analysis_trace: SafeAnalysisTrace
    scope_summary: DecisionScopeSummary
    opportunities: tuple[SnapshotFinding, ...] = ()
    risks: tuple[SnapshotFinding, ...] = ()
    recommendations: tuple[SnapshotRecommendation, ...] = ()
    competitor_evidence: tuple[SnapshotCompetitorEvidence, ...] = ()
    feedback_evidence: tuple[SnapshotFeedbackEvidence, ...] = ()

    @field_validator("captured_at", "analysis_generated_at")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return _require_timezone(value)

    @model_validator(mode="after")
    def _validate_projection(self) -> Self:
        if self.safe_analysis_trace.generated_at != self.analysis_generated_at:
            raise ValueError("analysis trace timestamp must match analysis timestamp")
        item_keys = [item.item_key for item in self.opportunities]
        item_keys.extend(item.item_key for item in self.risks)
        item_keys.extend(item.item_key for item in self.recommendations)
        if not item_keys:
            raise ValueError("snapshot must contain at least one shortlisted item")
        if len(set(item_keys)) != len(item_keys):
            raise ValueError("snapshot item keys must be unique")
        for family, family_items in (
            ("opportunity", self.opportunities),
            ("risk", self.risks),
            ("recommendation", self.recommendations),
        ):
            indices = [item.original_index for item in family_items]
            if indices != sorted(indices) or len(set(indices)) != len(indices):
                raise ValueError(f"{family} items must retain canonical source order")
        competitor_ids = [item.evidence_id for item in self.competitor_evidence]
        feedback_ids = [item.evidence_id for item in self.feedback_evidence]
        all_evidence_ids = competitor_ids + feedback_ids
        if len(set(all_evidence_ids)) != len(all_evidence_ids):
            raise ValueError("snapshot evidence IDs must be unique")
        referenced_ids = {
            evidence_id
            for item in (*self.opportunities, *self.risks)
            for evidence_id in item.evidence_ids
        } | {
            evidence_id
            for item in self.recommendations
            for evidence_id in item.supporting_evidence_ids
        }
        if referenced_ids != set(all_evidence_ids):
            raise ValueError(
                "snapshot evidence projection must exactly match shortlisted references"
            )
        return self

    @property
    def item_keys(self) -> tuple[str, ...]:
        return (
            *(item.item_key for item in self.opportunities),
            *(item.item_key for item in self.risks),
            *(item.item_key for item in self.recommendations),
        )


class DecisionItem(PrivateStorageModel):
    item_key: DecisionItemKey
    disposition: DecisionDisposition
    note: str = ""

    @field_validator("note")
    @classmethod
    def _validate_note(cls, value: str) -> str:
        if any(0xD800 <= ord(character) <= 0xDFFF for character in value):
            raise ValueError("analyst note contains an invalid Unicode surrogate")
        if utf16_code_unit_length(value) > 500:
            raise ValueError("analyst note exceeds 500 UTF-16 code units")
        return value


class DecisionRecord(PrivateStorageModel):
    decision_version: Literal[1] = CURRENT_DECISION_VERSION
    decision_id: StorageId
    snapshot_id: StorageId
    revision: Literal[1] = 1
    items: tuple[DecisionItem, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_items(self) -> Self:
        keys = [item.item_key for item in self.items]
        if len(set(keys)) != len(keys):
            raise ValueError("decision item keys must be unique")
        expected = sorted(
            keys,
            key=lambda key: (
                _FAMILY_ORDER[_item_key_parts(key)[0]],
                _item_key_parts(key)[1],
            ),
        )
        if keys != expected:
            raise ValueError("decision items must use canonical family and index order")
        return self


def validate_snapshot_decision_relationship(
    snapshot: ResultSnapshot,
    decision: DecisionRecord,
) -> None:
    """Fail closed unless a private snapshot and decision form one exact pair."""

    if decision.snapshot_id != snapshot.snapshot_id:
        raise ValueError("decision record belongs to a different snapshot")
    if decision.decision_id != decision_id_for_snapshot(snapshot.snapshot_id):
        raise ValueError("decision record identity does not match its snapshot")
    if snapshot.snapshot_id != snapshot_id_for_run(snapshot.run_id):
        raise ValueError("snapshot identity does not match its run")
    decision_keys = tuple(item.item_key for item in decision.items)
    if decision_keys != snapshot.item_keys:
        raise ValueError("decision items must exactly match snapshot items")
