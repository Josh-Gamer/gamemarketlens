"""Bounded synthetic SC23/SC24 intent semantics and atomic rollback preparation."""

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

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.session_intent_read_upgrade import (
    CONTRACT,
)
from game_market_intel.storage.postgresql.source_schedule_catalog import (
    admit_source_schedule_catalog,
    source_schedule_snapshot,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]
COMMAND = text(
    "SELECT gmi.session_revocation_intent("
    ":action,:owner,:session,:digest,:intent,:purpose,NULL,NULL,:lock)"
)


def cases(resources, proofs, *, repaired):
    from game_market_intel.authentication.session_security import (
        _derive_user_session_set_advisory_lock_key,
    )

    admin, runtime, *_ = resources
    proof, foreign = proofs[:2]
    results = []

    def invoke(action="read", *, owner=None, session=None, digest=None, intent=None):
        with runtime.auth_engine.begin() as c:
            return c.scalar(
                COMMAND,
                {
                    "action": action,
                    "owner": owner or proof.owner,
                    "session": session or proof.session,
                    "digest": digest if digest is not None else proof.credential_digest,
                    "intent": intent,
                    "purpose": None if action == "read" else "revoke_all",
                    "lock": _derive_user_session_set_advisory_lock_key(
                        owner or proof.owner
                    ),
                },
            )

    assert invoke()["outcome"] == "empty"
    results.append("absent_empty")
    for state in ("cancelled", "consumed", "expired", "pending"):
        intent = uuid4()
        assert invoke("create", intent=intent)["outcome"] == "pending"
        assert invoke()["outcome"] == "pending"
        with admin.begin() as c:
            c.execute(
                text("""
                UPDATE gmi.session_revocation_intents SET
                    credential_digest=:digest,
                    state=CASE WHEN :state='expired' THEN 'pending' ELSE :state END,
                    consumed_xid=CASE WHEN :state='consumed'
                        THEN pg_current_xact_id() ELSE NULL END,
                    created_at=CASE WHEN :state='expired'
                        THEN statement_timestamp()-interval '11 minutes'
                        ELSE created_at END,
                    expires_at=CASE WHEN :state='expired'
                        THEN statement_timestamp()-interval '1 minute'
                        ELSE expires_at END
                WHERE owner_user_id=:owner
            """),
                {
                    "digest": b"old-credential".ljust(32, b"x"),
                    "state": state,
                    "owner": proof.owner,
                },
            )
        expected = "empty" if repaired and state != "pending" else "forbidden"
        assert invoke()["outcome"] == expected, (state, expected)
        assert invoke("cancel", intent=intent)["outcome"] == "forbidden"
        assert invoke("consume", intent=intent)["outcome"] == "forbidden"
        results.append(state + "_" + expected)
    assert (
        invoke(digest=b"invalid-current".ljust(32, b"x"))["outcome"]
        == "authentication_required"
    )
    assert invoke(owner=foreign.owner)["outcome"] == "authentication_required"
    assert invoke(session=foreign.session)["outcome"] == "authentication_required"
    results.append("invalid_current_and_foreign_owner_rejected")
    # A different authenticated owner cannot observe the first owner's intent.
    with runtime.auth_engine.begin() as c:
        result = c.scalar(
            COMMAND,
            {
                "action": "read",
                "owner": foreign.owner,
                "session": foreign.session,
                "digest": foreign.credential_digest,
                "intent": None,
                "purpose": None,
                "lock": _derive_user_session_set_advisory_lock_key(foreign.owner),
            },
        )
        assert result == {"outcome": "empty"}
    results.append("foreign_valid_owner_empty")
    # Remove only this synthetic test intent; production/history is never touched.
    with admin.begin() as c:
        c.execute(
            text("DELETE FROM gmi.session_revocation_intents WHERE owner_user_id=:o"),
            {"o": proof.owner},
        )
    return results


def verify(resources, output):
    from tools.verification.daily_product_startup import startup
    from tools.verification.research_trial_profiles import verify as profiles

    proofs, _ = bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6ss0054")
        profiles(resources, "gml-security-v23-source-schedule")
        asyncio.run(startup(resources, daily=True, source_schedule=True))
        before_cases = cases(resources, proofs, repaired=False)
        before = snapshot_data(admin)
        with migration.connect() as c:
            transaction = c.begin()
            pg._run_alembic(c, "upgrade", "r5ir0055")
            transaction.rollback()
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            admit_source_schedule_catalog(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r6ss0054"
            )
        profiles(resources, "gml-security-v23-source-schedule")
        asyncio.run(startup(resources, daily=True, source_schedule=True))
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5ir0055")
        assert snapshot_data(admin) == before
        after_cases = cases(resources, proofs, repaired=True)
        profiles(resources, CONTRACT)
        asyncio.run(startup(resources, daily=True, source_schedule=True))
        with migration.connect() as c:
            catalog = source_schedule_snapshot(c)
        with admin.connect() as c:
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r5ir0055"
            )
        (output / "session-intent-catalog.json").write_text(
            json.dumps(catalog, indent=2) + "\n", encoding="utf-8"
        )
        result = {
            "scope": "isolated migration/semantics and SC23/SC24 startup",
            "predecessor": before_cases,
            "successor": after_cases,
            "catalog_sha256": catalog_fingerprint(catalog),
            "rollback": True,
            "existing_data_preserved": True,
            "production_sql": 0,
            "provider_http": 0,
        }
        (output / "intent-result.json").write_text(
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
                "tools.verification.session_intent_read_pg",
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
