"""Protect the matched trial's common input, conditional calls and review boundaries."""

from __future__ import annotations

from typing import Any

import pytest

from game_market_intel.research_reports.automatic_model_recovery import (
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.quality_pair.content import (
    ContentChanges,
    edition,
    partition,
    read_votes,
    revised_units,
)
from game_market_intel.research_reports.quality_pair.core import ROOT_HASH, Answer
from game_market_intel.research_reports.quality_pair.graph import NODES
from game_market_intel.research_reports.quality_pair.material import material
from game_market_intel.research_reports.quality_pair.workflow import process
from game_market_intel.research_reports.quality_study_packets import ContentReview
from game_market_intel.services.paired_report_study import answer_text


def test_only_the_three_frozen_shared_inputs_start_the_finite_graph() -> None:
    fixed = material()
    flow = process(fixed.seed, fixed.captured, fixed.now, fixed.protocol)
    first = next(flow)
    assert first.ordinal == 1
    assert first.packet.fingerprint == ROOT_HASH
    assert first.packet.wire["tools"] == []
    assert [n.ordinal for n in NODES if n.arm == "shared"] == [1, 2, 3]
    assert len({n.operation for n in NODES}) == 22
    required = [n for n in NODES if n.gate is None]
    assert (len(required), sum(n.reserve for n in required)) == (14, 3425144000)
    assert sum(n.reserve for n in NODES) == 5384344000
    with pytest.raises(ValueError, match="Predecessor"):
        flow.send(Answer("a" * 64, "resp_unrelated", {}))


def test_review_cannot_substitute_evidence_or_duplicate_another_unit() -> None:
    unit = dict(unit_id="claim-local", support=["fact-selected"], contrary=[])
    packet = edition(subject="Example", units=[unit], evidence={"fact-selected": {}})
    digest = packet["edition_sha256"]

    def voted(ref: str) -> dict[str, Any]:
        return dict(unit_id="claim-local", evidence_ids=[ref], action="omit")

    def checked(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return read_votes(
            ContentReview.model_validate(dict(edition_sha256=digest, decisions=rows)),
            packet,
        )

    with pytest.raises(ValueError, match="evidence"):
        checked([voted("fact-other")])
    with pytest.raises(ValueError, match="duplicate"):
        checked([voted("fact-selected")] * 2)
    assert partition(packet, checked([voted("fact-selected")])) == ({}, None)


@pytest.mark.parametrize(
    ("kind", "new", "eligible"),
    [
        ("observation", "The offer is USD 4.", True),
        ("quotation", "The offer is USD 4.", False),
        ("observation", "The offer is USD 40.", False),
        ("observation", "The offer is at https://other.example.", False),
    ],
)
def test_only_supported_prose_changes_reach_independent_recheck(
    kind: str, new: str, eligible: bool
) -> None:
    fixed = material()
    packet = edition(
        subject="Example",
        units=[
            dict(
                unit_id="c",
                classification=kind,
                draft="An offer.",
                support=["f"],
                contrary=[],
            )
        ],
        evidence={
            "f": dict(statement="The saved price is USD 4.", url="https://example.test")
        },
    )
    changes = ContentChanges.model_validate(
        dict(
            edition_sha256=packet["edition_sha256"],
            changes=[dict(unit_id="c", fields=None, replacement=new)],
        )
    )
    revised, _ = revised_units(
        packet, changes, {"findings": []}, fixed.captured, fixed.now
    )
    assert (revised is not None) is eligible
    if revised is not None:
        assert revised["units"][0]["draft"] == new
        assert revised["evidence"] == packet["evidence"]


def test_incomplete_or_ambiguous_provider_text_stays_unusable() -> None:
    raw: dict[str, Any] = dict(status="incomplete", output=[])
    with pytest.raises(ValueError, match="completed"):
        answer_text(raw)
    raw.update(
        status="completed",
        output=[
            dict(
                type="message",
                status="completed",
                content=[dict(type="output_text", text='{"a":1,"a":2}')],
            )
        ],
    )
    with pytest.raises(ResponseLookupInvalid):
        answer_text(raw)
