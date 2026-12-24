"""SC156/158/159. Closed registrations supply no new calls or approvals."""

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
import test_experiment_dispatch_probe as dispatch
import test_experiment_dispatch_transfer as prior
import test_experiment_pair_operator as original
from test_experiment_review_handoff import _grant

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    LookupRetry,
)
from game_market_intel.storage.postgresql import (
    operator_history,
    registered_history,
    seal_history,
)
from game_market_intel.storage.postgresql.operator_recovery_catalog import (
    CONTRACT as OPERATOR,
)
from game_market_intel.storage.postgresql.registered_recovery_catalog import CONTRACT
from game_market_intel.storage.postgresql.seal_recovery_catalog import CONTRACT as SEAL
from game_market_intel.storage.postgresql.standing_extension_catalog import (
    CONTRACT as EXTENDED,
)
from tools import experiment_comparison_transfer as comparison
from tools import experiment_transfer as transfer
from tools.experiment_reference_claim import Claim, Unconfirmed, _matches
from tools.experiment_source_probe import SourceProbe, fence_lease_seconds
from tools.experiment_source_timing import SourceObserver

pair = prior.pair
candidates = prior.candidates
case = prior.case
probe = dispatch.probe


def _successor(probe: SourceProbe, catalog: str) -> SourceProbe:
    p, chain = probe.packet, probe.authority.transfer
    link = p.continuation
    assert link and link.lookup_retry and link.sealed and chain
    field = {OPERATOR: "operator_retry", SEAL: "seal_retry"}.get(
        catalog, "registered_retry"
    )
    retry = link.lookup_retry.model_copy(update={field: p.seal})
    new_link = link.model_copy(update={"lookup_retry": retry, "ticket": uuid4()})
    new = p.model_copy(update={"continuation": new_link})
    handoff = replace(
        chain,
        lookup_retry=retry,
        registered_approval=chain.registered_approval or probe.authority.approval,
        operator_approval=(
            probe.authority.approval if catalog == OPERATOR else chain.operator_approval
        ),
        seal_approval=probe.authority.approval if catalog == SEAL else None,
        history=digest(["history", new.seal]),
    )
    grant = _grant(new, handoff, link.sealed.binding(new.seal))
    return replace(probe, packet=new, authority=grant, catalog=catalog)


type Successors = tuple[SourceProbe, SourceProbe]


@pytest.fixture(scope="module", params=(CONTRACT, EXTENDED, OPERATOR, SEAL))
def successors(request: pytest.FixtureRequest, probe: SourceProbe) -> Successors:
    previous = probe
    if request.param in (OPERATOR, SEAL):
        previous = _successor(probe, CONTRACT)
    if request.param == SEAL:
        previous = _successor(previous, OPERATOR)
    return previous, _successor(previous, request.param)


def test_one_more_seal_and_no_new_permits(successors: Successors) -> None:
    probe, registered = successors
    p = registered.packet
    field = "registered_retry"
    if p.operator_retry:
        field = "seal_retry" if p.seal_retry else "operator_retry"
    prior_link, current = probe.packet.continuation, p.continuation
    assert current and prior_link and prior_link.lookup_retry and current.lookup_retry
    old, now = prior_link.lookup_retry, current.lookup_retry
    assert now.pins == old.pins | {probe.packet.seal}
    assert now.identities == old.identities
    assert p.dispatch_retry == probe.packet.dispatch_retry != p.registered_retry
    if p.operator_retry:
        assert p.registered_retry == probe.packet.registered_retry
    if p.seal_retry:
        assert p.operator_retry == probe.packet.operator_retry
    assert getattr(p, field) == probe.packet.seal
    assert p.comparison == probe.packet.comparison and p.effective_path(2) == ()
    assert field.encode() not in probe.packet.pack()
    assert now.model_dump_json(exclude={field}) == old.model_dump_json()
    assert LookupRetry.model_validate_json(now.model_dump_json()) == now
    for key in ("0" * 64, *old.pins):
        with pytest.raises(ValueError):
            LookupRetry.model_validate_json(
                now.model_copy(update={field: key}).model_dump_json()
            )
    for missing in (
        "dispatch_retry",
        "citation_retry",
        "registered_retry",
        "operator_retry",
    ):
        if getattr(old, missing) is not None:
            with pytest.raises(ValueError):
                LookupRetry.model_validate_json(now.model_dump_json(exclude={missing}))


