"""Check the four-item repair against a full language verdict without paid calls."""

import json

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    hollow_repair_manifest as plan,
)
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import review


def test_receipt_binding_reproduces_the_separately_settled_unusable_digest() -> None:
    # The finance ledger stored this parsed-output digest even though the model
    # completed. The edition digest belongs to a different field in the payload.
    settled = "03ccd9d8f378a95c817b2301249b27440e522fdd34bb17ba02517b43bef44a44"
    assert (
        canonical_sha256(["completed", plan.LEDGER_RESPONSE_SHA256, "unusable"])
        == settled
    )
    assert canonical_sha256(["completed", plan.OBSERVATION, "unusable"]) != settled


@pytest.mark.parametrize("defect", ["", "wrong_ref", "cycle", "frozen", "digest"])
def test_repair_reuses_every_verified_decision(
    defect: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows: list[Row] = []
    for i in range(38):
        group = i // 2 if i < 6 else i
        rows.append(
            dict(
                unit_id=str(i),
                classification="observation",
                section="player_feedback_themes" if i == 1 else "strengths",
                draft=f"Reading {group}",
                support=[f"fact-{group}"],
                contrary=[],
            )
        )
    units = {r["unit_id"]: r for r in rows}
    q = edition(
        subject="fixture", units=rows, evidence={r["support"][0]: {} for r in rows}
    )
    initial = review(60, q, units, "English", language_final_review=True)
    packet = next(initial).packet
    initial.close()
    old: Row = {
        k: dict(a="accept", r="supported", x="Checked.", e=u["support"])
        for k, u in units.items()
    }
    for key, target in [("0", "1"), ("1", "0"), ("2", "3"), ("4", "5")]:
        old[key].update(a="omit", r="duplicate", d=target)
    for key in ("3", "5"):
        old[key].update(a="revise", r="missing_qualification")
    prior = Answer(
        packet.fingerprint,
        "resp_offline",
        dict(
            edition_sha256=json.loads(packet.wire["input"])["edition_sha256"],
            decisions=old,
        ),
    )
    monkeypatch.setattr(plan, "REQUEST", packet.fingerprint)
    monkeypatch.setattr(plan, "DECODED", canonical_sha256(prior.value))
    monkeypatch.setattr(plan, "TARGETS", {"0", "1", "2", "4"})
    flow = review(
        64, q, units, "English", language_final_review=True, prior_english=prior
    )
    pending = next(flow)
    assert pending.ordinal == 64
    data = json.loads(pending.packet.wire["input"])
    assert {u["unit_id"]: u["eligible_duplicate_locations"] for u in data["units"]} == {
        "0": ["1"],
        "1": [],
        "2": [],
        "4": [],
    }
    assert all(u["evidence"] for u in data["units"])
    new: Row = {
        k: dict(a="accept", r="supported", x="Reviewed.", e=units[k]["support"])
        for k in plan.TARGETS
    }
    new["0"] = old["0"]
    if defect == "wrong_ref":
        new["1"]["e"] = ["fact-1"]
    elif defect == "cycle":
        new["1"] = old["1"]
    elif defect == "frozen":
        new["3"] = old["3"]
    result = Answer(
        pending.packet.fingerprint,
        "resp_repair",
        {
            "edition_sha256": "f" * 64
            if defect == "digest"
            else data["edition_sha256"],
            "decisions": new,
        },
    )
    if defect:
        with pytest.raises(ValueError):
            flow.send(result)
    else:
        with pytest.raises(StopIteration) as done:
            flow.send(result)
        votes, errors = done.value.value
        assert not errors and len(votes) == 38
        assert votes["0"]["duplicate_of"] == "1"
        for k in set(old) - plan.TARGETS:
            assert votes[k] == {
                "action": old[k]["a"],
                "reason": old[k]["r"],
                "explanation": old[k]["x"],
                "evidence_ids": old[k]["e"],
                "duplicate_of": old[k].get("d"),
            }
