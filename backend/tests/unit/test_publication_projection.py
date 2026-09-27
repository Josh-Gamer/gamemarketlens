"""Regressions for retained source records outside the claim/fact selection."""

import hashlib

from game_market_intel.publication.model import from_joint
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.publication_fixtures import NOW, canonical


def test_critic_without_eligible_excerpt_keeps_outlet_and_original_link() -> None:
    raw = canonical("critic-without-excerpt")
    original = JointReportExport.model_validate_json(raw, strict=True)
    assert original.critic_evidence is not None
    count = len(original.critic_evidence.projection.reviews)
    facts = [f for f in original.report.structured_facts if f.kind == "critic_entry"]
    assert len(facts) == count - 1
    value = from_joint(raw, exported_at=NOW)
    section = next(
        s for s in value.sections if s.key == "professional_critic_evaluation"
    )
    entry = next(
        b for b in section.blocks if "No eligible excerpt retained as a fact." in b.text
    )
    assert entry.url and entry.references[0] in {s.key for s in value.sources}
    assert "not selected" in entry.label
    assert value.canonical_sha256 == hashlib.sha256(raw).hexdigest()
