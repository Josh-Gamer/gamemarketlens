"""SC156/158. The expired registration cannot supply new calls or approvals."""

from dataclasses import replace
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
from game_market_intel.storage.postgresql import operator_history, registered_history
from game_market_intel.storage.postgresql.operator_recovery_catalog import (
    CONTRACT as OPERATOR,
)
from game_market_intel.storage.postgresql.registered_recovery_catalog import CONTRACT
from game_market_intel.storage.postgresql.standing_extension_catalog import (
    CONTRACT as EXTENDED,
)
from tools import experiment_comparison_transfer as comparison
from tools import experiment_transfer as transfer
from tools.experiment_reference_claim import Claim, Unconfirmed, _matches
from tools.experiment_source_probe import SourceProbe
from tools.experiment_source_timing import SourceObserver

pair = prior.pair
candidates = prior.candidates
case = prior.case
probe = dispatch.probe


def _successor(probe: SourceProbe, catalog: str) -> SourceProbe:
    p, chain = probe.packet, probe.authority.transfer
    link = p.continuation
    assert link and link.lookup_retry and link.sealed and chain
    latest = catalog == OPERATOR
    field = "operator_retry" if latest else "registered_retry"
    retry = link.lookup_retry.model_copy(update={field: p.seal})
    new_link = link.model_copy(update={"lookup_retry": retry, "ticket": uuid4()})
    new = p.model_copy(update={"continuation": new_link})
    handoff = replace(
        chain,
        lookup_retry=retry,
        registered_approval=(
            chain.registered_approval if latest else probe.authority.approval
        ),
        operator_approval=probe.authority.approval if latest else None,
        history=digest(["history", new.seal]),
    )
    grant = _grant(new, handoff, link.sealed.binding(new.seal))
    return replace(probe, packet=new, authority=grant, catalog=catalog)


type Successors = tuple[SourceProbe, SourceProbe]


@pytest.fixture(scope="module", params=(CONTRACT, EXTENDED, OPERATOR))
def successors(request: pytest.FixtureRequest, probe: SourceProbe) -> Successors:
    previous = _successor(probe, CONTRACT) if request.param == OPERATOR else probe
    return previous, _successor(previous, request.param)


def test_one_more_seal_and_no_new_permits(successors: Successors) -> None:
    probe, registered = successors
    p = registered.packet
    field = "operator_retry" if p.operator_retry else "registered_retry"
    prior_link, current = probe.packet.continuation, p.continuation
    assert current and prior_link and prior_link.lookup_retry and current.lookup_retry
    old, now = prior_link.lookup_retry, current.lookup_retry
    assert now.pins == old.pins | {probe.packet.seal}
    assert now.identities == old.identities
    assert p.dispatch_retry == probe.packet.dispatch_retry != p.registered_retry
    if p.operator_retry:
        assert p.registered_retry == probe.packet.registered_retry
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
    for missing in ("dispatch_retry", "citation_retry", "registered_retry"):
        if missing != field:
            with pytest.raises(ValueError):
                LookupRetry.model_validate_json(now.model_dump_json(exclude={missing}))


def test_sole_marker_binds_previous_decision(
    successors: Successors, tmp_path: Path
) -> None:
    probe, registered = successors
    grant, packet = registered.authority, registered.packet
    kind = "operator" if packet.operator_retry else "registered"
    link = grant.transfer
    assert link and link.lookup_retry and probe.authority.transfer
    bad = (None, grant.approval, link.citation_approval, *link.lookup_retry.pins)
    if packet.operator_retry:
        with pytest.raises(PermissionError):
            duplicate = replace(link, operator_approval=link.registered_approval)
            duplicate.check(grant.expected)
    for value in bad:
        with pytest.raises(PermissionError):
            wrong = (
                replace(link, operator_approval=value)
                if packet.operator_retry
                else replace(link, registered_approval=value)
            )
            wrong.check(grant.expected)
    with pytest.raises(PermissionError):
        old = probe.authority.transfer
        injected = (
            replace(old, operator_approval=grant.approval)
            if packet.operator_retry
            else replace(old, registered_approval=grant.approval)
        )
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
            with pytest.raises(Unconfirmed, match=kind):
                claim._key()
        marker.write_bytes(probe.authority.approval.encode("ascii"))
        key = digest([f"{kind}-retry-once-v1", before])
        assert claim._key() == replace(claim)._key() == key


def test_approval_history_and_duplicate_search(successors: Successors) -> None:
    _, registered = successors
    latest = registered.packet.operator_retry is not None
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
        assert history.HISTORY_QUERY in str(first.args[0])
        assert set(first.args[0].compile().params) == first.args[1].keys()
        sql, params = second.args
        assert str(sql).count("->>'registered_retry'") == 2
        assert params["registered_retry"] and params["dispatch_retry"]
        assert str(sql).count("->>'operator_retry'") == 2
        assert params["operator_retry"] is latest
        assert set(sql.compile().params) == params.keys()
    with pytest.raises(PermissionError, match="mode"):
        transfer.history(reader, link.previous, pin, registered_retry=True)
    with pytest.raises(PermissionError, match="mode"):
        transfer.history(reader, link.previous, pin, operator_retry=True)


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
    reader.execute.assert_not_called()
    reader.execute.return_value.one_or_none.return_value = None
    with pytest.raises(PermissionError, match="No exact closed"):
        comparison.read(
            *args,
            abandoned=abandoned,
            retired=retired,
            registered=old,
            operator=operator,
        )
    sql, params = reader.execute.call_args.args
    assert set(sql.compile().params) == params.keys()
    for role, ticket in (
        ("registered", old),
        ("operator_ticket", operator),
        ("destination", current.ticket),
        ("abandoned", abandoned),
        ("retired", retired),
    ):
        assert f"x.ticket IS DISTINCT FROM CAST(:{role} AS uuid)" in str(sql)
        assert params[role] == ticket
    assert params["retry"] == retry.model_dump_json()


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
        )
        assert source.preflight(observer, catalog=catalog) is source
        reader = prior._connection()
        reader.execute.return_value.one_or_none.return_value = None
        assert source.observe(reader) is None
        sql, params = reader.execute.call_args.args
        assert set(sql.compile().params) == params.keys()
        if source is root:
            assert "evaluation_citation_successors" in str(sql)
        else:
            assert params["positions"] == 0 and "cursor" not in params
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
    assert params["operator_retry"] is (catalog == OPERATOR)
    assert "operator_retry" in str(sql)
    assert "registered_retry" in str(sql) and "stored.content" not in str(sql)
