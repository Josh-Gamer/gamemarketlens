"""Check the four-item repair against a full language verdict without paid calls."""

import json
from datetime import UTC, datetime
from uuid import UUID

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    hollow_repair_manifest as plan,
)
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import review


def test_traditional_final_requires_two_settled_decisions_and_an_uncalled_stage() -> (
    None
):
    from game_market_intel.research_reports.quality_pair import (
        hollow_traditional_manifest as tw,
    )
    from game_market_intel.services.paired_followup_study import PairedFollowupStudy
    from game_market_intel.storage.postgresql.paired_report_ledger import (
        History,
        Parent,
    )

    owner = UUID(int=9)
    report = "report-3288a4cebab2"
    parents = tuple(
        Parent(
            ordinal=o,
            operation=plan.NODES[i].operation,
            request="a" * 64,
            response=f"resp_{o}",
            observation="b" * 64,
            parsed=digest,
            verdict="usable" if i == 0 else "invalid",
            next_ordinal=next_step,
        )
        for i, (o, digest, next_step) in enumerate(
            (
                (64, tw.ENGLISH_PARSED, 65),
                (65, tw.SIMPLIFIED_PARSED, None),
            )
        )
    )
    history = History(
        owner=owner,
        deadline=datetime.now(UTC),
        stopped=True,
        response_bound=False,
        report_id=report,
        lineage=tw.PARENT,
        parents=parents,
    )
    require = PairedFollowupStudy._require_traditional_parent
    require(history, owner, report)
    for changes in (
        {"owner": UUID(int=10)},
        {"report_id": None},
        {"stopped": False},
        {"lineage": "f" * 64},
        {"response_bound": True},
        {"parents": parents[:1]},
        {"parents": (parents[0], parents[1].model_copy(update={"parsed": "a" * 64}))},
    ):
        with pytest.raises(ValueError):
            require(history.model_copy(update=changes), owner, report)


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
