"""Synthetic owner export and catalog/CHECK checks for the critic revision."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import Any

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ReadBudget, build_bundle
from game_market_intel.storage.postgresql.account_disablement_catalog import (
    admit_disablement_catalog,
)
from game_market_intel.storage.postgresql.account_export import (
    PostgresqlAccountExportReader,
)
from game_market_intel.storage.postgresql.report_family_catalog import (
    admit_report_family_catalog,
)
from tests.unit.test_account_export import request_for


def verify(admin: Any, url: Any, suffix: str, output: Path) -> list[str]:
    reader = "gmi_r4oc_reader_" + suffix
    password = "synthetic-reader-" + suffix
    with admin.begin() as c:
        admit_disablement_catalog(c)
        admit_report_family_catalog(c, "r4oc0019")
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
        owners = list(
            c.execute(
                text(
                    "SELECT DISTINCT owner_user_id FROM gmi.automatic_reports "
                    "ORDER BY owner_user_id"
                )
            ).scalars()
        )
    # root/child, partial, initial root, and confirmed missing-type owners.
    assert len(owners) == 4
    gates = ["new_disablement_and_report_catalog_exact"]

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
        report_sets: list[set[str]] = []
        for owner in owners:
            request = request_for(output, owner)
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
            assert snapshot.revision == "r4oc0019"
            bundle = build_bundle(request, snapshot)
            manifest = json.loads(bundle.members["manifest.json"])
            assert manifest["source_schema_revision"] == "r4oc0019"
            ids = {row["report_id"] for row in snapshot.rows["automatic_reports"]}
            report_sets.append(ids)
            for artifact in snapshot.rows["automatic_report_artifacts"]:
                extension = "md" if artifact["artifact_kind"] == "markdown" else "json"
                raw = bundle.members[
                    f"artifacts/{artifact['report_id']}/report.{extension}"
                ]
                assert raw == artifact["content"]
                assert hashlib.sha256(raw).hexdigest() == artifact["sha256"]
                assert (
                    b"OpenCritic" in raw and b"EXCLUDED_CRITIC_RAW_SENTINEL" not in raw
                )
                if extension == "json":
                    assert (
                        json.loads(raw)["schema_version"]
                        == "selected_igdb_opencritic_critic_evidence_v1"
                    )
        for index, report_ids in enumerate(report_sets):
            assert all(
                report_ids.isdisjoint(other) for other in report_sets[index + 1 :]
            )
        assert sorted(map(len, report_sets)) == [1, 1, 1, 5]
        gates.append(
            "new_revision_owner_export_exact_annex_original_bytes_and_isolation"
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
        rid, owner = c.execute(
            text(
                "SELECT report_id,owner_user_id FROM gmi.automatic_reports "
                "WHERE lifecycle_state='active' LIMIT 1"
            )
        ).one()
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
                        + " WHERE owner_user_id=:o AND report_id=:r"
                    ),
                    {"o": owner, "r": rid},
                )
        except IntegrityError as failure:
            assert failure.orig.sqlstate == "23514"
        else:
            raise AssertionError("Illegal critic public contract was accepted")
    gates.append("exact_critic_operation_family_outer_CHECK_rejections")
    return gates
