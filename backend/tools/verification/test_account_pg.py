"""Restricted additive policy migration and eight-slot isolation on synthetic PG."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.storage.postgresql.joint_recovery_catalog import (
    admit_joint_recovery_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.test_account_catalog import (
    admit_test_account_catalog,
)
from game_market_intel.storage.postgresql.test_account_catalog import (
    test_account_catalog_snapshot as policy_snapshot,
)
from game_market_intel.storage.postgresql.test_account_schema import TABLES
from tools.verification import postgresql_foundation as pg
from tools.verification.joint_recovery_pg import functions
from tools.verification.joint_recovery_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_session_scenarios import rejected
from tools.verification.r6_browser_database import database
from tools.verification.test_account_consumers import verify as consumers
from tools.verification.test_account_enrollment_cases import verify as enrollment
from tools.verification.test_account_races import verify_ordinary
from tools.verification.test_account_session_cases import verify as session_cases

BACKEND = Path(__file__).resolve().parents[2]
COMMAND = text(
    "SELECT gmi.configure_test_account(:action,:slot,:owner,:identity,:issuer,:subject)"
)


def cases(resources):
    admin, runtime, _, _, _, _, owners = resources
    subjects = list(owners)
    for seed in range(2841, 2848):
        owner, _ = pg._seed_sign_in_identity(admin, seed=seed, now=datetime.now(UTC))
        subjects.append(owner)
    with admin.connect() as c:
        bindings = [
            dict(
                c.execute(
                    text(
                        "SELECT user_id AS owner,external_identity_id AS identity,"
                        "issuer,subject FROM gmi.external_identities "
                        "WHERE user_id=:owner"
                    ),
                    {"owner": owner},
                )
                .mappings()
                .one()
            )
            for owner in subjects
        ]

    def configure(action, slot, index, *, engine=None, override=None):
        parameters = dict(bindings[index], action=action, slot=slot)
        parameters.update(override or {})
        with (engine or runtime.operator_engine).begin() as c:
            return c.scalar(COMMAND, parameters)

    def raw(engine, sql, parameters=None):
        with engine.begin() as c:
            return c.scalar(text(sql), parameters or {})

    # Ordinary/pre-auth principals cannot grant, read the register or call helpers.
    for engine in (
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        runtime.auth_engine,
    ):
        rejected(lambda: configure("grant", 1, 0, engine=engine), (SQLAlchemyError,))
        for statement in (
            "SELECT count(*) FROM gmi.designated_test_accounts",
            "SELECT count(*) FROM gmi.test_account_events",
            "SELECT gmi.designated_test_account(:owner)",
        ):
            rejected(
                lambda: raw(engine, statement, {"owner": subjects[0]}),
                (SQLAlchemyError,),
            )
    rejected(
        lambda: configure("grant", 1, 0, override={"subject": "wrong-subject"}),
        (SQLAlchemyError,),
    )
    rejected(
        lambda: configure("grant", 1, 0, override={"identity": uuid4()}),
        (SQLAlchemyError,),
    )
    verify_ordinary(resources)
    enrollment(resources, bindings)
    for index in range(8):
        assert configure("grant", index + 1, index) == {
            "outcome": "configured",
            "slot": index + 1,
            "enabled": True,
        }
        assert configure("inspect", index + 1, index)["eligible"] is True
    # Exact replay adds no second grant event.
    assert configure("grant", 1, 0)["enabled"] is True
    assert raw(admin, "SELECT count(*) FROM gmi.test_account_events") == 8
    for slot in (0, 9, 1):
        rejected(lambda: configure("grant", slot, 8), (SQLAlchemyError,))
    assert configure("revoke", 1, 0)["enabled"] is False
    rejected(lambda: configure("grant", 1, 8), (SQLAlchemyError,))
    assert configure("inspect", 1, 0)["eligible"] is False
    assert configure("grant", 1, 0)["enabled"] is True
    assert raw(admin, "SELECT count(*) FROM gmi.designated_test_accounts") == 8
    assert raw(admin, "SELECT count(*) FROM gmi.test_account_events") == 10

    # Failed rebindings and disabled/unverified identities never inherit access.
    for assignments in (
        "email_verified=false",
        "subject=subject || '-changed'",
        "issuer=issuer || 'changed/'",
    ):
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.external_identities SET "
                    + assignments
                    + " WHERE user_id=:u"
                ),
                {"u": subjects[0]},
            )
            assert (
                c.scalar(
                    text("SELECT gmi.designated_test_account(:u)"), {"u": subjects[0]}
                )
                is False
            )
            c.rollback()
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.users SET status='disabled' WHERE user_id=:u"),
            {"u": subjects[0]},
        )
        assert (
            c.scalar(text("SELECT gmi.designated_test_account(:u)"), {"u": subjects[0]})
            is False
        )
        c.rollback()
    # A member flag cannot substitute for a current authenticated session.
    rejected(
        lambda: raw(
            runtime.authenticated_engine,
            "SELECT gmi.read_public_product_policy(:u)",
            {"u": subjects[0]},
        ),
        (SQLAlchemyError,),
    )
    for engine in (runtime.operator_engine, runtime.authenticated_engine):
        rejected(
            lambda: raw(engine, "DELETE FROM gmi.designated_test_accounts"),
            (SQLAlchemyError,),
        )
        rejected(
            lambda: raw(engine, "UPDATE gmi.designated_test_accounts SET slot=8"),
            (SQLAlchemyError,),
        )
    assert (
        raw(admin, "SELECT gmi.designated_test_account(:u)", {"u": subjects[8]})
        is False
    )
    print(
        "Eight exact slots, ninth/rebinding denial, retained revocation, "
        "role isolation and absent-session denial passed; synthetic identities only.",
        flush=True,
    )
    session_cases(resources, configure)


def verify(resources, output, *, catalog_only):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    before = snapshot_data(admin)
    with admin.connect() as c:
        before_functions = functions(c)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            tx = c.begin()
            pg._run_alembic(c, "upgrade", "r11tp0040")
            tx.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            assert functions(c) == before_functions
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r11tp0040")
        after = snapshot_data(admin)
        assert {
            key: value for key, value in after.items() if key not in TABLES
        } == before
        assert all(after[table] == [] for table in TABLES)
        with admin.connect() as c:
            assert all(
                functions(c)[key] == body for key, body in before_functions.items()
            )
            admit_joint_recovery_catalog(c)
            snapshot = policy_snapshot(c)
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "policy_catalog_sha256": catalog_fingerprint(snapshot),
                    "restricted_migration_and_rollback": "passed",
                    "unchanged_SC10": True,
                    "all_existing_rows_preserved": True,
                    "new_members": 0,
                    "production_sql": 0,
                    "real_provider_calls": 0,
                    "real_model_calls": 0,
                }
            ),
            flush=True,
        )
        if not catalog_only:
            with admin.connect() as c:
                admit_test_account_catalog(c)
            consumers(resources, migration)
            cases(resources)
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
                "-m",
                "tools.verification.test_account_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--catalog-only"] if args.catalog_only else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=180,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output, catalog_only=args.catalog_only)


if __name__ == "__main__":
    main()
