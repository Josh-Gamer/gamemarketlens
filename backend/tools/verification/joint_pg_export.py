"""Actual owner-export projection and original-byte parity for the joint revision."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import text

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ReadBudget, build_bundle
from game_market_intel.storage.postgresql.account_export import (
    PostgresqlAccountExportReader,
)
from tests.unit.test_account_export import request_for


def verify(admin: Any, url: Any, output: Path, gates: list[str]) -> None:
    suffix = uuid4().hex[:12]
    reader, password = "gmi_joint_reader_" + suffix, "synthetic-reader-" + suffix
    profile = fields.TABLE_PROFILES["r4jg0020"]
    with admin.begin() as connection:
        owners = (
            connection.execute(
                text(
                    "SELECT DISTINCT owner_user_id FROM gmi.automatic_reports "
                    "WHERE report_family='joint_game_evidence'"
                )
            )
            .scalars()
            .all()
        )
        assert len(owners) == 1
        owner = owners[0]
        other = connection.execute(
            text(
                "SELECT owner_user_id FROM gmi.joint_source_grants "
                "WHERE owner_user_id<>:owner ORDER BY owner_user_id LIMIT 1"
            ),
            {"owner": owner},
        ).scalar_one()
        connection.exec_driver_sql(
            f"CREATE ROLE {reader} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            f"NOREPLICATION BYPASSRLS PASSWORD '{password}'"
        )
        connection.exec_driver_sql(f"GRANT USAGE ON SCHEMA gmi TO {reader}")
        connection.exec_driver_sql(
            f"GRANT SELECT(version_num) ON public.gmi_alembic_version TO {reader}"
        )
        for table, columns in profile.items():
            connection.exec_driver_sql(
                f"GRANT SELECT({','.join(columns)}) ON gmi.{table} TO {reader}"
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

    receipts = json.loads((output / "joint_report_receipts.json").read_text("utf-8"))
    expected_ids = {receipts["root"], receipts["child"]}
    deleted_ids = set(receipts["deleted"])
    assert len(deleted_ids) == 3 and not deleted_ids & expected_ids
    supplement_deleted = receipts.get("supplement_deleted")
    if supplement_deleted is not None:
        assert supplement_deleted not in deleted_ids | expected_ids
        deleted_ids.add(supplement_deleted)
        assert len(deleted_ids) == 4
    exported_hashes = {}
    try:
        for selected in (owner, other):
            request = request_for(output, selected)
            request = request.model_copy(
                update={
                    "target": request.target.model_copy(
                        update={
                            "database": url.database,
                            "reader": reader,
                        }
                    ),
                    "retain_until": datetime.now(UTC) + timedelta(hours=1),
                }
            )
            snapshot = PostgresqlAccountExportReader(connect).read(
                request,
                ReadBudget(monotonic()),
            )
            assert snapshot.revision == "r4jg0020"
            bundle = build_bundle(request, snapshot)
            ids = {row["report_id"] for row in snapshot.rows["automatic_reports"]}
            assert ids == (expected_ids | deleted_ids if selected == owner else set())
            for row in snapshot.rows["automatic_reports"]:
                deleted = row["report_id"] in deleted_ids
                assert row["lifecycle_state"] == (
                    "user_deleted" if deleted else "active"
                )
            assert {
                row["report_id"] for row in snapshot.rows["automatic_report_artifacts"]
            } == (expected_ids if selected == owner else set())
            for table in fields.JOINT_TABLE_FIELDS:
                document = json.loads(bundle.members[table + ".json"])
                assert document and all(
                    row["owner_user_id"] == str(selected) for row in document
                )
                assert b"credential_digest" not in bundle.members[table + ".json"]
            for artifact in snapshot.rows["automatic_report_artifacts"]:
                kind = artifact["artifact_kind"]
                extension = "md" if kind == "markdown" else "json"
                rid = artifact["report_id"]
                original = bundle.members[f"artifacts/{rid}/report.{extension}"]
                action = "root" if rid == receipts["root"] else "child"
                assert original == (output / (action + "." + kind)).read_bytes()
                assert original == artifact["content"] and original.endswith(b"\n")
                digest = hashlib.sha256(original).hexdigest()
                assert digest == artifact["sha256"]
                exported_hashes[action + ":" + kind] = digest
                if kind == "json":
                    assert json.loads(original)["family"] == "joint_game_evidence"
                assert b"PRIVATE-REVIEW-AUTHOR" not in original
                assert b"EXCLUDED_CRITIC_RAW_SENTINEL" not in original
    finally:
        with admin.begin() as connection:
            for table, columns in profile.items():
                connection.exec_driver_sql(
                    f"REVOKE SELECT({','.join(columns)}) ON gmi.{table} FROM {reader}"
                )
            connection.exec_driver_sql(
                "REVOKE SELECT(version_num) ON public.gmi_alembic_version "
                f"FROM {reader}"
            )
            connection.exec_driver_sql(f"REVOKE USAGE ON SCHEMA gmi FROM {reader}")
            connection.exec_driver_sql(f"DROP ROLE {reader}")
    (output / "joint_export_receipt.json").write_text(
        json.dumps({"original_sha256": exported_hashes}, indent=2) + "\n",
        encoding="utf-8",
    )
    gates.append(
        "owner_export_joint_original_bytes_admission_records_and_A_B_isolation"
    )
    print(gates[-1] + ": PASS", flush=True)
