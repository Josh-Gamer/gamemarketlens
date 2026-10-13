"""Shared review closure; input schema versions retain their own source rules."""

from __future__ import annotations

from datetime import datetime

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.strategy_contract import (
    StrategyBundle,
    StrategyReviewContent,
    StrategyRoleReceipt,
    StrategySynthesisContent,
    fingerprint,
)


def validate_review(
    *,
    bundle: StrategyBundle | CompetitionBundle,
    generated_at: datetime,
    synthesis: StrategySynthesisContent,
    review: StrategyReviewContent,
    roles: tuple[StrategyRoleReceipt, StrategyRoleReceipt],
) -> None:
    evidence = {e.evidence_id: e for e in bundle.evidence}
    subjects = {s.subject_id for s in bundle.scope.subjects}
    findings = {f.finding_id: f for f in synthesis.findings}
    decisions = {d.finding_id: d for d in review.decisions}
    if (
        len(findings) != len(synthesis.findings)
        or len(decisions) != len(review.decisions)
        or decisions.keys() != findings.keys()
        or not set(synthesis.executive_finding_ids) <= findings.keys()
        or generated_at < bundle.scope.as_of
    ):
        raise ValueError("Incomplete strategic review or analysis identity.")
    for finding in findings.values():
        refs = (*finding.supports, *finding.counterevidence)
        if (
            not set(finding.subject_ids) <= subjects
            or not set(refs) <= evidence.keys()
            or any(not evidence[key].model_allowed for key in refs)
            or not {evidence[key].subject_id for key in refs}
            <= set(finding.subject_ids)
            or set(decisions[finding.finding_id].checked_evidence_ids) != set(refs)
        ):
            raise ValueError("Finding support, subject or permission graph mismatch.")
    if tuple(r.role for r in roles) != ("strategy_synthesizer", "evidence_reviewer"):
        raise ValueError("Two independently dispatched roles are required.")
    expected_outputs = (
        fingerprint(synthesis.model_dump(mode="json")),
        fingerprint(review.model_dump(mode="json")),
    )
    if tuple(r.output_sha256 for r in roles) != expected_outputs:
        raise ValueError("Role output fingerprints differ.")
    eligible = tuple(e.evidence_id for e in bundle.evidence if e.model_allowed)
    if any(r.evidence_ids != eligible for r in roles):
        raise ValueError("Role evidence manifests differ.")
    visible = bundle.model_input()
    if tuple(r.input_sha256 for r in roles) != (
        fingerprint(visible),
        fingerprint({**visible, "draft": synthesis.model_dump(mode="json")}),
    ):
        raise ValueError("Role input fingerprints differ.")
