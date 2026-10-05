"""Translated database failures retain finite reasons and never expose values."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import OperationalError

from game_market_intel.publication.saved_visual import SavedVisualDelivery
from game_market_intel.publication.visual_diagnostics import (
    reset_visual_observer,
    set_visual_observer,
    visual_event,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
    PersistenceNotFoundError,
    PersistenceOperationError,
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
    PersistenceValidationError,
)

if TYPE_CHECKING:
    from test_durable_visual_cache import durable_config
    from test_saved_visual_cache import prepare
    from test_saved_visual_configuration import NOW
else:
    from tests.unit.test_durable_visual_cache import durable_config
    from tests.unit.test_saved_visual_cache import prepare
    from tests.unit.test_saved_visual_configuration import NOW

PRIVATE = "SECRET_SQL_HOST_PARAMETERS_BODY"


class DriverFailure(Exception):
    def __init__(self, state: object) -> None:
        super().__init__(PRIVATE)
        self.sqlstate = state


def database_error(state: object) -> OperationalError:
    return OperationalError(PRIVATE, {"password": PRIVATE}, DriverFailure(state))


def observe(error: Exception) -> dict[str, object]:
    rows: list[dict[str, object]] = []
    token = set_visual_observer(rows.append)
    try:
        visual_event("cache_load", "failed", error=error)
    finally:
        reset_visual_observer(token)
    assert len(rows) == 1
    assert PRIVATE not in json.dumps(rows)
    assert set(rows[0]) == {
        "visual_stage",
        "visual_outcome",
        "failure_kind",
        "database_reason",
    }
    assert rows[0]["failure_kind"] == "database"
    return rows[0]


@pytest.mark.parametrize(
    ("kind", "reason"),
    [
        (PersistenceConflictError, "conflict"),
        (PersistenceNotFoundError, "not_found"),
        (PersistenceOperationError, "operation"),
        (PersistenceUnavailableError, "unavailable"),
        (PersistenceUnitOfWorkStateError, "transaction_state"),
        (PersistenceValidationError, "validation"),
        (PersistenceError, "unknown"),
    ],
)
def test_translated_storage_failure_is_not_an_internal_error(
    kind: type[PersistenceError], reason: str
) -> None:
    assert observe(kind())["database_reason"] == reason


@pytest.mark.parametrize(
    ("state", "reason"),
    [
        ("55P03", "lock_unavailable"),
        ("57014", "query_cancelled"),
        ("40001", "serialization"),
        ("40P01", "deadlock"),
        ("42501", "permission_denied"),
    ],
)
@pytest.mark.parametrize("suppressed", [False, True])
def test_bounded_code_survives_database_error_translation(
    state: str, reason: str, suppressed: bool
) -> None:
    try:
        try:
            raise database_error(state)
        except OperationalError as original:
            if suppressed:
                raise PersistenceUnavailableError() from None
            raise PersistenceUnavailableError() from original
    except PersistenceUnavailableError as wrapped:
        assert observe(wrapped)["database_reason"] == reason


@pytest.mark.parametrize("state", [PRIVATE, None, [], 57014])
def test_unknown_or_malformed_codes_are_never_emitted(state: object) -> None:
    assert observe(database_error(state))["database_reason"] == "unknown"


def test_cycle_and_chain_bound_do_not_disrupt_observation() -> None:
    cycle = PersistenceUnavailableError()
    cycle.__context__ = cycle
    assert observe(cycle)["database_reason"] == "unavailable"
    current: Exception = database_error("55P03")
    for _ in range(8):
        wrapped = PersistenceUnavailableError()
        wrapped.__cause__ = current
        current = wrapped
    assert observe(current)["database_reason"] == "unavailable"


def test_hostile_driver_attribute_cannot_replace_application_failure() -> None:
    class HostileDriver(Exception):
        @property
        def sqlstate(self) -> str:
            raise RuntimeError(PRIVATE)

    error = OperationalError(PRIVATE, {PRIVATE: PRIVATE}, HostileDriver())
    assert observe(error)["database_reason"] == "unknown"


def test_cache_load_failure_keeps_original_exception_and_zero_provider_calls() -> None:
    error = PersistenceUnavailableError()
    error.__context__ = database_error("55P03")
    rows: list[dict[str, object]] = []
    token = set_visual_observer(rows.append)
    admission = MagicMock()
    admission.cache.side_effect = error
    secrets = MagicMock(side_effect=AssertionError("No credential access"))
    transport = MagicMock(side_effect=AssertionError("No provider access"))
    delivery = SavedVisualDelivery(
        durable_config(), admission, secrets, lambda: NOW, transport
    )
    try:
        with pytest.raises(PersistenceUnavailableError) as caught:
            prepare(delivery)
        assert caught.value is error
        failed = [row for row in rows if row["visual_outcome"] == "failed"]
        assert [row["visual_stage"] for row in failed] == [
            "cache_load",
            "preparation",
        ]
        assert all(row["database_reason"] == "lock_unavailable" for row in failed)
        assert PRIVATE not in json.dumps(rows)
        admission.cache.assert_called_once()
        admission.check.assert_not_called()
        secrets.assert_not_called()
        transport.assert_not_called()
    finally:
        delivery.close()
        reset_visual_observer(token)
