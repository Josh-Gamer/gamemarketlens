"""Exact policy proposals and safe store readback, without live calls."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from game_market_intel.administration_web_quote_proposal import (
    WebQuoteDecision,
    WebQuoteProposal,
    WebQuoteTarget,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.persistence_errors import (
    PersistenceOperationError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)

if TYPE_CHECKING:
    from test_administration_web_quote import request
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_administration_web_quote import request
    from tests.unit.test_postgresql_administration import PROOF, fixture


def proposal(*, reviewed: bool = False) -> WebQuoteProposal:
    value = request()
    return WebQuoteProposal(
        request=value,
        proposal_sha256=fingerprint(value.model_dump(mode="json")),
        original_reserved_usd_nano=100,
        actual_usd_nano=130,
        reviewed_by=PROOF.owner if reviewed else None,
    )


def target(*, decided: bool = False) -> WebQuoteTarget:
    value = proposal()
    common = WebQuoteTarget(
        owner_user_id=value.request.owner_user_id,
        operation_id=value.request.operation_id,
        receipt_sha256=value.request.receipt_sha256,
    )
    return (
        WebQuoteDecision(
            owner_user_id=common.owner_user_id,
            operation_id=common.operation_id,
            receipt_sha256=common.receipt_sha256,
            proposal_sha256=value.proposal_sha256,
        )
        if decided
        else common
    )


@pytest.mark.parametrize("mode", ["prepare", "status", "apply"])
def test_only_saved_target_and_token_are_sent(mode: str) -> None:
    wanted = target(decided=mode != "prepare")
    expected = proposal(reviewed=mode != "prepare")
    store, factory, session = fixture(expected.model_dump(mode="json"))
    with authorization_scope(PROOF):
        assert store.web_quote_proposal(wanted, apply=mode == "apply") == expected
    query, values = session.scalar.call_args.args
    assert str(query).startswith(
        "SELECT gmi."
        + ("apply" if mode == "apply" else "read")
        + "_administration_web_quote_proposal"
    )
    assert values == dict(
        owner=PROOF.owner,
        target=wanted.owner_user_id,
        operation=wanted.operation_id,
        receipt=wanted.receipt_sha256,
        proposal=expected.proposal_sha256 if mode != "prepare" else None,
    )
    assert factory.call_count == 1


@pytest.mark.parametrize("mode", ["prepare", "status", "apply"])
def test_absent_result_never_clears_hold(mode: str) -> None:
    store, _, _ = fixture(None)
    with authorization_scope(PROOF):
        if mode == "apply":
            with pytest.raises(PersistenceOperationError):
                store.web_quote_proposal(target(decided=True), apply=True)
        else:
            assert store.web_quote_proposal(target(decided=mode == "status")) is None


@pytest.mark.parametrize(
    "fault", ["owner", "operation", "receipt", "digest", "amount", "unreviewed"]
)
def test_foreign_inconsistent_or_unconfirmed_result_rolls_back(fault: str) -> None:
    value = proposal(reviewed=True).model_dump(mode="json")
    if fault in {"owner", "operation", "receipt"}:
        field = {
            "owner": "owner_user_id",
            "operation": "operation_id",
            "receipt": "receipt_sha256",
        }[fault]
        value["request"][field] = "f" * 64 if fault == "receipt" else str(UUID(int=777))
        value["proposal_sha256"] = fingerprint(value["request"])
    elif fault == "digest":
        value["proposal_sha256"] = "f" * 64
    elif fault == "amount":
        value["actual_usd_nano"] = 141
    else:
        value["reviewed_by"] = None
    store, _, session = fixture(value)
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.web_quote_proposal(target(decided=True), apply=True)
    assert (
        session.begin.return_value.__exit__.call_args.args[0]
        is PersistenceOperationError
    )


def test_missing_auth_or_invalid_target_never_opens_db() -> None:
    store, factory, _ = fixture()
    with authorization_scope(), pytest.raises(SessionAuthorizationRequired):
        store.web_quote_proposal(target())
    with authorization_scope(PROOF), pytest.raises(PersistenceValidationError):
        store.web_quote_proposal(target(), apply=True)
    with authorization_scope(PROOF), pytest.raises(PersistenceValidationError):
        store.web_quote_proposal(
            target().model_copy(update={"owner_user_id": UUID(int=0)})
        )
    factory.assert_not_called()


def test_lost_commit_is_not_retried() -> None:
    store, factory, session = fixture(proposal(reviewed=True).model_dump(mode="json"))
    session.begin.return_value.__exit__.side_effect = OperationalError(
        "synthetic private query", {}, Exception("lost commit")
    )
    with authorization_scope(PROOF), pytest.raises(PersistenceUnavailableError):
        store.web_quote_proposal(target(decided=True), apply=True)
    assert factory.call_count == 1 and session.scalar.call_count == 1


@pytest.mark.parametrize(
    "field",
    ["actor_user_id", "replacement_quote", "actual_usd_nano", "authority_sha256"],
)
def test_browser_cannot_choose_pricing_or_authority(field: str) -> None:
    value = {**target(decided=True).model_dump(mode="json"), field: "untrusted"}
    with pytest.raises(ValidationError):
        WebQuoteDecision.model_validate_json(json.dumps(value))
