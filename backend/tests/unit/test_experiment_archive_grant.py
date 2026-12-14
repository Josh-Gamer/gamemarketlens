"""Legacy exposure is not a fresh attempt, spare capacity or issuer evidence."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
import test_experiment_bridge as historical
from test_experiment_incident import example

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_archive_grant import Continuity, project
from game_market_intel.services.experiment_authentication import is_request
from game_market_intel.services.experiment_incident import Incident, Readback
from game_market_intel.services.experiment_turn import Unconfirmed

if TYPE_CHECKING:
    from test_experiment_authentication import PATH
    from test_experiment_availability import END, NOW
    from test_experiment_lookup import ready, seal
else:
    from tests.unit.test_experiment_authentication import PATH
    from tests.unit.test_experiment_availability import END, NOW
    from tests.unit.test_experiment_lookup import ready, seal


def source(monkeypatch: pytest.MonkeyPatch) -> tuple[Incident, Readback, Continuity]:
    monkeypatch.setattr(historical, "NOW", NOW - timedelta(hours=5))
    event, _, archive = example()
    event = event.model_copy(update={"application": digest("shared")})
    view = archive.view
    evidence = Continuity(
        incident=event.key,
        application=event.application,
        deployment=digest(view.registration.deployment),
        credential=digest(["credential reference", 1]),
        owner=digest("separate decision maker"),
        statement=digest("owner configuration chronology"),
        reviewer=digest("security"),
        review=digest("independent comparison of old and current reference"),
        recorded=NOW - timedelta(minutes=1),
        verified=NOW,
        until=END,
        withdrawn=False,
    )
    return (
        event,
        replace(
            view,
            incident=event.key,
            approved=evidence.key,
            now=NOW,
            until=END,
        ),
        evidence,
    )


def test_one_legacy_marker_no_invented_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    event, view, proof = source(monkeypatch)
    original = project(event, view, proof, pinned=event.key)
    prior = original.opening()
    assert sum(is_request(e.phase) for e in prior.events) == 1
    assert prior.events[-1].receipt == event.key
    assert prior.events[-1].phase == "unknown"
    assert prior.events[-1].at == event.failed
    assert all(e.valid_until is None for e in prior.events)
    assert {e.at for e in prior.events[:2]} == {event.issued}
    store, release = ready(archived=original, account=view.trace.owner, attributed=True)
    assert release.baseline == prior
    assert store.sent == 0
    store.issue()
    seal(store)
    for phase in PATH[3:]:
        store.advance(phase)
    assert store.sent == 4
    assert store.state.journal.events[:3] == prior.events
    assert event.closure.unknown == 1 and not event.closure.reusable
    assert view.trace.receipts[-1].status is None
    assert view.records[0].binding() == view.custody[0]
    assert view.records[1].binding() == view.custody[1]
    with pytest.raises(Unconfirmed):
        store.advance("reserved")
    assert store.sent == 4


@pytest.mark.parametrize(
    "field",
    ["application", "incident", "deployment", "withdrawn", "until", "reviewer"],
)
def test_new_pin_cannot_repair_origin(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    event, view, proof = source(monkeypatch)
    wrong = {"withdrawn": True, "until": NOW, "reviewer": proof.owner}
    changed = proof.model_copy(update={field: wrong.get(field, digest("foreign"))})
    with pytest.raises(PermissionError):
        project(event, replace(view, approved=changed.key), changed, pinned=event.key)


def test_reject_different_read_or_ledger(monkeypatch: pytest.MonkeyPatch) -> None:
    event, view, proof = source(monkeypatch)
    with pytest.raises(PermissionError):
        project(event, view, proof, pinned=digest("later event"))
    with pytest.raises(PermissionError):
        project(event, replace(view, approved=event.key), proof, pinned=event.key)
    with pytest.raises(ValueError):
        project(event, replace(view, records=view.records[1:]), proof, pinned=event.key)
    changed = event.model_copy(update={"permit": UUID(int=1)})
    with pytest.raises(ValueError):
        project(changed, replace(view, incident=changed.key), proof, pinned=changed.key)


@pytest.mark.parametrize("field", ["owner", "reviewer", "credential", "account"])
def test_archive_is_not_a_business_permit(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    event, view, proof = source(monkeypatch)
    account = view.trace.owner
    if field == "account":
        account = UUID(int=account.int ^ 1)
    else:
        proof = proof.model_copy(update={field: digest("foreign")})
    origin = project(event, replace(view, approved=proof.key), proof, pinned=event.key)
    store, _ = ready(archived=origin, account=account)
    with pytest.raises(Unconfirmed):
        store.advance("reserved")
    assert store.sent == 0
    assert store.state.journal == origin.opening()


def test_archive_review_changes_without_rewriting_history(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    event, view, proof = source(monkeypatch)
    before = project(event, view, proof, pinned=event.key)
    later = NOW + timedelta(seconds=1)
    next_proof = proof.model_copy(
        update={"verified": later, "review": digest("new independent review")}
    )
    after = project(
        event,
        replace(view, now=later, approved=next_proof.key),
        next_proof,
        pinned=event.key,
    )
    assert before.opening() == after.opening()
    assert before.operation == after.operation
    assert before.evidence.key != after.evidence.key


@pytest.mark.parametrize("attributed", [True, False])
@pytest.mark.parametrize("field", ["statement", "review"])
def test_configuration_is_not_supplier_evidence(
    monkeypatch: pytest.MonkeyPatch, attributed: bool, field: str
) -> None:
    event, view, proof = source(monkeypatch)
    source_pin = digest(
        "owner statement" if attributed else "independent channel review"
    )
    proof = proof.model_copy(update={field: source_pin})
    origin = project(event, replace(view, approved=proof.key), proof, pinned=event.key)
    store, _ = ready(archived=origin, account=view.trace.owner, attributed=attributed)
    with pytest.raises(Unconfirmed):
        store.advance("reserved")
    assert store.sent == 0
