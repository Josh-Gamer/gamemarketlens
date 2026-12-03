"""A corrected ballot replaces only its scoped passages in an entire edition."""

from copy import deepcopy

import pytest

from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import remaining_passages
from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.scoped_reading_manifest import (
    SETTLED,
)
from game_market_intel.services.scoped_report_reading import (
    corrected_edition,
)


def sample(final: scope.Final) -> tuple[Row, Row]:
    targets = remaining_passages.TARGETS.get(
        final.node.ordinal,
        scope.AIRPORT if final.node.ordinal == 114 else scope.CRITICS,
    )
    rows = {
        k: dict(
            unit_id=k,
            section="body",
            draft="Fixture " + ref,
            support=[ref],
            contrary=[],
            reader_visible_source_credit=source,
        )
        for k, (ref, source) in targets.items()
    }
    keep = {
        "unit_id": "unaffected",
        "support": ["other"],
        "contrary": [],
        "section": "strengths",
        "draft": "Unchanged",
    }
    original = {"language": final.node.language, "units": [keep, *rows.values()]}
    old: Row = {
        "locations": {k: {"action": "exclude"} for k in rows},
        "decisions": {"unaffected": {"action": "accept", "evidence_ids": ["other"]}},
    }
    old["locations"]["unaffected"] = {"action": "retain", "section": "strengths"}
    retained = {}
    locations = {}
    identifiers: dict[str, str] = {}
    for key, unit in rows.items():
        ref = unit["support"][0]
        if ref in identifiers:
            locations[key] = {
                "action": "duplicate",
                "section": "body",
                "retained": identifiers[ref],
            }
        else:
            identifiers[ref] = key
            retained[key] = {
                "section": "body",
                "sha256": canonical_sha256(unit["draft"]),
                "text": unit["draft"],
                "credit": unit["reader_visible_source_credit"],
                "evidence": [ref],
            }
            locations[key] = {"action": "retain", "section": "body"}
    return (
        dict(
            units={keep["unit_id"]: keep, **rows},
            selected=rows,
            baseline=original,
            published={keep["unit_id"]: keep},
            first_final=old,
        ),
        dict(
            decisions={
                k: {"action": "accept", "evidence_ids": u["support"]}
                for k, u in rows.items()
            },
            locations=locations,
            retained=retained,
            errors={},
            old_final=remaining_passages.PRECEDING.get(
                final.node.ordinal, final.previous
            ),
            old_response_sha256=(
                SETTLED[remaining_passages.PRECEDING[final.node.ordinal]][1]
                if final.node.ordinal in remaining_passages.FINALS
                else final.observation
            ),
        ),
    )


@pytest.mark.parametrize("final", (*scope.FINALS, *remaining_passages.FINALS.values()))
def test_original_reading_and_other_decisions_survive(final: scope.Final) -> None:
    material, ballot = sample(final)
    before = deepcopy(material)
    editions, proof = corrected_edition(final, material, ballot)
    lang = final.node.language
    assert material == before
    assert editions["baseline"][lang] == before["baseline"]
    target = editions["candidate"][lang]
    assert set(target) == {"unaffected", *ballot["retained"]}
    assert target["unaffected"] == before["published"]["unaffected"]
    assert (
        proof["final"][lang]["decisions"]["unaffected"]
        == before["first_final"]["decisions"]["unaffected"]
    )
    for key, item in ballot["retained"].items():
        assert target[key]["support"] == item["evidence"]
        assert target[key]["draft"] == item["text"]
        assert target[key]["reader_visible_source_credit"] == item["credit"]


@pytest.mark.parametrize("ordinal", [119, 120, 121, 122])
def test_successor_exports_are_bound_to_the_revised_version(ordinal: int) -> None:
    command = {
        "view": "reading",
        "language": remaining_passages.FINALS[ordinal].node.language,
        "arm": "candidate",
        "ordinal": str(ordinal),
        "confirmation": "aa11bb22-1234-4fff-8eee-123456789abc",
    }
    assert ReadingCommand.model_validate(command).arm == "candidate"
    with pytest.raises(ValueError, match="own bound delivery"):
        ReadingCommand.model_validate({**command, "arm": "baseline"})


@pytest.mark.parametrize(
    "error", ["lost_target", "different_source", "different_wording", "absent_original"]
)
def test_mismatch_stops_projection(error: str) -> None:
    final = scope.FINALS[-1]
    material, ballot = sample(final)
    key = next(iter(ballot["retained"]))
    if error == "lost_target":
        next(
            row for row in ballot["locations"].values() if row["action"] == "duplicate"
        )["retained"] = "deleted"
    elif error == "different_source":
        ballot["retained"][key]["evidence"] = ["other"]
    elif error == "different_wording":
        ballot["retained"][key]["text"] = "Unreviewed"
    else:
        del material["first_final"]["locations"]["unaffected"]
    with pytest.raises(ValueError):
        corrected_edition(final, material, ballot)
