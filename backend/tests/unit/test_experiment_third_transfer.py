"""Synthetic reconstruction of a paid SC159 position, without reading originals."""

from unittest.mock import Mock
from uuid import uuid4

import pytest
import test_experiment_third_review as paid
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection
from sqlalchemy.exc import MultipleResultsFound

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    LookupRetry,
)
from game_market_intel.storage.postgresql import third_history
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION
from tools.experiment_third_transfer import reference

pair = paid.pair
candidates = paid.candidates
case = paid.case
probe = paid.probe
review = paid.review


def _reader(metadata: tuple[object, ...] | None) -> Mock:
    reader = Mock(spec=Connection)
    reader.in_transaction.return_value = True
    reader.in_nested_transaction.return_value = False
    raw = reader.connection.driver_connection
    raw.autocommit = False
    raw.info.transaction_status = TransactionStatus.INTRANS
    reader.exec_driver_sql.return_value.one_or_none.return_value = ("1", "1", "off")
    result = reader.execute.return_value
    result.one_or_none.return_value = metadata
    result.scalar_one_or_none.return_value = True
    return reader


def _metadata(review: paid.Review) -> tuple[object, ...]:
    current, attempt, _ = review
    pin = current.third
    assert pin
    return (
        attempt.record.model_dump(mode="json"),
        pin.ticket,
        pin.root,
        pin.root_head,
        pin.strategy_proof,
        pin.scope,
        pin.review,
        pin.receipt,
        pin.inventory,
        pin.checked,
        pin.approved,
        pin.head,
        pin.completed,
    )


@pytest.mark.parametrize("renew", (False, True))
def test_exact_reference_without_payloads(review: paid.Review, renew: bool) -> None:
    current, old, _ = review
    parent = old.registration
    link = current.continuation
    assert link and link.lookup_retry and current.third
    reader = _reader(_metadata(review))
    decision = Mock(return_value=old.use)
    retry = link.lookup_retry.model_copy(update={"third": None}) if renew else None
    pin, record = reference(
        reader,
        parent,
        opens=current.order.opens,
        until=current.order.closes,
        permission=decision,
        renewed=retry,
    )
    decision.assert_called_once_with(current.third.ledger)
    assert record == old.record and pin == current.third
    first, last = reader.execute.call_args_list
    assert PROJECTION in str(first.args[0]) and ".content" not in str(first.args[0])
    assert third_history.CLOSED in str(last.args[0])
    args = last.args[1]
    assert args["seal"] == parent.seal and args["study"] == parent.order.rules.study
    assert args["opens"] == current.order.opens
    rebound = LookupRetry.model_validate_json(args["retry"])
    assert rebound.third == pin
    if renew:
        assert rebound == link.lookup_retry
    reader.commit.assert_not_called()


def test_unconfirmed_closure_and_permission_never_return_reference(
    review: paid.Review,
) -> None:
    current, old, _ = review
    for valid in (True, False):
        reader = _reader(_metadata(review))
        reader.execute.return_value.scalar_one_or_none.return_value = False
        use = old.use.model_copy(update={"withdrawn": not valid})
        decision = Mock(return_value=use)
        with pytest.raises(PermissionError):
            reference(
                reader,
                old.registration,
                opens=current.order.opens,
                until=current.order.closes,
                permission=decision,
            )
        assert reader.execute.call_count == (2 if valid else 1)


def test_no_reference_on_stale_or_ambiguous_book(review: paid.Review) -> None:
    current, old, _ = review
    metadata = _metadata(review)
    book = old.record.model_dump(mode="json")
    ambiguous = _reader(metadata)
    ambiguous.execute.return_value.one_or_none.side_effect = MultipleResultsFound()
    wrong_mode = _reader(metadata)
    wrong_mode.exec_driver_sql.return_value.one_or_none.return_value = None
    for reader in (
        ambiguous,
        wrong_mode,
        _reader(None),
        _reader(({**book, "sample": str(uuid4())}, *metadata[1:])),
        _reader(({**book, "postings": []}, *metadata[1:])),
        _reader(({**book, "state": "invalid"}, *metadata[1:])),
        _reader((*metadata[:-1], current.order.opens)),
    ):
        decision = Mock()
        with pytest.raises(PermissionError):
            reference(
                reader,
                old.registration,
                opens=current.order.opens,
                until=current.order.closes,
                permission=decision,
            )
        decision.assert_not_called()
        reader.commit.assert_not_called()
