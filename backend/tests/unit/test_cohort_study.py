"""The cohort charges only new steps and resolves repetitions against the final body."""

import json
from collections.abc import Generator
from dataclasses import replace
from typing import Any

import pytest

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import cohort_manifest as manifest
from game_market_intel.research_reports.quality_pair import cohort_trial
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import review_packet
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.graph import LANGUAGES
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from tools.verification.publication_fixtures import canonical


def test_mixed_language_original_localizes_only_cited_fields_in_reused_editions() -> (
    None
):
    from pathlib import Path

    from game_market_intel.publication.evidence_copy import evidence_text
    from game_market_intel.research_reports.original_report_language import (
        original_has_language,
    )

    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    facts = {f.fact_id: f for f in original.report.structured_facts}
    expected = {
        "/top_critic_average": "84.25 / 100",
        "/critics_recommend_percent": "77.75%",
    }
    claims = [
        c
        for c in original.report.report_claims
        if c.classification == "observation"
        and len(c.fact_ids) == 1
        and facts[c.fact_ids[0]].locator in expected
    ]
    assert {facts[c.fact_ids[0]].locator for c in claims} == expected.keys()
    items = [
        dict(
            unit_id=c.claim_id,
            draft=c.statement,
            classification=c.classification,
            section=c.section_id,
            support=list(c.fact_ids),
            contrary=[],
            evidence={c.fact_ids[0]: {"stream": "opencritic"}},
        )
        for c in claims
    ]
    sample = replace(
        manifest.FACTORIO, title="Mixed-language fixture", unit_count=len(items)
    )
    base = {
        lang: edition(
            language=lang,
            units=[
                dict(
                    unit_id=r["unit_id"],
                    reading="Combined historical scores.",
                    original=r["draft"],
                    fact_ids=r["support"],
                )
                for r in items
            ],
        )
        for lang in LANGUAGES
    }
    _, readings, _, _ = cohort_trial.common_material(
        sample, original, {"subject": sample.title, "units": items}, base
    )
    for lang in LOCALE:
        assert not original_has_language(original, lang)
        for row in base[lang]["units"]:
            locator = facts[row["fact_ids"][0]].locator
            wording = readings[row["unit_id"]][lang]
            assert row["reading"] == wording
            assert evidence_text(lang, locator[1:]) in wording
            assert {n for n in expected.values() if n in wording} == {expected[locator]}


def test_cohort_costs_bind_three_originals_and_no_shared_operations() -> None:
    """The accounting envelope excludes all reused steps."""
    rows = manifest.NODES
    assert len({n.operation for n in rows}) == 18
    assert sum(n.reserve for n in rows) == manifest.MAXIMUM_NANO_USD == 4347144000
    usual = [n for s in manifest.SAMPLES for n in (s.nodes[0], *s.nodes[3:])]
    assert len(usual) == 12 and sum(n.reserve for n in usual) == 2895024000
    for s in manifest.SAMPLES:
        assert not set(s.nodes) & set(s.shared)
        assert tuple(n.language for n in s.nodes[3:]) == LANGUAGES


