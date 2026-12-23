"""Fresh, independently measured continuation statements, without model clients."""

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from unittest.mock import MagicMock, Mock
from uuid import uuid4, uuid5

import pytest
from test_experiment_prefix_decision import _case, _decision, _sources

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.services import experiment_reference_reader as rr
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_permissions import Terms
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL, Original
from game_market_intel.services.experiment_sequence import Slice, Statement
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_transfer import Window


def setup_reader(
    monkeypatch: pytest.MonkeyPatch,
    *,
    select: Callable[[SourceReview, datetime], str] | None = None,
) -> tuple[rr.Reader, MagicMock, rr.Reading]:
    event, citation, current = _case(monkeypatch)
    prior = current.prior
    old = prior.registration
    lookup = Lookup.start(
        old.order,
        old.targets[0],
        (),
        expected=old.scope,
        owner=old.order.owner,
        at=old.order.opens,
    )
    ticket = Ticket(
        ticket=current.prefix.ticket,
        lane=1,
        binding=lookup.key,
        opens=lookup.opens,
        deadline=lookup.closes,
        stopped=event.closure.stopped,
    )
    original = Original(
        Window(old, ticket, citation.original, citation.archived, event.batch),
        (digest(1), digest(2), digest(3)),
    )
    prefix = current.prefix.model_copy(
        update={"evaluation": digest([old.scope, original.reviewers])}
    )
    reg = current.suffix.target
    current = replace(current, prefix=prefix)
    citation = replace(
        citation, decisions=citation.decisions.model_copy(update={"prefix": prefix.key})
    )
    sources = _sources(event, current, reg.targets)
    if select:
        directory = select(sources, prior.now)
        current = replace(current, directory=directory)
        citation = replace(
            citation,
            decisions=citation.decisions.model_copy(update={"directory": directory}),
        )
        one, two = sources.live
        sources = replace(sources, live=(one, replace(two, generated=None)))
    grant = reg.continuation
    assert grant is not None
    from game_market_intel.services.experiment_carry import quote
    from game_market_intel.services.experiment_prefix_decision import terms

    amended = grant.model_copy(
        update={"terms": terms(citation), "allocation": sources.order.key}
    )
    reg = reg.model_copy(update={"continuation": amended})
    carry = quote(event, prior, reg, batch=event.batch)
    citation = replace(
        citation, decisions=citation.decisions.model_copy(update={"carry": carry.key})
    )
    current = replace(current, suffix=replace(current.suffix, target=reg))
    rights = citation.intersect(current, synthetic=True).key
    current = replace(current, approved=rights)
    decision = _decision((event, citation, current), uuid4())
    sealed = rr.Archive.model_validate(
        dict(
            version="reviewed-pair-archive-v1",
            request=decision.request,
            event=event,
            original=original,
            citation=citation,
            trace=prior.trace,
            records=prior.records,
            custody=prior.custody,
            ordinary=tuple(prior.ordinary[k] for k in prefix.operations),
            day=prior.day,
            prefix=prefix,
            projections=current.projections,
            rights=rights,
            carry=carry.key,
        )
    )
    restored = rr.Archive.model_validate_json(sealed.model_dump_json())
    assert restored == sealed
    at = prior.now
    first = Ticket(
        ticket=decision.ticket,
        binding=decision.head,
        lane=1,
        opens=reg.order.opens,
        deadline=reg.order.opens + timedelta(hours=3),
        stopped=None,
    )
    lane = Slice(first, (), (), decision.head, ())
    snapshot = Snapshot((lane,), (), {})
    b = MagicMock(spec=Bridge)
    b.registration = reg
    b.approval = Mock()
    b.permit = Mock()
    b.policy = prior.policy
    b.clock = Mock(return_value=at)
    b.factory = MagicMock()
    b.snapshot.return_value = snapshot
    evaluator = b.factory.return_value.__enter__.return_value.evaluation
    evaluator.terms.return_value = (b"synthetic", b"terms")
    monkeypatch.setattr(Terms, "read", lambda *_: citation.active)
    observed = rr.Reading(
        observed=at,
        decision=decision,
        used=0,
        ordinary=0,
        ticket=first.ticket,
        head=decision.head,
    )
    statement = Statement(reg.seal, reg.budget.key, current.suffix.day, {}, ())
    monkeypatch.setattr(rr, "independent", lambda *_: statement)
    body = json.loads(observed.model_dump_json())
    evaluator.reference.return_value = body
    return rr.Reader(b, restored, sealed.key, sources), evaluator, observed


