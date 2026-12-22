"""Independent registration, live authority and receipt pins are all required."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Link
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.services.experiment_continuation import References, Use
from game_market_intel.services.experiment_evidence import Review
from game_market_intel.services.experiment_permissions import License
from game_market_intel.services.experiment_retained_sources import _rights
from game_market_intel.services.experiment_witness import (
    Authority,
    Receipt,
    Roster,
    Witness,
)
from tools.experiment_inventory_rights import _horizon, _issue

if TYPE_CHECKING:
    from test_experiment_bridge import NOW, service
    from test_experiment_custody import Consent, terms
else:
    from tests.unit.test_experiment_bridge import NOW, service
    from tests.unit.test_experiment_custody import Consent, terms


def test_retained_rights_do_not_renew_or_replace_the_old_license() -> None:
    bridge, _, _ = service()
    base = bridge.registration
    first = base.order
    live = terms(first)
    subject = base.targets[0]

    def issue(days: int, *, expired: bool = False) -> tuple[Registration, License]:
        offset = timedelta(days=days)
        order = first.model_copy(
            update={
                "rules": first.rules.model_copy(update={"study": uuid4()}),
                "opens": first.opens + offset,
                "closes": first.closes + offset,
            }
        )
        approved = Consent()
        approved.trial = base.trial
        approved(subject, order)
        license = approved.rights.model_copy(
            update={
                "source_terms": live.key,
                "valid_until": order.closes + timedelta(seconds=0 if expired else 60),
            }
        )
        item, *rest = order.selections
        chosen = (item.model_copy(update={"evidence_rights": license.key}), *rest)
        order = order.model_copy(update={"selections": chosen})
        return base.model_copy(update={"order": order, "scope": order.key}), license

    old, original = issue(0)
    new, current = issue(2)
    frozen = original.model_dump_json()
    past, now = _rights(live, (original, current), old, new, synthetic=True)
    assert original.model_dump_json() == frozen
    assert past.history.expires_at == original.valid_until < new.order.opens
    assert now.history.expires_at == current.valid_until > new.order.closes
    assert past.grants != now.grants and past.uses == now.uses
    # Cross-window reissue uses fresh rights after expiry of the earlier receipt.
    uses = tuple(
        Use(
            kind="projection" if i < 5 else "settled",
            position=i + 1,
            original=digest(["original", i]),
            permission=digest(["new-use", i]),
            purposes=current.purposes,
            valid_from=new.order.opens,
            right_end=current.valid_until,
            retention_end=current.valid_until,
            withdrawn=False,
        )
        for i in range(7)
    )
    checked = References(
        version="completed-prefix-v1",
        carry=digest("carry"),
        ticket=uuid4(),
        prefix=digest("prefix"),
        protocol=first.rules.review_protocol,
        common=digest("common"),
        directory=digest("directory"),
        cutoff=first.opens,
        opens=new.order.opens,
        closes=new.order.closes,
        uses=uses,
    )
    end = _horizon(live, past, now, checked, synthetic=True)
    assert end == current.valid_until
    records = tuple(
        EvidenceUse(
            key=f"fact-{i}",
            record=digest(["fact", i]),
            license_sha256=digest(["old", i]),
            control=frozenset({"review", "display", "export", "retain"}),
            candidate=frozenset({"review", "display", "export", "retain"}),
            valid_until=original.valid_until,
            revoked=False,
        )
        for i in range(39)
    )
    renewed = _issue(records, first.closes, checked, end, checked.key)
    assert len({i.license_sha256 for i in renewed}) == 39
    assert renewed == _issue(records, first.closes, checked, end, checked.key)
    for a, b in zip(records, renewed, strict=True):
        assert a.valid_until < checked.opens < checked.closes < b.valid_until
        assert a.record == b.record and a.license_sha256 != b.license_sha256
    for change in (
        {"withdrawn": True},
        {"right_end": checked.closes},
        {"retention_end": checked.closes},
        {"purposes": "storage-only"},
    ):
        blocked = checked.model_copy(
            update={"uses": (*uses[:-1], uses[-1].model_copy(update=change))}
        )
        with pytest.raises(PermissionError):
            _horizon(live, past, now, blocked, synthetic=True)
    short_term = live.policy.source_grants[0].model_copy(
        update={"expires_at": checked.closes}
    )
    lapsed = replace(
        live,
        policy=live.policy.model_copy(
            update={"source_grants": (short_term, *live.policy.source_grants[1:])}
        ),
    )
    with pytest.raises(PermissionError):
        _horizon(lapsed, past, now, checked, synthetic=True)
    stale = replace(
        now, history=now.history.model_copy(update={"retention_until": checked.closes})
    )
    with pytest.raises(PermissionError):
        _horizon(live, past, stale, checked, synthetic=True)
    for invalid in (
        None,
        (original, original),
        (current, original),
        (current, current),
    ):
        with pytest.raises((ValueError, PermissionError)):
            _rights(live, invalid, old, new, synthetic=True)
    bad, short = issue(2, expired=True)
    with pytest.raises(ValueError, match="license"):
        _rights(live, (original, short), old, bad, synthetic=True)
    invalid_use = live.private[0].model_copy(update={"model_text": False})
    withdrawn = replace(live, private=(invalid_use, *live.private[1:]))
    with pytest.raises(ValueError, match="license"):
        _rights(withdrawn, (original, current), old, new, synthetic=True)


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
