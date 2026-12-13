"""No provider or database. Exercise an independent authenticated transaction."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from game_market_intel.services.experiment_bridge import Transaction
from game_market_intel.services.experiment_statement import confirm, independent
from game_market_intel.storage.postgresql.evaluation_store import (
    EvaluationStore,
    ReceiptFrame,
)

if TYPE_CHECKING:
    from test_experiment_bridge import service
else:
    from tests.unit.test_experiment_bridge import service


def test_confirmation_requires_distinct_transaction_and_body_hashes() -> None:
    bridge, reads, transactions = service()
    bridge.register()
    previous = bridge.snapshot()
    auth = bridge.approval
    meta: dict[str, object] = dict(
        scope=auth.order,
        seal=auth.scope.seal,
        day=auth.day,
        tickets=0,
        positions=0,
        contacts=0,
    )
    packet: ReceiptFrame = ("packet", -1, 0, meta, auth.scope.seal)
    session = Mock(spec=Session)
    session.execute.return_value = [packet]
    new = Mock(spec=Transaction)
    new.evaluation = EvaluationStore(session, auth.scope.owner, lambda: None)

    @contextmanager
    def fresh(owner: UUID) -> Iterator[Transaction]:
        assert owner == auth.scope.owner and session not in reads
        yield new

    result = independent(replace(bridge, factory=fresh), previous)
    assert (
        not result.receipts
        and not result.ordinary
        and result.registration == auth.scope.seal
    )
    assert result.day == auth.day and result.budget == auth.budget
    session.execute.assert_called_once()
    sql, params = session.execute.call_args.args
    assert "encode(sha256(body)" in str(sql) and "gmi.study_snapshot" in str(sql)
    assert tuple(params.values()) == (
        auth.scope.owner,
        auth.scope.study,
        auth.scope.seal,
        auth.scope.release,
    )
    new.commit.assert_not_called()
    transactions[-1].commit.assert_not_called()
    with pytest.raises(ValueError, match="Missing expected"):
        confirm(bridge, previous, ())
    with pytest.raises(ValueError, match="Changed receipt"):
        confirm(bridge, previous, (("packet", -1, 0, meta, "0" * 64),))
    with pytest.raises(ValueError, match="Changed receipt"):
        confirm(bridge, previous, (packet, packet))
    with pytest.raises(ValueError, match="between transactions"):
        confirm(bridge, replace(previous, ordinary={uuid4(): 0}), (packet,))
    with pytest.raises(ValueError, match="Foreign|identity"):
        confirm(
            bridge,
            previous,
            (("packet", -1, 0, dict(meta, day=None), auth.scope.seal),),
        )


def test_owner_required_before_receipt_query() -> None:
    bridge, _, _ = service()
    session = Mock(spec=Session)
    reader = EvaluationStore(session, uuid4(), lambda: None)
    with pytest.raises(ValueError, match="Wrong study owner"):
        reader.receipts(bridge.approval.scope)
    session.execute.assert_not_called()