def test_sole_marker_binds_previous_decision(
    successors: Successors, tmp_path: Path
) -> None:
    probe, registered = successors
    grant, packet = registered.authority, registered.packet
    kind = "operator" if packet.operator_retry else "registered"
    if packet.seal_retry:
        kind = "seal"
    link = grant.transfer
    assert link and link.lookup_retry and probe.authority.transfer
    bad = (None, grant.approval, link.citation_approval, *link.lookup_retry.pins)
    if packet.operator_retry:
        with pytest.raises(PermissionError):
            duplicate = replace(link, operator_approval=link.registered_approval)
            duplicate.check(grant.expected)
    if packet.seal_retry:
        with pytest.raises(PermissionError):
            duplicate = replace(link, seal_approval=link.operator_approval)
            duplicate.check(grant.expected)
    for value in bad:
        with pytest.raises(PermissionError):
            if packet.seal_retry:
                wrong = replace(link, seal_approval=value)
            elif packet.operator_retry:
                wrong = replace(link, operator_approval=value)
            else:
                wrong = replace(link, registered_approval=value)
            wrong.check(grant.expected)
    with pytest.raises(PermissionError):
        old = probe.authority.transfer
        if packet.seal_retry:
            injected = replace(old, seal_approval=grant.approval)
        elif packet.operator_retry:
            injected = replace(old, operator_approval=grant.approval)
        else:
            injected = replace(old, registered_approval=grant.approval)
        injected.check(probe.authority.expected)
    actor = digest("operator")
    with patch("tools.experiment_reference_claim._matches", return_value=True):
        before = Claim(probe.packet, probe.authority, actor, tmp_path)._key()
    marker = tmp_path / (before + ".attempt")
    claim = Claim(packet, grant, actor, tmp_path)
    with patch(
        "tools.experiment_reference_claim._matches",
        side_effect=lambda path, key: path != marker or _matches(path, key),
    ):
        for invalid in (None, probe.packet.seal, grant.approval):
            if invalid:
                marker.write_bytes(invalid.encode("ascii"))
            with pytest.raises(Unconfirmed, match="signed" if kind == "seal" else kind):
                claim._key()
        marker.write_bytes(probe.authority.approval.encode("ascii"))
        key = digest([f"{kind}-retry-once-v1", before])
        assert claim._key() == replace(claim)._key() == key


