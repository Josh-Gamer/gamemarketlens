"""Read-only capability admission rejects incompatible or overprivileged databases."""

from __future__ import annotations

import traceback
from typing import Any
from unittest.mock import Mock

import pytest
from sqlalchemy.engine import URL

from game_market_intel.api import bff_application_database as admission
from game_market_intel.storage.postgresql import POSTGRESQL_METADATA
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.security_roles import (
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
)

CANARY = "PRIVATE-SYNTHETIC-G18G-DB-CANARY"


def catalog(category: admission.ApplicationLogin) -> list[Any]:
    role = next(
        item.target
        for item in ENVIRONMENT_LOGIN_MEMBERSHIPS
        if item.login_class == category
    )
    tables = [
        (
            table.name,
            "r",
            True,
            True,
            "gmi_schema_owner",
            category == "authenticated",
            False,
        )
        for table in POSTGRESQL_METADATA.tables.values()
    ]
    functions = []
    for name, signature in admission._FUNCTION_SIGNATURES.items():
        family = (
            "pre_auth"
            if name in admission._PREAUTH_FUNCTIONS
            else "auth"
            if name in admission._AUTH_FUNCTIONS
            else "authenticated"
        )
        owner = (
            "gmi_preauth_function_owner"
            if family == "pre_auth"
            else "gmi_auth_function_owner"
        )
        functions.append(
            (name, "f", True, owner, category == family, category == family, *signature)
        )
    return [
        None,
        None,
        (
            "task_db",
            "task_login",
            "task_login",
            True,
            False,
            False,
            False,
            False,
            False,
        ),
        (False,) * 6,
        [(role, "task_login", False, True, False)],
        ("gmi_schema_owner", True, False, False),
        tables,
        False,
        [],
        functions,
    ]


def execute_catalog(
    monkeypatch: pytest.MonkeyPatch,
    rows: list[Any],
    category: admission.ApplicationLogin,
    failure: int | None = None,
) -> list[str]:
    engine = create_postgresql_engine(
        URL.create(
            "postgresql+psycopg",
            username="task_login",
            password=CANARY,
            host="localhost",
            database="task_db",
        )
    )
    if not rows[8]:
        rows[8] = [
            (
                table.name,
                column.name,
                not column.nullable,
                column.type.compile(dialect=engine.dialect)
                .lower()
                .replace("varchar", "character varying")
                .split(" collate ", 1)[0],
                getattr(column.type, "collation", None),
            )
            for table in POSTGRESQL_METADATA.tables.values()
            for column in table.columns
        ]
    connection = Mock()
    # Exact report CHECKs are accepted separately by synthetic PG acceptance;
    # retain this unit's historical privilege/column/function inventory contract.
    checks = Mock()
    monkeypatch.setattr(admission, "admit_report_family_catalog", checks)
    statements: list[str] = []

    def execute(statement: Any, *args: Any) -> Mock:
        index = len(statements)
        statements.append(str(statement))
        if index == failure:
            raise RuntimeError(CANARY)
        result = Mock()
        result.one.return_value = rows[index]
        result.all.return_value = rows[index]
        result.scalar_one.return_value = rows[index]
        return result

    connection.execute.side_effect = execute
    context = Mock()
    context.__enter__ = Mock(return_value=connection)
    context.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(engine, "connect", lambda: context)
    try:
        assert admission.admit_application_database(engine, category) == "g17aj0013"
        checks.assert_called_once_with(connection, "g17aj0013")
        assert context.__exit__.call_count == 1
        return statements
    finally:
        engine.dispose()


