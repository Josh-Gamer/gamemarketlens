"""Authenticated exact-receipt recovery, without receipt/amount injection."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from game_market_intel.administration_web_money import (
    WebMoneyRecoveryReceipt,
    WebMoneyRecoveryRequest,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceOperationError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)

if TYPE_CHECKING:
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_postgresql_administration import PROOF, fixture


def request() -> WebMoneyRecoveryRequest:
    return WebMoneyRecoveryRequest(
        request_id=UUID(int=19),
        owner_user_id=UUID(int=20),
        operation_id=UUID(int=21),
        receipt_sha256="b" * 64,
    )


def receipt(*, cost: int = 140) -> WebMoneyRecoveryReceipt:
    return WebMoneyRecoveryReceipt(
        **request().model_dump(),
        actor_user_id=PROOF.owner,
        binding_sha256="c" * 64,
        before_journal_sha256="d" * 64,
        after_journal_sha256="e" * 64,
        actual_usd_nano=cost,
        posted_at=datetime.now(UTC),
    )


@pytest.mark.parametrize("read", [False, True])
def test_server_actor_exact_target_and_no_amount_in_command(read: bool) -> None:
    wanted, saved = request(), receipt()
    store, factory, session = fixture(saved.model_dump(mode="json"))
    with authorization_scope(PROOF):
        result = (store.read_web_money_recovery if read else store.recover_web_money)(
            wanted
        )
    assert result == saved
    query, values = session.scalar.call_args.args
    assert values == (
        dict(owner=PROOF.owner, request=wanted.request_id)
        if read
        else dict(
            owner=PROOF.owner,
            request=wanted.request_id,
            target=wanted.owner_user_id,
            operation=wanted.operation_id,
            receipt=wanted.receipt_sha256,
        )
    )
    assert str(query).startswith(
        "SELECT gmi.read_administration_web_money_recovery"
        if read
        else "SELECT gmi.recover_administration_web_money"
    )
    assert factory.call_count == 1


@pytest.mark.parametrize("read", [False, True])
def test_missing_login_never_connects(read: bool) -> None:
    store, factory, _ = fixture()
    with authorization_scope(), pytest.raises(SessionAuthorizationRequired):
        (store.read_web_money_recovery if read else store.recover_web_money)(request())
    factory.assert_not_called()


@pytest.mark.parametrize("field", ["request_id", "owner_user_id", "operation_id"])
def test_copied_invalid_ids_rechecked(field: str) -> None:
    store, factory, _ = fixture()
    invalid = request().model_copy(update={field: UUID(int=0)})
    with authorization_scope(PROOF), pytest.raises(PersistenceValidationError):
        store.recover_web_money(invalid)
    factory.assert_not_called()


@pytest.mark.parametrize(
    "field",
    [
        "request_id",
        "actor_user_id",
        "owner_user_id",
        "operation_id",
        "receipt_sha256",
        "actual_usd_nano",
        "posted_at",
    ],
)
def test_changed_or_missing_receipt_never_acknowledged(field: str) -> None:
    value = receipt().model_dump(mode="json")
    if field in ("actual_usd_nano", "posted_at"):
        value.pop(field)  # absence is never interpreted as zero/current time
    elif field == "receipt_sha256":
        value[field] = "f" * 64
    else:
        value[field] = str(UUID(int=99))
    store, _, session = fixture(value)
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.recover_web_money(request())
    assert (
        session.begin.return_value.__exit__.call_args.args[0]
        is PersistenceOperationError
    )


@pytest.mark.parametrize("extra", ["actor_user_id", "actual_usd_nano", "evidence"])
def test_caller_cannot_supply_actor_money_or_receipt_content(extra: str) -> None:
    value = request().model_dump(mode="json")
    value[extra] = 0
    with pytest.raises(ValidationError):
        WebMoneyRecoveryRequest.model_validate_json(json.dumps(value))


def test_verified_zero_is_distinct_from_missing_amount() -> None:
    saved = receipt(cost=0)
    store, _, _ = fixture(saved.model_dump(mode="json"))
    with authorization_scope(PROOF):
        assert store.recover_web_money(request()).actual_usd_nano == 0


def test_read_absence_is_not_a_successful_write() -> None:
    store, _, _ = fixture(None)
    with authorization_scope(PROOF):
        assert store.read_web_money_recovery(request()) is None
        with pytest.raises(PersistenceOperationError):
            store.recover_web_money(request())


def test_uncertain_commit_does_not_retry_and_can_be_read_independently() -> None:
    saved = receipt()
    store, factory, session = fixture(saved.model_dump(mode="json"))
    session.begin.return_value.__exit__.side_effect = OperationalError(
        "private-statement",
        {},
        Exception("lost acknowledgement"),
    )
    with authorization_scope(PROOF), pytest.raises(PersistenceUnavailableError):
        store.recover_web_money(request())
    assert factory.call_count == session.scalar.call_count == 1
    reader, read_factory, read_session = fixture(saved.model_dump(mode="json"))
    with authorization_scope(PROOF):
        assert reader.read_web_money_recovery(request()) == saved
    assert read_factory.call_count == read_session.scalar.call_count == 1
    assert "read_administration_web_money_recovery" in str(
        read_session.scalar.call_args.args[0]
    )
