"""Old-schema numeric compatibility and real restricted owner exports."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from uuid import uuid4

import httpx
import psycopg
from psycopg.rows import dict_row
from pydantic import SecretStr
from sqlalchemy import text

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ExportTarget, ReadBudget, build_bundle
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
)
from game_market_intel.storage.postgresql.account_export import (
    PostgresqlAccountExportReader,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from tests.unit.test_account_export import request_for
from tools.verification.password_revalidation_cases import MANAGEMENT


def seed_numeric(checker, owner, seed, passed):
    calls = []

    def respond(request):
        calls.append(request.method)
        if request.method == "POST":
            return httpx.Response(
                200,
                json=dict(
                    access_token="synthetic-old-schema-token",
                    expires_in=3600,
                    scope="read:users",
                    token_type="Bearer",
                ),
            )
        subject = "auth0|independent-" + str(seed)
        assert request.url.path == "/api/v2/users/" + subject
        return httpx.Response(
            200,
            json=dict(
                user_id=subject,
                last_password_reset=(datetime.now(UTC) - timedelta(hours=2))
                .isoformat()
                .replace("+00:00", "Z"),
                identities=[
                    dict(
                        connection=MANAGEMENT.connection,
                        provider="auth0",
                        user_id=subject.removeprefix("auth0|"),
                        isSocial=False,
                    )
                ],
            ),
        )

    gateway = PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)),
        MANAGEMENT,
        ManagementPasswordClient(MANAGEMENT, transport=httpx.MockTransport(respond)),
    )
    try:
        gateway.ensure(owner)
        assert calls == ["POST", "GET"]
    finally:
        gateway.close()
    passed("new_code_original_schema_real_numeric_client_gateway_complete_confirm")


def export(admin, owner, revision, output, passed):
    name = "gmi_na_export_" + uuid4().hex[:12]
    password = "synthetic-export-only"
    url = admin.url
    with admin.begin() as c:
        c.exec_driver_sql(
            f"CREATE ROLE {name} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            f"NOREPLICATION BYPASSRLS PASSWORD '{password}'"
        )
        c.exec_driver_sql(f"GRANT USAGE ON SCHEMA gmi TO {name}")
        c.exec_driver_sql(
            f"GRANT SELECT(version_num) ON public.gmi_alembic_version TO {name}"
        )
        for table, columns in fields.TABLE_PROFILES[revision].items():
            c.exec_driver_sql(
                "GRANT SELECT("
                + ",".join(columns)
                + ") ON gmi."
                + table
                + " TO "
                + name
            )
    connections = []

    def connect():
        c = psycopg.connect(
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
        connections.append(c)
        return c

    request = request_for(Path(output), owner).model_copy(
        update=dict(
            target=ExportTarget(
                host="localhost",
                port=url.port,
                database=str(url.database),
                reader=name,
                ca_file=Path(output) / "unused-synthetic-ca.pem",
            )
        )
    )
    snapshot = PostgresqlAccountExportReader(connect).read(
        request, ReadBudget(monotonic())
    )
    assert all(c.closed for c in connections) and snapshot.revision == revision
    bundle = build_bundle(request, snapshot)
    requests = json.loads(bundle.members["password_revalidation_requests.json"])
    assert requests and all(item["owner_user_id"] == str(owner) for item in requests)
    assert all(
        set(item)
        == set(fields.TABLE_PROFILES[revision]["password_revalidation_requests"])
        for item in requests
    )
    if revision == "r5na0027":
        bindings = json.loads(bundle.members["password_first_bindings.json"])
        assert len(bindings) == 1 and bindings[0]["owner_user_id"] == str(owner)
        assert any(
            r["observation_kind"] == "absent" and r["reset_value"] is None
            for r in requests
        )
    else:
        assert all(
            "observation_kind" not in r and r["reset_value"] is not None
            for r in requests
        )
    assert "password_change_signals.json" not in bundle.members
    for forbidden in (
        "digest",
        "identity_key",
        "raw_profile",
        "access_token",
        "client_secret",
    ):
        assert ('"' + forbidden + '"').encode() not in b"".join(bundle.members.values())
    # Remove only this verifier's column grants before exact catalog comparison.
    with admin.begin() as c:
        for table, columns in fields.TABLE_PROFILES[revision].items():
            c.exec_driver_sql(
                "REVOKE SELECT("
                + ",".join(columns)
                + ") ON gmi."
                + table
                + " FROM "
                + name
            )
        c.exec_driver_sql(f"REVOKE USAGE ON SCHEMA gmi FROM {name}")
        c.exec_driver_sql(
            f"REVOKE SELECT(version_num) ON public.gmi_alembic_version FROM {name}"
        )
    passed(revision + "_real_column_only_export_owner_integrity_no_secret_projection")


def history(admin):
    with admin.connect() as c:
        return {
            table: c.execute(text("SELECT * FROM gmi." + table + " ORDER BY 1")).all()
            for table in ("owner_password_security", "password_change_receipts")
        }
