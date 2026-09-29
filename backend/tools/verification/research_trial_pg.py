"""Synthetic local PostgreSQL trial migration and permission verification."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_catalog,
    password_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.research_trial_catalog import (
    TRIAL_FUNCTIONS,
    trial_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_trial_schema import TRIAL_TABLES
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import verify as verify_http

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output):
    admin, runtime, url, roles, _, _, _ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6sc0028")
        with admin.connect() as c:
            before = password_catalog_snapshot(c)
            admit_password_catalog(c)
        from tools.verification.research_trial_profiles import verify as verify_profiles

        verify_profiles(resources, "gml-security-v1")
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4tr0029")
        with admin.connect() as c:
            print(
                "Observed trial catalog: "
                + catalog_fingerprint(trial_catalog_snapshot(c)),
                flush=True,
            )
        verify_profiles(resources, "gml-security-v2-trial")
        with admin.connect() as c:
            after = trial_catalog_snapshot(c)
            assert isinstance(after, dict) and isinstance(before, dict)
            old = {f["name"]: f for f in before["catalog"]["functions"]}
            changed = {
                f["name"]
                for f in after["base"]["catalog"]["functions"]
                if f != old[f["name"]]
            }
            assert changed == {
                "security_contract_version",
                "adopt_password_revalidation",
                "expand_password_revalidation",
                "adopt_password_absence",
                "research_cost_command",
                "joint_source_command",
            }
            for field in ("tables", "indexes", "policies", "triggers", "revision_read"):
                assert before["catalog"][field] == after["base"]["catalog"][field], (
                    field
                )
            assert before["triggers"] == after["base"]["triggers"]
            for table in sorted(TRIAL_TABLES):
                assert c.scalar(text(f"SELECT count(*) FROM gmi.{table}")) == 0
                for role in (
                    "gmi_authenticated_runtime",
                    "gmi_auth_runtime",
                    "gmi_preauth_runtime",
                ):
                    assert (
                        c.scalar(
                            text(
                                "SELECT has_table_privilege("
                                ":role,:table,'SELECT,INSERT,UPDATE,DELETE')"
                            ),
                            {"role": role, "table": "gmi." + table},
                        )
                        is False
                    )
            # Renamed canonical implementations cannot bypass the active trial guard.
            for signature in (
                "research_cost_command_before_trial(uuid,uuid,text,text,jsonb,bigint)",
                "joint_source_command_before_trial(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)",
            ):
                assert (
                    c.scalar(
                        text(
                            "SELECT has_function_privilege("
                            "'gmi_authenticated_runtime',:fn,'EXECUTE')"
                        ),
                        {"fn": "gmi." + signature},
                    )
                    is False
                )
            assert {f["name"] for f in after["trial"]["functions"]} == TRIAL_FUNCTIONS
            counts = {
                k: len(v) for k, v in after["trial"].items() if isinstance(v, list)
            }
        from tools.verification.research_trial_cases import verify as verify_cases

        prior = verify_cases(resources)
        print("Trial clock, cost, expiry and closure: PASS", flush=True)
        asyncio.run(verify_http(resources, prior))
        output.mkdir()
        (output / "catalog.json").write_text(
            json.dumps(after, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "catalog_sha256": catalog_fingerprint(after),
                    "trial_counts": counts,
                    "migration": "forward; empty and closed",
                    "direct_table_access": "denied",
                    "legacy_bypass": "denied",
                    "real_provider_calls": 0,
                    "real_model_calls": 0,
                    "production_sql": 0,
                }
            ),
            flush=True,
        )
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
                "-m",
                "tools.verification.research_trial_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=180,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        # Only this synthetic verifier discloses the suppressed assertion context.
        if error.__context__ is not None:
            raise error.__context__ from error
        raise
