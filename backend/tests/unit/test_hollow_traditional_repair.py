"""A Traditional follow-up keeps the original 35 decisions and their evidence."""

import json
from pathlib import Path

import pytest

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    traditional_reader_repair as repair,
)
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import (
    duplicate_options,
    final_locations,
    review_packet,
)
from game_market_intel.research_reports.quality_pair.language_final import expand


def test_only_the_three_failed_passages_can_receive_new_votes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = Path(__file__).parents[3] / "frontend/src/test/joint-root.json"
    saved = JointReportExport.model_validate_json(path.read_bytes())
    facts = {fact.locator: fact for fact in saved.report.structured_facts}
    quote = facts["/schinese/negative/reviews[schinese:negative:03]"]
    average = facts["/top_critic_average"]
    rate = facts["/critics_recommend_percent"]
    targets = {"pain": quote.fact_id, "mean": average.fact_id, "rate": rate.fact_id}
    monkeypatch.setattr(repair, "TARGETS", targets)
    units: Row = {}
    decisions: Row = {}
    for i in range(38):
        keys = list(targets)
        key = keys[i] if i < 3 else f"row-{i}"
        category = keys[i % 3]
        ref = targets[category] if i < 6 else f"fact-{i}"
        statement = (
            quote.statement if i < 6 and category == "pain" else f"reading {ref}"
        )
        units[key] = dict(
            unit_id=key,
            section="weaknesses_and_player_pain_points"
            if category == "pain"
            else "executive_summary",
            classification="quotation" if ref == quote.fact_id else "observation",
            subject_ids=["subject-0"],
            draft=statement,
            support=[ref],
            contrary=[],
            reader_visible_source_credit="Original source",
        )
        decisions[key] = dict(a="accept", r="supported", e=[ref], x=f"Decision {i}.")
        if i < 3:
            decisions[key].update(a="omit", r="duplicate", d=f"row-{i + 3}")
        elif i < 6:
            decisions[key].update(a="revise", r="missing_qualification")
    evidence = {u["support"][0]: {"stream": "fixture"} for u in units.values()}
    query = edition(
        subject="Hollow Knight", units=list(units.values()), evidence=evidence
    )
    first_packet, original = review_packet(
        query, duplicate_options(query, units), "", compact=True
    )
    first = Answer(
        first_packet.fingerprint,
        "resp_first",
        dict(edition_sha256=original["edition_sha256"], decisions=decisions),
    )
    monkeypatch.setattr(repair, "ORIGINAL_REQUEST", first.request_hash)
    monkeypatch.setattr(repair, "ORIGINAL_ANSWER", canonical_sha256(first.value))
    changed = repair.qualified_readings(saved, units)
    assert changed["pain"]["draft"] == quote.statement
    assert "簡體中文原文" in changed["pain"]["reader_visible_source_credit"]
    assert (
        "84.25 / 100" in changed["mean"]["draft"]
        and "77.75%" not in changed["mean"]["draft"]
    )
    assert (
        "77.75%" in changed["rate"]["draft"] and "84.25" not in changed["rate"]["draft"]
    )
    expected = repair._packet(original["edition_sha256"], changed, evidence)
    monkeypatch.setattr(repair, "FOLLOWUP_REQUEST", expected.fingerprint)
    material = json.loads(expected.wire["input"])
    assert {r["unit_id"]: r["evidence_id"] for r in material["units"]} == targets

    def run() -> tuple[Row, Row]:
        flow = repair.run(saved, first, query, units, "")
        try:
            pending = next(flow)
            assert (
                pending.ordinal == 72
                and pending.packet.fingerprint == expected.fingerprint
            )
            with pytest.raises(StopIteration) as done:
                flow.send(Answer(expected.fingerprint, "resp_followup", result))
            votes, revised = done.value.value
            return votes, revised
        finally:
            flow.close()

    result: Row = dict(
        edition_sha256=material["edition_sha256"],
        decisions={
            k: dict(
                disposition="retain_supported",
                source=ref,
                explanation="Checked against the saved source.",
            )
            for k, ref in targets.items()
        },
    )
    votes, revised = run()
    assert len(votes) == 38 and set(revised) == set(targets)
    previous = expand(first.value)["decisions"]
    assert all(votes[k] == previous[k] for k in units.keys() - targets.keys())
    body = final_locations(units, {**units, **revised}, votes, {})
    for k, ref in targets.items():
        assert body["published"][k]["support"] == [ref]
        assert body["locations"][k] == {
            "action": "retain",
            "section": units[k]["section"],
        }

    result["decisions"]["rate"]["disposition"] = "revise_qualification"
    votes, revised = run()
    assert (
        "rate"
        not in final_locations(units, {**units, **revised}, votes, {})["published"]
    )
    result["decisions"]["rate"]["source"] = average.fact_id
    with pytest.raises(ValueError):
        run()
    result["decisions"]["rate"]["source"] = rate.fact_id
    result["decisions"]["pain"]["disposition"] = "duplicate"
    with pytest.raises(ValueError):
        run()
