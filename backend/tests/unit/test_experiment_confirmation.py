"""Server authority is independent of the requesting session and caller bytes."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.quality_pair.claim_graph import Link
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_confirmation import Confirmations
from game_market_intel.services.experiment_evidence import Review
from game_market_intel.services.experiment_witness import Receipt
from game_market_intel.storage.postgresql import evaluation_attestation as sql

if TYPE_CHECKING:
    from test_experiment_bridge import NOW, service
else:
    from tests.unit.test_experiment_bridge import NOW, service


def test_only_an_active_bound_session_may_confirm() -> None:
    bridge, queries, transactions = service()
    check = Confirmations(bridge)
    ticket = Ticket(
        ticket=uuid4(),
        binding="f" * 64,
        lane=1,
        opens=NOW,
        deadline=NOW + timedelta(minutes=30),
        stopped=None,
    )
    seal = bridge.registration.seal
    with pytest.raises(PermissionError):
        check.active("b" * 64, ticket)
    with pytest.raises(PermissionError):
        check.active(seal, ticket.model_copy(update={"stopped": NOW}))
    with pytest.raises(PermissionError):
        Confirmations(replace(bridge, clock=lambda: ticket.deadline)).active(
            seal, ticket
        )
    assert not queries
    check.active(seal, ticket)
    query, params = queries[0].execute.call_args.args
    assert "gmi.study_authorized(" in str(query)
    assert tuple(params.values()) == (
        bridge.approval.scope.owner,
        bridge.approval.scope.study,
        seal,
        bridge.registration.deployment,
        ticket.ticket,
        ticket.binding,
    )
    transactions[0].commit.assert_called_once_with()
    fake = Mock(spec=Bridge)
    fake.approval = bridge.approval
    fake.registration = bridge.registration
    fake.clock = bridge.clock
    fake.apply.return_value = 1
    with pytest.raises(PermissionError):
        Confirmations(fake).active(seal, ticket)
    fake.apply.assert_called_once_with("authorized", ticket.ticket, ticket.binding)


def test_read_again_with_pinned_bytes_and_reject_unrelated_valid_receipts() -> None:
    real, _, _ = service()
    bridge = Mock(spec=Bridge)
    bridge.approval = real.approval
    seal = real.registration.seal
    scope = Confirmations(bridge)
    task = uuid4()
    binding = "c" * 64
    head = "d" * 64
    review = Review(
        version="paired-placement-review-v1",
        policy="1" * 64,
        batch="2" * 64,
        sample="3" * 64,
        head=head,
        upstream="5" * 64,
        links=(Link(unit_id="claim-one", relation="observation", depends_on=()),),
    )
    record = Receipt(
        version="paired-reviewed-inventory-v2",
        registration=seal,
        ticket=task,
        root="7" * 64,
        review=review,
        approval="8" * 64,
        frozen=NOW,
        proof="9" * 64,
        checksum="a" * 64,
    )
    with pytest.raises(PermissionError):
        scope.receipt("a" * 64, task, binding, head)
    bridge.apply.assert_not_called()
    raw = record.model_dump_json().encode()
    pin = sha256(raw).digest()
    bridge.apply.return_value = pin + raw
    assert scope.receipt(seal, task, binding, head) == (raw, pin.hex())
    bridge.apply.assert_called_once_with("attested", task, binding, head)
    for altered in (
        record.model_copy(update={"registration": "e" * 64}),
        record.model_copy(update={"ticket": uuid4()}),
        record.model_copy(
            update={"review": review.model_copy(update={"head": "f" * 64})}
        ),
    ):
        body = altered.model_dump_json().encode()
        bridge.apply.return_value = sha256(body).digest() + body
        with pytest.raises(PermissionError, match="Unrelated"):
            scope.receipt(seal, task, binding, head)
    for bad in (None, b"", pin, raw, pin + raw + b" ", pin + bytes(524289)):
        bridge.apply.return_value = bad
        with pytest.raises((PermissionError, ValueError)):
            scope.receipt(seal, task, binding, head)
    assert bridge.apply.call_count == 10


def test_endorsement_is_append_only_and_operator_only() -> None:
    storage = sql.storage()
    gateway = sql.gateway()
    assert "FORCE ROW LEVEL SECURITY" in storage
    assert "PRIMARY KEY REFERENCES gmi.evaluation_tickets" in storage
    assert f"REVOKE ALL ON FUNCTION gmi.{sql.ENDORSE} FROM PUBLIC;" in gateway
    assert gateway.count("TO gmi_operator_runtime;") == 1
    for forbidden in (
        "TO gmi_authenticated_runtime",
        "TO PUBLIC",
        "UPDATE gmi.",
        "DELETE FROM",
        "study_enter(",
        "study_decide(",
    ):
        assert forbidden not in gateway + storage
