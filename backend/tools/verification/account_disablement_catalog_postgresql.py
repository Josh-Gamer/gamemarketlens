"""Bounded Phase 6G R4 catalog correction scenarios on task-owned PG only."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from sqlalchemy import URL, insert, text
from sqlalchemy.engine import Engine

from game_market_intel.account_disablement import (
    DisablementError,
    DisablementRequest,
    DisablementResult,
    InspectionResult,
)
from game_market_intel.api.bff_application_database import (
    ApplicationLogin,
    BffDatabaseAdmissionError,
    admit_application_database,
)
from game_market_intel.storage.postgresql.account_disablement import (
    PostgresqlAccountDisablement,
    admit_operator,
)
from game_market_intel.storage.postgresql.account_disablement_catalog import (
    CATALOG_TABLES,
    DISABLEMENT_CATALOG_SHA256,
    DISABLEMENT_CATALOG_SQL,
    DISABLEMENT_FUNCTIONS,
    admit_disablement_catalog,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    COST_CATALOG_SHA256,
    COST_TABLES,
    DISABLEMENT_COST_CATALOG_SHA256,
    admit_cost_catalog,
    catalog_fingerprint,
    cost_catalog_snapshot,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.account_disablement_scenarios import verify_export

# Independent migration-derived expectations, not values learned from the database.
COST_COUNTS = dict(tables=3, columns=26, constraints=56, indexes=4, functions=3)
DISABLEMENT_COUNTS = dict(
    tables=5, columns=43, constraints=89, indexes=11, policies=26, functions=2
)
PARTIAL_COST_SHA256 = "498f0da6fabe01373dad029b2128f8d94d5e275d45cbf0dac1f88d29984ed2fb"


def expected_policies(disablement: bool) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def add(table: str, name: str, command: str, role: str, check: str | None) -> None:
        rows.append(
            dict(
                name=table,
                polname=name,
                polcmd=command,
                polpermissive=True,
                roles=[role],
                using_expression="true",
                check_expression=check,
            )
        )

    for table in sorted(COST_TABLES):
        add(table, table + "_functions", "*", "gmi_auth_function_owner", "true")
        add(table, table + "_author_read", "r", "gmi_operator_runtime", None)
        if table == "research_cost_control":
            add(table, table + "_policy", "r", "gmi_authenticated_runtime", None)
        if disablement and table != "research_cost_operations":
            add(
                table, "r4_disablement_select", "r", "gmi_operator_function_owner", None
            )
            add(
                table,
                "r4_disablement_update",
                "w",
                "gmi_operator_function_owner",
                "true",
            )
    return sorted(rows, key=lambda r: (r["name"], r["polname"]))


def policy_ddl(row: dict[str, Any]) -> str:
    # Only the closed, internal fixture names above (or explicit test-only extras).
    command = {"*": "ALL", "r": "SELECT", "w": "UPDATE"}[row["polcmd"]]
    mode = "PERMISSIVE" if row["polpermissive"] else "RESTRICTIVE"
    statement = (
        f"CREATE POLICY {row['polname']} ON gmi.{row['name']} AS {mode} "
        f"FOR {command} TO {','.join(row['roles'])} "
        f"USING ({row['using_expression']})"
    )
    if row["check_expression"] is not None:
        statement += f" WITH CHECK ({row['check_expression']})"
    return statement


def verify_catalog(
    admin: Engine,
    migration: Engine,
    runtime: pg._RoleSpecificRuntime,
    roles: pg._TaskRoleState,
    url: URL,
    connect: Callable[..., Any],
    base: DisablementRequest,
    output: Path,
) -> None:
    evidence: dict[str, Any] = {
        "phase": "Phase 6G - R4",
        "gates": [],
        "production_database_operations": 0,
        "provider_calls": 0,
    }

    def save() -> None:
        (output / "catalog-evidence.json").write_text(
            json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    def passed(name: str) -> None:
        evidence["gates"].append(name)
        save()
        print(name + ": PASS", flush=True)

    service = PostgresqlAccountDisablement(connect)
    profiles: tuple[tuple[ApplicationLogin, Engine], ...] = (
        ("authenticated", runtime.authenticated_engine),
        ("pre_auth", runtime.pre_auth_engine),
        ("auth", runtime.auth_engine),
    )
    modes: tuple[Literal["disable", "inspect"], ...] = ("disable", "inspect")

    def request() -> DisablementRequest:
        now = datetime.now(UTC)
        return base.model_copy(
            update={
                "operation_id": uuid4(),
                "owner": owner,
                "valid_from": now - timedelta(minutes=1),
                "valid_until": now + timedelta(minutes=10),
            }
        )

    def state(new: bool) -> dict[str, list[str]]:
        tables = [
            "users",
            "external_identities",
            "application_sessions",
            "automatic_reports",
            "automatic_report_artifacts",
            *sorted(COST_TABLES),
        ]
        if new:
            tables.append("account_disablement_operations")
        with admin.connect() as c:
            return {
                t: sorted(
                    c.execute(
                        text(f"SELECT row_to_json(x)::text FROM gmi.{t} x")
                    ).scalars()
                )
                for t in tables
            }

    def admissions(new: bool) -> None:
        for category, engine in profiles:
            admit_application_database(engine, category)
        with runtime.authenticated_engine.connect() as c:
            admit_cost_catalog(c)
            if new:
                admit_disablement_catalog(c)
        if new:
            with connect() as c:
                admit_operator(c, request())

    def rejected(new: bool) -> None:
        before = state(new)
        with runtime.authenticated_engine.connect() as c:
            try:
                admit_cost_catalog(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Invalid cost catalog admitted")
        for category, engine in profiles:
            try:
                admit_application_database(engine, category)
            except BffDatabaseAdmissionError:
                pass
            else:
                raise AssertionError("Invalid BFF catalog admitted")
        if new:
            for mode in modes:
                try:
                    service.run(request(), mode)
                except DisablementError as error:
                    assert error.outcome == "denied", error.outcome
                else:
                    raise AssertionError("Invalid operator catalog admitted")
        assert before == state(new), "Catalog admission changed business rows"

    def independent_policies() -> list[dict[str, Any]]:
        with admin.connect() as c:
            rows = c.execute(
                text("""
                SELECT tablename,policyname,cmd,permissive,roles,qual,with_check
                FROM pg_catalog.pg_policies WHERE schemaname='gmi'
                  AND tablename=ANY(:tables)
                ORDER BY tablename,policyname LIMIT 32
            """),
                {"tables": sorted(COST_TABLES)},
            ).mappings()
            return [
                dict(
                    name=r["tablename"],
                    polname=r["policyname"],
                    polcmd={"ALL": "*", "SELECT": "r", "UPDATE": "w"}[r["cmd"]],
                    polpermissive=r["permissive"] == "PERMISSIVE",
                    roles=r["roles"],
                    using_expression=r["qual"],
                    check_expression=r["with_check"],
                )
                for r in rows
            ]

    def baseline(new: bool) -> dict[str, Any]:
        expected = expected_policies(new)
        before = state(new)
        with admin.connect() as c:
            snapshot = cost_catalog_snapshot(c)
            assert isinstance(snapshot, dict)
            counts = {k: len(snapshot[k]) for k in (*COST_COUNTS, "policies")}
            assert counts == {**COST_COUNTS, "policies": 11 if new else 7}, counts
            assert snapshot["policies"] == expected == independent_policies()
            digest = catalog_fingerprint(snapshot)
            evidence["r4ad0015" if new else "g18m0014"] = {
                "counts": counts,
                "sha256": digest,
                "policies": expected,
            }
            if new:
                disablement = c.execute(
                    text(DISABLEMENT_CATALOG_SQL),
                    dict(
                        tables=CATALOG_TABLES, functions=sorted(DISABLEMENT_FUNCTIONS)
                    ),
                ).scalar_one()
                disable_counts = {k: len(disablement[k]) for k in DISABLEMENT_COUNTS}
                evidence["disablement"] = {
                    "counts": disable_counts,
                    "sha256": catalog_fingerprint(disablement),
                }
                save()
                assert disable_counts == DISABLEMENT_COUNTS, disable_counts
                assert catalog_fingerprint(disablement) == DISABLEMENT_CATALOG_SHA256
                assert digest != PARTIAL_COST_SHA256
            save()
            assert digest == (
                DISABLEMENT_COST_CATALOG_SHA256 if new else COST_CATALOG_SHA256
            ), digest
        admissions(new)
        assert before == state(new)
        return snapshot

    def overflow(
        new: bool,
        count: int,
        table: Literal["research_cost_owners", "research_cost_operations"] = (
            "research_cost_owners"
        ),
    ) -> None:
        # The owners table sorts last, then these names sort after its legitimate
        # policies: a limit of 11 would hide the new-version extras completely.
        names = [f"zz_catalog_extra_{n}" for n in range(count)]
        try:
            with admin.begin() as c:
                for name in names:
                    c.execute(
                        text(
                            f"CREATE POLICY {name} ON gmi.{table} "
                            "FOR SELECT TO gmi_operator_runtime USING (true)"
                        )
                    )
            with admin.connect() as c:
                snapshot = cost_catalog_snapshot(c)
                assert isinstance(snapshot, dict)
                assert len(snapshot["policies"]) == min((11 if new else 7) + count, 12)
            rejected(new)
        finally:
            with admin.begin() as c:
                for name in names:
                    c.execute(text(f"DROP POLICY {name} ON gmi.{table}"))
        baseline(new)

    with migration.connect() as c:
        pg._run_alembic(c, "upgrade", "g18m0014")
    owner, _ = pg._seed_sign_in_identity(
        admin, seed=201, now=datetime.now(UTC) - timedelta(hours=1)
    )
    fixture = pg._report_fixture(
        owner, "report-000000000201", "research_report_igdb_game_profile_run"
    )
    with admin.begin() as c:
        c.execute(insert(AutomaticReportRow), fixture.row)
        c.execute(insert(AutomaticReportArtifactRow), list(fixture.artifacts))
    baseline(False)
    for mode in modes:
        try:
            service.run(request(), mode)
        except DisablementError as error:
            assert error.outcome == "schema_not_ready"
        else:
            raise AssertionError("Old schema accepted disablement")
    overflow(False, 1)
    overflow(False, 6)
    passed(
        "old_7_complete_original_hash_three_admissions_cli_refusal_8_and_13_rejected"
    )
    before_upgrade = state(False)
    with migration.connect() as c:
        pg._run_alembic(c, "upgrade", "r4ad0015")
    assert before_upgrade == state(False)
    # Exact historical inner selection: outer sorting cannot recover the omitted rows.
    with admin.connect() as c:
        legacy = (
            c.execute(
                text("""
            SELECT c.relname AS name,p.polname
            FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid
            JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='gmi' AND c.relname=ANY(:tables) LIMIT 8
        """),
                {"tables": sorted(COST_TABLES)},
            )
            .mappings()
            .all()
        )
        actual = independent_policies()
        evidence["original_gap"] = {
            "actual_count": len(actual),
            "legacy_count": len(legacy),
            "legacy_keys": [dict(r) for r in legacy],
            "actual_policies": actual,
        }
        save()
        assert len(actual) == 11 and len(legacy) == 8
    original = baseline(True)
    passed("new_11_complete_six_projection_counts_all_admissions_original_8_gap")
    policies = expected_policies(True)
    cases: list[tuple[dict[str, Any], str, Any]] = [
        (row, "using_expression", "false") for row in policies
    ]
    for row in policies:
        if row["polname"].endswith("_author_read"):
            cases.extend(
                [
                    (row, "missing", None),
                    (row, "roles", ["gmi_auth_function_owner"]),
                    (row, "polcmd", "w"),
                ]
            )
        if row["polname"].endswith("_functions"):
            cases.append((row, "check_expression", "false"))
    cases.append(
        (
            next(r for r in policies if r["name"] == "research_cost_operations"),
            "polpermissive",
            False,
        )
    )
    for row, field, value in cases:
        changed = {**row, field: value}
        drop = f"DROP POLICY {row['polname']} ON gmi.{row['name']}"
        try:
            with admin.begin() as c:
                c.execute(text(drop))
                if field != "missing":
                    c.execute(text(policy_ddl(changed)))
            rejected(True)
        finally:
            with admin.begin() as c:
                if field != "missing":
                    c.execute(text(drop))
                c.execute(text(policy_ddl(row)))
        baseline(True)
        evidence.setdefault("negative_cases", []).append(
            f"{row['name']}.{row['polname']}:{field}"
        )
    overflow(True, 1)
    overflow(True, 5)
    overflow(True, 1, "research_cost_operations")
    passed(
        "all_11_definitions_missing_roles_commands_checks_permissive_and_overflow_refused"
    )
    with admin.connect() as c:
        old_oids = (
            c.execute(
                text(
                    "SELECT oid FROM pg_policy WHERE polrelid IN "
                    "(SELECT oid FROM pg_class WHERE relnamespace='gmi'::regnamespace "
                    "AND relname=ANY(:tables)) ORDER BY oid"
                ),
                {"tables": sorted(COST_TABLES)},
            )
            .scalars()
            .all()
        )
    with admin.begin() as c:
        for row in policies:
            c.execute(text(f"DROP POLICY {row['polname']} ON gmi.{row['name']}"))
        for row in reversed(policies):
            c.execute(text(policy_ddl(row)))
    assert baseline(True) == original
    with admin.connect() as c:
        new_oids = (
            c.execute(
                text(
                    "SELECT oid FROM pg_policy WHERE polrelid IN "
                    "(SELECT oid FROM pg_class WHERE relnamespace='gmi'::regnamespace "
                    "AND relname=ANY(:tables)) ORDER BY oid"
                ),
                {"tables": sorted(COST_TABLES)},
            )
            .scalars()
            .all()
        )
    assert set(old_oids).isdisjoint(new_oids)
    passed("reverse_recreation_new_oids_identical_complete_projection_and_fingerprint")
    pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
    req = request()
    result = service.run(req, "disable")
    assert isinstance(result, DisablementResult) and result.outcome == "disabled"
    result = service.run(req, "inspect")
    assert isinstance(result, InspectionResult)
    assert result.historical_outcome == "disabled" and result.invariants_satisfied
    verify_export(admin, connect, url, roles, output, owner)
    baseline(True)
    passed(
        "psycopg_disable_read_only_inspect_disabled_export_bytes_and_all_re_admissions"
    )
