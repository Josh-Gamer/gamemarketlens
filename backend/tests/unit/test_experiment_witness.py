"""Independent registration, live authority and receipt pins are all required."""

from dataclasses import replace
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.quality_pair.claim_graph import Link
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.services.experiment_evidence import Review
from game_market_intel.services.experiment_permissions import License
from game_market_intel.services.experiment_witness import (
    Authority,
    Receipt,
    Roster,
    Witness,
)

if TYPE_CHECKING:
    from test_experiment_bridge import NOW, service
    from test_experiment_custody import Consent, terms
else:
    from tests.unit.test_experiment_bridge import NOW, service
    from tests.unit.test_experiment_custody import Consent, terms


def test_permissions_are_per_target_and_lane() -> None:
    bridge, reads, _ = service()
    reg = bridge.registration
    order = reg.order
    rights: list[License] = []
    for item, target in zip(order.selections, reg.targets, strict=True):
        consent = Consent()
        consent.trial = reg.trial
        consent(target, order)
        rights.append(consent.rights.model_copy(update={"unseen": item.unseen}))
    assert len(rights) == 2
    chosen = tuple(
        item.model_copy(update={"evidence_rights": license.key})
        for item, license in zip(order.selections, rights, strict=True)
    )
    order = order.model_copy(update={"selections": chosen})
    budget = Budget.quoted(order, daily=reg.budget.daily)
    reg = reg.model_copy(update={"order": order, "scope": order.key, "budget": budget})
    approval = replace(
        bridge.approval,
        order=order.key,
        budget=budget.key,
        scope=replace(bridge.approval.scope, seal=reg.seal),
    )
    live = replace(bridge, registration=reg, approval=approval)
    terms_now = terms(order)
    roster = Roster.bind(live, terms_now, tuple(rights), synthetic=True)
    a, b = rights
    for wrong in ((b, a), (a, a), (a,), ()):
        with pytest.raises(ValueError):
            Roster.bind(live, terms_now, wrong, synthetic=True)
    with pytest.raises(ValueError, match="license"):
        Roster.bind(live, terms_now, tuple(rights), synthetic=False)
    first = Lookup.start(
        order, reg.targets[0], (), expected=order.key, owner=order.owner, at=NOW
    )
    scope = roster.scope(live, first)
    assert scope.permissions.license == a
    with pytest.raises(ValueError, match="custody"):
        roster.scope(live, first.model_copy(update={"target": reg.targets[1].key}))
    with pytest.raises(ValueError, match="roster"):
        roster.scope(bridge, first)
    task = Ticket(
        ticket=uuid4(),
        binding=first.key,
        lane=1,
        opens=first.opens,
        deadline=first.closes,
        stopped=None,
    )
    guard = Mock(spec=Authority)
    witness = Witness(live, roster, task, guard)
    assert (
        witness.matches(live, True)
        and not witness.matches(live, False)
        and not witness.matches(bridge, True)
    )
    witness.current()
    guard.active.assert_called_once_with(reg.seal, task)
    guard.active.side_effect = PermissionError("withdrawn")
    with pytest.raises(PermissionError):
        witness.current()
    with pytest.raises(ValueError, match="inactive"):
        replace(witness, ticket=task.model_copy(update={"stopped": NOW})).current()
    with pytest.raises(ValueError, match="inactive"):
        replace(witness, bridge=replace(live, clock=lambda: task.deadline)).current()
    assert not reads


def test_reject_injected_or_noncanonical_placement_review() -> None:
    review = Review(
        version="paired-placement-review-v1",
        policy="1" * 64,
        batch="2" * 64,
        sample="3" * 64,
        head="4" * 64,
        upstream="5" * 64,
        links=(Link(unit_id="claim-one", relation="observation", depends_on=()),),
    )
    receipt = Receipt(
        version="paired-reviewed-inventory-v2",
        registration="6" * 64,
        ticket=uuid4(),
        root="7" * 64,
        review=review,
        approval="8" * 64,
        frozen=NOW,
        proof="9" * 64,
        checksum="a" * 64,
    )
    data = receipt.model_dump_json().encode()
    pin = sha256(data).hexdigest()
    assert Receipt.read(data, pin) == receipt
    with pytest.raises(ValueError, match="different review"):
        Receipt.read(data, "a" * 64)
    extended = data + b" "
    with pytest.raises(ValueError, match="Noncanonical"):
        Receipt.read(extended, sha256(extended).hexdigest())
