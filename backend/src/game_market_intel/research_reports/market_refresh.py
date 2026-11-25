"""Derive the selected price view from two permissioned observations of one game."""

import json
from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from game_market_intel.research_reports.competition_bundle import (
    SubjectHistory,
    history_evidence,
)
from game_market_intel.research_reports.market_price_changes import (
    price_history_source,
    target_history,
)
from game_market_intel.research_reports.market_price_chart import (
    chart_changes,
    target_price_figure,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.strategy_history_figures import history_figure
from game_market_intel.research_reports.strategy_versions import (
    SavedResearch,
    original_bundle,
)
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
    HistoryUse,
)
from game_market_intel.sources.itad_projection import Closed

type PriceRefreshScope = Literal["analysis", "chart"]
type PriceRefreshState = Literal[
    "offered",
    "waiting",
    "sent_unconfirmed",
    "received",
    "saved",
    "expired",
    "cancelled",
    "retired",
]


class PriceRefreshSelection(Closed):
    operation: UUID
    state: PriceRefreshState
    scope: PriceRefreshScope
    original: Hash
    snapshot: Hash | None
    version: Hash | None


class PriceVersionReference(Closed):
    operation: UUID
    observed_at: AwareDatetime


class PriceRefreshLibrary(Closed):
    refresh: PriceRefreshSelection | None
    availability: Literal[
        "eligible", "limited", "disabled", "unavailable", "offer_expired"
    ]
    offer: UUID | None
    retry_at: AwareDatetime | None
    versions: Annotated[tuple[PriceVersionReference, ...], Field(max_length=9)]

    @model_validator(mode="after")
    def validate_listing(self) -> Self:
        if (
            (self.offer is not None) != (self.availability == "eligible")
            or (self.retry_at is not None and self.availability != "limited")
            or len({v.operation for v in self.versions}) != len(self.versions)
        ):
            raise ValueError("Price update availability is inconsistent.")
        return self


class PriceRefreshRecord(Closed):
    """Private normalized inputs and receipts for one price update."""

    state: PriceRefreshState
    scope: PriceRefreshScope
    subject: str
    run_id: UUID
    analysis_hash: Hash
    request: HistoryRequest
    use: HistoryUse
    valid_until: datetime
    source_turn: UUID | None
    base_hash: Hash
    old_history: Hash
    snapshot_hash: Hash | None
    result_hash: Hash | None
    snapshot: HistorySnapshot | None


def derive_price_view(
    saved: SavedResearch, record: PriceRefreshRecord, now: datetime
) -> tuple[str, dict[str, object]]:
    old, new = target_history(saved), record.snapshot
    if old is None or new is None:
        raise ValueError("Price observation unavailable.")
    subject = original_bundle(saved).scope.subjects[0].subject_id
    before, after = price_history_source(old, now), price_history_source(new, now)
    if (
        before is None
        or after is None
        or subject != record.subject
        or old.sha256 != record.old_history
        or new.sha256 != record.snapshot_hash
        or new.request != record.request
        or new.use != record.use
        or old.request.binding != new.request.binding
        or old.use.synthetic != new.use.synthetic
        or new.retrieved_at <= old.retrieved_at
        or (before.country, before.platform, before.currency, before.shop)
        != (after.country, after.platform, after.currency, after.shop)
    ):
        raise ValueError("Price observation binding differs.")
    update = SubjectHistory(subject_id=subject, snapshot=new)
    result = {
        "before_source": before.model_dump(mode="json"),
        "after_source": after.model_dump(mode="json"),
        "original": record.base_hash,
        "analysis": record.analysis_hash,
        "run_id": str(record.run_id),
    }
    if record.scope == "analysis":
        prior = history_evidence(SubjectHistory(subject_id=subject, snapshot=old))
        current = history_evidence(update)
        return fingerprint(current.model_dump(mode="json")), {
            **result,
            "baseline": json.loads(prior.statement),
            "updated": json.loads(current.statement),
        }
    chart = target_price_figure(saved)
    if (
        chart is None
        or chart.snapshot_sha256 != old.sha256
        or chart.subject_id != subject
        or chart.evidence_id != update.evidence_id
    ):
        raise ValueError("Saved target chart unavailable.")
    updated = history_figure(
        new, subject_id=subject, evidence_id=update.evidence_id, now=now
    )
    if updated is None:
        raise ValueError("Updated target chart unavailable.")
    return updated.specification_sha256, {
        **result,
        "baseline": chart.model_dump(mode="json"),
        "updated": updated.model_dump(mode="json"),
        "changes": chart_changes(chart, updated).model_dump(mode="json"),
    }
