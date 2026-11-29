"""An expanded final must conserve coverage, source bindings and old billing."""

import json

import pytest

from game_market_intel.research_reports.automatic_model_recovery import (
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.quality_pair import (
    hollow_final_manifest as study,
)
from game_market_intel.research_reports.quality_pair import (
    hollow_knight_manifest as old,
)
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import review
from game_market_intel.research_reports.quality_pair.graph import Node
from game_market_intel.research_reports.quality_pair.language_final import (
    UnusableLanguageFinal,
)
from game_market_intel.services.paired_report_study import answer_text


def test_new_language_final_defaults_and_old_incomplete_identity() -> None:
    assert [n.language for n in study.NODES] == ["en", "zh-CN", "zh-TW"]
    old_finals = old.NODES[-3:]
    assert {n.operation for n in study.NODES}.isdisjoint(
        n.operation for n in old_finals
    )
    for n, prior in zip(study.NODES, old_finals, strict=True):
        default = Node(n.ordinal, n.arm, n.role, n.language, None, None)
        assert n.output_cap == default.output_cap == 16_384
        assert n.reserve == default.reserve == 242_788_000
        assert prior.output_cap == 8192 and prior.reserve == 236_644_000
    assert sum(n.reserve for n in study.NODES) == study.MAXIMUM_NANO_USD == 728_364_000


@pytest.mark.parametrize(
    "defect",
    [
        "",
        "missing",
        "extra",
        "wrong_source",
        "empty",
        "wrong_digest",
        "unoffered_duplicate",
    ],
)
def test_all_decisions_and_each_evidence_binding(defect: str) -> None:
    rows: list[Row] = [
        dict(
            unit_id=f"claim-{i}",
            classification="observation",
            section="strengths",
            draft=f"Individual comment {i}",
            support=[f"fact-{i}"],
            contrary=[],
        )
        for i in range(38)
    ]
    canonical = {r["unit_id"]: r for r in rows}
    query = edition(
        subject="fixture", units=rows, evidence={r["support"][0]: {} for r in rows}
    )
    old_flow = review(57, query, canonical, "English")
    original = next(old_flow).packet
    old_flow.close()
    flow = review(
        60,
        query,
        canonical,
        "English",
        language_final_review=True,
        predecessor_hash=original.fingerprint,
    )
    packet = next(flow).packet
    assert packet.wire["input"] == original.wire["input"]
    assert packet.fingerprint != original.fingerprint
    votes: Row = {
        r["unit_id"]: dict(a="accept", r="supported", x="Attributed.", e=r["support"])
        for r in rows
    }
    digest = json.loads(packet.wire["input"])["edition_sha256"]
    if defect == "missing":
        del votes["claim-37"]
    elif defect == "extra":
        votes["foreign"] = votes["claim-0"]
    elif defect == "wrong_source":
        votes["claim-2"]["e"] = ["fact-3"]
    elif defect == "empty":
        votes["claim-2"]["e"] = []
    elif defect == "wrong_digest":
        digest = "f" * 64
    elif defect == "unoffered_duplicate":
        votes["claim-2"].update(a="omit", r="duplicate", d="claim-3")
    answer = Answer(
        packet.fingerprint, "resp_offline", dict(edition_sha256=digest, decisions=votes)
    )
    if defect:
        with pytest.raises(ValueError) as failure:
            flow.send(answer)
        if defect == "wrong_source":
            assert not isinstance(failure.value, UnusableLanguageFinal)
    else:
        with pytest.raises(StopIteration) as done:
            flow.send(answer)
        checked, errors = done.value.value
        assert not errors and checked.keys() == canonical.keys()
        assert all(
            checked[k]["evidence_ids"] == r["support"]
            and checked[k]["duplicate_of"] is None
            for k, r in canonical.items()
        )


def test_duplicate_destinations_must_survive_before_the_language_can_finish() -> None:
    rows: list[Row] = [
        dict(
            unit_id=key,
            classification="observation",
            section=section,
            draft=group,
            support=[group],
            contrary=[],
        )
        for key, section, group in [
            ("a", "strengths", "player"),
            ("b", "player_feedback_themes", "player"),
            ("c", "executive_summary", "media"),
            ("d", "professional_critics", "media"),
            ("e", "executive_summary", "platforms"),
            ("f", "game_profile", "platforms"),
        ]
    ]
    canonical = {row["unit_id"]: row for row in rows}
    query = edition(
        subject="fixture", units=rows, evidence={r["support"][0]: {} for r in rows}
    )
    flow = review(60, query, canonical, "English", language_final_review=True)
    packet = next(flow).packet
    votes: Row = {
        key: dict(a="accept", r="supported", x="Evidence checked.", e=row["support"])
        for key, row in canonical.items()
    }
    for key, destination in [("a", "b"), ("b", "a"), ("c", "d"), ("e", "f")]:
        votes[key].update(a="omit", r="duplicate", d=destination)
    votes["d"].update(a="revise", r="missing_qualification")
    value = dict(
        edition_sha256=json.loads(packet.wire["input"])["edition_sha256"],
        decisions=votes,
    )
    with pytest.raises(UnusableLanguageFinal) as error:
        flow.send(Answer(packet.fingerprint, "resp_offline", value))
    assert error.value.errors == dict.fromkeys("abc", "No retained matching duplicate.")
    assert set(error.value.checked) == {"d", "e", "f"}
    assert error.value.checked["d"]["action"] == "revise"
    assert error.value.checked["e"]["duplicate_of"] == "f"
    assert error.value.checked["f"]["evidence_ids"] == ["platforms"]


def test_duplicate_json_keys_rejected_before_final_validation() -> None:
    with pytest.raises(ResponseLookupInvalid):
        answer_text(
            dict(
                status="completed",
                output=[
                    dict(
                        type="message",
                        status="completed",
                        content=[
                            dict(
                                type="output_text",
                                text='{"decisions":{"claim-A":{},"claim-A":{}}}',
                            )
                        ],
                    )
                ],
            )
        )
