"""SC46 exact admission rejects partial catalogs and never falls back to SC45."""

from typing import Any, cast
from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    commercial_product_catalog as commercial,
)
from game_market_intel.storage.postgresql import (
    controlled_policy_catalog as controlled,
)
from game_market_intel.storage.postgresql import (
    model_capacity_catalog as jobs,
)
from game_market_intel.storage.postgresql import (
    password_recovery_catalog as passwords,
)
from game_market_intel.storage.postgresql import (
    product_outcome_catalog as predecessor_catalog,
)
from game_market_intel.storage.postgresql import (
    security_contract as security,
)


def envelope() -> dict[str, Any]:
    return {
        "function_count": commercial.FUNCTION_LIMIT - 1,
        "snapshot": {
            "relations": [],
            "schema": [],
            "extra_types": False,
            "triggers": [],
            "catalog": {
                "sha256": "0" * 64,
                "counts": {
                    key: limit - 1 for key, limit in commercial.LIMITS._asdict().items()
                },
            },
        },
    }


@pytest.mark.parametrize("field", commercial.LIMITS._fields)
@pytest.mark.parametrize("fault", ["missing", "boolean", "overflow"])
def test_missing_or_truncated_counts_never_imply_a_valid_catalog(
    field: str, fault: str
) -> None:
    value = envelope()
    counts = value["snapshot"]["catalog"]["counts"]
    if fault == "missing":
        del counts[field]
    elif fault == "boolean":
        counts[field] = False
    else:
        counts[field] = commercial.LIMITS._asdict()[field]
    connection = MagicMock(spec=Connection)
    connection.execute.return_value.scalar_one.return_value = value
    with pytest.raises(ValueError, match="digest"):
        commercial.admit_commercial_catalog(cast(Connection, connection))


@pytest.mark.parametrize("consumer", ["administration", "jobs", "password"])
def test_rejected_successor_never_retries_a_predecessor(
    monkeypatch: pytest.MonkeyPatch, consumer: str
) -> None:
    monkeypatch.setattr(
        security, "latest_security_profile", lambda _connection: commercial.CONTRACT
    )
    predecessor = MagicMock()
    monkeypatch.setattr(
        predecessor_catalog, "admit_product_outcome_catalog", predecessor
    )
    candidate = MagicMock(side_effect=ValueError("exact catalog rejected"))
    monkeypatch.setattr(commercial, "admit_commercial_catalog", candidate)
    connection = cast(Connection, MagicMock(spec=Connection))
    with pytest.raises(ValueError, match="exact catalog rejected"):
        if consumer == "administration":
            controlled.admit_administration_version(connection)
        elif consumer == "jobs":
            jobs.admit_product_job_catalog(connection)
        else:
            passwords.admit_password_catalog(connection, revision=commercial.CONTRACT)
    candidate.assert_called_once_with(connection)
    predecessor.assert_not_called()
