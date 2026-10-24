"""Committed SC43 migration and independent principal admission, offline only."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from psycopg.rows import dict_row
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.storage.postgresql.administration_database import (
    admit_administration_database,
)
from game_market_intel.storage.postgresql.administration_operator_catalog import (
    admit_operator_administration_catalog,
)
from game_market_intel.storage.postgresql.durable_artwork_catalog import (
    admit_artwork_catalog,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_product_job_catalog,
)
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_product_execution_catalog,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    CONTRACT,
    NEWS_COMPACT_SHA256,
    NEWS_SHA256,
    REVISION,
    admit_news_catalog,
    news_snapshot,
)
from game_market_intel.storage.postgresql.news_product_upgrade import install
from game_market_intel.storage.postgresql.news_runtime_interfaces import INTERFACES
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.visual_catalog import admit_visual_catalog
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.c_runtime_interface_cases import TABLES
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database


def conserve(before, after):
    """Only the two explicitly added, initially null checkpoint fields differ."""
    additions = {"execution_checkpoint_content", "execution_checkpoint_sha256"}
    for name, rows in before.items():
        actual = after[name]
        if name == "product_jobs":
            assert all(all(row[key] is None for key in additions) for row in actual)
            actual = [
                {key: value for key, value in row.items() if key not in additions}
                for row in actual
            ]
            actual = sorted(actual, key=lambda row: json.dumps(row, sort_keys=True))
            rows = sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))
        assert actual == rows, name
    assert set(after) - set(before) == set(TABLES)
    assert all(not after[name] for name in TABLES)


def verify(resources, output):
    admin, runtime, url, roles, receiver, checker, _owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    administration = None

    def predecessor(_resources, _output):
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6da0073")
            admit_artwork_catalog(c)

    try:
        prepare(resources, output / "foundation", schema_preparation=predecessor)
        before = snapshot_data(admin)
        with migration.connect() as c:
            assert c.scalar(text("SELECT session_user=current_user")) is True
            assert (
                c.scalar(
                    text("SELECT rolsuper FROM pg_roles WHERE rolname=session_user")
                )
                is False
            )
            c.rollback()
            with c.begin() as trial:
                install(c)
                admit_news_catalog(c)
                trial.rollback()
            admit_artwork_catalog(c)
        assert snapshot_data(admin) == before
        passed = ["actual migration login installs and rolls back to exact SC42"]

        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", REVISION)
        conserve(before, snapshot_data(admin))
        passed.append("committed Alembic migration preserves every existing field")
        with migration.connect() as c:
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == REVISION
            )
            admit_news_catalog(c)
            full = news_snapshot(c)
            compact = news_snapshot(c, compact=True)
            assert catalog_fingerprint(full) == NEWS_SHA256
            assert catalog_fingerprint(compact) == NEWS_COMPACT_SHA256
            admit_visual_catalog(c, durable=True)
        (output / "catalog.json").write_text(
            json.dumps(dict(full=full, compact=compact), indent=2) + "\n",
            encoding="utf-8",
        )
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("auth", runtime.auth_engine),
            ("pre_auth", runtime.pre_auth_engine),
        ):
            assert admit_application_database(engine, category) == CONTRACT
        admit_password_receiver(receiver)
        assert admit_revalidation_principal(checker) is True
        passed.append("three BFF logins plus password receiver/checker admit SC43")

        raw = runtime.operator_engine.raw_connection()
        try:
            connection = raw.driver_connection
            original_factory = connection.row_factory
            connection.row_factory = dict_row
            try:
                connection.execute("SET TRANSACTION READ ONLY")
                admit_operator_administration_catalog(connection, news_product=True)
            finally:
                connection.rollback()
                connection.row_factory = original_factory
        finally:
            raw.close()
        login = "gmi_news_admin_" + uuid4().hex[:12]
        password = "synthetic-news-administration"
        with admin.begin() as c:
            c.exec_driver_sql(
                f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                f"NOREPLICATION NOBYPASSRLS PASSWORD '{password}'"
            )
            c.exec_driver_sql(
                f"GRANT gmi_administration_runtime TO {login} "
                "WITH INHERIT TRUE,SET FALSE,ADMIN FALSE"
            )
        administration = pg.create_postgresql_engine(
            url.set(username=login, password=password)
        )
        assert admit_administration_database(administration) == CONTRACT
        passed.append("actual operator and narrow web-administration logins admit SC43")

        with runtime.authenticated_engine.connect() as c:
            assert admit_product_job_catalog(c) == CONTRACT
            assert admit_product_execution_catalog(c) == CONTRACT
            assert (
                c.scalar(
                    text(
                        "SELECT has_function_privilege(current_user,"
                        "'gmi.model_execution_item(uuid,text,uuid)','EXECUTE')"
                    )
                )
                is False
            )
            for table in TABLES:
                assert (
                    c.scalar(
                        text(
                            "SELECT has_table_privilege(current_user,:table,"
                            "'SELECT,INSERT,UPDATE,DELETE')"
                        ),
                        dict(table="gmi." + table),
                    )
                    is False
                )
            for signature in INTERFACES:
                name, types = signature[:-1].split("(")
                statement = (
                    "SELECT gmi."
                    + name
                    + "("
                    + ",".join("NULL::" + item for item in types.split(","))
                    + ")"
                )
                try:
                    with c.begin_nested():
                        c.execute(text(statement)).all()
                except DBAPIError as error:
                    assert error.orig.sqlstate == "P0001", signature
                else:
                    raise AssertionError("Unbound C interface accepted: " + name)
        passed.append(
            "real runtime login has no C table access; unbound C calls refuse"
        )
        conserve(before, snapshot_data(admin))
        result = dict(
            passed=passed,
            revision=REVISION,
            profile=CONTRACT,
            source_or_model_calls=0,
            production_adoption=False,
            not_verified=[
                "complete queued worker generation and restart recovery",
                "live providers, C policy activation and hosted admission",
            ],
        )
        (output / "result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        if administration is not None:
            administration.dispose()
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.c_product_admission_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=backend,
            env=build_offline_child_environment(backend),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, backend)
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()
