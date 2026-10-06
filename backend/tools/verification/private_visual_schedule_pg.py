"""Restricted additive deadline migration and idle-safe cleanup; synthetic only."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.api.bff_application_database import (
    BffDatabaseAdmissionError,
    admit_application_database,
)
from game_market_intel.storage.postgresql import private_visual_schedule as schedule
from game_market_intel.storage.postgresql.model_queue_catalog import (
    admit_model_queue_catalog,
)
from game_market_intel.storage.postgresql.private_visual_expiry import (
    PrivateVisualExpiry,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.joint_recovery_pg import functions
from tools.verification.model_queue_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as profiles

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, catalog_only=False):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, receiver, checker, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        before = snapshot_data(admin)
        with admin.connect() as c:
            prior_functions = functions(c)
        with migration.connect() as c:
            transaction = c.begin()
            pg._run_alembic(c, "upgrade", "r6vs0048")
            transaction.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            assert functions(c) == prior_functions
            admit_model_queue_catalog(c)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6vs0048")
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            admit_model_queue_catalog(c)
            observed = schedule.snapshot(c)
        (output / "catalog.json").write_text(
            json.dumps(observed, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "schedule_sha256": catalog_fingerprint(observed),
                    "restricted_migration_and_rollback": "passed",
                    "all_existing_data_preserved": True,
                }
            ),
            flush=True,
        )
        if catalog_only:
            return
        profiles(resources, "gml-security-v17-model-queue")
        with admin.begin() as c:
            c.execute(text("DROP FUNCTION gmi.next_private_visual_expiry()"))
        try:
            try:
                admit_application_database(
                    runtime.authenticated_engine, "authenticated"
                )
            except BffDatabaseAdmissionError:
                pass
            else:
                raise AssertionError("Missing adopted schedule admitted")
        finally:
            with admin.begin() as c:
                c.execute(text(schedule.DDL))
                c.execute(
                    text(
                        "ALTER FUNCTION gmi.next_private_visual_expiry() "
                        "OWNER TO gmi_auth_function_owner"
                    )
                )
                c.execute(
                    text(
                        "REVOKE ALL ON FUNCTION "
                        "gmi.next_private_visual_expiry() FROM PUBLIC"
                    )
                )
                c.execute(
                    text(
                        "GRANT EXECUTE ON FUNCTION gmi.next_private_visual_expiry() "
                        "TO gmi_authenticated_runtime"
                    )
                )
        profiles(resources, "gml-security-v17-model-queue")
        with runtime.authenticated_engine.connect() as c:
            schedule.admit(c)
            assert c.scalar(text("SELECT gmi.next_private_visual_expiry()")) is None
        for engine in (
            runtime.auth_engine,
            runtime.pre_auth_engine,
            runtime.operator_engine,
            receiver,
            checker,
            migration,
        ):
            try:
                with engine.connect() as c:
                    c.scalar(text("SELECT gmi.next_private_visual_expiry()"))
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501"
            else:
                raise AssertionError("Unexpected deadline execution privilege")
        with admin.connect() as c:
            c.execute(
                text(
                    "GRANT EXECUTE ON FUNCTION "
                    "gmi.next_private_visual_expiry() TO PUBLIC"
                )
            )
            try:
                schedule.admit(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Expanded schedule privilege admitted")
            c.rollback()
        with admin.begin() as c:
            for index, (offset, basis) in enumerate(
                (
                    (-1, "private-research-visual-v1"),
                    (3600, "private-research-visual-v1"),
                    (-1, "historical-other-use"),
                )
            ):
                c.execute(
                    text(
                        "INSERT INTO gmi.saved_report_visual_admissions "
                        "(admission_id,owner_user_id,report_id,configuration,"
                        "starts_at,ends_at,display_ends_at,web_cache,pdf_cache,claims) "
                        "VALUES (:a,:o,:r,jsonb_build_object("
                        "'use_basis',CAST(:b AS text)),"
                        "statement_timestamp()-interval '2 hours',"
                        "statement_timestamp()-interval '1 hour',"
                        "clock_timestamp()+CAST(:seconds AS integer)"
                        "*interval '1 second',"
                        ":payload,:payload,CAST(:claims AS jsonb))"
                    ),
                    dict(
                        a=uuid4(),
                        o=owners[0],
                        r=f"report-{index:012x}",
                        b=basis,
                        seconds=offset,
                        payload=b"synthetic-cache",
                        claims='{"web":{"claim":"fixed"}}',
                    ),
                )
        prior = snapshot_data(admin)
        with patch(
            "game_market_intel.storage.postgresql.private_visual_expiry.threading.Thread"
        ):
            expiry = PrivateVisualExpiry(runtime.authenticated_engine)
        try:
            delay = expiry._scan()
            assert 3500 < delay <= 3600
            with admin.connect() as c:
                rows = c.execute(
                    text(
                        "SELECT report_id,web_cache,pdf_cache,claims "
                        "FROM gmi.saved_report_visual_admissions ORDER BY report_id"
                    )
                ).all()
            assert rows[0][1:3] == (None, None)
            assert rows[1][1] == rows[2][1] == b"synthetic-cache"
            after = snapshot_data(admin)
            assert all(
                after[k] == prior[k]
                for k in prior
                if k != "saved_report_visual_admissions"
            )
            for old, new in zip(
                prior["saved_report_visual_admissions"],
                after["saved_report_visual_admissions"],
                strict=True,
            ):
                assert old["claims"] == new["claims"]
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.saved_report_visual_admissions SET closed=true "
                        "WHERE report_id='report-000000000001'"
                    )
                )
            assert expiry._scan() == 21600
        finally:
            expiry.close()
        print(
            "PASS: empty/restart/future/closed deadlines; preserved claims/reports/"
            "foreign custody; least privilege; six-hour idle reconciliation; "
            "zero providers",
            flush=True,
        )
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--catalog-only", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.private_visual_schedule_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--catalog-only"] if args.catalog_only else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output, catalog_only=args.catalog_only)


if __name__ == "__main__":
    main()
