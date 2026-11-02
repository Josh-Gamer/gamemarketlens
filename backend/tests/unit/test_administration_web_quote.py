"""Owned management correction and readback, with no provider or budget changes."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from game_market_intel.administration_web_quote import (
    WebQuoteReview,
    WebQuoteReviewRequest,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.research_reports.official_web_quote import WebSupplierQuote
from game_market_intel.storage.persistence_errors import (
    PersistenceOperationError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_postgresql_administration import PROOF, fixture


def request() -> WebQuoteReviewRequest:
    return WebQuoteReviewRequest(
        owner_user_id=UUID(int=20),
        operation_id=UUID(int=21),
        authority_sha256="a" * 64,
        receipt_sha256="b" * 64,
        replacement_quote=WebSupplierQuote(
            account_sha256="c" * 64,
            allowance_sha256="d" * 64,
            pricing_evidence_sha256="e" * 64,
            reserve_usd_nano=140,
            charge_basis="bounded-incremental-charge",
            synthetic=True,
        ),
    )


def test_actor_comes_from_server_proof_and_target_is_separate() -> None:
    wanted = request()
    expected = wanted.for_actor(PROOF.owner)
    store, factory, session = fixture(canonical(expected))
    with authorization_scope(PROOF):
        assert store.review_web_quote(wanted) == expected
    query, values = session.scalar.call_args.args
    assert str(query).startswith("SELECT gmi.review_administration_web_quote")
    assert values == dict(
        owner=PROOF.owner,
        target=wanted.owner_user_id,
        operation=wanted.operation_id,
        content=canonical(expected),
    )
    assert factory.call_count == 1
    assert not session.scalar.call_args.kwargs


@pytest.mark.parametrize("read", [False, True])
def test_missing_session_never_opens_connection(read: bool) -> None:
    wanted = request()
    store, factory, _ = fixture()
    with authorization_scope(), pytest.raises(SessionAuthorizationRequired):
        if read:
            store.read_web_quote_review(
                wanted.owner_user_id, wanted.operation_id, wanted.for_actor(PROOF.owner)
            )
        else:
            store.review_web_quote(wanted)
    factory.assert_not_called()


@pytest.mark.parametrize("field", ["owner_user_id", "operation_id"])
def test_invalid_copied_identifier_is_revalidated_before_sql(field: str) -> None:
    wanted = request().model_copy(update={field: UUID(int=0)})
    store, factory, _ = fixture()
    with authorization_scope(PROOF), pytest.raises(PersistenceValidationError):
        store.review_web_quote(wanted)
    factory.assert_not_called()


@pytest.mark.parametrize(
    "fault", ["actor", "receipt", "authority", "quote", "noncanonical", "missing"]
)
def test_changed_or_missing_acknowledgement_rolls_back(fault: str) -> None:
    wanted = request()
    expected = wanted.for_actor(PROOF.owner)
    value = canonical(expected)
    if fault == "actor":
        value = canonical(expected.model_copy(update={"actor_user_id": UUID(int=30)}))
    elif fault in ("receipt", "authority"):
        value = canonical(expected.model_copy(update={fault + "_sha256": "f" * 64}))
    elif fault == "quote":
        quote = expected.replacement_quote.model_copy(update={"reserve_usd_nano": 141})
        value = canonical(expected.model_copy(update={"replacement_quote": quote}))
    elif fault == "noncanonical":
        value += b" "
    else:
        value = b"{}"
    store, factory, session = fixture(value)
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.review_web_quote(wanted)
    assert factory.call_count == 1
    assert session.begin.return_value.__exit__.call_args.args[0] is (
        PersistenceOperationError
    )


def test_commit_failure_is_not_retried_or_reported_as_success() -> None:
    wanted = request()
    store, factory, session = fixture(canonical(wanted.for_actor(PROOF.owner)))
    session.begin.return_value.__exit__.side_effect = OperationalError(
        "private-statement", {}, Exception("lost acknowledgement")
    )
    with authorization_scope(PROOF), pytest.raises(PersistenceUnavailableError):
        store.review_web_quote(wanted)
    assert factory.call_count == 1
    assert session.scalar.call_count == 1


@pytest.mark.parametrize("present", [False, True])
def test_explicit_readback_only_reads_exact_expected_receipt(present: bool) -> None:
    wanted = request()
    expected = wanted.for_actor(PROOF.owner)
    store, factory, session = fixture(canonical(expected) if present else None)
    with authorization_scope(PROOF):
        assert store.read_web_quote_review(
            wanted.owner_user_id, wanted.operation_id, expected
        ) == (expected if present else None)
    assert "read_administration_web_quote_review" in str(
        session.scalar.call_args.args[0]
    )
    assert factory.call_count == 1
    assert session.scalar.call_count == 1


def test_readback_conflict_is_not_mistaken_for_absence() -> None:
    wanted = request()
    expected = wanted.for_actor(PROOF.owner)
    changed = expected.model_copy(update={"authority_sha256": "f" * 64})
    store, _, _ = fixture(canonical(changed))
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read_web_quote_review(wanted.owner_user_id, wanted.operation_id, expected)


def test_review_cannot_imply_free_pricing_or_accept_unknown_fields() -> None:
    value = request().model_dump(mode="json")
    value["actor_user_id"] = str(PROOF.owner)
    with pytest.raises(ValidationError):
        WebQuoteReviewRequest.model_validate_json(json.dumps(value))
    free = request().replacement_quote.model_copy(
        update={"reserve_usd_nano": 0, "charge_basis": "verified-included-charge"}
    )
    with pytest.raises(ValidationError):
        WebQuoteReview(
            actor_user_id=PROOF.owner,
            authority_sha256="a" * 64,
            receipt_sha256="b" * 64,
            replacement_quote=free,
        )
