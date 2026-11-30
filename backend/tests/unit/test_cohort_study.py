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
from game_market_intel.research_reports.quality_pair.graph import LANGUAGES
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from tools.verification.publication_fixtures import canonical


def test_cohort_costs_bind_three_originals_and_no_shared_operations() -> None:
    rows = manifest.NODES
    assert len({n.operation for n in rows}) == 18
    assert sum(n.reserve for n in rows) == manifest.MAXIMUM_NANO_USD == 4347144000
    usual = [n for s in manifest.SAMPLES for n in (s.nodes[0], *s.nodes[3:])]
    assert len(usual) == 12 and sum(n.reserve for n in usual) == 2895024000
    for s in manifest.SAMPLES:
        assert not set(s.nodes) & set(s.shared)
        assert tuple(n.language for n in s.nodes[3:]) == LANGUAGES


@pytest.mark.parametrize("needs_revision", [True, False])
def test_three_language_first_pass_only_merges_verified_passages(
    needs_revision: bool,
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

    flow = cohort_trial.run(sample, shared(), [], original, {"baseline": baseline})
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
                if index < 3:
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