@pytest.mark.parametrize("replay_sc97", [True, False])
@pytest.mark.parametrize("needs_revision", [True, False])
def test_three_language_first_pass_only_merges_verified_passages(
    needs_revision: bool,
    replay_sc97: bool,
) -> None:
    original = JointReportExport.model_validate_json(canonical("reader-boundaries"))
    source = {
        "fact-a": {"stream": "igdb"},
        "fact-b": {"stream": "steam_reviews", "language": "english"},
    }
    common = dict(
        classification="observation",
        draft="A dated catalogue entry.",
        subject_ids=["subject-0"],
        confidence="supported",
        support=["fact-a"],
        contrary=[],
    )
    units: list[Row] = [
        dict(common, unit_id="summary", section="executive_summary"),
        dict(common, unit_id="profile", section="game_profile"),
        dict(
            common,
            unit_id="claim-unique",
            classification="quotation",
            section="player_feedback_themes",
            draft="One player's reading.",
            support=["fact-b"],
        ),
    ]
    packet = edition(subject="Three-way fixture", units=units, evidence=source)
    previous, _ = review_packet(packet, {u["unit_id"]: [] for u in units}, "Test")
    baseline = {
        lang: edition(
            language=lang,
            units=[
                dict(
                    unit_id=u["unit_id"],
                    original=u["draft"],
                    fact_ids=u["support"],
                    reading=u["draft"],
                )
                for u in units
            ],
        )
        for lang in LANGUAGES
    }
    sample = replace(
        manifest.FACTORIO, title="Three-way fixture", unit_count=3, shared=()
    )

    def shared() -> Generator[Awaiting, Answer, tuple[Row, Row]]:
        yield Awaiting(sample.previous_review, previous)
        raise AssertionError("A paid predecessor would have been invoked again.")

    flow = cohort_trial.run(
        sample, shared(), [], original, {"baseline": baseline}, replay_sc97=replay_sc97
    )
    step = next(flow)
    seen = []
    while True:
        seen.append(step.ordinal)
        material = json.loads(step.packet.wire["input"])
        index = step.ordinal - sample.start
        response: dict[str, Any] = {"edition_sha256": material["edition_sha256"]}
        if index == 1:
            assert [u["unit_id"] for u in material["units"]] == ["claim-unique"]
            response["items"] = [
                dict(
                    unit_id="claim-unique",
                    edits=[
                        dict(
                            field="text",
                            readings={
                                lang: "One player describes this experience."
                                for lang in LANGUAGES
                            },
                        )
                    ],
                )
            ]
        else:
            votes = {}
            for u in material["units"]:
                assert u["eligible_duplicate_locations"] == []
                key = u["unit_id"]
                action, reason = "accept", "supported"
                if needs_revision and index == 0 and key == "claim-unique":
                    action, reason = "revise", "missing_qualification"
                if index == 4 and key == "profile":
                    action, reason = "omit", "outside_section"
                if not replay_sc97:
                    votes[key] = dict(
                        verdict=f"{action}_{reason}",
                        x="Checked on its own cited evidence.",
                        e=u["support"],
                    )
                elif index < 3:
                    votes[key] = dict(
                        action=action,
                        reason=reason,
                        explanation="Bound to this evidence.",
                        evidence_ids=u["support"],
                        duplicate_of=None,
                    )
                else:
                    votes[key] = dict(
                        a=action,
                        r=reason,
                        x="Checked the localized wording.",
                        e=u["support"],
                    )
            response["decisions"] = votes
        try:
            step = flow.send(
                Answer(step.packet.fingerprint, f"resp_test_{index}", response)
            )
        except StopIteration as done:
            editions, proof = done.value
            break
    assert [i - sample.start for i in seen] == (
        [0, 1, 2, 3, 4, 5] if needs_revision else [0, 3, 4, 5]
    )
    for lang in LANGUAGES:
        winner = "summary" if lang == "zh-CN" else "profile"
        copy = "profile" if winner == "summary" else "summary"
        assert set(editions["candidate"][lang]) == {winner, "claim-unique"}
        assert proof["final"][lang]["locations"][copy]["retained"] == winner
        assert editions["candidate"][lang][winner]["support"] == ["fact-a"]
        assert editions["candidate"][lang]["claim-unique"]["support"] == ["fact-b"]
        credit = editions["candidate"][lang]["claim-unique"][
            "reader_visible_source_credit"
        ]
        if needs_revision:
            assert (
                credit
                == {
                    "en": "Paraphrase of one Steam player's comment",
                    "zh-CN": "转述一位 Steam 玩家的评论",
                    "zh-TW": "轉述一位 Steam 玩家的評論",
                }[lang]
            )
        elif lang == "en":
            assert credit.endswith("original wording")
        assert editions["candidate"][lang]["claim-unique"]["draft"] == (
            "One player describes this experience."
            if needs_revision
            else "One player's reading."
        )
