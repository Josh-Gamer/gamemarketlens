"""Derive a deterministic executive snapshot from validated analysis outputs."""

from game_market_intel.models import (
    ExecutiveSnapshot,
    ExecutiveSnapshotItem,
    OpportunityRiskItem,
    RecommendationCandidate,
)

EXECUTIVE_SNAPSHOT_ANALYZER_VERSION = "deterministic-executive-snapshot-v1"

_NO_SNAPSHOT_NOTE = (
    "No executive snapshot items were generated because no supported "
    "opportunities, risks, or recommendation candidates were available from "
    "the bounded input set."
)


def _first_finding(
    findings: tuple[OpportunityRiskItem, ...],
    kind: str,
) -> OpportunityRiskItem | None:
    return next((finding for finding in findings if finding.kind == kind), None)


def _candidate_signal(
    candidates: tuple[RecommendationCandidate, ...],
) -> RecommendationCandidate | None:
    research_followup = next(
        (
            candidate
            for candidate in candidates
            if candidate.recommendation_type == "research_followup_candidate"
        ),
        None,
    )
    if research_followup is not None:
        return research_followup
    return candidates[0] if candidates else None


def _coverage_note(items: tuple[ExecutiveSnapshotItem, ...]) -> str:
    if not items:
        return _NO_SNAPSHOT_NOTE

    suffix = "" if len(items) == 1 else "s"
    return (
        f"{len(items)} snapshot item{suffix} cite resolved normalized evidence "
        "IDs from the bounded input set."
    )


def build_executive_snapshot(
    opportunities_and_risks: tuple[OpportunityRiskItem, ...],
    recommendation_candidates: tuple[RecommendationCandidate, ...],
) -> ExecutiveSnapshot:
    """Build a bounded snapshot without provider calls or project-context evidence."""

    items: list[ExecutiveSnapshotItem] = []

    opportunity = _first_finding(opportunities_and_risks, "opportunity")
    if opportunity is not None:
        items.append(
            ExecutiveSnapshotItem(
                label=opportunity.title,
                item_type="opportunity_signal",
                summary=(
                    "Supported opportunity signal derived from supplied evidence "
                    f"in the bounded input set: {opportunity.analysis}"
                ),
                evidence_ids=opportunity.evidence_ids,
            )
        )

    risk = _first_finding(opportunities_and_risks, "risk")
    if risk is not None:
        items.append(
            ExecutiveSnapshotItem(
                label=risk.title,
                item_type="risk_signal",
                summary=(
                    "Supported risk signal derived from supplied evidence in the "
                    f"bounded input set: {risk.analysis}"
                ),
                evidence_ids=risk.evidence_ids,
            )
        )

    candidate = _candidate_signal(recommendation_candidates)
    if candidate is not None:
        items.append(
            ExecutiveSnapshotItem(
                label=candidate.title,
                item_type="recommendation_candidate_signal",
                summary=(
                    "Candidate follow-up signal for further validation, derived "
                    f"from supplied evidence: {candidate.rationale}"
                ),
                evidence_ids=candidate.supporting_evidence_ids,
            )
        )

    snapshot_items = tuple(items)
    return ExecutiveSnapshot(
        items=snapshot_items, coverage_note=_coverage_note(snapshot_items)
    )
