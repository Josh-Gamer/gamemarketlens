"""Account directory validation, binding and minimal labels."""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_accounts import (
    AdministrationAccountPage,
    AdministrationAccountQuery,
)
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.persistence_errors import PersistenceOperationError

if TYPE_CHECKING:
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_postgresql_administration import PROOF, fixture

PAGE = AdministrationAccountPage(
    observed_at=datetime(2026, 10, 11, tzinfo=UTC),
    search="",
    after_user_id=None,
    items=(),
    next_user_id=None,
    policy_active=False,
)


@pytest.mark.parametrize("search", [" space", "space ", "a\n", "a\x7f", "中" * 107])
def test_invalid_queries_refused(search: str) -> None:
    with pytest.raises(ValidationError):
        AdministrationAccountQuery(search=search)


@pytest.mark.parametrize(
    "search", ["", "User+_%@example.invalid", "中" * 100, str(UUID(int=4))]
)
def test_literal_queries_are_not_patterns(search: str) -> None:
    query = AdministrationAccountQuery(search=search)
    assert query.search == search
    assert search not in repr(query) or not search


@pytest.mark.parametrize(
    "case", ["order", "duplicate", "cursor", "overflow", "unverified_field"]
)
def test_unsafe_page_refused(case: str) -> None:
    raw = PAGE.model_dump(mode="json")
    item = {
        "user_id": str(UUID(int=2)),
        "verified_email": "two@example.invalid",
        "exempt": False,
    }
    raw["items"] = [item]
    if case == "order":
        raw["items"].append({**item, "user_id": str(UUID(int=1))})
    elif case == "duplicate":
        raw["items"].append(item)
    elif case == "cursor":
        raw["after_user_id"] = item["user_id"]
    elif case == "overflow":
        raw["next_user_id"] = item["user_id"]
    else:
        raw["items"][0]["subject"] = "private-provider-identity"
    with pytest.raises(ValidationError):
        AdministrationAccountPage.model_validate_json(json.dumps(raw))


@pytest.mark.parametrize(
    "field,value", [("search", "foreign"), ("after_user_id", str(UUID(int=1)))]
)
def test_store_refuses_a_page_from_another_query(field: str, value: str) -> None:
    raw = PAGE.model_dump(mode="json")
    raw[field] = value
    store, _, _ = fixture(raw)
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read_accounts(AdministrationAccountQuery())


def test_query_uses_bound_parameters_and_passive_owner_proof() -> None:
    query = AdministrationAccountQuery(search="'_%")
    raw = PAGE.model_dump(mode="json")
    raw["search"] = query.search
    store, _, session = fixture(raw)
    with authorization_scope(PROOF):
        assert store.read_accounts(query).search == query.search
    statement, parameters = session.scalar.call_args.args
    assert (
        str(statement)
        == "SELECT gmi.read_administration_accounts(:owner,:search,:after)"
    )
    assert parameters == {"owner": PROOF.owner, "search": query.search, "after": None}
