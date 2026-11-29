"""One four-item receipt must produce a complete edition or retain the failure."""

import json
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from game_market_intel.research_reports.quality_pair import (
    hollow_simplified_manifest as plan,
)
from game_market_intel.research_reports.quality_pair import (
    simplified_reader_repair,
)
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import (
    duplicate_options,
    final_locations,
    review_packet,
)
from game_market_intel.research_reports.strategy_numeric_facts import (
    NumericCatalog,
    NumericFact,
)


@pytest.mark.parametrize(
    "invalid",
    ["", "other-evidence", "pending-target", "extra", "wrong-edition", "missing-field"],
)
def test_scoped_decisions_bind_the_revised_readings_and_freeze_the_other_34(
    monkeypatch: pytest.MonkeyPatch, invalid: str
) -> None:
    profile, summary, average, recommendation = plan.FIELDS
    critics = ("average-body", "recommendation-body")
    rows: Row = {}
    facts = []
    for key, (ref, meaning) in plan.FIELDS.items():
        rows[key] = dict(
            unit_id=key,
            section="game_profile" if key == profile else "executive_summary",
            draft=meaning,
            classification="observation",
            support=[ref],
            contrary=[],
        )
        if key == summary:
            continue
        value, unit, scope, qualification = {
            "release_date": (
                date(2000, 4, 3),
                "calendar_date",
                "IGDB / first release",
                "source_release_date",
            ),
            "top_critic_average": (
                Decimal("82.436"),
                "score_100",
                "OpenCritic / mixed platforms",
                "critic_denominator_unknown",
            ),
            "recommend_percent": (
                Decimal("76.254"),
                "percent",
                "OpenCritic / mixed platforms",
                "critic_denominator_unknown",
            ),
        }[meaning]
        facts.append(
            NumericFact.model_validate(
                dict(
                    subject_id="subject-0",
                    subject_title="Fixture",
                    evidence_id="e-0-" + ref,
                    evidence_sha256="a" * 64,
                    meaning=meaning,
                    value=value,
                    unit=unit,
                    observed_at=datetime(2026, 1, 1, tzinfo=UTC),
                    scope=scope,
                    qualification=qualification,
                )
            )
        )
    for target, source in zip(critics, (average, recommendation), strict=True):
        rows[target] = {
            **rows[source],
            "unit_id": target,
            "section": "professional_critic_evaluation",
        }
    for i in range(32):
        key = f"other-{i}"
        rows[key] = dict(
            unit_id=key,
            section="strengths",
            classification="observation",
            draft=key,
            support=[key],
            contrary=[],
        )
    query = edition(
        subject="Fixture",
        units=list(rows.values()),
        evidence={u["support"][0]: {} for u in rows.values()},
    )
    packet, bound = review_packet(
        query, duplicate_options(query, rows), "Simplified", compact=True
    )
    monkeypatch.setattr(plan, "REQUEST", packet.fingerprint)
    old = {
        k: dict(a="accept", r="supported", x="Eligible.", e=u["support"])
        for k, u in rows.items()
    }
    for key, target in [
        (summary, profile),
        (profile, summary),
        (average, critics[0]),
        (recommendation, critics[1]),
    ]:
        old[key].update(a="omit", r="duplicate", d=target)
    for key in critics:
        old[key].update(a="revise", r="missing_qualification")
    prior = Answer(
        packet.fingerprint,
        "resp_fixture",
        {"edition_sha256": bound["edition_sha256"], "decisions": old},
    )
    catalog = NumericCatalog(
        facts=tuple(facts if invalid != "missing-field" else facts[:-1])
    )
    flow = simplified_reader_repair.run(prior, query, rows, "Simplified", catalog)
    if invalid == "missing-field":
        with pytest.raises(ValueError, match="exact source field"):
            next(flow)
        return
    pending = next(flow)
    assert pending.ordinal == 70 and pending.packet.wire["max_output_tokens"] == 16384
    four = json.loads(pending.packet.wire["input"])
    edited = {u["unit_id"]: u for u in four["units"]}
    assert edited.keys() == plan.FIELDS.keys()
    assert all(not u["eligible_duplicate_locations"] for u in edited.values())
    assert (
        "82.44/100" in edited[average]["draft"]
        and "76.25%" in edited[recommendation]["draft"]
    )
    assert (
        "跨平台" in edited[average]["draft"]
        and "未列出" in edited[recommendation]["draft"]
    )
    assert (
        edited[profile]["draft"] == edited[summary]["draft"]
        and "2000 年 4 月 3 日" in edited[profile]["draft"]
    )
    votes = {
        k: dict(
            a="accept",
            r="supported",
            e=u["support"],
            x="Verified against the bound source.",
        )
        for k, u in edited.items()
    }
    if invalid == "pending-target":
        votes[summary].update(a="omit", r="duplicate", d=profile)
    elif invalid == "other-evidence":
        votes[average]["e"] = votes[recommendation]["e"]
    elif invalid == "extra":
        votes[critics[0]] = old[critics[0]]
    result = Answer(
        pending.packet.fingerprint,
        "resp_four",
        {
            "edition_sha256": "0" * 64
            if invalid == "wrong-edition"
            else four["edition_sha256"],
            "decisions": votes,
        },
    )
    if invalid:
        with pytest.raises(ValueError):
            flow.send(result)
        return
    with pytest.raises(StopIteration) as done:
        flow.send(result)
    checked, changed = done.value.value
    assert len(checked) == 38 and changed.keys() == plan.FIELDS.keys()
    for k in old.keys() - changed.keys():
        assert checked[k] == dict(
            action=old[k]["a"],
            reason=old[k]["r"],
            explanation=old[k]["x"],
            evidence_ids=old[k]["e"],
            duplicate_of=None,
        )
    final = final_locations(rows, {**rows, **changed}, checked, {})
    assert final["locations"][summary] == {
        "action": "duplicate",
        "retained": profile,
        "section": "game_profile",
    }
    for k in (average, recommendation, profile):
        assert final["published"][k]["draft"] == edited[k]["draft"]
        assert final["published"][k]["support"] == [plan.FIELDS[k][0]]
