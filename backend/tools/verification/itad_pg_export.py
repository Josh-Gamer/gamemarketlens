"""Synthetic owner export and exact CHECK/retired-row rollback acceptance."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import URL, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ReadBudget, build_bundle
from game_market_intel.storage.postgresql.account_export import (
    PostgresqlAccountExportReader,
)
from tests.unit.test_account_export import request_for
from tools.verification import postgresql_foundation as pg


def export_and_constraints(
    admin: Engine,
    url: URL,
    roles: Any,
    runtime: Any,
    owner: UUID,
    other: UUID,
    output: Path,
) -> list[str]:
    gates: list[str] = []
    reader = "gmi_r4_reader_" + roles.suffix
    password = "synthetic-reader-" + roles.suffix
    with admin.begin() as c:
        c.execute(
            text(
                f"CREATE ROLE {reader} LOGIN NOSUPERUSER NOCREATEDB "
                f"NOCREATEROLE NOREPLICATION BYPASSRLS PASSWORD '{password}'"
            )
        )
        c.execute(text(f"GRANT USAGE ON SCHEMA gmi TO {reader}"))
        c.execute(
            text(f"GRANT SELECT(version_num) ON public.gmi_alembic_version TO {reader}")
        )
        for table, columns in fields.ALL_TABLE_FIELDS.items():
            c.execute(
                text(f"GRANT SELECT({','.join(columns)}) ON gmi.{table} TO {reader}")
            )

    def connect() -> Any:
        return psycopg.connect(
            host="127.0.0.1",
            port=url.port,
            dbname=url.database,
            user=reader,
            password=password,
            autocommit=True,
            row_factory=dict_row,
            sslmode="disable",
            connect_timeout=5,
        )

    try:
        bundles = []
        for selected in (owner, other):
            request = request_for(output, selected)
            request = request.model_copy(
                update={
                    "target": request.target.model_copy(
                        update={"database": url.database, "reader": reader}
                    ),
                    "retain_until": datetime.now(UTC) + timedelta(hours=1),
                }
            )
            snapshot = PostgresqlAccountExportReader(connect).read(
                request, ReadBudget(monotonic())
            )
            assert snapshot.revision == "r4it0016"
            bundle = build_bundle(request, snapshot)
            assert (
                json.loads(bundle.members["manifest.json"])["source_schema_revision"]
                == "r4it0016"
            )
            ids = {
                row["report_id"]
                for row in snapshot.rows["automatic_reports"]
                if row["report_family"] == "igdb_itad_price_snapshot"
            }
            assert len(ids) == (2 if selected == owner else 0)
            for artifact in snapshot.rows["automatic_report_artifacts"]:
                extension = "md" if artifact["artifact_kind"] == "markdown" else "json"
                raw = bundle.members[
                    f"artifacts/{artifact['report_id']}/report.{extension}"
                ]
                assert raw == artifact["content"]
                if artifact["report_id"] in ids:
                    assert b"89.123456789012" in raw
                    assert b"ITAD" in raw
            bundles.append(bundle)
        gates.append(
            "new_revision_actual_owner_export_complete_outer_original_bytes_A_B_isolation"
        )
    finally:
        with admin.begin() as c:
            for table, columns in fields.ALL_TABLE_FIELDS.items():
                c.execute(
                    text(
                        f"REVOKE SELECT({','.join(columns)}) "
                        f"ON gmi.{table} FROM {reader}"
                    )
                )
            c.execute(
                text(
                    "REVOKE SELECT(version_num) ON public.gmi_alembic_version "
                    f"FROM {reader}"
                )
            )
            c.execute(text(f"REVOKE USAGE ON SCHEMA gmi FROM {reader}"))
            c.execute(text(f"DROP ROLE {reader}"))

    with admin.connect() as c:
        ids = list(
            c.execute(
                text(
                    "SELECT report_id FROM gmi.automatic_reports "
                    "WHERE owner_user_id=:owner "
                    "AND report_family='igdb_itad_price_snapshot' "
                    "ORDER BY generation_number DESC"
                ),
                {"owner": owner},
            ).scalars()
        )
    assert len(ids) == 2
    for assignment in (
        "report_family='arbitrary'",
        "report_family='igdb_game_profile'",
        "outer_schema_version=NULL",
        "outer_schema_version='selected_igdb_wikidata_research_report_v1'",
    ):
        try:
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.automatic_reports SET "
                        + assignment
                        + " WHERE owner_user_id=:owner AND report_id=:report"
                    ),
                    {"owner": owner, "report": ids[0]},
                )
        except IntegrityError as failure:
            assert failure.orig.sqlstate == "23514"
        else:
            raise AssertionError("Illegal family/outer combination accepted")
    gates.append("exact_operation_family_outer_CHECK_rejects_illegal_combinations")

    publisher = pg._publication_service(
        runtime.factories.authenticated, datetime.now(UTC)
    )
    for rid in ids:
        publisher.delete(owner, rid)
    with admin.connect() as c:
        assert set(
            c.execute(
                text(
                    "SELECT lifecycle_state FROM gmi.automatic_reports "
                    "WHERE owner_user_id=:owner "
                    "AND report_family='igdb_itad_price_snapshot'"
                ),
                {"owner": owner},
            ).scalars()
        ) == {"user_deleted"}
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        try:
            with migration.connect() as c:
                pg._run_alembic(c, "downgrade", "r4ad0015")
        except pg.FoundationVerificationError as failure:
            cause: BaseException = failure
            while cause.__context__ is not None:
                cause = cause.__context__
            assert isinstance(cause, psycopg.errors.CheckViolation)
        else:
            raise AssertionError("Retired new family incorrectly allowed rollback")
    finally:
        migration.dispose()
    with admin.connect() as c:
        assert (
            c.execute(
                text("SELECT version_num FROM public.gmi_alembic_version")
            ).scalar_one()
            == "r4it0016"
        )
        assert (
            c.execute(
                text(
                    "SELECT count(*) FROM gmi.automatic_reports "
                    "WHERE owner_user_id=:owner "
                    "AND report_family='igdb_itad_price_snapshot' "
                    "AND lifecycle_state='user_deleted'"
                ),
                {"owner": owner},
            ).scalar_one()
            == 2
        )
    gates.append("retired_tombstones_block_downgrade_without_deletion_or_relabel")
    return gates
