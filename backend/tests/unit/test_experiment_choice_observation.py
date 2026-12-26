"""Exercise R6 rejection, disclosure and accounting with a synthetic service port."""

from __future__ import annotations

import json
import logging
from copy import copy, deepcopy
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest

from game_market_intel.research_reports.quality_pair import (
    experiment_panel_choice as choice,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    compare,
)
from game_market_intel.services import experiment_panel as panel
from game_market_intel.services import experiment_review as review
from game_market_intel.services import experiment_transmission as transport
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.services.experiment_panel_wire import BlindBudget
from game_market_intel.services.experiment_timing import Sample, monitor, transaction
from tools.verification import citation_panel_fixture as probe
from tools.verification.experiment_journal_audit import fixture

if TYPE_CHECKING:
    from test_experiment_panel_cell import _history
    from test_experiment_panel_choice import from_citation
    from test_experiment_panel_citation import _answer
    from test_experiment_panel_relations import linked_answer
    from test_experiment_panel_service import _Port
    from test_experiment_progress import POLICY
    from test_experiment_review import _reply
else:
    from tests.unit.test_experiment_panel_cell import _history
    from tests.unit.test_experiment_panel_choice import from_citation
    from tests.unit.test_experiment_panel_citation import _answer
    from tests.unit.test_experiment_panel_relations import linked_answer
    from tests.unit.test_experiment_panel_service import _Port
    from tests.unit.test_experiment_progress import POLICY
    from tests.unit.test_experiment_review import _reply

_MARKER = "synthetic-restricted-detail"


@dataclass(frozen=True, repr=False)
class _Ballot:
    before: _Port
    step: Action
    call: review.ReviewCall
    raw: Row

    def run(self, raw: Row, expected: str) -> _Port:
        # Each fault starts from an independent copy of the same synthetic prefix.
        port = copy(self.before)
        port.entries = port.entries.copy()
        port.rows = port.rows.copy()
        port.events = port.events.copy()
        port.checks = port.checks.copy()
        port.timeline = []
        port.wire = Mock()
        port.wire.create.return_value = raw
        port.reserve(self.step)
        reserved = compare(port.read(), self.step.proposal, POLICY)
        assert isinstance(reserved, Action) and reserved.kind == "reserved"
        result = transport.run(
            port,
            port.wire,
            reserved,
            0,
            POLICY,
            panel=port.panel,
            authorize=port.current,
            clock=port.clock,
            blind=BlindBudget(port.now, port.ticket.deadline),
        )
        assert result == expected
        port.wire.create.assert_called_once_with(
            self.step.proposal.operation, self.call.envelope(), 120
        )
        port.wire.retrieve.assert_not_called()
        return port

    def corrupt(self, assessment: str) -> Row:
        raw = deepcopy(self.raw)
        content = raw["output"][0]["content"][0]
        answer = json.loads(content["text"])
        items = answer["left"] or answer["right"]
        items[next(iter(items))] = {
            "empty": "",
            "siblings": {"alignment": "gap"},
            "assessment": assessment,
            "reason": _MARKER,
        }
        content["text"] = json.dumps(answer)
        return raw


@pytest.fixture(scope="module")
def ballots() -> tuple[_Ballot, ...]:
    """Inherit the sealed cell. A synthetic disagreement requires arbitration."""
    source = probe._original(uuid4(), uuid4())
    gap = timedelta(hours=1)
    prior = probe._projection(source, uuid4(), source.batch.closes + gap, ORDERED)
    old = prior.build()
    new = probe._projection(source, uuid4(), old.batch.closes + gap, CHOICE).build()
    rows = probe.ordered_rows(old, uuid4(), history="b" * 64)
    history, frames = _history(old, rows)
    target = replace(new, inherited=verify_cell(old, new, history, frames, POLICY))
    port = _Port(target, "normal")
    cases = []
    for pos in range(1, 7):
        journal = port.read()
        action = panel.advance(target, journal, POLICY)
        assert isinstance(action, Action) and action.proposal.position == pos
        if pos <= 3:
            assert action.kind == "skip"
            port.record(action)
            continue
        proposal = action.proposal
        req = proposal.request
        assert action.kind == "prepare" and req and req.nonce
        votes, _ = panel._recover(journal, target)
        call = review.prepare(
            target,
            votes,
            at=target.opened,
            pinned=target.key,
            request=proposal.proof,
            nonce=req.nonce,
            operation=proposal.operation,
            reserved=charges()[proposal.slot - 1],
            policy=POLICY,
        )
        packet = call.ask.packet
        assert packet.assignment.display.reviewer == target.reviewers[pos - 4]
        answer = linked_answer(packet.body, disagree=pos == 5)
        raw = _reply(call)
        raw.update(fixture(1)[1].bill)
        raw["id"] = f"resp_synthetic_choice_{pos}"
        raw["output"][0]["content"][0]["text"] = json.dumps(
            from_citation(_answer(packet, answer))
        )
        case = _Ballot(port, action, call, raw)
        cases.append(case)
        port = case.run(raw, "answered")
        valid = port.read().steps[-1]
        assert valid.reply and valid.reply.review_seal and not valid.reply.failure
    return tuple(cases)


