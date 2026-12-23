"""Lookup inventory, unique local handoff and committed readback with mock SQL."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
import test_experiment_pair_operator as prior
from sqlalchemy import Connection
from test_experiment_review_handoff import _grant

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    LookupRetry,
    Registration,
)
from game_market_intel.services.experiment_native_capacity import inventory
from tools.experiment_reference_claim import Claim, Unconfirmed
from tools.experiment_reference_operator import Evidence, inspect_receipt
from tools.experiment_transfer import retry_inventory

pair = prior.pair


def _interruption(
    example: prior.Example, permits: tuple[UUID, ...]
) -> tuple[object, ...]:
    packet = example.study[3].target
    pin = example.authority.expected
    return (
        pin.request,
        pin.ticket,
        pin.release,
        pin.head,
        pin.basis,
        pin.rights,
        pin.carry,
        pin.expires,
        packet.order.rules.study,
        packet.targets[1].sample,
        uuid4(),
        permits,
        permits[-1],
    )


def test_read_only_registry_includes_the_unanswered_call(pair: prior.Example) -> None:
    books = pair.study[1].sealed_books
    assert books
    old = books.registration
    stopped = pair.study[3].target
    authority = digest("independent lookup risk")
    reader = Mock(spec=Connection)
    with pytest.raises(PermissionError, match="read-only"):
        retry_inventory(reader, old, stopped, authority)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    with pytest.raises(PermissionError):
        retry_inventory(reader, old, stopped, "0" * 64)
    with pytest.raises(PermissionError):
        retry_inventory(reader, stopped, old, authority)
    reader.execute.assert_not_called()
    permits = tuple(uuid4() for _ in range(6))
    record = _interruption(pair, permits)
    reader.execute.side_effect = [prior._row(pair.previous()), prior._row(record)]
    retry, ids = retry_inventory(reader, old, stopped, authority)
    assert ids == frozenset((*pair.permits, *permits))
    assert retry.sample == stopped.targets[1].sample
    assert retry.ticket == record[10] and retry.permit == permits[-1]
    assert retry.history == inventory(ids) and retry.authority == authority
    query, fields = reader.execute.call_args.args
    assert set(query.compile().params) == fields.keys()
    assert fields["prior_seal"] == stopped.seal and fields["destination"] is None
    assert "c.slot=47 THEN j.permit IS NULL" in str(query)
    for bad in (
        None,
        (*record[:8], uuid4(), *record[9:]),
        (*record[:9], uuid4(), *record[10:]),
        (*record[:11], permits[1:], permits[-1]),
        (*record[:11], (*pair.permits[:1], *permits[1:]), permits[-1]),
        (*record[:12], permits[0]),
    ):
        reader.execute.side_effect = [prior._row(pair.previous()), prior._row(bad)]
        with pytest.raises(PermissionError):
            retry_inventory(reader, old, stopped, authority)


def _successor(
    example: prior.Example, retry: LookupRetry, *, lookup_approval: str | None = None
) -> tuple[Registration, Evidence]:
    stopped = example.study[3].target
    link = stopped.continuation
    chain = example.authority.transfer
    assert link and link.sealed and chain
    targets = tuple(t.model_copy(update={"sample": uuid4()}) for t in stopped.targets)
    selections = tuple(
        item.model_copy(update={"sample": target.sample, "target": target.key})
        for item, target in zip(stopped.order.selections, targets, strict=True)
    )
    order = stopped.order.model_copy(
        update={
            "rules": stopped.order.rules.model_copy(update={"study": uuid4()}),
            "approval": digest(["new approval", lookup_approval]),
            "selections": selections,
        }
    )
    budget = stopped.budget.model_copy(
        update={
            "study": order.rules.study,
            "approval": order.approval,
            "scope": order.key,
            "samples": tuple(t.sample for t in targets),
        }
    )
    renewed = stopped.model_copy(
        update={
            "order": order,
            "scope": order.key,
            "targets": targets,
            "budget": budget,
            "continuation": link.model_copy(
                update={"ticket": uuid4(), "lookup_retry": retry}
            ),
        }
    )
    transfer = replace(
        chain,
        sealed_study=order.rules.study,
        sealed_inventory=retry.history,
        sealed_approval=example.authority.approval,
        lookup_retry=retry,
        lookup_approval=lookup_approval,
        history=digest(["updated history", lookup_approval]),
    )
    fresh = _grant(renewed, transfer, link.sealed.binding(renewed.seal))
    fresh.check(renewed)
    fresh.fields()
    return renewed, fresh


def test_retry_requires_first_attempt_and_its_own_readback(
    pair: prior.Example, tmp_path: Path
) -> None:
    stopped = pair.study[3].target
    books = pair.study[1].sealed_books
    assert books
    reader = Mock(spec=Connection)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    second = _interruption(pair, tuple(uuid4() for _ in range(6)))
    reader.execute.side_effect = [prior._row(pair.previous()), prior._row(second)]
    retry, _ = retry_inventory(
        reader, books.registration, stopped, digest("independent lookup risk")
    )
    packet, evidence = _successor(pair, retry)
    actor = digest("auditor")
    decision, chain = evidence.expected, evidence.transfer
    assert chain and chain.sealed_of
    with pytest.raises(PermissionError):
        replace(evidence, transfer=replace(chain, lookup_retry=None)).check(packet)
    for altered in (
        replace(chain, sealed_approval=None),
        replace(chain, sealed_approval=chain.scoped_approval),
        replace(chain, sealed_inventory=inventory(frozenset(pair.permits))),
    ):
        with pytest.raises(PermissionError):
            altered.check(decision)

    claim = Claim(packet, evidence, actor, tmp_path)
    key = digest(["transfer-once-v1", str(decision.owner), str(chain.previous)])
    for phase, ticket, approval in (
        ("recheck", chain.recheck_of, chain.prior_approval),
        ("resume", chain.resume_of, chain.recheck_approval),
        ("revisit", chain.revisit_of, chain.resume_approval),
        ("inherit", chain.rebound_of, chain.signed_approval),
        ("review", chain.review_of, chain.rebound_approval),
        ("verified", chain.recovery_of, chain.review_approval),
        ("scoped", chain.scoped_of, chain.recovery_approval),
        ("sealed-pair", chain.sealed_of, chain.scoped_approval),
    ):
        assert approval
        (tmp_path / (key + ".attempt")).write_bytes(approval.encode("ascii"))
        key = digest([phase + "-once-v1", key, str(ticket)])
    assert Claim(stopped, pair.authority, actor, tmp_path)._key() == key
    with pytest.raises(Unconfirmed):
        claim._key()
    prior_file = tmp_path / (key + ".attempt")
    prior_file.write_bytes(digest("wrong").encode("ascii"))
    with pytest.raises(Unconfirmed):
        claim._key()
    prior_file.write_bytes(pair.authority.approval.encode("ascii"))
    assert claim._key() == digest(["lookup-retry-once-v1", key]) != key
    assert prior_file.read_bytes() == pair.authority.approval.encode("ascii")

    confirmed = (
        decision.ticket,
        chain.previous,
        chain.history,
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

    transfer_history = chain.history

    def check(found: bool, interrupted: object) -> bool:
        reader.reset_mock()
        values = (
            transfer_history,
            confirmed if found else None,
            pair.previous(),
            interrupted,
            (True,) if found else None,
            decision.basis,
        )
        reader.execute.side_effect = [prior._row(v) for v in values]
        return inspect_receipt(reader, evidence, actor=actor)

    assert not check(False, second)
    assert check(True, second)
    for call in reader.execute.call_args_list:
        query, fields = call.args
        assert set(query.compile().params) == fields.keys()
    query, fields = reader.execute.call_args_list[1].args
    assert fields["lookup_retry"] is True
    assert str(query).count("->>'lookup_retry'") == 2
    _, bound = reader.execute.call_args_list[3].args
    assert bound["retry"] == retry.model_dump_json()
    assert bound["fresh"] == packet.seal
    for bad in (None, (uuid4(), *second[1:]), (*second[:10], uuid4(), *second[11:])):
        with pytest.raises(PermissionError):
            check(True, bad)
