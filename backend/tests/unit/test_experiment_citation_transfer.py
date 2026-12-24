"""SC154 citation successor. Synthetic decisions and journal markers only."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest
import test_experiment_pair_operator as prior
from sqlalchemy import Connection
from test_experiment_comparison_review import _probe
from test_experiment_review_handoff import _grant

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    LookupRetry,
    Registration,
)
from tools.experiment_reference_claim import Claim, Unconfirmed
from tools.experiment_reference_operator import Evidence
from tools.experiment_transfer import inspect

pair = prior.pair
type Candidates = tuple[Registration, Evidence, Registration, Evidence]


@pytest.fixture(scope="module")
def candidates(pair: prior.Example) -> Candidates:
    old, _, _, _ = _probe(pair)
    fresh, _, _, _ = _probe(pair)
    previous, approval = old.packet, old.authority
    chain = approval.transfer
    link = fresh.packet.continuation
    assert chain and chain.lookup_retry and link and link.sealed
    retry = chain.lookup_retry.model_copy(update={"citation_retry": previous.seal})
    # Use fresh task and study identities but exactly the original source pins.
    packet = fresh.packet.model_copy(
        update={"continuation": link.model_copy(update={"lookup_retry": retry})}
    )
    transfer = replace(
        chain,
        history=digest("citation continuation"),
        sealed_study=packet.order.rules.study,
        lookup_retry=retry,
        comparison_approval=approval.expected.key,
    )
    grant = _grant(packet, transfer, link.sealed.binding(packet.seal))
    grant.check(packet)
    grant.fields()
    return previous, approval, packet, grant


def test_citation_seal_preserves_old_registration(candidates: Candidates) -> None:
    previous, approval, packet, grant = candidates
    assert approval.transfer and approval.transfer.lookup_retry
    assert grant.transfer and grant.transfer.lookup_retry
    old, retry = approval.transfer.lookup_retry, grant.transfer.lookup_retry
    assert b'"citation_retry"' not in previous.pack()
    assert Registration.model_validate_json(previous.pack()).pack() == previous.pack()
    assert retry.citation_retry == previous.seal != packet.seal
    assert retry.model_copy(update={"citation_retry": None}) == old
    assert retry.pins == old.pins | {previous.seal}
    assert retry.identities == old.identities
    assert packet.effective_path(2) == previous.effective_path(2) == (54, 55, 56, 57)
    assert packet.budget.research == previous.budget.research
    assert grant.transfer.comparison_approval == approval.approval
    for wrong in ("", "0" * 64, "z" * 64, previous.seal[:-1], *old.pins):
        invalid = retry.model_copy(update={"citation_retry": wrong})
        with pytest.raises(ValueError):
            LookupRetry.model_validate_json(invalid.model_dump_json())
    for change in ({"comparison": None}, {"permit": old.ticket}):
        invalid = retry.model_copy(update=change)
        with pytest.raises(ValueError):
            LookupRetry.model_validate_json(invalid.model_dump_json())


def test_citation_approval_must_be_separate_and_match_the_packet(
    candidates: Candidates,
) -> None:
    _, approval, packet, grant = candidates
    chain, pin = grant.transfer, grant.expected
    assert chain and chain.lookup_retry and approval.transfer
    retry = chain.lookup_retry
    with pytest.raises(PermissionError):
        replace(approval.transfer, comparison_approval=grant.approval).check(
            approval.expected
        )
    for collision in (
        None,
        "0" * 64,
        approval.approval[:-1],
        chain.prior_approval,
        chain.scoped_approval,
        chain.sealed_approval,
        chain.lookup_approval,
        chain.observer_approval,
        pin.key,
        *retry.pins,
    ):
        with pytest.raises(PermissionError):
            replace(chain, comparison_approval=collision).check(pin)
    for identity in (pin.request, pin.ticket, pin.owner, *pin.operations):
        changed = retry.model_copy(update={"ticket": identity})
        with pytest.raises(PermissionError):
            replace(chain, lookup_retry=changed).check(pin)
    changed = retry.model_copy(update={"citation_retry": digest("other packet")})
    wrong = replace(grant, transfer=replace(chain, lookup_retry=changed))
    with pytest.raises(PermissionError):
        wrong.check(packet)


def test_citation_journal_checks_the_closed_twelfth_attempt(
    candidates: Candidates, tmp_path: Path
) -> None:
    previous, approval, packet, grant = candidates
    chain = grant.transfer
    assert chain
    actor = digest("operator")
    key = digest(["transfer-once-v1", str(grant.expected.owner), str(chain.previous)])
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
    for phase, receipt in (
        ("lookup", chain.sealed_approval),
        ("observer", chain.lookup_approval),
        ("comparison", chain.observer_approval),
    ):
        assert receipt
        (tmp_path / (key + ".attempt")).write_bytes(receipt.encode("ascii"))
        key = digest([phase + "-retry-once-v1", key])
    old = Claim(previous, approval, actor, tmp_path)
    new = Claim(packet, grant, actor, tmp_path)
    assert old._key() == key
    mark = tmp_path / (key + ".attempt")
    for wrong in (None, previous.seal, grant.approval, approval.approval[:-1]):
        if wrong:
            mark.write_bytes(wrong.encode("ascii"))
        with pytest.raises(Unconfirmed, match="closed comparison receipt"):
            new._key()
    mark.write_bytes(approval.approval.encode("ascii"))
    mismatch = replace(chain, comparison_approval=digest("different decision"))
    with pytest.raises(Unconfirmed, match="closed comparison receipt"):
        replace(new, evidence=replace(grant, transfer=mismatch))._key()
    successor = digest(["citation-retry-once-v1", key])
    assert successor != key
    assert new._key() == replace(new)._key() == successor
    assert old._key() == key and mark.read_bytes() == approval.approval.encode("ascii")
    assert len(list(tmp_path.glob("*.attempt"))) == 12


def test_withdrawn_decision_is_reconstructed_before_its_approval_is_used(
    candidates: Candidates, pair: prior.Example
) -> None:
    from tools.experiment_sealed_transfer import _abandoned, verify

    _, approval, packet, grant = candidates
    chain, old = grant.transfer, approval.expected
    assert chain and chain.lookup_retry and chain.comparison_approval
    row = (
        old.request,
        old.ticket,
        old.release,
        old.head,
        old.basis,
        old.rights,
        old.carry,
        old.expires,
    )
    reader = Mock(spec=Connection)
    reader.execute.return_value = prior._row(row)
    actual = _abandoned(reader, pair.prior.expected, packet.trial, chain.lookup_retry)
    assert actual == old and actual.key == chain.comparison_approval
    query, params = reader.execute.call_args.args
    assert params["retry"] == chain.lookup_retry.model_dump_json()
    assert set(query.compile().params) == params.keys()
    for bad in (
        None,
        (old.request, grant.expected.ticket, *row[2:]),
        (*row[:5], digest("different rights"), *row[6:]),
    ):
        reader.execute.side_effect = [prior._row(pair.previous()), prior._row(bad)]
        with pytest.raises(PermissionError, match="unsigned"):
            verify(reader, chain, grant.expected, packet.trial, False)


def test_readback_separates_the_citation_and_comparison_decisions(
    candidates: Candidates,
) -> None:
    _, prior_grant, _, fresh = candidates
    actor = digest("operator")
    for grant, active in ((prior_grant, False), (fresh, True)):
        pin = grant.expected
        chain = grant.transfer
        assert chain
        row = (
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
        reader = Mock(spec=Connection)
        reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
        reader.execute.side_effect = [prior._row(chain.history), prior._row(row)]
        assert inspect(reader, chain, pin, actor)
        history, decision = reader.execute.call_args_list
        assert ("unsigned154" in str(history.args[0])) is active
        query, params = decision.args
        assert params["comparison_retry"] and params["citation_retry"] is active
        assert str(query).count("->>'citation_retry'") == 2
        assert set(query.compile().params) == params.keys()
        reader.execute.side_effect = [
            prior._row(chain.history),
            prior._row((*row[:-2], False, True)),
        ]
        with pytest.raises(PermissionError, match="Conflicting transfer"):
            inspect(reader, chain, pin, actor)
