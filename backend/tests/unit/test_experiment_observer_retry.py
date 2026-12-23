"""SC152 sealed history, no transfer of the expired proposal or its permits."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
import test_experiment_lookup_operator as lookup
import test_experiment_pair_operator as prior
from sqlalchemy import Connection
from test_experiment_lookup_retry import _retry, _sources

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    LookupRetry,
    ObserverRetry,
    Registration,
)
from game_market_intel.services.experiment_native_capacity import inventory
from game_market_intel.services.experiment_prefix_decision import interrupted_inventory
from tools.experiment_reference_claim import Claim, Unconfirmed
from tools.experiment_reference_operator import Evidence, inspect_receipt
from tools.experiment_transfer import observer_inventory, retry_inventory

pair = prior.pair


def _observer(
    retry: LookupRetry,
    permits: tuple[UUID, ...],
    prior_seal: str,
    sample: UUID | None = None,
) -> LookupRetry:
    observer = ObserverRetry(
        prior_seal=prior_seal,
        ticket=uuid4(),
        sample=sample or uuid4(),
        authority=digest("one observer decision"),
        proposal=digest("unsigned collection"),
        history=retry.history,
    )
    return LookupRetry(
        prior_seal=retry.prior_seal,
        ticket=retry.ticket,
        sample=retry.sample,
        permit=retry.permit,
        authority=retry.authority,
        history=inventory(frozenset(permits)),
        observer=observer,
    )


def _expired(
    packet: Registration,
    authority: Evidence,
    retry: LookupRetry,
    permits: tuple[UUID, ...],
) -> tuple[object, ...]:
    pin = authority.expected
    assert retry.observer and retry.observer.prior_seal == packet.seal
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
        retry.observer.ticket,
        permits,
        retry.observer.proposal,
    )


def test_observer_includes_original_gap_and_only_fourteen_new_calls() -> None:
    permits = tuple(uuid4() for _ in range(22))
    old = _retry(permits[:14])
    retry = _observer(old, permits, digest("SC151"))
    observer = retry.observer
    assert observer
    assert '"observer"' not in old.model_dump_json()
    assert observer.history == old.history
    assert retry.authority == old.authority and retry.permit == old.permit
    assert retry.history == interrupted_inventory(_sources(permits), retry)
    for missing in (permits[:8], permits[:14], permits[:-1], permits + (uuid4(),)):
        with pytest.raises(PermissionError):
            interrupted_inventory(_sources(missing), retry)
    source = _sources(permits)
    first, lane = source.order.lanes
    assert len(lane.remaining()) == 14 and lane.normal_ceiling == 36
    for ceiling in (28, 35, 37):
        different = lane.model_copy(update={"normal_ceiling": ceiling})
        source.order.lanes = (first, different)
        with pytest.raises(PermissionError):
            interrupted_inventory(source, retry)
    for bad in ({"sample": permits[1]}, {"ticket": permits[15]}):
        changed = retry.model_copy(update={"observer": observer.model_copy(update=bad)})
        with pytest.raises(PermissionError):
            interrupted_inventory(_sources(permits), changed)
    for delta in (
        {"ticket": old.permit},
        {"sample": old.ticket},
        {"ticket": observer.sample},
        {"ticket": UUID(int=0)},
        {"authority": old.authority},
        {"history": retry.history},
        {"prior_seal": old.prior_seal},
        {"proposal": "0" * 64},
    ):
        edited = observer.model_copy(update=delta)
        changed = retry.model_copy(update={"observer": edited})
        with pytest.raises(ValueError):
            LookupRetry.model_validate_json(changed.model_dump_json())


def test_readback_excludes_unsigned_results_and_spent_retries(
    pair: prior.Example, tmp_path: Path
) -> None:
    books = pair.study[1].sealed_books
    assert books
    old, stopped = books.registration, pair.study[3].target
    reader = Mock(spec=Connection)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    gap = lookup._interruption(pair, tuple(uuid4() for _ in range(6)))
    reader.execute.side_effect = [prior._row(pair.previous()), prior._row(gap)]
    base, permits = retry_inventory(reader, old, stopped, digest("original risk"))
    previous, approval = lookup._successor(pair, base)
    eight = tuple(uuid4() for _ in range(8))
    retry = _observer(
        base, (*permits, *eight), previous.seal, previous.targets[1].sample
    )
    observer = retry.observer
    assert observer and b'"observer"' not in previous.pack()
    closed = _expired(previous, approval, retry, eight)
    originals = (old, stopped, previous)
    reader.reset_mock()
    reader.exec_driver_sql.return_value.scalar_one.return_value = "off"
    with pytest.raises(PermissionError, match="read-only"):
        observer_inventory(reader, *originals, observer.authority)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    for denied in ("0" * 64, base.authority):
        with pytest.raises(PermissionError):
            observer_inventory(reader, *originals, denied)
    reader.execute.assert_not_called()

    def supply(*rows: object) -> None:
        reader.reset_mock()
        reader.execute.side_effect = [prior._row(v) for v in rows]

    supply(pair.previous(), closed, gap)
    observed, total = observer_inventory(reader, *originals, observer.authority)
    assert observed == retry and total == permits.union(eight)
    query, args = reader.execute.call_args_list[1].args
    assert set(query.compile().params) == args.keys()
    assert args["lookup"] == base.model_dump_json() and args["destination"] is None
    assert "released<=clock_timestamp()" in str(query)
    assert "evaluation_source_endorsements" in str(query)
    assert "c.issued" in str(query) and "j.cost_nano=0" in str(query)
    assert "interval '180 seconds'" in str(query)
    for bad in (
        None,
        (*closed[:8], uuid4(), *closed[9:]),
        (*closed[:9], uuid4(), *closed[10:]),
        (*closed[:11], eight[1:], closed[12]),
        (*closed[:11], (base.permit, *eight[1:]), closed[12]),
    ):
        supply(pair.previous(), bad, gap)
        with pytest.raises(PermissionError):
            observer_inventory(reader, *originals, observer.authority)

    packet, fresh = lookup._successor(pair, retry, lookup_approval=approval.approval)
    pin, chain = fresh.expected, fresh.transfer
    assert chain and packet.continuation and stopped.continuation
    original_positions = stopped.continuation.execution_positions
    assert packet.continuation.execution_positions == original_positions
    assert len(original_positions) == 23
    assert packet.budget.items == previous.budget.items
    assert Registration.model_validate_json(packet.pack()) == packet
    with pytest.raises(PermissionError):
        observer_inventory(reader, old, stopped, packet, digest("again"))
    for refused in (None, observer.authority, chain.sealed_approval, pin.key):
        with pytest.raises(PermissionError):
            replace(chain, lookup_approval=refused).check(pin)

    actor = digest("operator")
    claim = Claim(packet, fresh, actor, tmp_path)
    # Independent evidence of every earlier attempt is required on restart.
    key = digest(["transfer-once-v1", str(pin.owner), str(chain.previous)])
    for phase, ticket, receipt in (
        ("recheck", chain.recheck_of, chain.prior_approval),
        ("resume", chain.resume_of, chain.recheck_approval),
        ("revisit", chain.revisit_of, chain.resume_approval),
        ("inherit", chain.rebound_of, chain.signed_approval),
        ("review", chain.review_of, chain.rebound_approval),
        ("verified", chain.recovery_of, chain.review_approval),
        ("scoped", chain.scoped_of, chain.recovery_approval),
        ("sealed-pair", chain.sealed_of, chain.scoped_approval),
    ):
        assert receipt
        (tmp_path / (key + ".attempt")).write_bytes(receipt.encode("ascii"))
        key = digest([phase + "-once-v1", key, str(ticket)])
    (tmp_path / (key + ".attempt")).write_bytes(pair.authority.approval.encode("ascii"))
    prior_key = Claim(previous, approval, actor, tmp_path)._key()
    with pytest.raises(Unconfirmed):
        claim._key()
    mark = tmp_path / (prior_key + ".attempt")
    mark.write_bytes(pair.authority.approval.encode("ascii"))
    with pytest.raises(Unconfirmed):
        claim._key()
    mark.write_bytes(approval.approval.encode("ascii"))
    slot = digest(["observer-retry-once-v1", prior_key])
    assert claim._key() == replace(claim)._key() == slot != prior_key
    other, changed = lookup._successor(pair, retry, lookup_approval=approval.approval)
    assert Claim(other, changed, actor, tmp_path)._key() == slot

    confirmed = (
        pin.ticket,
        chain.previous,
        chain.history,
        pin.request,
        pin.basis,
        pin.rights,
        pin.carry,
        actor,
        pin.expires,
        pin.head,
        True,
        True,
    )
    for found in (False, True):
        supply(
            chain.history,
            confirmed if found else None,
            pair.previous(),
            closed,
            gap,
            (True,) if found else None,
            pin.basis,
        )
        assert inspect_receipt(reader, fresh, actor=actor) is found
        for call in reader.execute.call_args_list:
            query, args = call.args
            assert set(query.compile().params) == args.keys()
        query, args = reader.execute.call_args_list[1].args
        assert args["observer_retry"] and str(query).count("->>'observer_retry'") == 2
        _, newer = reader.execute.call_args_list[3].args
        _, older = reader.execute.call_args_list[4].args
        assert newer["retry"] == retry.model_dump_json()
        assert newer["fresh"] == packet.seal
        assert older["retry"] == base.model_dump_json()
        assert older["fresh"] == previous.seal
    for bad in (
        None,
        (uuid4(), *closed[1:]),
        (*closed[:10], uuid4(), *closed[11:]),
        (*closed[:12], digest("different proposal")),
    ):
        supply(chain.history, confirmed, pair.previous(), bad, gap)
        with pytest.raises(PermissionError):
            inspect_receipt(reader, fresh, actor=actor)
