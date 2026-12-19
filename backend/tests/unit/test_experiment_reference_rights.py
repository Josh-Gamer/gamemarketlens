"""Finite use of completed work. No source request or grant issuance."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
import test_experiment_bridge as bridge
from test_experiment_continuation import Worker, ready
from test_experiment_custody import Consent

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.services.experiment_continuation import (
    Current,
    Unconfirmed,
    prepare,
    resume,
)
from game_market_intel.services.experiment_incident import Incident
from game_market_intel.services.experiment_reference_rights import Citation


@pytest.fixture
def history(monkeypatch: pytest.MonkeyPatch) -> tuple[Incident, Citation, Current]:
    return reference_context(monkeypatch)


def reference_context(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Incident, Citation, Current]:
    original = bridge.packet()
    order = original.order
    auth = Consent()
    auth.trial = original.trial
    auth(original.targets[0], order)
    auth.rights = auth.rights.model_copy(
        update={"valid_until": order.closes + timedelta(seconds=5)}
    )
    key = auth.rights.key
    first = order.selections[0].model_copy(update={"evidence_rights": key})
    order = order.model_copy(update={"selections": (first, *order.selections[1:])})
    budget = Budget.quoted(order, daily=original.budget.daily)
    source = original.model_copy(
        update={"order": order, "scope": order.key, "budget": budget}
    )
    monkeypatch.setattr(bridge, "packet", lambda: source)
    event, link, current = ready()
    prefix = current.prefix.model_copy(update={"rights": key})
    packet = Citation(
        order.owner,
        source.trial,
        auth.rights,
        auth.data,
        auth.data,
        digest("separate holder permission"),
        link.model_copy(update={"prefix": prefix.key}),
    )
    return event, packet, replace(current, prefix=prefix)


def test_active_rights_are_not_a_ticket(
    history: tuple[Incident, Citation, Current],
) -> None:
    event, packet, current = history
    review = packet.intersect(current, synthetic=True)
    assert current.prefix.fresh_until < packet.original.valid_until < review.opens
    assert len(review.uses) == len({u.permission for u in review.uses}) == 7
    assert review != packet.decisions
    with pytest.raises(PermissionError):
        packet.verify(current, synthetic=True)
    approved = replace(current, approved=review.key)
    with pytest.raises((PermissionError, ValueError)):
        packet.verify(approved)
    checked = packet.verify(approved, synthetic=True)
    claim = prepare(event, checked, approved)
    assert claim.operations == current.prefix.operations
    assert claim.slot == 3
    assert claim.until == current.prior.until


@pytest.mark.parametrize("index", range(7))
@pytest.mark.parametrize("field", ["right_end", "retention_end"])
def test_each_original_bounds_the_whole_window(
    history: tuple[Incident, Citation, Current], index: int, field: str
) -> None:
    event, packet, current = history
    stop = current.prior.now + timedelta(seconds=10)
    link = packet.decisions
    uses = list(link.uses)
    uses[index] = uses[index].model_copy(update={field: stop})
    bounded = replace(packet, decisions=link.model_copy(update={"uses": tuple(uses)}))
    review = bounded.intersect(current, synthetic=True)
    assert review.closes == stop
    approved = replace(current, approved=review.key)
    assert prepare(event, review, approved).until == stop
    stale = replace(approved, prior=replace(approved.prior, now=stop))
    with pytest.raises(PermissionError):
        bounded.verify(stale, synthetic=True)
    for changes in ({"permission": digest("changed")}, {"withdrawn": True}):
        items = uses.copy()
        items[index] = uses[index].model_copy(update=changes)
        swapped = link.model_copy(update={"uses": tuple(items)})
        changed = replace(packet, decisions=swapped)
        with pytest.raises(PermissionError):
            changed.verify(approved, synthetic=True)


@pytest.mark.parametrize("index", range(4))
def test_no_text_for_metrics_and_no_new_request_budget(
    history: tuple[Incident, Citation, Current], index: int
) -> None:
    _, packet, current = history
    active = packet.active
    policy = active.policy
    grants = list(policy.source_grants)
    stop = current.prior.now + timedelta(seconds=25)
    grants[index] = grants[index].model_copy(update={"expires_at": stop})
    limits = tuple(
        a.model_copy(update={"request_limit": 1, "byte_limit": 1})
        for a in active.allowances
    )

    def changed() -> Citation:
        now = policy.model_copy(update={"source_grants": tuple(grants)})
        return replace(packet, active=replace(active, policy=now, allowances=limits))

    assert changed().intersect(current, synthetic=True).closes == stop
    field = "model_metrics" if grants[index].stream == "itad" else "model_text"
    grants[index] = grants[index].model_copy(update={field: False})
    with pytest.raises(ValueError, match="Insufficient rights"):
        changed().intersect(current, synthetic=True)


def test_review_early_but_verify_only_during_the_window(
    history: tuple[Incident, Citation, Current],
) -> None:
    _, packet, current = history
    before = packet.decisions.opens - timedelta(microseconds=1)
    early = replace(current, prior=replace(current.prior, now=before))
    review = packet.intersect(early, synthetic=True)
    reviewed = replace(early, approved=review.key)
    with pytest.raises(PermissionError):
        packet.verify(reviewed, synthetic=True)
    start = replace(current.prior, now=review.opens)
    assert packet.verify(replace(reviewed, prior=start), synthetic=True) == review
    stale = replace(start, until=start.now)
    with pytest.raises(PermissionError):
        packet.verify(replace(reviewed, prior=stale), synthetic=True)


@pytest.mark.parametrize("field", ["storage", "export", "display"])
def test_lost_private_consent_even_under_the_same_policy(
    history: tuple[Incident, Citation, Current], field: str
) -> None:
    _, packet, current = history
    permissions = list(packet.active.private)
    permissions[2] = permissions[2].model_copy(update={field: False})
    reduced = replace(packet.active, private=tuple(permissions))
    with pytest.raises(ValueError, match="Insufficient rights"):
        replace(packet, active=reduced).intersect(current, synthetic=True)


def test_current_rights_require_positive_evidence(
    history: tuple[Incident, Citation, Current],
) -> None:
    _, packet, current = history
    policy = packet.active.policy
    for changes in (
        {"source_grants": policy.source_grants[1:]},
        {"source_grants": (*policy.source_grants, policy.source_grants[0])},
        {"expires_at": packet.decisions.opens},
        {"starts_at": packet.decisions.opens + timedelta(seconds=1)},
    ):
        active = replace(packet.active, policy=policy.model_copy(update=changes))
        with pytest.raises(PermissionError):
            replace(packet, active=active).intersect(current, synthetic=True)


@pytest.mark.parametrize("stream", ["igdb", "steam_store", "steam_reviews"])
def test_frozen_metrics_cannot_survive_a_text_only_grant(
    history: tuple[Incident, Citation, Current], stream: str
) -> None:
    _, packet, current = history
    private = tuple(
        u.model_copy(update={"model_metrics": False}) if u.stream == stream else u
        for u in packet.active.private
    )
    reduced = replace(packet, active=replace(packet.active, private=private))
    with pytest.raises(PermissionError):
        reduced.intersect(current, synthetic=True)


def test_recipient_replacement_and_missing_streams(
    history: tuple[Incident, Citation, Current],
) -> None:
    _, packet, current = history
    active = packet.active
    review = packet.intersect(current, synthetic=True)
    approved = replace(current, approved=review.key)
    for altered in (
        replace(packet, owner=uuid4()),
        replace(packet, trial=uuid4()),
        replace(packet, holder=packet.original.holder),
        replace(packet, holder=digest("another holder")),
        replace(packet, active=replace(active, private=active.private[::-1])),
        replace(packet, archived=replace(active, private=active.private[::-1])),
        replace(packet, active=replace(active, allowances=active.allowances[:-1])),
    ):
        with pytest.raises((PermissionError, ValueError)):
            altered.verify(approved, synthetic=True)


def test_revocation_at_reservation_does_not_issue_or_replay(
    history: tuple[Incident, Citation, Current],
) -> None:
    event, packet, current = history
    review = packet.intersect(current, synthetic=True)
    approved = replace(current, approved=review.key)

    class Restricted(Worker):
        def read(self) -> Current:
            rights = packet.active
            if self.claim:
                rights = replace(rights, private=())
            replace(packet, active=rights).verify(self.current, synthetic=True)
            return self.current

    worker = Restricted(approved)
    with pytest.raises(Unconfirmed):
        resume(event, review, worker)
    assert worker.claim and worker.sends == 0
    restart = Worker(approved, claim=worker.claim)
    with pytest.raises(Unconfirmed):
        resume(event, review, restart)
    assert restart.sends == 0 and restart.current.prior.records == current.prior.records