@pytest.fixture(params=(0, 1, 2), ids=("first", "second", "arbiter"))
def ballot(ballots: tuple[_Ballot, ...], request: pytest.FixtureRequest) -> _Ballot:
    index: int = request.param
    return ballots[index]


@pytest.mark.parametrize(
    ("assessment", "rule", "family"),
    (
        # Both points and limits contradict absence. Preserve the first violation.
        ("absent/lost/none/1/false/", "panel_presence_absent_points", "panel_presence"),
        ("malformed", "panel_assessment", "panel_schema"),
        ("bogus/uncertain/none/0/false/", "panel_assessment", "panel_schema"),
        ("absent/other/none/1/false/", "panel_assessment", "panel_schema"),
        ("absent/kept/other/1/false/", "panel_assessment", "panel_schema"),
    ),
)
def test_first_rule_survives_logging_failure_and_settlement(
    ballot: _Ballot,
    caplog: pytest.LogCaptureFixture,
    assessment: str,
    rule: str,
    family: str,
) -> None:
    raw = ballot.corrupt(assessment)
    port = ballot.run(raw, "invalid")
    failed = port.read().steps[-1]
    assert failed.reply and failed.reply.failure
    assert failed.reply.failure.model_dump() == {"code": rule}
    assert failed.reply.value is None and failed.reply.review_seal is None
    assert _MARKER not in failed.reply.model_dump_json()
    assert failed.ledger.state == "invalid"
    assert failed.ledger.reconcile(POLICY) == (0, 15000)
    assert [m for m in caplog.messages if m.startswith("study_panel_rejected")] == [
        f"study_panel_rejected stage=model_result reason={family} "
        "settlement=not_attempted request_id=None"
    ]
    for private in (rule, _MARKER, raw["id"], ballot.call.ask.key):
        assert private not in caplog.text

    with patch.object(
        logging.getLogger(transport.__name__), "warning", side_effect=RuntimeError
    ) as down:
        silent = ballot.run(raw, "invalid")
    assert any(
        c.args[0].startswith("study_panel_rejected") for c in down.call_args_list
    )
    assert silent.read() == port.read()
    assert silent.timeline.count("settle") == 1
    assert silent.timeline.count("read_settlement") == 1


@pytest.mark.parametrize(
    ("change", "rule"),
    (
        ("location", "panel_location_format"),
        ("alignment", "panel_assessment"),
        ("root", "panel_missing_field"),
        ("blank", "panel_schema"),
        ("entry", "panel_missing_field"),
        ("sibling", "panel_missing_field"),
    ),
)
def test_syntax_before_content(ballot: _Ballot, change: str, rule: str) -> None:
    raw = (
        deepcopy(ballot.raw)
        if change == "blank"
        else ballot.corrupt("absent/lost/none/1/false/")
    )
    content = raw["output"][0]["content"][0]
    answer = json.loads(content["text"])
    row = next(iter((answer["left"] or answer["right"]).values()))
    if change == "location":
        row["empty"] = "broken"
    elif change == "alignment":
        row["siblings"]["alignment"] = "broken"
    elif change == "root":
        del answer["preference"]
    elif change == "blank":
        answer["reason"] = "  "
    elif change == "entry":
        del row["reason"]
    else:
        del row["siblings"]["alignment"]
    content["text"] = json.dumps(answer)
    result = ballot.call.observe(raw)
    assert result.failure and result.failure.code == rule
    assert result.failure.category == "format"
    assert result.state == "invalid" and result.actual == 15000
    assert not result.response and not result.seal_key


