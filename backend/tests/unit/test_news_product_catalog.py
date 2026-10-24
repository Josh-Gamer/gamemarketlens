"""Catalog truncation/missing fields must fail closed, never imply zero usage."""

from copy import deepcopy
from typing import Any, cast
from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import news_product_catalog as catalog


def envelope() -> dict[str, Any]:
    return {
        "function_count": catalog.FUNCTION_LIMIT - 1,
        "snapshot": {
            "relations": [],
            "schema": [],
            "extra_types": False,
            "triggers": [],
            "catalog": {
                "sha256": "0" * 64,
                "counts": {
                    key: limit - 1 for key, limit in catalog.LIMITS._asdict().items()
                },
            },
        },
    }


def connection_for(value: object) -> Connection:
    connection = MagicMock(spec=Connection)
    connection.execute.return_value.scalar_one.return_value = value
    return cast(Connection, connection)


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        {},
        {"function_count": 1},
        {"snapshot": {}},
        envelope() | {"function_count": True},
        envelope() | {"function_count": -1},
        envelope() | {"function_count": catalog.FUNCTION_LIMIT},
    ],
)
def test_incomplete_outer_inventory_is_rejected(invalid: object) -> None:
    with pytest.raises(ValueError, match="inventory"):
        catalog.news_snapshot(connection_for(invalid), compact=True)


@pytest.mark.parametrize("field", ["relations", "schema", "extra_types", "triggers"])
def test_missing_envelope_field_never_becomes_an_empty_value(field: str) -> None:
    value = envelope()
    del value["snapshot"][field]
    with pytest.raises(ValueError, match="envelope"):
        catalog.news_snapshot(connection_for(value), compact=True)


@pytest.mark.parametrize("field", catalog.LIMITS._fields)
@pytest.mark.parametrize("fault", ["missing", "boolean", "overflow"])
def test_missing_or_truncated_catalog_count_is_rejected(field: str, fault: str) -> None:
    value = envelope()
    counts = value["snapshot"]["catalog"]["counts"]
    if fault == "missing":
        del counts[field]
    elif fault == "boolean":
        counts[field] = False
    else:
        counts[field] = catalog.LIMITS._asdict()[field]
    with pytest.raises(ValueError, match="digest"):
        catalog.news_snapshot(connection_for(value), compact=True)


@pytest.mark.parametrize("field", ["relations", "triggers"])
def test_outer_relation_and_trigger_truncation_is_rejected(field: str) -> None:
    value = envelope()
    bound = catalog.RELATION_LIMIT if field == "relations" else catalog.TRIGGER_LIMIT
    value["snapshot"][field] = [None] * bound
    with pytest.raises(ValueError, match="oversized"):
        catalog.news_snapshot(connection_for(value), compact=True)


@pytest.mark.parametrize("digest", ["", "g" * 64, "0" * 63, None])
def test_invalid_database_digest_is_rejected(digest: object) -> None:
    value = envelope()
    value["snapshot"]["catalog"]["sha256"] = digest
    with pytest.raises(ValueError, match="digest"):
        catalog.news_snapshot(connection_for(value), compact=True)


def test_well_shaped_but_different_catalog_is_not_admitted() -> None:
    value = envelope()
    original = deepcopy(value)
    # It is well shaped, but no exact schema/body/ACL fingerprint matches.
    with pytest.raises(ValueError, match="incompatible"):
        catalog.admit_news_catalog(connection_for(value))
    assert value == original
