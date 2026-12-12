"""Exercise the saved-parent language continuation without a provider or database."""

import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    final_repair,
    passage_vote,
    prepublication_manifest,
    reading_amendment,
)
from game_market_intel.research_reports.quality_pair import (
    hike_reading_repair as repair,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.services import hike_reading_study
from game_market_intel.services.paired_followup_study import PairedFollowupStudy
from game_market_intel.storage.postgresql.paired_report_ledger import History, Parent

PRICE_REF = "fact-167c000e9909"
C = repair.COMPARISON
P = repair.PRICE


def vote(refs: list[str], *, returned: bool = False) -> Row:
    return {
        "action": "revise" if returned else "accept",
        "reason": "missing_qualification" if returned else "supported",
        "evidence_ids": refs,
        "duplicate_of": None,
        "explanation": "Check the source and scope.",
    }


def material() -> tuple[Row, Row, Row, Row]:
    rows: Row = {}
    evidence: Row = {}
    for k, section, ref, draft in [
        (C, "competitor_comparison", "peer", "这些游戏互相替代。"),
        (P, "pricing_and_promotions", PRICE_REF, "见已保存的报价。"),
        ("other", "game_profile", "game", "先前已核实的资料。"),
    ]:
        rows[k] = dict(
            unit_id=k,
            section=section,
            support=[ref],
            contrary=[],
            classification="observation",
            source_credits={},
            draft=draft,
        )
        evidence[ref] = dict(
            statement="Saved description.",
            model_allowed=True,
            web_allowed=True,
            pdf_allowed=True,
        )
    pub = {k: r for k, r in rows.items() if k != P}
    loc = {k: {"action": "retain", "section": r["section"]} for k, r in pub.items()}
    loc[P] = {"action": "exclude", "reason": "Check the source and scope."}
    final: Row = {
        "locations": loc,
        "decisions": {k: vote(r["support"], returned=k == P) for k, r in rows.items()},
        "reviewed_sha256": {
            k: passage_vote.duplicate_reading_digest(r) for k, r in pub.items()
        },
        "invalid": {},
    }
    return rows, evidence, pub, final


@pytest.mark.parametrize(
    "outcome",
    [
        "accept",
        "return",
        "withdraw",
        "wrong_receipt",
        "revoked",
        "restart",
        "changed_receipt",
        "continuation",
    ],
)
def test_same_archived_price_one_new_revision_and_one_independent_final(
    monkeypatch: pytest.MonkeyPatch,
    outcome: str,
) -> None:
    rows, evidence, pub, first = material()
    initial = deepcopy(first)
    final = {**first, "repair": {"first_final": first, "withdrawn": [P]}}
    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    original = original.model_copy(
        update={
            "report": original.report.model_copy(
                update={"report_id": repair.HIKE.report}
            )
        }
    )
    monkeypatch.setitem(repair.WORDINGS, 230, canonical_sha256(rows[C]["draft"]))
    monkeypatch.setattr(
        repair, "EVIDENCE", canonical_sha256({"peer": evidence["peer"]})
    )
    monkeypatch.setattr(
        repair, "PRICE_EVIDENCE", canonical_sha256({PRICE_REF: evidence[PRICE_REF]})
    )
    price = "该报价仅反映当时的记录。"
    monkeypatch.setattr(repair, "PRICE_WORDING", sha256(price.encode()).hexdigest())
    historical = next(n for n in prepublication_manifest.NODES if n.ordinal == 234)
    old = final_repair.revise(
        original, repair.HIKE.title, "zh-CN", historical, rows, rows, evidence, first
    )
    try:
        request = next(old)
        payload = json.loads(request.packet.wire["input"])
        settled = Answer(
            "bad" if outcome == "wrong_receipt" else request.packet.fingerprint,
            "historic",
            {
                "edition_sha256": payload["edition_sha256"],
                "changes": [
                    {"unit_id": P, "fields": [{"field": "text", "text": price + " "}]}
                ],
            },
        )
    finally:
        old.close()
    guard = Mock()
    nodes = repair.CONTINUATION if outcome == "continuation" else repair.NODES
    run = repair.simplified(
        original, rows, rows, evidence, pub, final, settled, guard, nodes=nodes
    )
    if outcome == "wrong_receipt":
        with pytest.raises(ValueError, match="settled price"):
            next(run)
        return
    step = next(run)
    assert step.ordinal == nodes[0].ordinal and [
        r["unit_id"] for r in json.loads(step.packet.wire["input"])["units"]
    ] == [C]
    if outcome == "revoked":
        guard.side_effect = PermissionError()
        with pytest.raises(PermissionError):
            run.send(
                Answer(
                    step.packet.fingerprint,
                    "new",
                    {
                        "edition_sha256": json.loads(step.packet.wire["input"])[
                            "edition_sha256"
                        ],
                        "changes": [{"unit_id": C, "fields": None}],
                    },
                )
            )
        return
    revised = "资料可用来对照玩法，无法证实商业替代关系。"
    decision = {
        "unit_id": C,
        "fields": None
        if outcome == "withdraw"
        else [{"field": "text", "text": revised}],
    }
    revision = Answer(
        step.packet.fingerprint,
        "resp_fixture_249",
        {
            "edition_sha256": json.loads(step.packet.wire["input"])["edition_sha256"],
            "changes": [decision],
        },
    )
    step = run.send(revision)
    if outcome in ("restart", "changed_receipt"):
        expected_request = step.packet.fingerprint
        run.close()
        node = repair.NODES[0]
        raw = {
            "id": revision.response_id,
            "status": "completed",
            "model": "gpt-6-luna",
            "metadata": {
                "gml_operation_id": str(node.operation),
                "gml_stage": "synthesis",
                "gml_request_sha256": revision.request_hash,
            },
            "output": [
                {
                    "type": "message",
                    "status": "completed",
                    "content": [
                        {"type": "output_text", "text": json.dumps(revision.value)}
                    ],
                }
            ],
        }
        row = Parent(
            ordinal=249,
            operation=node.operation,
            request=revision.request_hash,
            response=revision.response_id,
            observation=canonical_sha256(raw),
            parsed=canonical_sha256(revision.value),
            verdict="usable",
            next_ordinal=250,
        )
        until = datetime.now(UTC) + timedelta(minutes=5)
        history = History(
            owner=UUID(int=6),
            deadline=until,
            stopped=False,
            response_bound=False,
            report_id=repair.HIKE.report,
            lineage=repair.ROOT,
            parents=(row,),
        )
        persisted = History.model_validate_json(history.model_dump_json())
        resumed = repair.simplified(
            original, rows, rows, evidence, pub, final, settled, guard
        )
        factory = Mock()
        fresh_study = PairedFollowupStudy(factory, Mock())
        lookup = Mock()
        lookup.retrieve.return_value = (
            raw if outcome == "restart" else {**raw, "status": "failed"}
        )
        if outcome == "changed_receipt":
            with pytest.raises(ValueError, match="receipt differs"):
                fresh_study.replay_parents(resumed, persisted, until, lookup, guard)
            assert lookup.retrieve.call_count == 1
            return
        run, step = fresh_study.replay_parents(resumed, persisted, until, lookup, guard)
        assert step.packet.fingerprint == expected_request
        assert lookup.retrieve.call_count == 1
        assert lookup.retrieve.call_args.args[0] == revision.response_id
        factory.assert_not_called()
    assert step.ordinal == nodes[1].ordinal
    packet = json.loads(step.packet.wire["input"])
    offered = {r["unit_id"]: r for r in packet["units"]}
    assert offered[P]["draft"] == price and set(offered) == (
        {P} if outcome == "withdraw" else {C, P}
    )
    answers = {
        k: {
            "verdict": "revise_overstatement"
            if k == C and outcome == "return"
            else "accept_supported",
            "x": "Scope checked.",
            "e": r["support"],
        }
        for k, r in offered.items()
    }
    with pytest.raises(StopIteration) as done:
        run.send(
            Answer(
                step.packet.fingerprint,
                "review",
                {"edition_sha256": packet["edition_sha256"], "decisions": answers},
            )
        )
    visible, proof = done.value.value
    assert visible[P]["draft"] == price and (C in visible) == (
        outcome in ("accept", "restart", "continuation")
    )
    if C in visible:
        assert visible[C]["draft"] == revised
    assert visible["other"] == pub["other"] and first == initial
    assert proof["amendment"]["previous_final"] == final and P not in pub


def test_traditional_prior_is_bound_to_exact_wording_source_and_retained_destination(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows, evidence, pub, final = material()
    donor = deepcopy(pub)
    donor[C]["draft"] = "可對照玩法。現有資料無法證實商業替代關係。"
    previous = deepcopy(final)
    previous["reviewed_sha256"][C] = passage_vote.duplicate_reading_digest(donor[C])
    monkeypatch.setitem(repair.WORDINGS, 231, canonical_sha256(pub[C]["draft"]))
    monkeypatch.setitem(repair.WORDINGS, 224, canonical_sha256(donor[C]["draft"]))
    monkeypatch.setattr(
        repair, "EVIDENCE", canonical_sha256({"peer": evidence["peer"]})
    )
    kept, proof = repair.traditional(
        rows, rows, evidence, pub, final, donor, previous, evidence
    )
    assert (
        kept[C] == donor[C]
        and kept["other"] == pub["other"]
        and proof["amendment"]["basis"]["prior_review"] == 224
    )
    for delta in (
        {"statement": "New source text."},
        {"pdf_allowed": False},
        {"web_allowed": False},
    ):
        changed = {**evidence, "peer": {**evidence["peer"], **delta}}
        with pytest.raises(ValueError):
            repair.traditional(
                rows, rows, evidence, pub, final, donor, previous, changed
            )
    with pytest.raises(ValueError):
        repair.traditional(rows, rows, evidence, pub, final, pub, previous, evidence)
    with pytest.raises(ValueError):
        reading_amendment.apply_decisions(
            "zh-TW",
            rows,
            rows,
            pub,
            final,
            {C: {**donor[C], "contrary": ["unreviewed"]}},
            {C: vote(["peer"])},
            {},
            basis={},
        )


def test_legacy_donor_requires_the_replayed_independently_accepted_proposal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows, evidence, published, current = material()
    prior = deepcopy(current)
    del prior["reviewed_sha256"]
    prior["decisions"][C] = vote(["peer"], returned=True)
    prior["locations"][C] = {"action": "exclude", "reason": "Narrow the claim."}
    revised = {**rows[C], "draft": "可比較遊戲設計。現有資料無法證實商業替代關係。"}
    reviewed = {C: revised}
    donor, checked = final_repair.merge(
        rows,
        rows,
        prior,
        reviewed,
        {C: vote(["peer"])},
        {},
        {"requested": [C], "withdrawn": []},
    )
    original_proof = deepcopy(checked)
    monkeypatch.setitem(repair.WORDINGS, 231, canonical_sha256(published[C]["draft"]))
    monkeypatch.setitem(repair.WORDINGS, 224, canonical_sha256(revised["draft"]))
    monkeypatch.setattr(
        repair, "EVIDENCE", canonical_sha256({"peer": evidence["peer"]})
    )

    def reuse(historical: Row, replayed: Row | None) -> Row:
        kept, _ = repair.traditional(
            rows,
            rows,
            evidence,
            published,
            current,
            donor,
            historical,
            evidence,
            reviewed_proposals=replayed,
        )
        return kept

    assert reuse(checked, deepcopy(reviewed)) == {**published, C: revised}
    assert checked == original_proof and "reviewed_sha256" not in checked
    for wrong in (
        None,
        {},
        {C: {**revised, "draft": "Other wording"}},
        {C: {**revised, "reader_visible_source_credit": "Another author"}},
        {C: {**revised, "support": ["another"]}},
    ):
        with pytest.raises(ValueError, match="Prior decision"):
            reuse(checked, wrong)
    changes: tuple[Row, ...] = ({"accepted": []}, {"decisions": {C: vote(["other"])}})
    for change in changes:
        with pytest.raises(ValueError, match="Prior decision"):
            reuse({**checked, "repair": {**checked["repair"], **change}}, reviewed)
    with pytest.raises(ValueError, match="Prior decision"):
        reuse({**checked, "reviewed_sha256": {C: "0" * 64}}, reviewed)


def test_amending_comparison_keeps_one_independently_corrected_player_account() -> None:
    units, _, _, first = material()
    units["other"]["section"] = "player_feedback_themes"
    units["copy"] = {**units["other"], "unit_id": "copy", "section": "weaknesses"}
    rows = deepcopy(units)
    revisions: Row = {}
    for key in ("other", "copy"):
        rows[key]["draft"] = "Every player agrees."
        first["decisions"][key] = vote(["game"], returned=True)
        first["locations"][key] = {"action": "exclude", "reason": "Narrow scope."}
        first["reviewed_sha256"].pop(key, None)
        revisions[key] = {
            **rows[key],
            "draft": "I liked the short sessions.",
            "reader_visible_source_credit": "One Steam player (translated)",
        }
    published, final = final_repair.merge(
        units,
        rows,
        first,
        revisions,
        {k: vote(["game"]) for k in revisions},
        {},
        {"requested": list(revisions), "withdrawn": []},
    )
    for key, row in revisions.items():
        final["reviewed_sha256"][key] = passage_vote.duplicate_reading_digest(row)
    before = deepcopy((rows, published, final))
    change = {**rows[C], "draft": "可比較玩法，無法確認是否能互相替代。"}

    def apply(body: Row, prior: Row) -> tuple[Row, Row]:
        return reading_amendment.apply_decisions(
            "zh-TW",
            units,
            rows,
            body,
            prior,
            {C: change},
            {C: vote(["peer"])},
            {},
            basis={},
        )

    visible, amended = apply(published, final)
    assert visible == {C: change, "other": revisions["other"]}
    assert amended["locations"]["copy"] == {
        "action": "duplicate",
        "retained": "other",
        "section": "player_feedback_themes",
        "reading_sha256": final["reviewed_sha256"]["copy"],
    }
    assert before == (rows, published, final)

    for delta in (
        {"draft": "A different reading."},
        {"reader_visible_source_credit": "The publisher"},
        {"support": ["peer"]},
    ):
        with pytest.raises(ValueError):
            apply({**published, "other": {**revisions["other"], **delta}}, final)
    for field in ("digest", "vote", "location", "target", "scope"):
        changed = deepcopy(final)
        if field == "digest":
            changed["reviewed_sha256"].pop("copy")
        elif field == "vote":
            changed["repair"]["decisions"]["copy"] = vote(["peer"])
        elif field == "location":
            changed["locations"]["copy"].pop("reading_sha256")
        elif field == "target":
            changed["locations"]["copy"]["retained"] = "absent"
        else:
            changed["repair"]["accepted"].remove("copy")
        with pytest.raises(ValueError):
            apply(published, changed)


def test_dispatch_entry_requires_live_owner_and_closed_history_before_lookup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = UUID(int=6)
    monkeypatch.setattr(
        hike_reading_study, "OWNER_SHA256", sha256(str(owner).encode()).hexdigest()
    )
    from unittest.mock import MagicMock

    factory = MagicMock()
    study = PairedFollowupStudy(factory, Mock())
    until = datetime.now(UTC) + timedelta(minutes=5)
    ledger = factory.return_value.__enter__.return_value.paired_followup
    lookup = Mock()
    for slot in (*repair.BY_CASE, *repair.WINDOWS):
        with pytest.raises(ValueError, match="live grant"):
            next(study.initial_flow(owner, until, lookup, Mock(), {}, ordinal=slot))
    ledger.history.side_effect = [
        Mock(owner=owner, stopped=False, deadline=until, report_id=repair.HIKE.report),
        Mock(stopped=False),
        Mock(stopped=False),
    ]
    with pytest.raises(ValueError, match="closed report"):
        next(
            study.initial_flow(owner, until, lookup, Mock(), {}, ordinal=repair.PREVIEW)
        )
    ledger.reserve.assert_not_called()
    assert not lookup.mock_calls
    assert sum(n.reserve for n in repair.NODES) == 497_864_000