@pytest.mark.parametrize("seconds", [60, 90])
def test_snapshot_uses_observation_time_and_earliest_expiry(
    monkeypatch: pytest.MonkeyPatch, seconds: int
) -> None:
    assert REFERENCE_TTL == timedelta(seconds=90)
    monkeypatch.setattr(rr, "REFERENCE_TTL", timedelta(seconds=seconds))
    reader, _, reading = setup_reader(monkeypatch)
    ticket = reader.bridge.snapshot().slices[0].ticket
    start = reading.observed
    end = start + timedelta(seconds=seconds)
    late = end - timedelta(microseconds=1)
    assert reading.horizon(ticket, reading.head, late) == end
    with pytest.raises(PermissionError):
        reading.horizon(ticket, reading.head, end)
    short = start + timedelta(seconds=30)
    earlier = ticket.model_copy(update={"deadline": short})
    assert reading.horizon(earlier, reading.head, start) == short
    with pytest.raises(PermissionError):
        reading.horizon(earlier, reading.head, short)
    grant = reading.decision.model_copy(update={"expires": short})
    restricted = reading.model_copy(update={"decision": grant})
    assert restricted.horizon(ticket, reading.head, start) == short
    with pytest.raises(PermissionError):
        restricted.horizon(ticket, reading.head, short)

    last = start.replace(hour=23, minute=59, second=30, microsecond=0)
    day_end = last + timedelta(seconds=30)
    after = day_end + timedelta(seconds=30)
    late_ticket = ticket.model_copy(update={"deadline": after})
    late_grant = reading.decision.model_copy(update={"expires": after})
    evening = reading.model_copy(update={"decision": late_grant, "observed": last})
    assert evening.horizon(late_ticket, evening.head, last) == day_end
    with pytest.raises(PermissionError):
        evening.horizon(late_ticket, evening.head, day_end)


def test_claim_read_after_independent_endorsement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, evaluator, observed = setup_reader(monkeypatch)
    decision, at = observed.decision, observed.observed
    body = json.loads(observed.model_dump_json())
    gate = reader.gate()
    live = reader.read()
    assert live.current.operation == uuid5(decision.ticket, "control-v1/3")
    assert live.current.slot == 3 and live.current.prior.until == at + REFERENCE_TTL
    assert gate._permission(live, at, None, synthetic=True) == decision
    assert evaluator.reference.call_count == 2
    snapshot = reader.bridge.snapshot()
    before = evaluator.reference.call_count
    statement, checked = reader.inspect(snapshot)
    assert statement.registration == live.current.suffix.target.seal
    assert checked == live and evaluator.reference.call_count == before + 1
    evaluator.cited.assert_not_called()
    evaluator.terms.assert_called()
    evaluator.apply.assert_not_called()
    for change in (
        {"head": digest("stale")},
        {"ticket": str(uuid4())},
        {"ordinary": True},
        {"observed": (at - REFERENCE_TTL).isoformat()},
        {"observed": (at + timedelta(seconds=1)).isoformat()},
        {"used": -1},
        {"extra": "sensitive synthetic value"},
        *(
            {"decision": body["decision"] | {name: digest("changed")}}
            for name in ("carry", "head", "rights", "seal", "old")
        ),
    ):
        evaluator.reference.return_value = body | change
        with pytest.raises((ValueError, PermissionError)):
            reader.read()
    evaluator.reference.return_value = body
    with pytest.raises(PermissionError):
        replace(reader, expected=digest("foreign")).read()
    monkeypatch.setattr(Terms, "read", lambda *_: None)
    with pytest.raises(PermissionError):
        reader.read()
