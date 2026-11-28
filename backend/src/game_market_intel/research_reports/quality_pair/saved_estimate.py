"""A new, one-study model use of two immutable, previously reviewed estimates."""

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.strategy_contract import (
    StrategyEvidence,
    fingerprint,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle

from . import saved_manifest as manifest

FINDING = "f-provider-estimates"
REFERENCES = frozenset(
    ("e-gamalytic-35ef86dfa627dd2f2f1207c9", "e-gamalytic-643c5ce18abacfab8b25ecf1")
)


@dataclass(frozen=True)
class EstimateReviewGrant:
    """Supplied only after an authenticated lookup of the operator-opened batch."""

    owner: UUID
    report_id: str
    deadline: datetime

    def evidence(
        self, bundle: NewsStrategyBundle, now: datetime
    ) -> dict[str, StrategyEvidence]:
        original = bundle.news_view.binding.original
        if (
            now >= self.deadline
            or self.owner != bundle.news.context.owner_user_id
            or sha256(self.report_id.encode()).hexdigest() != manifest.REPORT_HASH
            or original.report_id != self.report_id
            or original.content_sha256 != manifest.ORIGINAL
            or bundle.commercial is None
        ):
            raise ValueError("Saved estimate review grant is unavailable.")
        snapshots = {
            fingerprint(r.snapshot.model_dump(mode="json"))
            for phase in bundle.commercial.phases
            for r in phase.records
            if r.snapshot is not None
            and r.binding.permission.model_metrics
            and (
                r.binding.permission.retention_until is None
                or now < r.binding.permission.retention_until
            )
        }
        # The immutable artifact has already validated the historical input and its
        # two role receipts. The fresh grant admits only these particular facts.
        scoped = {
            r.evidence_id: r
            for r in bundle.evidence
            if r.evidence_id in REFERENCES
            and r.original_sha256 in snapshots
            and r.subject_id == "subject-0"
            and r.model_allowed
            and r.nature == "supplier_estimate"
            and r.reading_extent == "retained_fact"
        }
        if scoped.keys() != REFERENCES:
            raise ValueError("Saved supplier estimates do not match the renewed scope.")
        return scoped
