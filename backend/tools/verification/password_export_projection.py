"""Read the R5 owned projection through the real narrow export reader."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from time import monotonic
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ExportTarget, ReadBudget, build_bundle
from game_market_intel.storage.postgresql.account_export import (
    PostgresqlAccountExportReader,
)
from tests.unit.test_account_export import request_for


def verify(
    admin: Engine,
    owner: UUID,
    output: Path,
    passed: Callable[[str], None],
) -> None:
    # Synthetic reader is independent of all application capability roles.
    # BYPASSRLS follows the existing manual export contract, with column SELECT
    # only. This is not the receiver or a proposed production principal.
    name = "gmi_r5_synthetic_export"
    password = "synthetic-task-export-only"
    url = admin.url
    request = request_for(output, owner).model_copy(
        update={
            "target": ExportTarget(
                host="localhost",
                port=url.port or 5432,
                database=str(url.database),
                reader=name,
                ca_file=output / "unused-synthetic-ca.pem",
            ),
        }
    )
    connections: list[psycopg.Connection] = []

    def connect() -> psycopg.Connection:
        connection = psycopg.connect(
            host="127.0.0.1",
            port=url.port,
            dbname=url.database,
            user=name,
            password=password,
            sslmode="disable",
            connect_timeout=2,
            autocommit=True,
            row_factory=dict_row,
        )
        connections.append(connection)
        return connection

    with admin.begin() as connection:
        connection.exec_driver_sql(
            f"CREATE ROLE {name} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            f"NOREPLICATION BYPASSRLS PASSWORD '{password}'"
        )
        connection.exec_driver_sql(f"GRANT USAGE ON SCHEMA gmi TO {name}")
        connection.exec_driver_sql(
            f"GRANT SELECT(version_num) ON public.gmi_alembic_version TO {name}"
        )
        for table, columns in fields.TABLE_PROFILES["r5ps0017"].items():
            connection.exec_driver_sql(
                "GRANT SELECT("
                + ",".join(columns)
                + ") ON gmi."
                + table
                + " TO "
                + name
            )

    # Provisioning commits immediately before the guarded read.
    try:
        snapshot = PostgresqlAccountExportReader(connect).read(
            request,
            ReadBudget(monotonic()),
        )
        assert snapshot.revision == "r5ps0017"
        assert all(connection.closed for connection in connections)
        bundle = build_bundle(request, snapshot)
        for table in fields.PASSWORD_TABLE_FIELDS:
            rows = json.loads(bundle.members[table + ".json"])
            assert rows, table
            assert all(row["owner_user_id"] == str(owner) for row in rows)
            assert all(
                set(row) == set(fields.PASSWORD_TABLE_FIELDS[table]) for row in rows
            )
        assert all(
            forbidden not in b"".join(bundle.members.values())
            for forbidden in (b"credential_digest", b"body_digest", password.encode())
        )
        with admin.connect() as connection:
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM gmi.password_change_receipts "
                        "WHERE outcome='unknown_identity'"
                    )
                )
                > 0
            )
        assert all(
            row["outcome"] != "unknown_identity"
            for row in json.loads(bundle.members["password_change_receipts.json"])
        )
        passed(
            "actual_r5_export_reader_minimal_owned_audit_no_unknown_receipts_or_hashes"
        )
    finally:
        with admin.begin() as connection:
            connection.exec_driver_sql(f"DROP OWNED BY {name}")
            connection.exec_driver_sql(f"DROP ROLE {name}")
