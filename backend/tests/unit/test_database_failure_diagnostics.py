"""Database diagnosis is finite and cannot expose exception, SQL or parameters."""

import json
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_standing_exchange import ExchangeTrace
from game_market_intel.api.request_diagnostics import (
    RequestDiagnostics,
    diagnostic_research_failure,
)
from game_market_intel.identity.discovery_observation import (
    reset_discovery_observer,
    set_discovery_observer,
)
from game_market_intel.sources.database_failure_diagnostics import (
    database_failure_label,
)
from game_market_intel.storage.persistence_errors import PersistenceOperationError


class SyntheticDatabaseError(Exception):
    def __init__(self, state: object, message: str) -> None:
        self.sqlstate = state
        self.diag = SimpleNamespace(message_primary=message)
        super().__init__("PRIVATE_DATABASE_EXCEPTION")


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("57014", "query_cancelled"),
        ("55P03", "lock_unavailable"),
        ("40P01", "deadlock"),
        ("40001", "serialization_failure"),
        ("42501", "permission_denied"),
        ("23505", "unique_conflict"),
        ("23503", "foreign_key_conflict"),
        ("23514", "constraint_rejected"),
        ("P0001", "contract_rejected"),
        ("P0002", "required_record_unavailable"),
        ("08006", "connection_failure"),
        ("PRIVATE_STATE", "database_unclassified"),
        (None, "database_unclassified"),
    ],
)
def test_sqlstate_is_classified_without_sql_or_private_message(
    state: object, expected: str
) -> None:
    original = SyntheticDatabaseError(state, "PRIVATE_SERVER_MESSAGE")
    database = DBAPIError("PRIVATE_SQL", {"password": "PRIVATE_PARAMETER"}, original)
    wrapper = RuntimeError("PRIVATE_WRAPPER")
    wrapper.__context__ = database
    label = database_failure_label(wrapper)
    assert label == expected and "PRIVATE" not in label
    records: list[str] = []
    BffResearchObservation(records.append).study_failure(wrapper)
    (record,) = records
    assert "PRIVATE" not in record
    parsed = json.loads(record)
    assert parsed["database"] == expected
    assert parsed["sqlstate"] == (None if state == "PRIVATE_STATE" else state)


@pytest.mark.parametrize(
    ("state", "primary", "expected"),
    [
        ("57014", "canceling statement due to statement timeout", "statement_timeout"),
        (
            "57014",
            "canceling statement due to user request",
            "query_cancelled_by_request",
        ),
        (
            "57014",
            "canceling statement due to statement timeout PRIVATE",
            "query_cancelled",
        ),
        ("57014", "canceling statement due to user request PRIVATE", "query_cancelled"),
        ("57014", "Trial discovery proof unavailable.", "query_cancelled"),
        ("57014", None, "query_cancelled"),
        ("57014", ["PRIVATE"], "query_cancelled"),
        ("55P03", "canceling statement due to statement timeout", "lock_unavailable"),
        ("P0001", "canceling statement due to user request", "contract_rejected"),
    ],
)
def test_cancellation_requires_matching_state_and_exact_driver_primary(
    state: str, primary: object, expected: str
) -> None:
    original = SyntheticDatabaseError(state, "PRIVATE")
    original.diag.message_primary = primary
    wrapper = RuntimeError("canceling statement due to statement timeout")
    wrapper.__cause__ = DBAPIError("PRIVATE", None, original)
    assert database_failure_label(wrapper) == expected


def test_unreadable_primary_preserves_cancellation_without_guessing() -> None:
    class Broken(Exception):
        sqlstate = "57014"

        @property
        def diag(self) -> object:
            raise RuntimeError("PRIVATE")

    original = Broken("canceling statement due to user request")
    assert database_failure_label(DBAPIError(None, None, original)) == "query_cancelled"


def test_only_exact_fixed_server_contract_messages_are_named() -> None:
    original = SyntheticDatabaseError("P0001", "Trial discovery proof unavailable.")
    assert database_failure_label(DBAPIError(None, None, original)) == "discovery_proof"
    original.diag.message_primary += " PRIVATE_SUFFIX"
    label = database_failure_label(DBAPIError(None, None, original))
    assert label == "contract_rejected"


@pytest.mark.parametrize(
    ("primary", "label"),
    [
        ("Lookup handoff unavailable", "task_lock_or_isolation"),
        ("Invalid task session", "task_session_or_permission"),
        ("Task out of order", "task_order_or_scope"),
        ("Task deadline unavailable", "task_deadline"),
        ("Task history intent differs", "task_history_intent"),
    ],
)
def test_task_trace_requires_exact_raise_and_preserves_first_error(
    primary: str, label: str
) -> None:
    for state, message, expected in (
        ("P0001", primary, label),
        ("P0002", primary, "required_record_unavailable"),
        ("P0001", primary + " PRIVATE_SUFFIX", "contract_rejected"),
        ("P0001", "PRIVATE_UNKNOWN", "contract_rejected"),
    ):
        records: list[dict[str, object]] = []
        token = set_discovery_observer(records.append)
        try:
            trace = ExchangeTrace("submit", "submit_sql", "entered")
            with pytest.raises(DBAPIError), trace.observe():
                raise DBAPIError(
                    "PRIVATE_SQL",
                    {"secret": "PRIVATE_PARAMETER"},
                    SyntheticDatabaseError(state, message),
                )
            trace.stage = "close"
            trace.report(RuntimeError("PRIVATE_CLEANUP"))
        finally:
            reset_discovery_observer(token)
        assert records == [
            {
                "submit_stage": "submit_sql",
                "transaction": "entered",
                "reason": "database",
                "database": expected,
                "sqlstate": state,
            }
        ]


def test_password_revalidation_label_requires_exact_owned_message() -> None:
    original = SyntheticDatabaseError(
        "P0002", "Password safety verification unavailable."
    )
    assert database_failure_label(DBAPIError(None, None, original)) == (
        "password_revalidation_unavailable"
    )
    original.diag.message_primary += " PRIVATE_SUFFIX"
    assert database_failure_label(DBAPIError(None, None, original)) == (
        "required_record_unavailable"
    )


def test_unrelated_or_cyclic_errors_do_not_gain_database_classification() -> None:
    first, second = RuntimeError("PRIVATE_A"), RuntimeError("PRIVATE_B")
    first.__context__, second.__context__ = second, first
    assert database_failure_label(first) is None


def test_capacity_persistence_wrapper_retains_finite_database_diagnosis() -> None:
    receipts: list[str] = []
    app = FastAPI()
    app.add_middleware(RequestDiagnostics, sink=receipts.append)

    @app.get("/api/v1/failure")
    async def fail() -> dict[str, bool]:
        error = PersistenceOperationError()
        error.__context__ = DBAPIError(
            "PRIVATE_SQL",
            {"private": "PRIVATE_PARAMETER"},
            SyntheticDatabaseError("55P03", "PRIVATE_SERVER_MESSAGE"),
        )
        diagnostic_research_failure(error)
        return {"unchanged": True}

    with TestClient(app) as client:
        assert client.get("/api/v1/failure").json() == {"unchanged": True}
    rows = [json.loads(line) for line in receipts]
    assert [
        row["reason"] for row in rows if row["event"] == "research_database_failed"
    ] == ["lock_unavailable"]
    assert "PRIVATE" not in "\n".join(receipts)
