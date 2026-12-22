"""Synthetic one-way failure receipts and authorized, in-memory diagnostics."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Packet
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    Failure,
    ReviewRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Reply,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    compare,
)
from game_market_intel.services.experiment_observation import (
    Recheck,
    recheck,
    recheck_key,
)
from game_market_intel.services.experiment_timing import Sample, monitor

if TYPE_CHECKING:
    from test_experiment_progress import POLICY
    from test_experiment_transmission import Server
else:
    from tests.unit.test_experiment_progress import POLICY
    from tests.unit.test_experiment_transmission import Server

PRIVATE = "untrusted-payload"
ORIGINAL = "a" * 40
REVIEW = "b" * 40


class Simulation(Server):
    def __init__(self, output: str = '{"received":1}', fault: str = "") -> None:
        super().__init__(fault)
        self.output = output
        self.raw: Row = {}

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.raw = super().handle(request).json()
        self.raw["output"][0]["content"][0]["text"] = self.output
        if self.fault == "provider":
            self.raw["status"] = "failed"
        return httpx.Response(200, json=self.raw)

    def complete(
        self, action: Action, identifier: UUID, bill: Row, document: bytes
    ) -> str:
        if self.fault == "before_save":
            raise TimeoutError(PRIVATE)
        return super().complete(action, identifier, bill, document)


def review(
    api: Simulation,
    current: Callable[[], tuple[str, datetime]] | None = None,
    *,
    book: Journal | None = None,
) -> Recheck:
    audit = book or api.read()
    deadline = api.s.now + timedelta(minutes=1)
    pin = recheck_key(audit, ORIGINAL, REVIEW, deadline)
    return recheck(
        audit,
        api.action.proposal,
        api.raw,
        POLICY,
        original_build=ORIGINAL,
        review_build=REVIEW,
        until=deadline,
        current=current or (lambda: (pin, api.s.now)),
    )


@pytest.mark.parametrize(
    ("text", "fault", "code"),
    [
        ("{}", "provider", "provider_terminal"),
        ("[1]", "", "structured_message"),
        ("[", "", "strict_json"),
        ('{"a":1,"a":2}', "", "strict_json"),
        ('{"received":"untrusted-payload"}', "", "schema"),
    ],
)
def test_completed_rejection_never_forgives_usage(
    text: str, fault: str, code: str
) -> None:
    api = Simulation(text, fault)
    assert api.invoke(api.action) == "invalid"
    book = api.read()
    step = book.steps[-1]
    refusal = step.reply
    assert refusal and refusal.value is None and refusal.failure
    assert refusal.failure.code == code and PRIVATE not in refusal.model_dump_json()
    assert step.ledger.reconcile(POLICY) == (0, 15000)
    result = review(api)
    assert result.result == "rejected" and result.spent == 15000
    assert result.original == result.current == refusal.failure
    assert PRIVATE not in repr(result)
    assert api.invoke(api.action) == "unknown"
    assert api.read() == book and api.calls == ["POST"]


@pytest.mark.parametrize(
    ("error", "category"),
    [
        (ReviewRejection("fields", PRIVATE), "format"),
        (ReviewRejection("citation", PRIVATE), "content"),
        (ReviewRejection("content", PRIVATE), "content"),
        (TypeError(PRIVATE), "local_exception"),
        (ValueError(PRIVATE), "unknown"),
    ],
)
def test_rejection_class_survives_lost_settlement_ack(
    error: Exception, category: str
) -> None:
    api = Simulation(fault="settle")
    with patch.object(Packet, "validate", side_effect=error):
        assert api.invoke(api.action) == "unknown"
        book = api.read()
        diagnostic = review(api)
        assert diagnostic.current and diagnostic.current.category == category
    step = book.steps[-1]
    assert step.ledger.state == "invalid"
    assert step.ledger.reconcile(POLICY) == (0, 15000)
    assert PRIVATE.encode() not in api.s.entries[-1].content
    # Reconfirm the very same body with a functional parser. No retroactive
    # settlement, admission, operator signature or answer is synthesized.
    result = review(api)
    assert result.result == "parsed_unapplied" and result.current is None
    assert result.original == diagnostic.original
    assert compare(book, api.action.proposal, POLICY) == Action(
        "failed", book.head, api.action.proposal
    )
    assert api.invoke(api.action) == "unknown"
    assert api.read() == book and api.calls == ["POST"]


@pytest.mark.parametrize(
    ("fault", "phase", "outcome", "settled"),
    [
        ("seen", "model_seen", "timeout", False),
        ("lost_proof", "model_seen_readback", "timeout", False),
        ("before_save", "model_settle", "timeout", False),
        ("settle", "model_settle", "timeout", True),
        ("wrong_cost", "model_settle_readback", "failed", True),
    ],
)
def test_write_ambiguity_and_unconfirmed_readback_are_separate(
    fault: str, phase: str, outcome: str, settled: bool
) -> None:
    api = Simulation("[]", fault)
    samples: list[tuple[Sample, ...]] = []
    with monitor(samples.append):
        assert api.invoke(api.action) == "unknown"
    assert len(samples) == 1 and PRIVATE not in repr(samples)
    assert (phase, outcome) in {(p, o) for _, p, _, o in samples[0]}
    book = api.read()
    assert (book.steps[-1].reply is not None) is settled
    assert api.invoke(api.action) == "unknown"
    assert api.read() == book and api.calls == ["POST"]


@pytest.mark.parametrize("fault", ["before_save", "seen", "lost_proof"])
def test_unsettled_response_never_creates_a_recheck_or_retry(fault: str) -> None:
    api = Simulation(fault=fault)
    assert api.invoke(api.action) == "unknown"
    book = api.read()
    assert book.steps[-1].reply is None
    assert book.steps[-1].ledger.postings[0].held_change > 0
    with pytest.raises(ValueError, match="No settled"):
        review(api)
    assert api.invoke(api.action) == "unknown"
    assert api.read() == book and api.calls == ["POST"]


def test_expired_revoked_cross_scope_changed_or_missing_material_is_refused() -> None:
    api = Simulation("[]")
    assert api.invoke(api.action) == "invalid"
    book = api.read()
    deadline = api.s.now + timedelta(minutes=1)
    pin = recheck_key(book, ORIGINAL, REVIEW, deadline)
    with pytest.raises(PermissionError):
        review(api, lambda: (pin, deadline))
    checks = iter([(pin, api.s.now), ("revoked", api.s.now)])
    with pytest.raises(PermissionError):
        review(api, lambda: next(checks))
    step = book.steps[-1]
    foreign = replace(step, ledger=step.ledger.model_copy(update={"owner": uuid4()}))
    with pytest.raises(PermissionError):
        review(api, lambda: (pin, api.s.now), book=replace(book, steps=(foreign,)))
    api.raw["added"] = PRIVATE
    with pytest.raises(ValueError, match="Unmatched response"):
        review(api)
    api.raw.clear()
    with pytest.raises(ValueError, match="Unmatched response"):
        review(api)
    assert api.read() == book and api.calls == ["POST"]


def test_legacy_rejection_is_reviewable_without_changing_the_original() -> None:
    api = Simulation("[]")

    def legacy(**kwargs: object) -> Reply:
        return Reply.model_validate({**kwargs, "failure": None})

    with patch("game_market_intel.services.experiment_observation.Reply", legacy):
        assert api.invoke(api.action) == "invalid"
    book = api.read()
    result = review(api)
    assert result.original is None and result.result == "rejected"
    assert result.current == Failure(code="structured_message")
    assert review(api) == result
    assert api.read() == book and api.calls == ["POST"]
    altered = replace(api.action.proposal, operation=uuid4())
    api.action = replace(api.action, proposal=altered)
    with pytest.raises(ValueError):
        review(api)
    assert api.read() == book and api.calls == ["POST"]


def test_old_serialization_and_failure_guard() -> None:
    api = Simulation("[]")
    assert api.invoke(api.action) == "invalid"
    step = api.read().steps[-1]
    assert step.reply
    old = step.reply.model_copy(update={"failure": None})
    raw = old.model_dump_json()
    assert '"failure"' not in raw
    assert Reply.model_validate_json(raw).model_dump_json() == raw
    old.check(step.ledger, old.remote.binding)
    with pytest.raises(ValidationError):
        Failure.model_validate({"code": PRIVATE})
    changes: tuple[Row, ...] = (
        {"failure": Failure(code="provider_terminal")},
        {"value": {}},
    )
    for change in changes:
        with pytest.raises(ValueError, match="Unbound failure"):
            step.reply.model_copy(update=change).check(step.ledger, old.remote.binding)
