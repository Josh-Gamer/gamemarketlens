"""Reject cross-item references and duplicate deletions with no surviving primary."""

from copy import deepcopy

import pytest

from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Packet
from game_market_intel.research_reports.quality_pair.followup_review import (
    scope_checked_votes,
    scoped_content_review,
)


def _case() -> tuple[Packet, Row, Row]:
    ids = {
        "price": "fact-steam",
        "other-shop": "fact-gog",
        "strategy": "e-0-fact-steam",
        "body": "fact-release",
        "summary": "fact-release",
    }
    units = [
        dict(
            unit_id=k,
            draft="retained observation",
            section=k,
            classification="observation",
            support=[v],
            contrary=[],
        )
        for k, v in ids.items()
    ]
    original = edition(
        subject="Example",
        units=units,
        evidence={v: {"statement": v} for v in ids.values()},
    )
    request, packet = scoped_content_review(original)
    votes = {
        k: dict(
            action="accept",
            reason="supported",
            explanation="Matches the cited field.",
            duplicate_of=None,
            evidence_ids=[v],
        )
        for k, v in ids.items()
    }
    return (
        request,
        packet,
        dict(edition_sha256=packet["edition_sha256"], decisions=votes),
    )


@pytest.mark.parametrize("invalid", ["e-0-fact-steam", "fact-gog"])
def test_wire_schema_rejects_other_evidence_even_when_in_same_packet(
    invalid: str,
) -> None:
    request, packet, raw = _case()
    assert scope_checked_votes(request.validate(raw), packet)["price"][
        "evidence_ids"
    ] == ["fact-steam"]
    raw["decisions"]["price"]["evidence_ids"] = [invalid]
    with pytest.raises(ValueError):
        request.validate(raw)


def test_duplicate_needs_matching_evidence_and_a_surviving_copy() -> None:
    request, packet, raw = _case()
    vote = raw["decisions"]["summary"]
    vote.update(action="omit", reason="duplicate", duplicate_of="body")
    assert (
        scope_checked_votes(request.validate(raw), packet)["summary"]["duplicate_of"]
        == "body"
    )
    vote["duplicate_of"] = "price"
    with pytest.raises(ValueError, match="matching duplicate"):
        scope_checked_votes(request.validate(raw), packet)
    vote["duplicate_of"] = "body"
    raw["decisions"]["body"].update(action="omit", reason="unsupported")
    with pytest.raises(ValueError, match="matching duplicate"):
        scope_checked_votes(request.validate(raw), packet)


def test_edition_unit_and_evidence_coverage_are_checked_separately() -> None:
    request, packet, raw = _case()
    different = {**raw, "edition_sha256": "0" * 64}
    with pytest.raises(ValueError, match="edition"):
        scope_checked_votes(request.validate(different), packet)
    missing = deepcopy(raw)
    del missing["decisions"]["body"]
    with pytest.raises(ValueError):
        request.validate(missing)
    raw["decisions"]["price"]["evidence_ids"] *= 2
    with pytest.raises(ValueError, match="reference"):
        scope_checked_votes(request.validate(raw), packet)
