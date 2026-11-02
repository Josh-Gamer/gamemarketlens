"""Candidate metadata must be complete and exact; no permissive fallback."""

from typing import Any, cast
from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    commercial_product_catalog as predecessor_catalog,
)
from game_market_intel.storage.postgresql import (
    controlled_policy_catalog as controlled,
)
from game_market_intel.storage.postgresql import (
    event_product_catalog as events,
)
from game_market_intel.storage.postgresql import (
    model_capacity_catalog as jobs,
)
from game_market_intel.storage.postgresql import (
    model_queue_budget_catalog as execution,
)
from game_market_intel.storage.postgresql import (
    password_recovery_catalog as passwords,
)
from game_market_intel.storage.postgresql import (
    security_contract as security,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)


def envelope() -> dict[str, Any]:
    return {
        "function_count": events.FUNCTION_LIMIT - 1,
        "snapshot": {
            "relations": [],
            "schema": [],
            "extra_types": False,
            "triggers": [],
            "catalog": {
                "sha256": "0" * 64,
                "counts": {
                    name: bound - 1 for name, bound in events.LIMITS._asdict().items()
                },
            },
        },
    }


def connection(value: dict[str, Any]) -> Connection:
    result = MagicMock(spec=Connection)
    result.execute.return_value.scalar_one.return_value = value
    return cast(Connection, result)


@pytest.mark.parametrize("field", events.LIMITS._fields)
@pytest.mark.parametrize("fault", ["missing", "boolean", "overflow"])
def test_partial_or_truncated_inventory_is_refused(field: str, fault: str) -> None:
    value = envelope()
    counts = value["snapshot"]["catalog"]["counts"]
    if fault == "missing":
        del counts[field]
    elif fault == "boolean":
        counts[field] = False
    else:
        counts[field] = events.LIMITS._asdict()[field]
    with pytest.raises(ValueError, match="digest"):
        events.event_snapshot(connection(value), compact=True)


@pytest.mark.parametrize("fault", ["missing", "boolean", "overflow", "extra"])
def test_function_inventory_is_required(fault: str) -> None:
    value = envelope()
    if fault == "missing":
        del value["function_count"]
    elif fault == "boolean":
        value["function_count"] = True
    elif fault == "overflow":
        value["function_count"] = events.FUNCTION_LIMIT
    else:
        value["unexpected"] = 1
    with pytest.raises(ValueError, match="inventory"):
        events.event_snapshot(connection(value), compact=True)


@pytest.mark.parametrize(
    "consumer", ["administration", "jobs", "password", "execution"]
)
def test_rejected_successor_never_retries_a_predecessor(
    monkeypatch: pytest.MonkeyPatch, consumer: str
) -> None:
    monkeypatch.setattr(
        security, "latest_security_profile", lambda _connection: events.CONTRACT
    )
    predecessor = MagicMock()
    monkeypatch.setattr(predecessor_catalog, "admit_commercial_catalog", predecessor)
    candidate = MagicMock(side_effect=ValueError("exact catalog rejected"))
    monkeypatch.setattr(events, "admit_event_catalog", candidate)
    mock = MagicMock(spec=Connection)
    mock.execute.return_value.scalar_one.return_value = (
        f"SELECT '{events.CONTRACT}'::text"
    )
    selected = cast(Connection, mock)
    with pytest.raises(ValueError, match="exact catalog rejected"):
        if consumer == "administration":
            controlled.admit_administration_version(selected)
        elif consumer == "jobs":
            jobs.admit_product_job_catalog(selected)
        elif consumer == "execution":
            execution.admit_product_execution_catalog(selected)
        else:
            passwords.admit_password_catalog(selected, revision=events.CONTRACT)
    candidate.assert_called_once_with(selected)
    predecessor.assert_not_called()


def test_exact_frozen_fingerprint_and_no_unfrozen_admission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = envelope()
    monkeypatch.setattr(events, "EVENT_COMPACT_SHA256", "")
    with pytest.raises(ValueError, match="incompatible"):
        events.admit_event_catalog(connection(value))
    monkeypatch.setattr(
        events, "EVENT_COMPACT_SHA256", catalog_fingerprint(value["snapshot"])
    )
    events.admit_event_catalog(connection(value))
    value["snapshot"]["catalog"]["sha256"] = "1" * 64
    with pytest.raises(ValueError, match="incompatible"):
        events.admit_event_catalog(connection(value))
