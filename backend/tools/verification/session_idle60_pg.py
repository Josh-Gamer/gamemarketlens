"""Bounded SC24/SC25 migration preparation on fresh synthetic PostgreSQL18.6."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.research_session_policy import V2, V3
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.session_idle60_transition_sql import CONTRACT
from game_market_intel.storage.postgresql.session_intent_read_catalog import (
    admit_session_intent_catalog,
)
from game_market_intel.storage.postgresql.source_schedule_catalog import (
    source_schedule_snapshot,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.daily_product_startup import startup
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as profiles
from tools.verification.session_idle60_cases import verify as session_cases

BACKEND = Path(__file__).resolve().parents[2]
ADOPT = text(
    "SELECT gmi.transition_research_session_policy("
    ":request,:expected,:target,:issuer,:tenant,:connection,:origin)"
)


def adoption(resources):
    admin, runtime, *_ = resources
    with admin.connect() as c:
        config = (
            c.execute(
                text(
                    "SELECT issuer,tenant,connection_id AS connection,"
                    "target_origin AS origin "
                    "FROM gmi.password_security_policy WHERE singleton=1"
                )
            )
            .mappings()
            .one()
        )
    params = dict(config) | dict(request=uuid4(), expected=V2, target=V3)
    before = snapshot_data(admin)
    for engine in (runtime.auth_engine, runtime.authenticated_engine):
        try:
            with engine.begin() as c:
                c.scalar(ADOPT, params)
        except DBAPIError as error:
            assert error.orig.sqlstate == "42501"
        else:
            raise AssertionError("Application principal adopted a session policy.")
    with runtime.operator_engine.connect() as c:
        transaction = c.begin()
        assert c.scalar(ADOPT, params)["outcome"] == "transitioned"
        transaction.rollback()
    assert snapshot_data(admin) == before
    with runtime.operator_engine.begin() as c:
        assert c.scalar(ADOPT, params) == {
            "outcome": "transitioned",
            "request_id": str(params["request"]),
        }
    after = snapshot_data(admin)
    changed = {key for key in before if before[key] != after[key]}
    assert changed == {"password_security_policy", "session_policy_transition"}
    assert len(after["session_policy_transition"]) == 2
    assert before["session_policy_transition"][0] in after["session_policy_transition"]
    with runtime.operator_engine.begin() as c:
        assert c.scalar(ADOPT, params)["outcome"] == "transitioned"
        policy = c.scalar(text("SELECT gmi.inspect_research_session_policy()"))
        assert policy["version"] == V3
        assert policy["request_id"] == str(params["request"])
    assert snapshot_data(admin) == after
    for invalid in (
        params | dict(request=uuid4()),
        params | dict(expected=V3),
        params | dict(origin="https://wrong.example.invalid"),
    ):
        try:
            with runtime.operator_engine.begin() as c:
                c.scalar(ADOPT, invalid)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Conflicting policy adoption accepted.")
    assert snapshot_data(admin) == after
    return {
        "rollback": True,
        "idempotent": True,
        "application_denied": True,
        "conflicts_denied": True,
        "old_sessions_and_fees_unchanged": True,
    }


def verify(resources, output):
    proofs, _ = bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5ir0055")
        with migration.connect() as c:
            admit_session_intent_catalog(c)
            predecessor = source_schedule_snapshot(c)
        profiles(resources, "gml-security-v24-session-intent")
        asyncio.run(
            startup(resources, daily=True, source_schedule=True, issuance_policy=V2)
        )
        before = snapshot_data(admin)
        with migration.connect() as c:
            transaction = c.begin()
            pg._run_alembic(c, "upgrade", "r5si0056")
            transaction.rollback()
        assert snapshot_data(admin) == before
        with migration.begin() as c:
            admit_session_intent_catalog(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r5ir0055"
            )
            pg._run_alembic(c, "upgrade", "r5si0056")
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            catalog = source_schedule_snapshot(c)
        # Migration can inspect definitions but has no schema/function execution
        # capability. Read the adopted marker through the independent task owner.
        with admin.connect() as c:
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r5si0056"
            )
        profiles(resources, CONTRACT)
        asyncio.run(
            startup(resources, daily=True, source_schedule=True, issuance_policy=V2)
        )
        adopted = adoption(resources)
        asyncio.run(
            startup(resources, daily=True, source_schedule=True, issuance_policy=V3)
        )
        sessions = session_cases(resources, proofs)
        for name, value in (("predecessor", predecessor), ("idle60", catalog)):
            (output / (name + "-catalog.json")).write_text(
                json.dumps(value, indent=2) + "\n", encoding="utf-8"
            )
        result = {
            "scope": "isolated migration, startup and SQL session semantics",
            "catalog_sha256": catalog_fingerprint(catalog),
            "migration_rollback": True,
            "migration_preserves_all_data": True,
            "adoption": adopted,
            "startup_sc24_v2_sc25_v2_sc25_v3": True,
            "session_cases": sessions,
            "production_sql": 0,
            "provider_http": 0,
        }
        (output / "idle60-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.session_idle60_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
            check=False,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert args.output.is_absolute() and not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output)


if __name__ == "__main__":
    main()
