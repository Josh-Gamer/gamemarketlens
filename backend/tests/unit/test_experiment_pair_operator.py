"""SC149 independent Operator checks. Synthetic records and mock SQL only."""

from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import UUID, uuid4, uuid5

import pytest
from sqlalchemy import Connection
from test_experiment_lookup_retry import _sources
from test_experiment_review_handoff import _grant
from test_experiment_sealed_carry import Study, sealed_case, sealed_ready

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.services.experiment_continuation import prepare
from game_market_intel.services.experiment_native_capacity import inventory
from tools.experiment_reference_basis import Opening
from tools.experiment_reference_claim import Claim, Unconfirmed
from tools.experiment_reference_operator import (
    Evidence,
    endorse,
    inspect_receipt,
    sealed_basis,
)
from tools.experiment_transfer import Transfer, sealed_inventory


@dataclass(frozen=True)
class Example:
    study: Study
    prior: Evidence
    authority: Evidence
    permits: tuple[UUID, ...]

    def previous(self) -> tuple[object, ...]:
        p = self.prior.expected
        books = self.study[1].sealed_books
        assert books
        return (
            p.request,
            p.owner,
            p.origin,
            p.ticket,
            *p.operations,
            p.old,
            p.seal,
            p.release,
            p.head,
            p.basis,
            p.rights,
            p.carry,
            p.expires,
            books.registration.order.rules.study,
            books.registration.targets[1].sample,
            self.permits,
        )


@pytest.fixture(scope="module")
def pair() -> Example:
    # Capture the exact decision behind the synthetic SC147 receipt.
    approvals: list[Evidence] = []

    def record(reg: Registration, link: Transfer, head: str) -> Evidence:
        grant = _grant(reg, link, head)
        approvals.append(grant)
        return grant

    with patch("test_experiment_sealed_restore._grant", record):
        case = sealed_case()
    (prior,) = approvals
    packet = case[3].target
    intent = packet.continuation
    assert intent and intent.sealed and prior.transfer
    permits = tuple(uuid4() for _ in range(8))
    link = replace(
        prior.transfer,
        sealed_of=intent.sealed.ticket,
        sealed_study=packet.order.rules.study,
        scoped_approval=prior.approval,
        sealed_inventory=inventory(frozenset(permits)),
        history=digest("old books"),
    )
    grant = _grant(packet, link, intent.sealed.binding(packet.seal))
    grant.check(packet)
    grant.fields()
    return Example(case, prior, grant, permits)


def test_closed_permits_are_only_metadata(pair: Example) -> None:
    books = pair.study[1].sealed_books
    assert books
    reg = books.registration
    reader = Mock(spec=Connection)
    with pytest.raises(PermissionError, match="read-only"):
        sealed_inventory(reader, reg)
    reader.execute.assert_not_called()
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    row = reader.execute.return_value.one_or_none
    row.return_value = pair.previous()
    assert sealed_inventory(reader, reg) == frozenset(pair.permits)
    query, fields = reader.execute.call_args.args
    assert set(query.compile().params) == fields.keys()
    assert fields["task"] == pair.prior.expected.ticket
    assert "d.sealed_pair" not in str(query)
    original = pair.previous()
    for bad in (
        None,
        (*original[:-1], pair.permits[:-1]),
        (*original[:-1], (*pair.permits[:-1], pair.permits[0])),
        (*original[:-2], uuid4(), pair.permits),
        (*original[:-3], uuid4(), *original[-2:]),
    ):
        row.return_value = bad
        with pytest.raises(PermissionError):
            sealed_inventory(reader, reg)


def test_new_decision_targets_only_the_second_sample(pair: Example) -> None:
    refs, current = sealed_ready(pair.study)
    grant = pair.authority
    pin = grant.expected
    link = grant.transfer
    assert link and current.prior.sealed_books
    assert current.prior.sealed_books.decision == link.scoped_approval
    source = _sources(pair.permits)
    first, lane = source.order.lanes
    assert lane.comparison_receipt is None
    assert lane.inventory_key == link.sealed_inventory
    opening = Opening(
        pair.study[0],
        current.prior,
        current.prefix,
        current.projections,
        source,
        Mock(decisions=refs),
        current.protocol,
        current.common,
        current.directory,
    )
    second = uuid4()

    def observe(ticket: UUID | None, op: UUID) -> None:
        with patch(
            "tools.experiment_reference_basis.evaluate", return_value=pin
        ) as run:
            observation = opening.observe(
                current.suffix,
                request=pin.request,
                approved=refs.key,
                binding=pin.head,
                basis=pin.basis,
                operation=op,
                day_used=0,
                ordinary=0,
                following=ticket,
            )
            fresh = run.call_args.args[2]
            assert fresh.sample == current.suffix.target.targets[1].sample
            assert fresh.slot == 1 and fresh.ticket == pin.ticket
            prepare(pair.study[0], refs, fresh)
            reviewed = replace(observation, transfer=link)
            reviewed.check(grant, current.prior.now)
            with pytest.raises(PermissionError):
                replace(reviewed, sealed_inventory=None).check(grant, current.prior.now)

    op = uuid5(second, "control-v1/1")
    observe(second, op)
    with pytest.raises(PermissionError):
        observe(None, op)
    with pytest.raises(PermissionError):
        observe(pin.ticket, uuid5(pin.ticket, "control-v1/1"))
    with pytest.raises(PermissionError):
        observe(second, uuid5(second, "control-v1/2"))
    for invalid in (
        {"comparison_receipt": digest("unexpected comparison receipt")},
        {"normal_ceiling": 23},
        {"issued": 7},
    ):
        source.order.lanes = (first, lane.model_copy(update=invalid))
        with pytest.raises(
            PermissionError, match="Different interrupted source inventory"
        ):
            observe(second, op)


