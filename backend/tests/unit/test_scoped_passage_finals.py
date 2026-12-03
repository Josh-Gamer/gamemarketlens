"""Trace targeted language decisions to the exact saved readings and evidence."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
)
from game_market_intel.research_reports.quality_pair.content import (
    Row,
    claim_unit,
    edition,
    source_record,
)
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import review_packet


@pytest.mark.parametrize(
    "final", scope.FINALS[:3], ids=["english", "simplified", "traditional"]
)
def test_recovers_receipt_wording_and_binds_named_outlets(
    final: scope.Final, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    facts = {f.fact_id: f for f in original.report.structured_facts}
    sources = {s.source_id: s for s in original.report.source_records}
    targets: Row = {}
    evidence: Row = {}
    rows = []
    votes = {}
    for c in original.report.report_claims:
        if c.classification != "observation" or len(c.fact_ids) != 1:
            continue
        (ref,) = c.fact_ids
        f = facts[ref]
        if f.kind != "critic_entry" or f.locator not in ("/reviews/0", "/reviews/1"):
            continue
        data = json.loads(f.statement)
        evidence[ref] = source_record(f, sources[f.source_id])
        targets[c.claim_id] = (ref, data["outlet_name"])
        rows.append(
            {
                **claim_unit(c),
                "draft": f"Score: {data['normalized_score']}/100",
                "reader_visible_source_credit": "OpenCritic",
            }
        )
        votes[c.claim_id] = {
            "a": "revise",
            "r": "missing_qualification",
            "x": "The credit needs the outlet.",
            "e": [ref],
        }
    assert len(targets) == 2
    monkeypatch.setattr(scope, "CRITICS", targets)
    packet, material = review_packet(
        edition(
            subject=final.sample.title,
            parent="synthetic",
            units=rows,
            evidence=evidence,
        ),
        {k: [] for k in targets},
        "Previous final",
        compact=True,
    )
    value = {"edition_sha256": material["edition_sha256"], "decisions": votes}
    answer = Answer(packet.fingerprint, "resp_synthetic_prior", value)
    bound = replace(final, request=packet.fingerprint, parsed=canonical_sha256(value))
    prepared, selected, lineage = scope.prepare(bound, original, packet, answer)
    assert selected == evidence and lineage["untouched_count"] == 0
    for row in rows:
        k = row["unit_id"]
        assert prepared[k]["draft"] == row["draft"]
        assert targets[k][1] in prepared[k]["reader_visible_source_credit"]
        assert prepared[k]["support"] == row["support"]
    with pytest.raises(ValueError, match="settled answer differs"):
        scope.prepare(replace(bound, parsed="0" * 64), original, packet, answer)
    with pytest.raises(ValueError, match="bound source differs"):
        with monkeypatch.context() as patch:
            k, other = list(targets)
            patch.setattr(scope, "CRITICS", {k: targets[other]})
            scope.prepare(bound, original, packet, answer)


def airport_units() -> Row:
    return {
        key: {
            "unit_id": key,
            "classification": "quotation",
            "draft": "One player's anecdote.",
            "section": section,
            "support": [ref],
            "contrary": [],
            "reader_visible_source_credit": "Steam",
            "original_wording_sha256": canonical_sha256("A saved source statement."),
        }
        for (key, (ref, _)), section in zip(
            scope.AIRPORT.items(), ("player_feedback_themes", "strengths"), strict=True
        )
    }


@pytest.mark.parametrize("accepted", [0, 1, 2])
def test_final_copy_requires_a_cited_accepted_destination(accepted: int) -> None:
    units = airport_units()
    ref = next(iter(scope.AIRPORT.values()))[0]
    flow = scope.review(scope.FINALS[-1], units, {ref: {"statement": "Fixture."}}, {})
    step = next(flow)
    assert step.ordinal == 114 and step.packet.wire["max_output_tokens"] == 16_384
    material = json.loads(step.packet.wire["input"])
    votes = {
        key: {
            "verdict": "accept_supported" if i < accepted else "revise_overstatement",
            "x": "Reviewed this player's wording.",
            "e": [ref],
        }
        for i, key in enumerate(units)
    }
    with pytest.raises(StopIteration) as done:
        flow.send(
            Answer(
                step.packet.fingerprint,
                "resp_synthetic",
                {"edition_sha256": material["edition_sha256"], "decisions": votes},
            )
        )
    _, proof = done.value.value
    assert proof["decisions"].keys() == units.keys()
    assert len(proof["retained"]) == min(accepted, 1)
    if accepted:
        k, other = units
        assert proof["retained"][k]["evidence"] == [ref]
        assert proof["locations"][other] == dict(
            action="duplicate", retained=k, section="player_feedback_themes"
        )
    else:
        assert all(p["action"] == "exclude" for p in proof["locations"].values())


def test_scoped_final_rejects_wrong_evidence_and_reserves_only_four_operations() -> (
    None
):
    assert (
        sum(f.node.reserve for f in scope.FINALS)
        == scope.MAXIMUM_NANO_USD
        == 971_152_000
    )
    assert len({f.node.operation for f in scope.FINALS}) == 4
    units = airport_units()
    ref = next(iter(scope.AIRPORT.values()))[0]
    flow = scope.review(scope.FINALS[-1], units, {ref: {"statement": "Fixture."}}, {})
    step = next(flow)
    with pytest.raises(ValueError):
        flow.send(
            Answer(
                step.packet.fingerprint,
                "resp_bad_reference",
                {
                    "edition_sha256": json.loads(step.packet.wire["input"])[
                        "edition_sha256"
                    ],
                    "decisions": {
                        k: {
                            "verdict": "accept_supported",
                            "e": ["other-source"],
                            "x": "Incorrect citation.",
                        }
                        for k in units
                    },
                },
            )
        )
