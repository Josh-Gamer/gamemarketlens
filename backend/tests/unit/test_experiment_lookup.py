"""An impact assessment alone never authorizes a lookup or changes the old hold."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_lookup as exact
from game_market_intel.services import experiment_quiescence as cuts
from game_market_intel.services import experiment_turn as gate
from game_market_intel.services.experiment_availability import assess
from game_market_intel.services.experiment_token_custody import Scope
from game_market_intel.services.research_risk import Dependency, Exposure

if TYPE_CHECKING:
    from test_experiment_authentication import PATH, mandate
    from test_experiment_availability import END, register
    from test_experiment_quiescence import AFTER, fleet, proposal
    from test_experiment_slot_evidence import incident
    from test_experiment_turn import Memory

    from game_market_intel.services.experiment_archive_grant import ArchivedGrant
else:
    from tests.unit.test_experiment_authentication import PATH, mandate
    from tests.unit.test_experiment_availability import END, register
    from tests.unit.test_experiment_quiescence import AFTER, fleet, proposal
    from tests.unit.test_experiment_slot_evidence import incident
    from tests.unit.test_experiment_turn import Memory


def ready(
    *,
    changed_credential: bool = False,
    attributed: bool = False,
    late: bool = False,
    conflict: str = "",
    archived: ArchivedGrant | None = None,
    search_proof: str | None = None,
    account: UUID = UUID(int=1),
) -> tuple[Memory, exact.Release]:
    prior = incident() if archived is None else archived.opening()
    obs, interval, case = proposal()
    if archived:
        obs = obs.model_copy(update={"journal": prior.key})
        interval = interval.model_copy(update={"journal": prior.key})
        case = case.model_copy(update={"incident": prior.events[-1].receipt})
    purpose: Literal["exact-windows-base-lookup-v1", "ordinary-name-search-v1"] = (
        "ordinary-name-search-v1"
        if search_proof is not None
        else "exact-windows-base-lookup-v1"
    )
    game = None if search_proof is not None else 27
    identity = search_proof or digest("independent synthetic identity")
    original = mandate(1, register())
    credential = (
        case.request.credential if changed_credential else original.binding.credential
    )
    binding = case.request.model_copy(
        update={"subject": digest([purpose, game, identity]), "credential": credential}
    )
    if conflict == "drain":
        obs = obs.model_copy(update={"reviewer": binding.worker})
    if conflict == "capacity":
        interval = interval.model_copy(update={"reviewer": binding.worker})
    case = case.model_copy(
        update={
            "request": binding,
            "account": digest(str(account)),
            "drain": obs.key,
            "inventory": interval.key,
        }
    )
    when = AFTER + timedelta(seconds=int(late))
    if attributed:
        source = cuts.Attribution(
            basis="owner-attributed-email-v1",
            application=prior.application,
            owner=digest("separate decision maker"),
            recorded=when,
            statement=digest("owner statement"),
            withdrawn=False,
            conditions="no-additional-conditions",
        )
        case = case.model_copy(update={"issuer": source})
    members = fleet()
    impact = cuts.alternative(
        members,
        prior,
        obs,
        interval,
        case,
        expected=binding.key,
        current=case.key,
        deployments=fleet().key,
        exclusive=interval.fence,
        head=prior.key,
        at=when,
    )
    risk = Exposure(
        event=case.incident,
        kind="credential-grant",
        impacted=(
            Dependency(resource="operation", identity=prior.events[-1].operation),
            Dependency(resource="application", identity=prior.application),
            Dependency(resource="provider", identity=binding.provider),
            Dependency(resource="credential", identity=binding.credential),
        ),
        resolution="unresolved",
        finding=None,
        evidence=digest("actual marker"),
        likelihood="unknown",
        consequence="bounded",
        reversible=False,
        sensitive=False,
        maximum_nano=0,
        controlled=True,
        isolation=obs.fence,
    )
    book = register()
    cap = book.capacity
    assert cap
    cap = cap.model_copy(
        update={
            "active": None,
            "pending": 0,
            "reserved": 0,
            "inventory": interval.key,
            "verified": interval.through,
        }
    )
    book = book.model_copy(
        update={
            "capacity": cap,
            "exposures": (risk,),
            "authority": digest("new independent permission"),
        }
    )
    ticket = mandate(2, book).model_copy(update={"binding": binding, "opens": AFTER})
    assignment = gate.Assignment(
        account=account,
        fleet=fleet().key,
        generation=interval.fence,
        consumer=fleet().members[0],
        ticket=ticket,
    )
    decision = exact.Decision(
        purpose=purpose,
        game=game,
        identity_proof=identity,
        account=account,
        assignment=assignment.key,
        generation=assignment.generation,
        mandate=ticket.key,
        impact=digest(impact.model_dump(mode="json")),
        executor=binding.worker,
        owner=digest("separate decision maker"),
        acceptance=digest("independent bounded acceptance"),
        permission=ticket.admission,
        custody=digest("reviewed cleanup agent"),
        monitoring=digest("continuous monitor"),
        approved=AFTER,
        until=END,
        withdrawn=False,
        old_grants_at_risk=25,
        additional_unknown=1,
        max_http=4,
        maximum_nano=0,
    )
    release = exact.Release(
        decision=decision,
        population=fleet(),
        baseline=prior,
        original=archived or original,
        observation=obs,
        interval=interval,
        case=case,
    )
    store = Memory()
    store.state = store.state.model_copy(update={"at": when, "journal": prior})
    store.change(assignment=assignment.key, review=release.key)
    store.turn = gate.Turn(store, assignment, book, release)
    return store, release


def seal(store: Memory) -> None:
    ticket = store.turn.assignment.ticket
    op = ticket.binding.operation
    scope = Scope(
        account=store.turn.assignment.account,
        mandate=ticket,
        issue=digest([op, "issuing"]),
    )
    store.change(seal=gate.Seal(scope=scope.key, proof=digest("sealed"), until=END))


def test_frozen_cut_allows_exactly_one_turn_and_preserves_the_old_incident() -> None:
    store, release = ready()
    ticket = store.turn.assignment.ticket
    health = assess(
        ticket.binding,
        store.turn.review,
        expected=ticket.binding.key,
        current=ticket.review,
        at=AFTER,
        ceiling=25,
    )
    assert health.constraints == ("business-unverified", "capacity", "incident")
    store.issue()
    with pytest.raises(gate.Unconfirmed):
        store.advance("validating")
    seal(store)
    for phase in PATH[3:]:
        store.advance(phase)
    assert store.sent == 4 and store.state.control.remaining == 0
    assert store.state.journal.events[:3] == release.baseline.events
    assert store.state.journal.events[2].phase == "unknown"
    assert store.turn.review.exposures[0].resolution == "unresolved"
    store.change(remaining=4)
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    assert store.sent == 4


def test_revoke_requires_matching_custody_and_honors_emergency_cleanup() -> None:
    for bad in (
        {"scope": digest("foreign")},
        {"proof": "0" * 64},
        {"until": END + timedelta(seconds=1)},
        {"until": AFTER},
    ):
        store, _ = ready()
        store.issue()
        seal(store)
        receipt = store.state.control.seal
        assert receipt
        store.change(seal=receipt.model_copy(update=bad))
        store.advance("cleanup")
        with pytest.raises(gate.Unconfirmed):
            store.advance("revoking")
        assert store.sent == 1
    for sealed in (False, True):
        store, _ = ready()
        store.issue()
        if sealed:
            seal(store)
        store.change(enabled=False)
        store.advance("cleanup")
        store.state = store.state.model_copy(update={"at": END - timedelta(seconds=2)})
        store.advance("revoking")
        assert store.sent == 2
        store.advance("unknown")
        with pytest.raises(gate.Unconfirmed):
            store.advance("revoking")


def test_source_expiry_applies_even_if_sealing_failed() -> None:
    store, _ = ready()
    store.advance("reserved")
    store.advance("issuing")
    deadline = AFTER + timedelta(seconds=1)
    store.turn.record(store.state.key, "granted", digest("grant"), until=deadline)
    store.advance("cleanup")
    store.state = store.state.model_copy(update={"at": deadline})
    with pytest.raises(gate.Unconfirmed):
        store.advance("revoking")
    assert store.sent == 1


def test_control_requires_explicit_current_permission_and_cut() -> None:
    # The normal control digest may not authorize this special release.
    store, release = ready()
    store.change(review=store.turn.review.key)
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    store.turn = replace(store.turn, release=None)
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    assert not store.sent and store.state.journal == release.baseline


def test_changed_evidence_or_scope_rejected_even_if_control_republished() -> None:
    store, basis = ready()
    d = basis.decision
    assert d.game is not None
    for update in (
        {"withdrawn": True},
        {"game": d.game + 1},
        {"owner": d.executor},
        {"executor": digest("other")},
        {"owner": basis.case.security_reviewer},
        {"assignment": digest("other")},
        {"account": UUID(int=2)},
        {"acceptance": basis.case.issuer},
        {"acceptance": basis.case.incident},
        {"acceptance": basis.observation.monitoring},
        {"acceptance": d.permission},
        {"monitoring": d.identity_proof},
        {"custody": "0" * 64},
        {"generation": digest("another deployment")},
        {"impact": digest("different cut")},
        {"until": END - timedelta(seconds=1)},
    ):
        changed = basis.model_copy(update={"decision": d.model_copy(update=update)})
        store.turn = replace(store.turn, release=changed)
        store.change(review=changed.key)
        with pytest.raises(gate.Unconfirmed):
            store.advance("reserved")
    assert store.sent == 0 and store.state.journal == basis.baseline


def test_live_withdrawal_before_handoff_permits_only_independent_cleanup() -> None:
    store, _ = ready()
    store.issue()
    seal(store)
    store.after = lambda: store.change(review=digest("withdrawn"), enabled=False)
    with pytest.raises(gate.Unconfirmed):
        store.advance("validating")
    store.after = None
    assert store.sent == 1 and store.state.control.remaining == 2
    with pytest.raises(gate.Unconfirmed):
        store.advance("querying")
    store.advance("cleanup")
    store.advance("revoking")
    store.advance("closed")
    assert store.sent == 2 and store.state.control.remaining == 1


@pytest.mark.parametrize("conflict", ["drain", "capacity"])
def test_live_worker_cannot_certify_its_own_fence(conflict: str) -> None:
    store, _ = ready(conflict=conflict)
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    assert not store.sent


def test_owner_attribution_cannot_replace_an_independent_decision() -> None:
    store, release = ready(attributed=True)
    owner = release.case.issuer
    assert isinstance(owner, cuts.Attribution)
    store.advance("reserved")
    for evidence in (owner.statement, owner.key):
        store, release = ready(attributed=True)
        d = release.decision.model_copy(update={"acceptance": evidence})
        changed = release.model_copy(update={"decision": d})
        store.turn = replace(store.turn, release=changed)
        store.change(review=changed.key)
        with pytest.raises(gate.Unconfirmed):
            store.advance("reserved")
    store, _ = ready(attributed=True, late=True)
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")


def test_original_operation_and_shared_credential_must_match() -> None:
    # Both records deliberately agree on the new credential alone.
    store, release = ready(changed_credential=True)
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    assert store.sent == 0 and store.state.journal == release.baseline
    store, release = ready()
    wrong = release.model_copy(update={"original": mandate(3, register())})
    store.turn = replace(store.turn, release=wrong)
    store.change(review=wrong.key)
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    assert not store.sent


def test_lost_issue_or_new_occupancy_cannot_be_overridden() -> None:
    # A different quota must prevent a send even with the same decision.
    store, _ = ready()
    store.advance("reserved")
    store.change(remaining=3)
    with pytest.raises(gate.Unconfirmed):
        store.advance("issuing")
    store.change(remaining=4)
    store.advance("issuing")
    store.advance("unknown")
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    assert store.sent == 1