def _row(value: object) -> Mock:
    result = Mock()
    result.scalar_one_or_none.return_value = value
    result.one_or_none.return_value = value
    return result


def test_independent_preflight_and_committed_marker(pair: Example) -> None:
    packet = pair.study[3].target
    grant = pair.authority
    decision = grant.expected
    link = grant.transfer
    actor = digest("operator")
    assert link and link.sealed_of and link.sealed_study
    reader = Mock(spec=Connection)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    reader.execute.return_value = _row(decision.basis)
    assert sealed_basis(reader, packet) == decision.basis
    virtual, params = reader.execute.call_args.args
    assert params["new_head"] == decision.head
    assert params["new_study"] == packet.order.rules.study
    assert set(virtual.compile().params) == params.keys()
    confirmed = (
        decision.ticket,
        link.previous,
        link.history,
        decision.request,
        decision.basis,
        decision.rights,
        decision.carry,
        actor,
        decision.expires,
        decision.head,
        True,
        True,
    )

    def read(
        claim: object,
        marker: object,
        basis: str = decision.basis,
        source: tuple[object, ...] = pair.previous(),
    ) -> bool:
        reader.reset_mock()
        reader.execute.side_effect = [
            _row(value) for value in (link.history, claim, source, marker, basis)
        ]
        return inspect_receipt(reader, grant, actor=actor)

    assert not read(None, None)
    history, pins = reader.execute.call_args_list[0].args
    assert "sealed-pair-history-v1" in str(history)
    assert "evaluation_key_orders" not in str(history)
    assert pins["previous"] == link.sealed_of
    assert pins["chain"][-2:] == [link.scoped_of, link.sealed_of]
    assert str(reader.execute.call_args.args[0]) == str(virtual)
    assert read(confirmed, (True,))
    for call in reader.execute.call_args_list:
        statement, fields = call.args
        assert set(statement.compile().params) == fields.keys()
    query, fields = reader.execute.call_args_list[1].args
    assert str(query).count("->>'sealed_pair'") == 2
    assert fields["sealed"] == link.sealed_of
    assert ":new_study" not in str(reader.execute.call_args.args[0])
    for claim, marker in (
        (None, (True,)),
        (confirmed, None),
        (confirmed, (False,)),
        ((link.sealed_of, *confirmed[1:]), (True,)),
    ):
        with pytest.raises(PermissionError):
            read(claim, marker)
    with pytest.raises(PermissionError):
        read(confirmed, (True,), digest("wrong actual basis"))
    with pytest.raises(PermissionError):
        read(None, None, source=(uuid4(), *pair.previous()[1:]))
    with pytest.raises(PermissionError):
        read(None, None, source=(*pair.previous()[:-1], (*pair.permits[1:], uuid4())))


def test_only_one_new_claim_after_closed_scoped_approval(
    pair: Example, tmp_path: Path
) -> None:
    packet = pair.study[3].target
    grant = pair.authority
    d = grant.expected
    chain = grant.transfer
    assert chain and chain.sealed_of and chain.scoped_approval
    for bad in (
        replace(chain, sealed_of=None),
        replace(chain, sealed_of=chain.scoped_of),
        replace(chain, sealed_study=d.ticket),
        replace(chain, sealed_inventory=None),
        replace(chain, scoped_approval=chain.recovery_approval),
        replace(chain, scoped_approval=d.key),
    ):
        with pytest.raises(PermissionError):
            bad.check(d)
    with pytest.raises(PermissionError):
        replace(grant, transfer=replace(chain, sealed_study=uuid4())).check(packet)
    with pytest.raises(PermissionError):
        replace(grant, transfer=pair.prior.transfer).check(packet)
    claim = Claim(packet, grant, digest("actor"), tmp_path)
    key = digest(["transfer-once-v1", str(d.owner), str(chain.previous)])
    for phase, ticket, approval in (
        ("recheck", chain.recheck_of, chain.prior_approval),
        ("resume", chain.resume_of, chain.recheck_approval),
        ("revisit", chain.revisit_of, chain.resume_approval),
        ("inherit", chain.rebound_of, chain.signed_approval),
        ("review", chain.review_of, chain.rebound_approval),
        ("verified", chain.recovery_of, chain.review_approval),
        ("scoped", chain.scoped_of, chain.recovery_approval),
    ):
        assert approval
        (tmp_path / (key + ".attempt")).write_bytes(approval.encode("ascii"))
        key = digest([phase + "-once-v1", key, str(ticket)])
    assert replace(claim, evidence=pair.prior)._key() == key
    path = tmp_path / (key + ".attempt")
    with pytest.raises(Unconfirmed):
        claim._key()
    path.write_bytes(digest("wrong old approval").encode("ascii"))
    with pytest.raises(Unconfirmed):
        claim._key()
    path.write_bytes(chain.scoped_approval.encode("ascii"))
    expected = digest(["sealed-pair-once-v1", key, str(chain.sealed_of)])
    assert claim._key() == expected != key
    assert path.read_bytes() == chain.scoped_approval.encode("ascii")
    operator = Mock(spec=Connection)
    at = packet.order.opens + timedelta(seconds=1)
    operator.exec_driver_sql.return_value.scalar_one.return_value = at
    operator.execute.return_value.scalar_one.return_value = True
    until = at + timedelta(seconds=7)
    endorse(operator, packet, grant, d, observed=at, audit_until=until)
    operator.execute.assert_called_once()
    sql, params = operator.execute.call_args.args
    assert "study_sealed_pair(" in str(sql)
    assert params["previous"] == chain.sealed_of != chain.previous
    assert params["history"] == chain.history
    assert params["audit_until"] == until
    assert params["destination"] == d.ticket
