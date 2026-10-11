"""Reject malformed allowance projections before committing administrative writes."""

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.administration_allowance import AllowanceState
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.public_product_configuration import PUBLIC_DAILY_LIMITS
from game_market_intel.storage.persistence_errors import (
    PersistenceOperationError,
    PersistenceValidationError,
)

if TYPE_CHECKING:
    from test_administration_allowance import CHANGE, CURRENT, NOW, OWNER, USAGE
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_administration_allowance import (
        CHANGE,
        CURRENT,
        NOW,
        OWNER,
        USAGE,
    )
    from tests.unit.test_postgresql_administration import PROOF, fixture

STATE = AllowanceState(
    target_user_id=OWNER,
    day=USAGE.window.day,
    policy=PUBLIC_DAILY_LIMITS,
    usage=USAGE,
    current=CURRENT,
    revision=0,
    exempt=False,
    observed_at=NOW,
    snapshot_sha256="a" * 64,
)
RECEIPT = STATE.preview(CHANGE)


def test_valid_read_and_change_bind_target_and_complete_receipt() -> None:
    store, _, session = fixture(STATE.model_dump(mode="json"))
    with authorization_scope(PROOF):
        assert store.read_allowance(OWNER, CHANGE.request_id) == STATE
        session.scalar.return_value = RECEIPT.model_dump(mode="json")
        assert store.change_allowance(CHANGE, STATE) == RECEIPT
    assert session.scalar.call_args.args[1]["owner"] == PROOF.owner
    assert session.scalar.call_args.args[1]["target"] == OWNER
    assert session.scalar.call_args.args[1]["snapshot"] == STATE.snapshot_sha256


@pytest.mark.parametrize(
    "change",
    [
        {"target_user_id": str(UUID(int=99))},
        {"day": (USAGE.window.day + timedelta(days=1)).isoformat()},
        {"observed_at": USAGE.window.resets_at.isoformat()},
        {"snapshot_sha256": "invalid"},
        {"exempt": "false"},
        {"private_body": "must not be projected"},
    ],
)
def test_invalid_read_projection_rolls_back(change: dict[str, Any]) -> None:
    store, _, session = fixture({**STATE.model_dump(mode="json"), **change})
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read_allowance(OWNER, CHANGE.request_id)
    assert session.begin.return_value.__exit__.call_args.args[0] is (
        PersistenceOperationError
    )


@pytest.mark.parametrize(
    "change",
    [
        {"request_id": str(UUID(int=99))},
        {"target_user_id": str(UUID(int=99))},
        {"next_revision": 2},
        {"expires_at": (RECEIPT.expires_at + timedelta(days=1)).isoformat()},
        {"remaining": {**RECEIPT.remaining.model_dump(), "paid_attempts": 9}},
        {"private_body": "must not be projected"},
    ],
)
def test_wrong_receipt_cannot_commit_even_if_database_returns_it(
    change: dict[str, Any],
) -> None:
    store, _, session = fixture({**RECEIPT.model_dump(mode="json"), **change})
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.change_allowance(CHANGE, STATE)
    assert session.begin.return_value.__exit__.call_args.args[0] is (
        PersistenceOperationError
    )


def test_preview_mismatch_never_opens_transaction() -> None:
    store, factory, _ = fixture()
    wrong = STATE.model_copy(update={"revision": 1})
    with authorization_scope(PROOF), pytest.raises(PersistenceValidationError):
        store.change_allowance(CHANGE, wrong)
    factory.assert_not_called()


def test_snapshot_keeps_owner_and_digest_out_of_representation() -> None:
    assert str(OWNER) not in repr(STATE)
    assert STATE.snapshot_sha256 not in repr(STATE)
