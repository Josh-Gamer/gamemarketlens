"""Check source-limited comparisons and a corrected historical quotation fixture."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.quality_pair import (
    blind_manifest,
    editions,
    passage_vote,
    prepublication_manifest,
    reading_preflight,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.edition_review import (
    decision_input,
    review_packet,
)
from game_market_intel.research_reports.report_language import ReportLanguage


def test_display_padding_never_repairs_an_anchor_or_changes_an_old_replay() -> None:
    key = "dated-quote"
    original = "Listed at USD 4.79, previously USD 7.99 on 2026-12-04."
    source = editions.source("claim-123456789abc", original, ["price"])
    tokens = editions.tokenized(source)
    changed = tokens["original"].replace("Listed at", "The recorded price was")
    assert changed != tokens["original"] and tokens["protected_anchors"]
    request = {
        "language": "en",
        "edition_sha256": "a" * 64,
        "units": [{"unit_id": key}],
    }
    parent = {
        "units": [
            dict(unit_id=key, original=original, reading=original, fact_ids=["price"])
        ]
    }

    def correct(value: str, *, trim: bool) -> Row | None:
        patch = editions.ReadingPatch.model_validate(
            dict(
                edition_sha256=request["edition_sha256"],
                changes=[dict(unit_id=key, fields=[dict(field="text", text=value)])],
            )
        )
        return editions.get_corrections(
            request, parent, {(key, "text"): source}, patch, trim_layout=trim
        )

    clean = correct(changed, trim=False)
    assert clean is not None and clean["units"][0]["fact_ids"] == ["price"]
    assert clean["units"][0]["reading"] == original.replace(
        "Listed at", "The recorded price was"
    )
    for pad in (" ", "\n", "\u00a0", "\u2009", "\u3000"):
        assert correct(changed + pad, trim=False) is None
        assert correct(changed + pad, trim=True) == clean
    assert correct(tokens["original"] + " ", trim=True) is None
    assert (
        correct(
            changed.replace(tokens["protected_anchors"][0]["token"], "999") + " ",
            trim=True,
        )
        is None
    )
    assert correct(changed + "\t", trim=True) is None
    assert (
        prepublication_manifest.sample(blind_manifest.HIKE, 43).final_reading_version
        == 1
    )


def _profiles() -> tuple[Row, Row]:
    evidence = {}
    for subject in ("subject-0", "igdb-37"):
        ref = f"e-profile-{subject}-summary"
        evidence[ref] = dict(
            evidence_id=ref,
            original_fact_id="profile-summary",
            source_id=f"s-profile-{subject}",
            subject_id=subject,
            locator="/profile/summary",
            attribution="IGDB",
            statement="An individual game's description.",
        )
    row = dict(
        unit_id="comparison",
        section="competitor_comparison",
        draft={"text": "Two games feature climbing."},
        support=list(evidence),
        contrary=[],
    )
    return row, evidence


@pytest.mark.parametrize("lang", ["en", "zh-CN", "zh-TW"])
def test_profile_only_review_requires_two_scope_judgments(lang: ReportLanguage) -> None:
    row, evidence = _profiles()
    prior = deepcopy(row)
    assert "comparison_basis" not in reading_preflight.annotate(row, evidence, lang)
    unit = reading_preflight.annotate(row, evidence, lang, check_comparison=True)
    assert row == prior and unit["comparison_basis"] == "game_descriptions"
    other = {**row, "unit_id": "ordinary", "section": "game_profile"}
    q = decision_input("Game", "b" * 64, [unit, other], evidence)
    packet, material = review_packet(
        q,
        {"comparison": [], "ordinary": []},
        "",
        compact=True,
        independent_passages=True,
    )
    vote = dict(
        verdict="accept_supported",
        x="The profiles support the comparison.",
        e=list(evidence),
    )

    def check(**grades: str) -> Row:
        response = {
            "edition_sha256": material["edition_sha256"],
            "decisions": {"comparison": {**vote, **grades}, "ordinary": vote},
        }
        value = packet.validate(response).model_dump(mode="json", by_alias=True)
        decisions = passage_vote.expand(value)["decisions"]
        assert decisions["ordinary"]["action"] == "accept"
        assert decisions["comparison"]["evidence_ids"] == list(evidence)
        decision: Row = decisions["comparison"]
        return decision

    with pytest.raises(ValidationError):
        check()
    grades = {
        "ordering": "feature_contrast_or_unknown",
        "substitution": "unestablished_or_unclaimed",
    }
    assert check(**grades)["action"] == "accept"
    for change, why in (
        ({"ordering": "unsupported_relative_rank"}, "ranking"),
        ({"substitution": "asserts_market_relationship"}, "commercial substitution"),
    ):
        result = check(**(grades | change))
        assert (result["action"], result["reason"]) == ("revise", "overstatement")
        assert why in result["explanation"]
    with pytest.raises(ValidationError):
        packet.validate(
            {
                "edition_sha256": material["edition_sha256"],
                "decisions": {
                    "comparison": {**vote, **grades, "e": ["unrelated"]},
                    "ordinary": vote,
                },
            }
        )


def test_scope_check_requires_distinct_bound_profile_summaries_only() -> None:
    row, evidence = _profiles()
    a, b = row["support"]
    cases = [
        ({**row, "support": [a]}, evidence),
        ({**row, "section": "game_profile"}, evidence),
        (
            {**row, "contrary": ["market"]},
            {**evidence, "market": {"statement": "A separate market study."}},
        ),
    ]
    for field in (
        "subject_id",
        "evidence_id",
        "source_id",
        "original_fact_id",
        "locator",
        "attribution",
    ):
        cases.append((row, {**evidence, b: {**evidence[b], field: "other"}}))
    for unit, records in cases:
        assert "comparison_basis" not in reading_preflight.annotate(
            unit, records, "en", check_comparison=True
        )
