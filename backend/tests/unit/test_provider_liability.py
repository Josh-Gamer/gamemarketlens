"""Two distinct opening liabilities, one new synthetic business turn."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import Connection

from game_market_intel.api import bff_product_channel as products
from game_market_intel.api import bff_search_channel as searches
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_archive_grant import project
from game_market_intel.services.experiment_lookup import Release
from game_market_intel.services.experiment_quiescence import Attribution, alternative
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.services.provider_liability import DiscoveryGap, JointRisk

if TYPE_CHECKING:
    from test_experiment_archive_grant import source
    from test_experiment_authentication import PATH
    from test_experiment_lookup import ready, seal
    from test_experiment_turn import Memory
    from test_product_channel import sample as product
    from test_search_admission import sample as search
else:
    from tests.unit.test_experiment_archive_grant import source
    from tests.unit.test_experiment_authentication import PATH
    from tests.unit.test_experiment_lookup import ready, seal
    from tests.unit.test_experiment_turn import Memory
    from tests.unit.test_product_channel import sample as product
    from tests.unit.test_search_admission import sample as search


def paired(monkeypatch: pytest.MonkeyPatch) -> tuple[Memory, Release, JointRisk]:
    event, view, proof = source(monkeypatch)
    old = project(event, view, proof, pinned=event.key)
    store, original = ready(archived=old, account=view.trace.owner, attributed=True)
    assert "joint" not in original.model_dump()
    assert Release.model_validate_json(original.model_dump_json()).key == original.key
    d = original.decision
    gap = DiscoveryGap(
        version="discovery-cleanup-unconfirmed-v1",
        trial=digest("one trial"),
        parent=digest("closed ordinary request"),
        permit=digest("missing discovery reply"),
        accounting=digest("retained debit"),
        dispatched=old.issued - timedelta(days=2),
        recovery_recorded=old.issued - timedelta(days=1),
        parent_state="failed-closed",
        issuance="unknown",
        cleanup="unconfirmed",
        attribution="possibly-shared",
        maximum_nano=0,
    )
    joint = JointRisk(
        version="provider-joint-risk-v1",
        discovery=gap,
        study=event.key,
        application=event.application,
        deployment=original.case.request.deployment,
        account=original.case.account,
        owner=d.owner,
        decision=digest("owner decision covering both risks"),
        inventory=digest("independent gap inventory"),
        verified=proof.verified,
        expires=d.until,
        withdrawn=False,
    )
    review = store.turn.review
    assert review.capacity
    review = review.model_copy(
        update={
            "capacity": review.capacity.model_copy(update={"unknown": 2}),
            "exposures": (*review.exposures, joint.exposure(d.generation)),
        }
    )
    prior = store.turn.assignment
    ticket = prior.ticket.model_copy(update={"review": review.key})
    assignment = prior.model_copy(update={"ticket": ticket})
    release = original.model_copy(update={"joint": joint})
    result = alternative(
        release.population,
        release.baseline,
        release.observation,
        release.interval,
        release.case,
        expected=ticket.binding.key,
        current=release.case.key,
        deployments=release.population.key,
        exclusive=d.generation,
        head=release.baseline.key,
        at=store.state.at,
    )
    decision = d.model_copy(
        update={
            "assignment": assignment.key,
            "mandate": ticket.key,
            "acceptance": joint.acceptance(release),
            "impact": release.impact(result),
        }
    )
    release = release.model_copy(update={"decision": decision})
    store.turn = replace(
        store.turn, assignment=assignment, review=review, release=release
    )
    store.change(assignment=assignment.key, review=release.key)
    return store, release, joint


def test_separate_exposures_both_survive_one_turn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store, release, joint = paired(monkeypatch)
    store.issue()
    seal(store)
    for phase in PATH[3:]:
        store.advance(phase)
    assert store.sent == 4
    assert store.state.journal.events[:3] == release.baseline.events
    assert release.baseline.events[-1].phase == "unknown"
    study, normal = store.turn.review.exposures
    assert study.event == joint.study
    assert normal.event == joint.discovery.key
    assert {edge.resource for edge in normal.impacted} == {
        "application",
        "provider",
        "operation",
    }
    assert study.resolution == normal.resolution == "unresolved"
    assert release.decision.old_grants_at_risk == 25
    with pytest.raises(Unconfirmed):
        store.advance("reserved")
    assert store.sent == 4


@pytest.mark.parametrize(
    "field",
    [
        "application",
        "deployment",
        "account",
        "owner",
        "study",
        "expires",
        "verified",
        "withdrawn",
        "inventory",
        "permit",
        "dispatched",
    ],
)
def test_signed_but_wrong_pair(monkeypatch: pytest.MonkeyPatch, field: str) -> None:
    store, release, joint = paired(monkeypatch)
    if field in ("permit", "dispatched"):
        gap = joint.discovery.model_copy(
            update={
                field: release.original.ticket if field == "permit" else store.state.at
            }
        )
        wrong = joint.model_copy(update={"discovery": gap})
    else:
        changes = {
            "withdrawn": True,
            "verified": store.state.at + timedelta(days=1),
            "expires": store.state.at,
            "inventory": "0" * 64,
        }
        wrong = joint.model_copy(update={field: changes.get(field, digest("foreign"))})
    signed = release.decision.model_copy(
        update={"acceptance": wrong.acceptance(release)}
    )
    packet = release.model_copy(update={"joint": wrong, "decision": signed})
    with pytest.raises(PermissionError):
        wrong.check(packet, store.state.at)
    assert store.sent == 0


def test_no_silent_repin_or_stripping(monkeypatch: pytest.MonkeyPatch) -> None:
    store, release, joint = paired(monkeypatch)
    review = store.turn.review
    ticket = store.turn.assignment.ticket
    checks = release.baseline, ticket, review, store.state.at, 25, 4
    release.check(*checks)
    other = joint.model_copy(update={"inventory": digest("changed")})
    for value in (None, other):
        with pytest.raises(PermissionError):
            release.model_copy(update={"joint": value}).check(*checks)
    assert review.capacity
    a, b = review.exposures
    for pair in (
        (a,),
        (a, b, b),
        (a, a),
        (b, a),
        (a, b.model_copy(update={"resolution": "contained"})),
        (a, b.model_copy(update={"sensitive": True})),
        (a, b.model_copy(update={"evidence": a.evidence})),
        (a, b.model_copy(update={"isolation": digest("wrong cut")})),
    ):
        with pytest.raises(PermissionError):
            release._risks(review.model_copy(update={"exposures": pair}), ticket)
    for count in (None, 0, 1, 3):
        capacity = review.capacity.model_copy(update={"unknown": count})
        with pytest.raises(PermissionError):
            release._risks(review.model_copy(update={"capacity": capacity}), ticket)


def test_stop_all_issues_but_allow_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    store, _, _ = paired(monkeypatch)
    store.issue()
    seal(store)
    store.change(enabled=False)
    with pytest.raises(Unconfirmed):
        store.advance("validating")
    store.advance("cleanup")
    store.advance("revoking")
    store.advance("unknown")
    store.change(enabled=True, remaining=4)
    with pytest.raises(Unconfirmed):
        store.advance("reserved")
    assert store.sent == 2
    events = store.state.journal.events
    assert events[-1].phase == "unknown"

    # Simulate the same interruption on a different operation. This ticket
    # is unused, but its old assessment must not cover the new unknown.
    changed = {"operation": digest("another draw"), "mandate": digest("other")}
    suffix = tuple(e.model_copy(update=changed) for e in events[3:])
    journal = store.state.journal.model_copy(update={"events": events[:3] + suffix})
    store.state = store.state.model_copy(update={"journal": journal})
    store.change(cleanup=True, seal=None)
    with pytest.raises(Unconfirmed):
        store.advance("reserved")
    assert store.sent == 2


@pytest.mark.parametrize("field", ["decision", "inventory"])
def test_no_reusing_original_statement(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    store, release, joint = paired(monkeypatch)
    issuer = release.case.issuer
    assert isinstance(issuer, Attribution)
    wrong = joint.model_copy(update={field: issuer.statement})
    signed = release.decision.model_copy(
        update={"acceptance": wrong.acceptance(release)}
    )
    packet = release.model_copy(update={"joint": wrong, "decision": signed})
    with pytest.raises(PermissionError, match="Reused joint"):
        packet.check(
            release.baseline,
            store.turn.assignment.ticket,
            store.turn.review,
            store.state.at,
            25,
            4,
        )


def test_no_legacy_observation_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    _, _, joint = paired(monkeypatch)
    connection = Mock(spec=Connection)
    connection.in_transaction.return_value = True
    item, _, _, _ = product(monkeypatch)
    old = item.evidence
    spec = old.manifest
    clearance = spec.clearance.model_copy(update={"joint": joint})
    manifest = replace(
        spec,
        clearance=clearance,
        order=spec.order.model_copy(update={"clearance": clearance.key}),
    )
    manifest.verify()
    packet = old.model_copy(update={"manifest": manifest})
    names, _, _ = search(monkeypatch)
    with pytest.raises(Unconfirmed):
        products.witness(item.model_copy(update={"evidence": packet}))
    with pytest.raises(Unconfirmed):
        products.register_observation(
            connection,
            item.model_copy(update={"evidence": packet}),
            command=uuid4(),
            approved_sha256=digest("not used"),
        )
    with pytest.raises(Unconfirmed):
        searches.witness(names.model_copy(update={"evidence": packet}))
    with pytest.raises(Unconfirmed):
        searches.register_observation(
            connection,
            names.model_copy(update={"evidence": packet}),
            command=uuid4(),
            previous=uuid4(),
            result=digest("previous"),
            approved_sha256=digest("not used"),
        )
    connection.scalar.assert_not_called()
