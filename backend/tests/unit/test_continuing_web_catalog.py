"""Continuing successor must never fall back after exact-catalog rejection."""

from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    continuing_web_allowance_catalog as continuing,
)
from game_market_intel.storage.postgresql import controlled_policy_catalog as controlled
from game_market_intel.storage.postgresql import event_product_catalog as events
from game_market_intel.storage.postgresql import model_capacity_catalog as jobs
from game_market_intel.storage.postgresql import model_queue_budget_catalog as execution
from game_market_intel.storage.postgresql import password_recovery_catalog as passwords
from game_market_intel.storage.postgresql import security_contract as security
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

if TYPE_CHECKING:
    from test_event_product_catalog import connection, envelope
else:
    from tests.unit.test_event_product_catalog import connection, envelope


@pytest.mark.parametrize(
    "consumer", ["administration", "jobs", "password", "execution"]
)
def test_rejected_successor_never_retries_a_predecessor(
    monkeypatch: pytest.MonkeyPatch, consumer: str
) -> None:
    monkeypatch.setattr(
        security, "latest_security_profile", lambda _connection: continuing.CONTRACT
    )
    predecessor = MagicMock()
    monkeypatch.setattr(events, "admit_event_catalog", predecessor)
    candidate = MagicMock(side_effect=ValueError("exact catalog rejected"))
    monkeypatch.setattr(continuing, "admit_continuing_web_catalog", candidate)
    mock = MagicMock(spec=Connection)
    mock.execute.return_value.scalar_one.return_value = (
        f"SELECT '{continuing.CONTRACT}'::text"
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
            passwords.admit_password_catalog(selected, revision=continuing.CONTRACT)
    candidate.assert_called_once_with(selected)
    predecessor.assert_not_called()


def test_exact_frozen_fingerprint_and_no_unfrozen_admission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = envelope()
    monkeypatch.setattr(continuing, "CONTINUING_COMPACT_SHA256", "")
    with pytest.raises(ValueError, match="incompatible"):
        continuing.admit_continuing_web_catalog(connection(value))
    monkeypatch.setattr(
        continuing, "CONTINUING_COMPACT_SHA256", catalog_fingerprint(value["snapshot"])
    )
    continuing.admit_continuing_web_catalog(connection(value))
    value["snapshot"]["catalog"]["sha256"] = "1" * 64
    with pytest.raises(ValueError, match="incompatible"):
        continuing.admit_continuing_web_catalog(connection(value))