@pytest.mark.parametrize("category", ["authenticated", "pre_auth", "auth"])
def test_only_bounded_metadata_read_after_readonly_transaction(
    monkeypatch: pytest.MonkeyPatch, category: admission.ApplicationLogin
) -> None:
    statements = execute_catalog(monkeypatch, catalog(category), category)
    assert statements[:2] == [
        "SET TRANSACTION READ ONLY",
        "SET LOCAL statement_timeout = '5s'",
    ]
    assert len(statements) == 10
    assert all(sql.startswith("SELECT ") for sql in statements[2:])
    assert all("FROM gmi." not in sql for sql in statements)
    assert "LIMIT 3" in statements[4]
    # SC21 adds eight tables; SC23 adds three source tables. Keep one sentinel.
    assert "LIMIT 76" in statements[6]
    assert "LIMIT 371" in statements[8]
    assert "LIMIT 63" in statements[9]  # This fixture is the base security profile.


@pytest.mark.parametrize("failure", range(10))
def test_every_database_failure_is_secret_safe(
    monkeypatch: pytest.MonkeyPatch, failure: int
) -> None:
    with pytest.raises(admission.BffDatabaseAdmissionError) as caught:
        execute_catalog(monkeypatch, catalog("auth"), "auth", failure)
    assert str(caught.value) == "BFF database admission failed."
    assert CANARY not in "".join(traceback.format_exception(caught.value))


@pytest.mark.parametrize(
    ("section", "row", "column", "replacement"),
    [
        (2, None, 0, "wrong_db"),
        (2, None, 1, "other_login"),
        (2, None, 2, "gmi_schema_owner"),
        (2, None, 3, False),
        *[(2, None, flag, True) for flag in range(4, 9)],
        *[(3, None, flag, True) for flag in range(6)],
        (4, 0, 0, "gmi_operator_runtime"),
        (4, 0, 2, True),
        (4, 0, 3, False),
        (4, 0, 4, True),
        (5, None, 0, "other_owner"),
        (5, None, 1, False),
        (5, None, 2, True),
        (5, None, 3, True),
        (6, 0, 0, "wrong_table"),
        (6, 0, 1, "v"),
        (6, 0, 2, False),
        (6, 0, 3, False),
        (6, 0, 4, "task_login"),
        (6, 0, 5, True),
        (6, 0, 6, True),
        (9, 0, 0, "wrong_function"),
        (9, 0, 1, "p"),
        (9, 0, 2, False),
        (9, 0, 3, "task_login"),
        (9, 0, 4, True),
        (9, 0, 5, True),
        (9, 0, 6, "uuid"),
        (9, 0, 7, "boolean"),
    ],
)
def test_rejects_wrong_identity_privilege_and_interface(
    monkeypatch: pytest.MonkeyPatch,
    section: int,
    row: int | None,
    column: int,
    replacement: Any,
) -> None:
    rows = catalog("auth")
    original = list(rows[section] if row is None else rows[section][row])
    original[column] = replacement
    if row is None:
        rows[section] = tuple(original)
    else:
        rows[section][row] = tuple(original)
    with pytest.raises(admission.BffDatabaseAdmissionError):
        execute_catalog(monkeypatch, rows, "auth")


@pytest.mark.parametrize("section", [4, 6, 9])
@pytest.mark.parametrize("mutation", ["missing", "extra"])
def test_rejects_missing_or_extra_objects_and_memberships(
    monkeypatch: pytest.MonkeyPatch, section: int, mutation: str
) -> None:
    rows = catalog("auth")
    if mutation == "missing":
        rows[section].pop()
    else:
        rows[section].append(rows[section][0])
    with pytest.raises(admission.BffDatabaseAdmissionError):
        execute_catalog(monkeypatch, rows, "auth")


@pytest.mark.parametrize("section", [7, 8])
def test_rejects_broadened_privilege_or_incompatible_column(
    monkeypatch: pytest.MonkeyPatch, section: int
) -> None:
    rows = catalog("auth")
    rows[section] = True if section == 7 else [("users", "user_id", True, "text")]
    with pytest.raises(admission.BffDatabaseAdmissionError):
        execute_catalog(monkeypatch, rows, "auth")
