"""Compact transfer retains exact admission and missing/overflow rejection."""

from copy import deepcopy
from typing import Any, cast
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import product_queue_catalog as catalog
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)


def compact_value(value: object) -> dict[str, Any]:
    return {
        "function_count": 1,
        "snapshot": {
            "relations": [["product_jobs", "r"]],
            "schema": [["owner", "ACL"]],
            "extra_types": False,
            "catalog": value,
            "triggers": [["product_jobs", "guard", "O", "definition"]],
        },
    }


def connection_for(value: object, *, compact: bool = True) -> Connection:
    connection = MagicMock(spec=Connection)
    if compact:
        connection.execute.return_value.scalar_one.return_value = compact_value(value)
        return cast(Connection, connection)
    connection.execute.side_effect = [
        MagicMock(**{"all.return_value": [("product_jobs", "r")]}),
        MagicMock(**{"scalars.return_value.all.return_value": ["test_function"]}),
        MagicMock(
            **{"all.return_value": [("product_jobs", "guard", "O", "definition")]}
        ),
        MagicMock(**{"scalar_one.return_value": value}),
        MagicMock(**{"all.return_value": [("gmi", "owner", "ACL")]}),
    ]
    connection.scalar.return_value = False
    return cast(Connection, connection)


def digest() -> dict[str, Any]:
    return {"sha256": "a" * 64, "counts": dict.fromkeys(catalog.LIMITS._fields, 1)}


def test_frozen_digest_and_outer_catalog_are_both_required() -> None:
    snapshot = catalog.product_queue_snapshot(connection_for(digest()), compact=True)
    expected = catalog_fingerprint(snapshot)
    with patch.object(catalog, "PRODUCT_QUEUE_COMPACT_SHA256", expected):
        catalog.admit_product_queue_catalog(connection_for(digest()))
        changed = digest() | {"sha256": "b" * 64}
        with pytest.raises(ValueError, match="incompatible"):
            catalog.admit_product_queue_catalog(connection_for(changed))
        for key in ("relations", "schema", "extra_types", "triggers"):
            altered = deepcopy(snapshot)
            altered[key] = None
            with (
                patch.object(catalog, "product_queue_snapshot", return_value=altered),
                pytest.raises(ValueError, match="incompatible"),
            ):
                catalog.admit_product_queue_catalog(connection_for(digest()))
    with (
        patch.object(catalog, "PRODUCT_QUEUE_COMPACT_SHA256", ""),
        pytest.raises(ValueError, match="incompatible"),
    ):
        catalog.admit_product_queue_catalog(connection_for(digest()))


@pytest.mark.parametrize("value", [None, {}, {"sha256": "a" * 64}, "a" * 64])
def test_missing_digest_projection_is_not_a_valid_empty_catalog(value: object) -> None:
    with pytest.raises(ValueError, match="incomplete"):
        catalog.product_queue_snapshot(connection_for(value), compact=True)


@pytest.mark.parametrize("value", [None, True, "1", -1, catalog.LIMITS.functions])
def test_bad_or_overflow_count_is_refused(value: object) -> None:
    observed = digest()
    observed["counts"]["functions"] = value
    with pytest.raises(ValueError, match="incomplete"):
        catalog.product_queue_snapshot(connection_for(observed), compact=True)


@pytest.mark.parametrize("value", [None, "", "a" * 63, "A" * 64, True])
def test_invalid_digest_is_refused(value: object) -> None:
    observed = digest() | {"sha256": value}
    with pytest.raises(ValueError, match="incomplete"):
        catalog.product_queue_snapshot(connection_for(observed), compact=True)


def test_full_capture_remains_available_without_compact_admission() -> None:
    full = {name: [{"retained": name}] for name in catalog.LIMITS._fields}
    result = catalog.product_queue_snapshot(connection_for(full, compact=False))
    assert result["catalog"] == full
    with pytest.raises(ValueError, match="incomplete"):
        catalog.product_queue_snapshot(connection_for(digest(), compact=False))


def test_one_statement_still_rereads_and_refuses_changed_catalog() -> None:
    connection = cast(MagicMock, connection_for(digest()))
    expected = catalog_fingerprint(compact_value(digest())["snapshot"])
    with patch.object(catalog, "PRODUCT_QUEUE_COMPACT_SHA256", expected):
        catalog.admit_product_queue_catalog(connection)
        assert connection.execute.call_count == 1
        assert str(connection.execute.call_args.args[0]) == catalog.COMPACT_SNAPSHOT_SQL
        changed = digest() | {"sha256": "b" * 64}
        connection.execute.return_value.scalar_one.return_value = compact_value(changed)
        with pytest.raises(ValueError, match="incompatible"):
            catalog.admit_product_queue_catalog(connection)
        assert connection.execute.call_count == 2


@pytest.mark.parametrize("value", [None, {}, [], {"snapshot": {}}])
def test_missing_single_statement_envelope_fails(value: object) -> None:
    connection = cast(MagicMock, connection_for(digest()))
    connection.execute.return_value.scalar_one.return_value = value
    with pytest.raises(ValueError, match="incomplete"):
        catalog.product_queue_snapshot(connection, compact=True)


@pytest.mark.parametrize("value", [None, True, "1", -1, catalog.FUNCTION_LIMIT])
def test_function_name_overflow_and_missing_count_fail(value: object) -> None:
    connection = cast(MagicMock, connection_for(digest()))
    observed = compact_value(digest()) | {"function_count": value}
    connection.execute.return_value.scalar_one.return_value = observed
    with pytest.raises(ValueError, match="incomplete"):
        catalog.product_queue_snapshot(connection, compact=True)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("relations", None),
        ("schema", {}),
        ("triggers", None),
        ("extra_types", None),
        ("relations", [["extra", "r"]] * catalog.RELATION_LIMIT),
        ("triggers", [["extra", "guard", "O", "definition"]] * catalog.TRIGGER_LIMIT),
    ],
)
def test_outer_projection_type_and_overflow_fail(field: str, value: object) -> None:
    connection = cast(MagicMock, connection_for(digest()))
    observed = compact_value(digest())
    observed["snapshot"][field] = value
    connection.execute.return_value.scalar_one.return_value = observed
    with pytest.raises(ValueError, match="incomplete"):
        catalog.product_queue_snapshot(connection, compact=True)