@pytest.mark.parametrize("fault", (RuntimeError, ValueError))
def test_internal_failure_keeps_usage_without_a_vote(
    ballot: _Ballot, fault: type[Exception]
) -> None:
    call = ballot.call
    valid = call.observe(ballot.raw)
    assert valid.actual == 15000 and valid.bill
    for owner, name, stage in (
        (choice, "decode", "decode"),
        (review, "validate", "validate"),
        (type(call.ask.packet), "seal", "seal"),
    ):
        with patch.object(owner, name, side_effect=fault(_MARKER)):
            result = call.observe(ballot.raw)
        assert result.failure and result.failure.category == "local_exception"
        assert result.failure.model_dump() == {"code": f"panel_{stage}_exception"}
        assert result.actual == valid.actual and result.bill == valid.bill
        assert result.state == "invalid" and not result.response and not result.seal_key


@pytest.mark.parametrize("change", ({"status": "queued"}, {"usage": {}}))
def test_unknown_precedes_ballot_diagnostics_and_keeps_hold(
    ballot: _Ballot, change: Row, caplog: pytest.LogCaptureFixture
) -> None:
    raw = {**ballot.corrupt("malformed"), **change}
    result = ballot.call.observe(raw)
    assert result.state == "unknown" and result.actual is None and result.bill is None
    assert result.failure is None and not result.response and result.seal_key is None
    port = ballot.run(raw, "unknown")
    step = port.read().steps[-1]
    assert step.state == "bound" and step.reply is None
    assert step.ledger.reconcile(POLICY) == (ballot.call.reserved, 0)
    assert port.timeline[-1] == "seen" and "settle" not in port.timeline
    assert _MARKER not in caplog.text and "study_panel_rejected" not in caplog.text


@pytest.mark.parametrize("committed", (False, True))
def test_rejection_then_lost_ack_and_failed_cleanup(
    ballots: tuple[_Ballot, ...],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    committed: bool,
) -> None:
    """Do not relabel an invalid vote or infer commit state from a disconnect."""
    case = ballots[0]
    raw = case.corrupt("absent/lost/none/1/false/")
    first = "panel_presence_absent_points"
    real_seen, real_complete = _Port.seen, _Port.complete
    findings: list[str] = []

    def lost(*args: Any) -> None:
        real_seen(*args)
        raise ConnectionError(_MARKER)

    def settle(*args: Any) -> str:
        findings.append(json.loads(args[-1])["failure"]["code"])
        try:
            if committed:
                with transaction("model_commit"):
                    real_complete(*args)
                    raise ConnectionError(_MARKER)
            with transaction("model_sql"):
                raise TimeoutError(_MARKER)
        except (ConnectionError, TimeoutError) as fault:
            raise RuntimeError(_MARKER) from fault
        raise AssertionError("Missing injected failure.")

    monkeypatch.setattr(_Port, "seen", lost)
    monkeypatch.setattr(_Port, "complete", settle)
    samples: list[Sample] = []
    reference = str(uuid4())
    with monitor(samples.extend, request_id=reference):
        port = case.run(raw, "unknown")
    assert case.step.proposal.slot == 27
    assert {entry[0] for entry in samples} == {24}
    assert port.position == 4 and port.timeline.count("match") == 1
    assert findings == [first]
    assert port.timeline.count("settle") == int(committed)
    step = port.read().steps[-1]
    if committed:
        assert step.reply and step.reply.failure and step.reply.failure.code == first
        assert step.reply.value is None and step.reply.review_seal is None
        assert step.ledger.reconcile(POLICY) == (0, 15000)
    else:
        assert not step.reply and step.state == "bound"
        assert step.ledger.reconcile(POLICY) == (case.call.reserved, 0)
    lines = [
        x for x in caplog.messages if x.startswith(("study_panel_", "study_model_"))
    ]
    rejected, seen, failed = lines
    assert "stage=model_result reason=panel_presence " in rejected
    assert "first_stop=model_seen " in seen
    assert "slot=24 " in seen and "slot=27 " not in caplog.text
    assert all(reference in line for line in lines)
    assert "first_stop=model_seen next_stop=model_settle " in failed
    assert ("stage=model_commit " if committed else "stage=model_sql ") in failed
    assert ("commit=unknown " if committed else "commit=not_attempted ") in failed
    assert "secondary=none" not in failed
    assert first not in caplog.text and _MARKER not in caplog.text