def test_approval_history_and_duplicate_search(successors: Successors) -> None:
    _, registered = successors
    latest = registered.packet.operator_retry is not None
    sealing = registered.packet.seal_retry is not None
    pin, link = registered.authority.expected, registered.authority.transfer
    assert link
    reader = prior._connection()
    actor = digest("operator")
    row = (
        pin.ticket,
        link.previous,
        link.history,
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
    for found in (None, row, (*row[:-2], False, True)):
        reader.reset_mock()
        reader.execute.side_effect = [original._row(link.history), original._row(found)]
        if found is None or found == row:
            assert transfer.inspect(reader, link, pin, actor) is (found is not None)
        else:
            with pytest.raises(PermissionError, match="Conflicting"):
                transfer.inspect(reader, link, pin, actor)
        first, second = reader.execute.call_args_list
        history = operator_history if latest else registered_history
        if sealing:
            history = seal_history
        assert history.HISTORY_QUERY in str(first.args[0])
        assert set(first.args[0].compile().params) == first.args[1].keys()
        sql, params = second.args
        assert str(sql).count("->>'registered_retry'") == 2
        assert params["registered_retry"] and params["dispatch_retry"]
        assert str(sql).count("->>'operator_retry'") == 2
        assert params["operator_retry"] is latest
        assert str(sql).count("->>'seal_retry'") == 2
        assert params["seal_retry"] is sealing
        assert set(sql.compile().params) == params.keys()
    with pytest.raises(PermissionError, match="mode"):
        transfer.history(reader, link.previous, pin, registered_retry=True)
    with pytest.raises(PermissionError, match="mode"):
        transfer.history(reader, link.previous, pin, operator_retry=True)
    with pytest.raises(PermissionError, match="mode"):
        transfer.history(reader, link.previous, pin, seal_retry=True)


def test_conflicting_successors_never_pass_as_history(
    pair: original.Example, case: prior.Case, successors: Successors
) -> None:
    previous_probe, registered = successors
    p = registered.packet
    assert p.comparison and p.continuation and p.continuation.lookup_retry
    retry = p.continuation.lookup_retry
    reader = prior._connection()
    previous = pair.prior.expected
    current = registered.authority.expected
    abandoned = case.unsigned.expected.ticket
    retired = case.prior.expected.ticket
    old = case.fresh.expected.ticket
    operator = previous_probe.authority.expected.ticket if p.operator_retry else None
    sealing = None
    if p.seal_retry:
        sealing, operator = operator, uuid4()
    args = (reader, previous, p.trial, p.comparison, current, retry)
    for wrong in (
        None,
        UUID(int=0),
        previous.ticket,
        current.ticket,
        p.comparison.ticket,
        abandoned,
        retired,
    ):
        with pytest.raises(PermissionError, match="registered"):
            comparison.read(
                *args, abandoned=abandoned, retired=retired, registered=wrong
            )
    invalid = None if operator else uuid4()
    for bad in (invalid, UUID(int=0), current.ticket, old, retired):
        with pytest.raises(PermissionError, match="operator"):
            comparison.read(
                *args,
                abandoned=abandoned,
                retired=retired,
                registered=old,
                operator=bad,
            )
    invalid = None if sealing else uuid4()
    for bad in (invalid, UUID(int=0), current.ticket, old, retired, operator or old):
        with pytest.raises(PermissionError, match="signed"):
            comparison.read(
                *args,
                abandoned=abandoned,
                retired=retired,
                registered=old,
                operator=operator,
                sealing=bad,
            )
    reader.execute.assert_not_called()
    reader.execute.return_value.one_or_none.return_value = None
    with pytest.raises(PermissionError, match="No exact closed"):
        comparison.read(
            *args,
            abandoned=abandoned,
            retired=retired,
            registered=old,
            operator=operator,
            sealing=sealing,
        )
    sql, params = reader.execute.call_args.args
    assert set(sql.compile().params) == params.keys()
    for role, ticket in (
        ("registered", old),
        ("operator_ticket", operator),
        ("seal_ticket", sealing),
        ("destination", current.ticket),
        ("abandoned", abandoned),
        ("retired", retired),
    ):
        assert f"x.ticket IS DISTINCT FROM CAST(:{role} AS uuid)" in str(sql)
        assert params[role] == ticket
    assert params["retry"] == retry.model_dump_json()


def test_only_sc159_can_verify_an_extended_source_grant(successors: Successors) -> None:
    previous, probe = successors
    replay, row, reference = dispatch._data(probe)
    observed = row[-1]
    assert isinstance(observed, datetime)
    reader = prior._connection()
    raw = reader.execute.return_value.one_or_none
    limit = 240 if probe.catalog == SEAL else 180
    lease = observed + timedelta(seconds=limit)
    raw.return_value = (*row[:2], lease + timedelta(microseconds=1), *row[3:])
    with pytest.raises(PermissionError, match="exceeds worker_seconds"):
        probe.observe(reader)
    active = (*row[:2], lease, *row[3:])
    raw.side_effect = (active, active, reference, active)
    sample = probe.observe(reader)
    assert sample is not None
    sample.point.require(
        draft=False,
        deadline=probe.ticket.deadline,
        lookup_lease=True,
        acquisition_seconds=180,
        lease_check=probe,
    )
    vote, generation, worker, stop = probe.retained_review(
        reader, request=uuid4(), until=probe.ticket.deadline, rebuild=replay
    )
    assert stop == lease and vote.until == vote.first + timedelta(seconds=180)
    probe.match(reader, vote, generation, worker, stop)
    if probe.catalog == SEAL:
        for check in (None, previous):
            with pytest.raises(TimeoutError, match="verified lease"):
                sample.point.require(
                    draft=False,
                    deadline=probe.ticket.deadline,
                    lookup_lease=True,
                    acquisition_seconds=180,
                    lease_check=check,
                )
        wrong = replace(sample.point, lease_scope=previous.scope)
        with pytest.raises(PermissionError, match="adaptive lease"):
            wrong.require(
                draft=False,
                deadline=probe.ticket.deadline,
                lookup_lease=True,
                acquisition_seconds=180,
                lease_check=probe,
            )
        with pytest.raises(PermissionError, match="draft"):
            sample.point.require(
                draft=True,
                deadline=probe.ticket.deadline,
                lookup_lease=False,
                lease_check=probe,
            )


def test_both_phases_retain_only_original_sources(successors: Successors) -> None:
    probe, registered = successors
    catalog = registered.catalog
    assert catalog
    if catalog == OPERATOR:
        with pytest.raises(PermissionError, match="catalog"):
            replace(registered, catalog=EXTENDED)
    with pytest.raises(PermissionError, match="catalog"):
        replace(registered, catalog=probe.catalog)
    with pytest.raises(PermissionError, match="catalog"):
        replace(probe, catalog=catalog)
    root = replace(
        registered,
        phase="collection",
        generation=0,
        worker=None,
        head=registered.ticket.binding,
        retained_scope=None,
        retained_receipt=None,
    )
    for source in (root, registered):
        observer = SourceObserver(
            0,
            0.319,
            source.scope,
            lambda _: None,
            lookup_retry=True,
            lookup_lease=True,
            cited_only=True,
            cold=1.5,
            receipt_seconds=1.2,
            seal_ack_seconds=8.0 if source is registered and catalog == SEAL else None,
        )
        assert source.preflight(observer, catalog=catalog) is source
        cap = 240 if source is registered and catalog == SEAL else 180
        assert (
            fence_lease_seconds(
                probe=source, lane=2, count=source.positions, catalog=catalog
            )
            == cap
        )
        assert observer.worker_seconds == 180
        assert fence_lease_seconds(probe=None, lane=2, count=3, catalog=catalog) == 60
        with pytest.raises(PermissionError, match="retained seal timing"):
            source.preflight(
                replace(
                    observer,
                    seal_ack_seconds=None if observer.seal_ack_seconds else 8.0,
                ),
                catalog=catalog,
            )
        reader = prior._connection()
        reader.execute.return_value.one_or_none.return_value = None
        assert source.observe(reader) is None
        sql, params = reader.execute.call_args.args
        assert set(sql.compile().params) == params.keys()
        if source is root:
            assert "evaluation_citation_successors" in str(sql)
        else:
            assert params["positions"] == 0 and "cursor" not in params
    if catalog == SEAL:
        item = root.packet.citation
        assert item
        closed = (
            item.prior,
            item.checked,
            item.scope,
            item.receipt,
            item.review,
            item.proof,
            item.inventory,
            list(item.checksums),
        )
        checked = root.baseline + timedelta(seconds=15)
        lease = checked + timedelta(seconds=180)
        sample: tuple[object, ...] = (
            1,
            digest("root worker"),
            lease,
            checked,
            *closed[2:7],
            checked,
            checked,
            [],
            [],
            checked,
        )
        late = (*sample[:2], lease + timedelta(microseconds=1), *sample[3:])
        root_reader = prior._connection()
        root_reader.execute.return_value.one_or_none.side_effect = (
            late,
            closed,
            sample,
            sample,
        )
        with pytest.raises(PermissionError, match="exceeds worker_seconds"):
            root.observe(root_reader)
        decision = root.cited_review(
            root_reader, request=uuid4(), until=root.ticket.deadline
        )
        assert decision[-1] == lease
        root.match(root_reader, *decision)
    replay, row, reference = dispatch._data(registered)
    reader = prior._connection()
    reader.execute.return_value.one_or_none.side_effect = (row, reference, row)
    vote, generation, worker, lease = registered.retained_review(
        reader, request=uuid4(), until=registered.ticket.deadline, rebuild=replay
    )
    registered.match(reader, vote, generation, worker, lease)
    sql, params = reader.execute.call_args_list[1].args
    assert set(sql.compile().params) == params.keys()
    assert params["previous"] == probe.packet.dispatch_retry
    assert params["registered"] is True
    assert params["operator_retry"] is (catalog in (OPERATOR, SEAL))
    assert params["seal_retry"] is (catalog == SEAL)
    assert "seal_retry" in str(sql)
    assert "operator_retry" in str(sql)
    assert "registered_retry" in str(sql) and "stored.content" not in str(sql)
