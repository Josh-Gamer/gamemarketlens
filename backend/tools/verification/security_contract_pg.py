"""Dedicated synthetic PG: physical migration progress preserves security admission."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from alembic.config import Config
from sqlalchemy import text

from alembic import command
from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_catalog,
    admit_password_receiver,
    password_catalog_snapshot,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.security_contract import SECURITY_CONTRACT
from game_market_intel.storage.postgresql.visual_catalog import admit_visual_catalog
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.saved_visual_retry_cases import verify_upgrade

BACKEND = Path(__file__).resolve().parents[2]


def admit_all(resources, profile):
    _, runtime, _, _, receiver, checker, _ = resources
    for kind, engine in (
        ("authenticated", runtime.authenticated_engine),
        ("pre_auth", runtime.pre_auth_engine),
        ("auth", runtime.auth_engine),
    ):
        assert admit_application_database(engine, kind) == profile
    admit_password_receiver(receiver)
    admit_revalidation_principal(checker)


def verify(resources, derive):
    admin, runtime, url, roles, _, _, _ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        verify_upgrade(resources, migration)
        with admin.connect() as c:
            before = password_catalog_snapshot(c)
            retained = c.execute(
                text(
                    "SELECT admission_id,configuration,claims,closed "
                    "FROM gmi.saved_report_visual_admissions ORDER BY admission_id"
                )
            ).all()
            assert len(retained) == 2 and any(row.claims for row in retained)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6sc0028")
        with admin.connect() as c:
            assert c.scalar(text("SELECT gmi.research_cost_revision()")) == "r6sc0028"
            after = password_catalog_snapshot(c)
            admit_visual_catalog(c)
        digest = catalog_fingerprint(after)
        print("Independent security catalog SHA256:", digest, flush=True)
        assert isinstance(before, dict) and isinstance(after, dict)
        old = {f["name"]: f for f in before["catalog"]["functions"]}
        changed = [
            f["name"] for f in after["catalog"]["functions"] if old.get(f["name"]) != f
        ]
        assert set(changed) == {
            "security_contract_version",
            "adopt_password_revalidation",
            "expand_password_revalidation",
            "adopt_password_absence",
        }
        for field in before["catalog"]:
            if field != "functions":
                assert before["catalog"][field] == after["catalog"][field], field
        assert before["triggers"] == after["triggers"]
        print("Only independent marker and three exact guard expressions changed.")
        if derive:
            print(
                json.dumps(
                    [
                        f
                        for f in after["catalog"]["functions"]
                        if f["name"] == "security_contract_version"
                    ],
                    sort_keys=True,
                )
            )
            return
        admit_all(resources, SECURITY_CONTRACT)
        # A real fixture migration changes business metadata and advances Alembic.
        config = Config(str(BACKEND / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND / "alembic"))
        config.set_main_option(
            "version_locations",
            os.pathsep.join(
                (
                    str(BACKEND / "alembic" / "versions"),
                    str(BACKEND / "tests" / "fixtures" / "security_contract"),
                )
            ),
        )
        with migration.connect() as c:
            config.attributes["connection"] = c
            command.upgrade(config, "test_business_head")
        with admin.connect() as c:
            assert (
                c.scalar(text("SELECT gmi.research_cost_revision()"))
                == "test_business_head"
            )
            observed_comment = c.scalar(
                text(
                    "SELECT obj_description("
                    "'gmi.saved_report_visual_admissions'::regclass)"
                )
            )
            assert observed_comment == "Offline business migration probe"
            admit_password_catalog(c)
        admit_all(resources, SECURITY_CONTRACT)
        for mutation in (
            "GRANT EXECUTE ON FUNCTION gmi.security_contract_version() TO PUBLIC",
            "ALTER TABLE gmi.application_sessions NO FORCE ROW LEVEL SECURITY",
            "ALTER FUNCTION gmi.security_contract_version() SET search_path=public",
        ):
            with admin.connect() as c:
                transaction = c.begin()
                c.exec_driver_sql(mutation)
                try:
                    admit_password_catalog(c)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Tampered security catalog admitted")
                transaction.rollback()
        with migration.connect() as c:
            config.attributes["connection"] = c
            command.downgrade(config, "r5na0027")
        admit_all(resources, "r5na0027")
        with admin.connect() as c:
            assert password_catalog_snapshot(c) == before
            assert (
                c.execute(
                    text(
                        "SELECT admission_id,configuration,claims,closed "
                        "FROM gmi.saved_report_visual_admissions ORDER BY admission_id"
                    )
                ).all()
                == retained
            )
            admit_visual_catalog(c)
        print(
            "All five principals; real successor head; tamper rejection; "
            "retained receipts; exact rollback PASS."
        )
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--derive", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.verification.security_contract_pg",
                "--container",
                args.container,
                "--child",
                *(["--derive"] if args.derive else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=180,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.derive)


if __name__ == "__main__":
    main()
