"""Ledger presentation keeps missing money, known zero and credit usage distinct."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_web_accounting import (
    WebAccountingItem,
    WebAccountingPage,
    WebAccountingQuery,
)
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.persistence_errors import PersistenceOperationError

if TYPE_CHECKING:
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_postgresql_administration import PROOF, fixture


def item(status: str = "unknown") -> WebAccountingItem:
    return WebAccountingItem.model_validate_json(
        json.dumps(
            dict(
                operation_id=str(UUID(int=20)),
                attempt_id=str(UUID(int=21)),
                source="official_web_search",
                created_at=datetime.now(UTC).isoformat(),
                state={"not_dispatched": "reserved", "released": "released"}.get(
                    status, "finished"
                ),
                reserved_usd_nano=100,
                held_usd_nano=0 if status in {"posted", "released"} else 100,
                actual_usd_nano=0 if status == "posted" else None,
                verified_usd_nano=0
                if status in {"posted", "posting_pending"}
                else None,
                receipt_sha256="a" * 64
                if status in {"posted", "posting_pending"}
                else None,
                money_status=status,
                assessed_usd_nano=0,
                original_assessed_usd_nano=None,
                budget_assessed_at=None,
                actual_credits=None,
                held_credits="0" if status == "released" else "1",
                quote_review_required=False,
            )
        )
    )


@pytest.mark.parametrize(
    "status",
    [
        "not_dispatched",
        "released",
        "unknown",
        "posting_pending",
        "posted",
    ],
)
def test_five_money_states_preserve_separate_credit_hold(status: str) -> None:
    value = item(status)
    assert value.actual_credits is None
    assert (value.actual_usd_nano == 0) == (status == "posted")


@pytest.mark.parametrize(
    "field",
    [
        "actual_usd_nano",
        "verified_usd_nano",
        "receipt_sha256",
        "actual_credits",
        "held_credits",
        "money_status",
        "assessed_usd_nano",
        "original_assessed_usd_nano",
        "budget_assessed_at",
    ],
)
def test_missing_fields_are_not_defaulted_to_zero(field: str) -> None:
    value = item().model_dump(mode="json")
    value.pop(field)
    with pytest.raises(ValidationError):
        WebAccountingItem.model_validate_json(json.dumps(value))


def test_conflicting_known_money_and_snapshot_binding_are_refused() -> None:
    value = item("posted").model_dump(mode="json")
    value["verified_usd_nano"] = 1
    with pytest.raises(ValidationError):
        WebAccountingItem.model_validate_json(json.dumps(value))
    query = WebAccountingQuery(owner_user_id=UUID(int=10))
    page = WebAccountingPage(
        owner_user_id=UUID(int=11),
        after_operation_id=None,
        items=(item(),),
        next_operation_id=None,
    )
    store, _, _ = fixture(page.model_dump(mode="json"))
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read_web_accounting(query)


def test_page_cursor_is_bounded_ordered_and_bound_to_account() -> None:
    rows = tuple(
        item().model_copy(update={"operation_id": UUID(int=30 + i)}) for i in range(20)
    )
    page = WebAccountingPage(
        owner_user_id=UUID(int=10),
        after_operation_id=None,
        items=rows,
        next_operation_id=rows[-1].operation_id,
    )
    store, _, session = fixture(page.model_dump(mode="json"))
    with authorization_scope(PROOF):
        assert (
            store.read_web_accounting(WebAccountingQuery(owner_user_id=UUID(int=10)))
            == page
        )
    query, values = session.scalar.call_args.args
    assert "read_administration_web_accounting" in str(query)
    assert values == dict(owner=PROOF.owner, target=UUID(int=10), after=None)
    for altered in (
        {"items": rows + (rows[-1],)},
        {"items": rows[::-1]},
        {"next_operation_id": UUID(int=99)},
        {"after_operation_id": UUID(int=31)},
    ):
        with pytest.raises(ValidationError):
            WebAccountingPage.model_validate_json(
                page.model_copy(update=altered).model_dump_json()
            )
