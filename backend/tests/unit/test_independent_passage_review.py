"""Reader attribution and decision coverage for independent passage reviews."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import passage_vote
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.edition_review import review_packet
from game_market_intel.research_reports.quality_pair.followup_review import (
    partition_checked_votes,
)
from game_market_intel.research_reports.quality_pair.saved_game_credit import (
    credit,
    review_credits,
)


@pytest.mark.parametrize(
    ("source_wording", "language", "display"),
    [
        ("My friend got disconnected.", "schinese", "One player reports a disconnect."),
        ("朋友掉线了。", "schinese", "朋友掉線了。"),
        ("朋友掉线了。", None, "One player reports a disconnect."),
    ],
)
def test_uncertain_original_or_reader_language_preserves_individual_attribution(
    source_wording: str, language: str | None, display: str
) -> None:
    unit = dict(
        unit_id="claim-feedback",
        classification="quotation",
        support=["fact-a"],
        contrary=[],
    )
    evidence = {
        "fact-a": dict(
            stream="steam_reviews", statement=source_wording, language=language
        )
    }
    reading = dict(original="朋友掉线了。", reading=display)
    label = credit(
        unit, evidence, "en", reading, use_source_statement=True, paraphrased=True
    )
    assert label == "Paraphrase of one Steam player's comment"


@pytest.mark.parametrize("compact", [False, True])
def test_single_verdict_still_requires_all_acceptance_evidence(compact: bool) -> None:
    unit = dict(unit_id="item", support=["for"], contrary=["against"])
    query = edition(subject="Game", units=[unit], evidence={"for": {}, "against": {}})
    options: dict[str, list[str]] = {"item": []}
    old, bound = review_packet(query, options, "Review.")
    packet, current = review_packet(
        query, options, "Review.", independent_passages=True, compact=compact
    )
    assert bound == current
    assert old.fingerprint != packet.fingerprint
    assert packet.wire["max_output_tokens"] == (16384 if compact else 8192)
    row = dict(
        verdict="accept_supported", x="Both roles checked.", e=["for", "against"]
    )
    response = dict(edition_sha256=bound["edition_sha256"], decisions={"item": row})

    def partition() -> tuple[Row, dict[str, str]]:
        value = packet.validate(response).model_dump(mode="json", by_alias=True)
        return partition_checked_votes(old.validate(passage_vote.expand(value)), bound)

    votes, errors = partition()
    assert not errors and votes["item"]["action"] == "accept"
    for invalid in (
        "omit_supported",
        "revise_supported",
        "accept_unsupported",
        "duplicate",
    ):
        row["verdict"] = invalid
        with pytest.raises(ValidationError):
            partition()
    row.update(verdict="revise_missing_qualification", e=["for"])
    votes, errors = partition()
    assert not errors and votes["item"]["reason"] == "missing_qualification"
    row.update(verdict="accept_supported", e=["for"])
    assert "item" in partition()[1]
    row["e"] = ["another-item"]
    with pytest.raises(ValidationError):
        partition()


def test_source_names_follow_the_cited_review_and_all_finding_refs() -> None:
    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    assert original.critic_evidence
    facts = {f.fact_id: f for f in original.report.structured_facts}
    media = [
        c
        for c in original.report.report_claims
        if c.classification == "observation"
        and len(c.fact_ids) == 1
        and facts[c.fact_ids[0]].kind == "critic_entry"
    ]
    assert len(media) >= 2
    units: Row = {}
    evidence: Row = {}
    for c in media:
        fact = facts[c.fact_ids[0]]
        units[c.claim_id] = dict(
            classification=c.classification, support=list(c.fact_ids), contrary=[]
        )
        evidence[fact.fact_id] = fact.model_dump(mode="json")
    steam = [
        f for f in facts.values() if f.stream == "steam_reviews" and f.model_eligible
    ]
    a, b = steam[:2]
    refs = [f"e-0-{f.fact_id}" for f in (a, b)]
    units["f-feedback"] = dict(support=refs[:1], contrary=refs[1:])
    for ref, f in zip(refs, (a, b), strict=True):
        evidence[ref] = dict(
            original_fact_id=f.fact_id,
            source_id=f"s-0-{f.source_id}",
            locator=f.locator,
            subject_id="subject-0",
            model_allowed=True,
        )
    labels = review_credits(original, units, evidence)
    for c in media:
        f = facts[c.fact_ids[0]]
        index = int(f.locator.removeprefix("/reviews/"))
        name = original.critic_evidence.projection.reviews[index].outlet_name
        assert all(name in text and "OpenCritic" in text for text in labels[c.claim_id])
    assert all("Steam" in text for text in labels["f-feedback"])
    evidence[media[0].fact_ids[0]]["locator"] = "/reviews/invalid"
    evidence[refs[1]]["subject_id"] = "subject-1"
    labels = review_credits(original, units, evidence)
    assert media[0].claim_id not in labels
    assert "f-feedback" not in labels
