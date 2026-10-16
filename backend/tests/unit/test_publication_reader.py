"""Reader semantics, exact evidence and closed citation mappings."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.model import Publication, from_joint
from game_market_intel.publication.reader import reader_text, rounded
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.publication_fixtures import NOW, canonical


@pytest.fixture(scope="module")
def original() -> bytes:
    return canonical("reader-boundaries")


def test_typed_critic_scale_precision_and_all_retained_entries(original: bytes) -> None:
    saved = JointReportExport.model_validate_json(original, strict=True)
    assert saved.critic_evidence is not None
    value = from_joint(original, exported_at=NOW)
    chapter = next(
        s for s in value.sections if s.key == "professional_critic_evaluation"
    )
    body = "\n".join(block.text for block in chapter.blocks)
    assert "92.86 / 100" in body and "90.88 / 100" in body and "96.67%" in body
    assert "Original numeric verdict: 4 / 5" in body
    assert "4 / 20" not in body
    assert "denominators are unknown" in body
    assert "not sentiment" in body and "no full article was read" in body
    for row in saved.critic_evidence.projection.reviews:
        assert row.snippet is not None and body.count(row.snippet) == 1
        block = next(b for b in chapter.blocks if b.url == row.external_url)
        assert "observation" in block.label and block.references
    exact = "\n".join(f.text for f in value.facts)
    assert "92.86086956521739" in exact and "90.88088235294117" in exact
    assert "96.66666666666667" in exact
    assert "Supplier score_base: 20 (conversion factor" in exact
    assert "short format: x / 5" in exact
    assert "Original language: en" in exact


def test_offers_have_complete_terms_exact_appendix_and_references(
    original: bytes,
) -> None:
    saved = JointReportExport.model_validate_json(original, strict=True)
    assert saved.pricing is not None
    value = from_joint(original, exported_at=NOW)
    chapter = next(s for s in value.sections if s.key == "pricing_and_promotions")
    facts = {f.locator: f for f in saved.report.structured_facts if f.kind == "offer"}
    for i, row in enumerate(saved.pricing.offers):
        fact = facts[f"/offers/{i}"]
        block = next(b for b in chapter.blocks if b.url == row.url)
        assert fact.fact_id in block.references and fact.source_id in block.references
        assert "USD 89.12" in block.text and "USD 100.00" in block.text
        assert "Country: US" in block.text and "voucher: None" in block.text
        assert "supplier discount: 13%" in block.text
        assert reader_timestamp(row.timestamp) in block.text
        assert "Expiry: Unknown" in block.text and "Windows" in block.text
        exact = next(f.text for f in value.facts if f.key == fact.fact_id)
        assert "89.123456789012 USD" in exact
        assert "amountInt / regular amountInt: 7 / 3" in exact
        assert "supplier scale unspecified" in exact
        assert row.url in exact


def test_opinion_and_selection_keep_original_ownership_once() -> None:
    path = Path(__file__).parents[3] / "frontend/src/test/joint-root.json"
    raw = path.read_bytes()
    saved = JointReportExport.model_validate_json(raw, strict=True)
    value = from_joint(raw, exported_at=NOW)
    opinion = next(
        c
        for c in saved.report.report_claims
        if c.classification == "analysis_inference"
    )
    chapter = next(
        s for s in value.sections if s.key == "professional_critic_evaluation"
    )
    body = "\n".join(b.text for b in chapter.blocks)
    assert body.count(opinion.statement) == 1
    block = next(b for b in chapter.blocks if b.text == opinion.statement)
    assert block.label == "analysis inference"
    assert block.references == (opinion.claim_id, *opinion.fact_ids)
    assert sum("Selected higher-score" in b.label for b in chapter.blocks) == 2
    assert sum("Selected lower-score" in b.label for b in chapter.blocks) == 2
    assert value.canonical_sha256 == hashlib.sha256(raw).hexdigest()
    assert path.read_bytes() == raw


def test_no_raw_structured_json_in_reading_chapters(original: bytes) -> None:
    saved = JointReportExport.model_validate_json(original, strict=True)
    value = from_joint(original, exported_at=NOW)
    body = "\n".join(b.text for s in value.sections for b in s.blocks)
    for fact in saved.report.structured_facts:
        if fact.kind in {"critic_entry", "offer"}:
            assert fact.statement not in body
    assert len(value.facts) == len(saved.report.structured_facts)
    assert len(value.claims) == len(saved.report.report_claims)
    for claim, retained in zip(value.claims, saved.report.report_claims, strict=True):
        assert claim.key == retained.claim_id
        assert claim.section == retained.section_id
        assert claim.classification == retained.classification
        assert claim.facts == retained.fact_ids


def test_missing_owner_is_limited_and_natural_braces_stay_text(
    original: bytes,
) -> None:
    saved = JointReportExport.model_validate_json(original, strict=True)
    critic = next(f for f in saved.report.structured_facts if f.kind == "critic_entry")
    unavailable = critic.model_copy(update={"locator": "/reviews/999"})
    assert "Reader presentation is limited" in reader_text(saved, unavailable)
    assert unavailable.fact_id in reader_text(saved, unavailable)
    ordinary = next(f for f in saved.report.structured_facts if f.kind == "store_text")
    prose = 'Natural prose includes {"a": 1}; it is not a typed critic record.'
    assert reader_text(saved, ordinary.model_copy(update={"statement": prose})) == prose
    assert rounded(None) == "Unknown"
    assert rounded(Decimal("0")) == "0.0"
    assert rounded(Decimal("1.005"), 2) == "1.01"


def test_strict_originals_reject_tampering_before_projection(original: bytes) -> None:
    document = json.loads(original)
    document["critic_evidence"]["projection"]["reviews"][0][
        "original_numeric_score"
    ] = "4.5"
    with pytest.raises(ValidationError):
        from_joint(json.dumps(document).encode(), exported_at=NOW)


@pytest.mark.parametrize("target", ["claim", "fact", "block"])
def test_projection_rejects_incomplete_reference_graph(
    original: bytes, target: str
) -> None:
    value = from_joint(original, exported_at=NOW)
    document = json.loads(value.model_dump_json())
    if target == "claim":
        document["claims"][0]["facts"] = ["missing-fact"]
    elif target == "fact":
        document["facts"][0]["source"] = "missing-source"
    else:
        document["sections"][0]["blocks"][0]["references"] = ["missing-claim"]
    with pytest.raises(ValidationError):
        Publication.model_validate_json(json.dumps(document), strict=True)
