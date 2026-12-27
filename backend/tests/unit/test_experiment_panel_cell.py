"""Recover one intact historical cell, then replay both synthetic games."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Any
from unittest.mock import patch
from uuid import uuid4, uuid5

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Reply
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    OrderedEntry,
    OrderedHistory,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import CitedPanel
from game_market_intel.services import experiment_panel as panel
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.services.experiment_snapshot import Frame
from tools.verification import citation_panel_fixture as probe

if TYPE_CHECKING:
    from test_experiment_panel_bytes import _sdk_body
    from test_experiment_panel_choice import from_citation
    from test_experiment_panel_citation import _answer
    from test_experiment_panel_relations import linked_answer
    from test_experiment_progress import POLICY, Storage
else:
    from tests.unit.test_experiment_panel_bytes import _sdk_body
    from tests.unit.test_experiment_panel_choice import from_citation
    from tests.unit.test_experiment_panel_citation import _answer
    from tests.unit.test_experiment_panel_relations import linked_answer
    from tests.unit.test_experiment_progress import POLICY, Storage


def _history(
    old: CitedPanel, rows: dict[str, list[dict[str, Any]]]
) -> tuple[OrderedHistory, tuple[Frame, ...]]:
    frames: list[Frame] = []
    entries = []
    for i, point in enumerate(rows["evaluation_positions"]):
        operation = point["operation"]
        held = rows["evaluation_holds"][i]
        result = rows["evaluation_results"][i]
        response = sha256(held["response_id"].encode()).hexdigest()
        seal = None
        if i < 3:
            info = dict(
                study=old.batch.rules.study,
                owner=old.batch.owner,
                approval=old.batch.approval,
                operation=operation,
                sample=point["sample"],
                slot=point["slot"],
                request=point["request"],
                pin=point["pin"],
                issued=held["issued"],
                dispatched=held["dispatched"],
                response=response,
                state=result["state"],
                consumed=result["consumed"],
                evidence=result["evidence"],
                bill=result["bill"],
                postings=[
                    {k: v for k, v in posting.items() if k != "operation"}
                    for posting in rows["evaluation_postings"]
                    if posting["operation"] == operation
                ],
            )
            payload = json.loads(json.dumps(info, default=str))
            for offset in (1, 3):
                event = rows["evaluation_entries"][3 * i + offset]
                name = "cell_" + event["kind"]
                raw = event["content"]
                frames.append((name, 0, i + 1, payload, raw))
                if offset == 3:
                    seal = Reply.model_validate_json(raw).review_seal
        entries.append(
            OrderedEntry(
                operation=operation,
                request=point["request"],
                pin=point["pin"],
                response=response,
                paid=result["consumed"],
                evidence=result["evidence"],
                review_seal=seal,
            )
        )
    return OrderedHistory(
        study=old.batch.rules.study,
        binding=old.key,
        ticket=rows["evaluation_tickets"][0]["ticket"],
        seal=old.registration.seal,
        opened=old.opened,
        closed=rows["evaluation_decisions"][0]["decided"],
        decision=digest(["synthetic-history", old.key]),
        entries=tuple(entries),
    ), tuple(frames)


@pytest.mark.parametrize(
    ("protocol", "execution", "inline"),
    [
        (CITATION, None, False),
        (CHOICE, None, False),
        (CHOICE, digest(["new assignment"]), False),
        (CHOICE, digest(["new assignment"]), True),
    ],
    ids=["R5", "R6", "independent R6", "independent inline R6"],
)
def test_complete_cell_is_referenced_once_without_replaying_old_ballots(
    protocol: str,
    execution: str | None,
    inline: bool,
) -> None:
    source = probe._original(uuid4(), uuid4())
    before = source.batch.closes + timedelta(hours=1)
    prior = probe._projection(source, uuid4(), before, ORDERED).build()
    current = probe._projection(
        source, uuid4(), prior.batch.closes + timedelta(hours=1), protocol
    ).build()
    from game_market_intel.research_reports import blind_wire
    from game_market_intel.services import experiment_panel_preflight as preflight
    from game_market_intel.services import experiment_review

    # The service must size both sides without inheriting any old ballot.
    preview = probe._projection(
        source, uuid4(), prior.batch.closes + timedelta(minutes=15), protocol
    ).build()
    if execution is not None:
        old = current
        current = replace(current, execution=execution, inline=inline)
        preview = replace(preview, execution=execution, inline=inline)
        assert old.key != current.key
        assert replace(current).allocation() == current.allocation()
        for repeated in (*old.reviewers, "0" * 64):
            with pytest.raises(ValueError):
                replace(current, execution=repeated).allocation()
        with pytest.raises(ValueError):
            replace(prior, execution=execution).allocation()
    assert preview.inherited is None and preview.key != current.key
    with patch.object(
        preflight, "_blueprint", wraps=experiment_review._blueprint
    ) as prepared:
        report = preflight.measure(preview, uuid4(), POLICY)
    sizes = []
    for call in prepared.call_args_list:
        envelope = experiment_review._blueprint(*call.args).envelope()
        body = _sdk_body(envelope)
        blind_wire.require_body(blind_wire.request_body(envelope), body)
        sizes.append(len(body))
    assert len(sizes) == 66 and report.candidates == 33
    assert max(sizes) == report.largest <= report.limit == 524_288

    rows = probe.ordered_rows(prior, uuid4(), history="b" * 64)
    history, frames = _history(prior, rows)
    cell = verify_cell(prior, current, history, frames, POLICY)
    assert cell.result.inherited_plan == prior.cases[0].plan
    for altered in (
        frames[:-1],
        frames + frames[:1],
        (frames[1], *frames[1:]),
        ((*frames[0][:4], b"{}"), *frames[1:]),
    ):
        with pytest.raises(ValueError):
            verify_cell(prior, current, history, altered, POLICY)
    with pytest.raises(ValueError):
        verify_cell(current, prior, history, frames, POLICY)
    with pytest.raises(ValueError):
        verify_cell(
            prior,
            current,
            history.model_copy(update={"entries": history.entries[::-1]}),
            frames,
            POLICY,
        )

    target = replace(current, inherited=cell)
    store = Storage(target.batch, 0, target.key, registration=target.registration)
    store.ticket = store.ticket.model_copy(update={"opens": target.opened})
    store.now = target.opened
    with pytest.raises(ValueError):
        panel.advance(current, store.recover(), POLICY)
    with patch.object(
        preflight, "_blueprint", wraps=experiment_review._blueprint
    ) as checked:
        start = panel.advance(target, store.recover(), POLICY)
    assert [
        len(
            blind_wire.request_body(experiment_review._blueprint(*call.args).envelope())
        )
        for call in checked.call_args_list
    ] == sizes
    assert [call.args[2] for call in checked.call_args_list] == [
        uuid5(store.ticket.ticket, f"blind-v1/{pos}")
        for pos in range(4, 37)
        for _ in range(2)
    ]
    assert [
        call.args[1].packet.assignment.candidate for call in checked.call_args_list
    ] == ["left", "right"] * 33
    assert all(
        call.args[1].review_protocol == protocol for call in checked.call_args_list
    )
    if execution is not None:

        def roster(calls: Any) -> list[str]:
            return [
                call.args[1].packet.assignment.display.reviewer
                for call in calls.call_args_list
            ]

        members = roster(checked)
        assert members == roster(prepared)
        assert members[::2] == members[1::2]
        assert len(set(members).difference(prior.reviewers)) == 33
        if inline:
            legacy = replace(preview, inline=False)
            assert preview.key != legacy.key
            assert preview.allocation() != legacy.allocation()
            first = preview.cases[0].inputs.spec.sample
            assert preview.roster("first_visible", first, "en") == prior.reviewers
            previous: set[str] = set()
            for call in prepared.call_args_list:
                _, ask, *params = call.args
                display = ask.packet.assignment.display
                assert ask.inline is True
                previous.update(
                    legacy.roster(display.stage, ask.sample, display.language)
                )
                with pytest.raises(ValueError, match="Different ballot representation"):
                    experiment_review._blueprint(legacy, ask, *params)
            assert len(previous) == 33 and previous.isdisjoint(members)
            with pytest.raises(ValueError):
                replace(current, execution=None)
            with pytest.raises(ValueError):
                replace(prior, execution=execution, inline=True)
        other = replace(current, execution=digest(["changed draw"]))
        assert other.key != target.key
        with pytest.raises(ValueError):
            panel.advance(
                replace(target, execution=other.execution), store.recover(), POLICY
            )
    assert isinstance(start, Checkpoint) and start.kind == "panel"
    assert "cell_summary" not in json.loads(start.payload)
    assert store.spent == 0 and not store.rows
    store.mark(start)
    paid = 0
    for pos in range(1, 37):
        journal = store.recover()
        step = panel.advance(target, journal, POLICY)
        assert isinstance(step, Action) and step.proposal.position == pos
        if pos <= 3:
            assert step.kind == "skip" and step.proposal.request is None
            assert step.proposal.proof == history.reference(target.key, pos)
            store.record(step)
            assert not store.rows[-1].postings
            continue
        if step.kind == "skip":
            assert pos % 3 == 0
            store.record(step)
            continue
        req = step.proposal.request
        assert req and req.nonce
        expected = "ChoiceResponse" if protocol == CHOICE else "CitationResponse"
        assert req.envelope["text"]["format"]["name"] == expected
        votes, _ = panel._recover(journal, target)
        ask = target.advance(
            votes, expected=target.key, at=target.opened, nonce=req.nonce
        ).next_vote
        assert ask and ask.inline is inline and ask.key == step.proposal.proof
        assert ask.ordinal + 23 == step.proposal.slot
        if execution is not None:
            assert ask.packet.assignment.display.reviewer == members[(pos - 4) * 2]
            assert execution not in json.dumps(req.envelope)
            if pos == 4:
                # A new reviewer never occupies the inherited role.
                old_ask = replace(target, execution=None, inherited=None, inline=False)
                assert old_ask.key != target.key
                assert ask.packet.assignment.display.reviewer not in old_ask.reviewers
        if pos == 4:
            assert (
                ask.ordinal == 4 and ask.packet.assignment.display.language == "zh-CN"
            )
        answer = linked_answer(ask.packet.body, disagree=pos == 5)
        copy = _answer(ask.packet, answer)
        if protocol == CHOICE:
            copy = from_citation(copy)
        rid = f"resp_synthetic_cell_{pos}"
        context = digest(["private-context-v1", rid])
        case = next(c for c in target.cases if c.inputs.spec.sample == ask.sample)
        seal = ask.packet.seal(
            case.plan, answer, expected=ask.packet.key, context=context
        ).key
        store.record(step, rid, copy, seal, target)
        paid += 1
    finish = panel.advance(target, store.recover(), POLICY)
    assert isinstance(finish, Checkpoint) and finish.kind == "review"
    store.mark(finish)
    final = panel.advance(target, store.recover(), POLICY)
    assert isinstance(final, panel.Reviewed)
    assert len(final.history) == paid == 23
    assert len(final.assessment.skipped) == 10
    assert len(final.assessment.results) == 12
    assert final.assessment.results[0] == cell.result
    assert sum(r.inherited_plan is not None for r in final.assessment.results) == 1
    report = json.loads(finish.payload)
    assert set(cell.references) == set(report["inherited"])
    assert report["ballots"] == [r.model_dump(mode="json") for r in final.history]
    assert len(report["ballots"]) == paid
    assert not set(history.identities).intersection(r.operation for r in store.rows)
    assert all(key.encode() not in finish.payload for key in cell.identities)
    summary = report["cell_summary"]
    assert (summary["game"], summary["stage"], summary["language"]) == (
        1,
        "first_visible",
        "en",
    )
    assert summary["calls"] == 3 and summary["arbitration"]
    assert summary["relationship_dispute"]
    assert not summary["grade_or_preference_dispute"]
    assert summary["resolved_scores"] and not summary["review_pending"]
    assert summary["status"] == summary["alternative"]["outcome"]
    units = len(prior.cases[0].plan.inventory)
    for side in ("original", "alternative"):
        score = summary[side]
        assert score["denominator"] == 2 * units
        assert score["graded_units"] == score["initial_grade_agreement"] == units
        assert score["relations"]["initial_agreement"] == 0
    results = final.assessment.results
    duplicate = replace(results[1], inherited_plan=cell.result.inherited_plan)
    for bad in (results[:1], (cell.result, duplicate, *results[2:])):
        with pytest.raises(ValueError, match="Incomplete"):
            partial = replace(final.assessment, results=bad)
            panel._finish(target, replace(final, assessment=partial))
    recovered = store.recover()
    opening, closing = recovered.checkpoints
    assert finish.payload.count(b'"calls":3') == 1
    forged = finish.payload.replace(b'"calls":3', b'"calls":2')
    altered_closure = closing.model_copy(update={"content": forged})
    with pytest.raises(ValueError, match="Changed review closure"):
        panel.advance(
            target, replace(recovered, checkpoints=(opening, altered_closure)), POLICY
        )
