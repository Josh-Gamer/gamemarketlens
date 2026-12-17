"""Same candidate application on SC20, rolled-back SC20 and adopted task SC21.

Uses fresh labelled synthetic PostgreSQL only. All provider transports deny IO;
this is startup/deployment-order evidence, not paid product or browser acceptance.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import httpx
from sqlalchemy import text

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationResources
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_recovery_pg import verify as bootstrap
from tools.verification.daily_product_pg import install
from tools.verification.issuer_cutover_pg import NEW
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_revalidation_cases import ISSUER
from tools.verification.password_revalidation_http import configured_values
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_cost_runtime import closed_factories
from tools.verification.research_trial_profiles import verify as profiles

BACKEND = Path(__file__).resolve().parents[2]


def startup_inputs(resources, issuance_policy=None):
    """Shared synthetic inputs and deny-only provider boundary."""
    _, _, url, roles, receiver, checker, _ = resources
    values = configured_values(url, roles, receiver, checker)
    values.update(
        {
            "GMI_BFF_ISSUER": NEW,
            "GMI_BFF_EXPECTED_ORIGIN": ORIGIN,
            "GMI_BFF_CALLBACK_URI": ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": ORIGIN + "/claims/auth0-session-attestation",
            "GMI_BFF_OIDC_ORIGINS": json.dumps([NEW.rstrip("/")]),
            "GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER": ISSUER,
            # Exercise the configured research graph with deny-only clients.
            # Closed mode intentionally has no research runtime in the app.
            "GMI_BFF_REPORT_MODEL": "gpt-6-luna",
        }
    )
    if issuance_policy is not None:
        values["GMI_BFF_RESEARCH_SESSION_POLICY"] = issuance_policy
    outbound: list[str] = []

    def deny(_request):
        outbound.append("forbidden")
        raise AssertionError("Startup must not contact an external provider.")

    def no_lookup(_settings):
        outbound.append("forbidden-recovery")
        raise AssertionError("No recovery task exists in this synthetic startup.")

    factories = replace(
        closed_factories(),
        management_transport=lambda: httpx.MockTransport(deny),
        private_visual_transport=lambda: httpx.MockTransport(deny),
        recovery_lookup=no_lookup,
    )
    return values, factories, outbound


async def startup(resources, *, daily, source_schedule=False, issuance_policy=None):
    values, factories, outbound = startup_inputs(resources, issuance_policy)
    config = load_bff_application_configuration(values)
    assert config is not None
    application = BffApplicationResources(config, factories)
    async with application.history() as history:
        history.require_available()
        assert (history.products is not None) is daily
        assert application._automatic_recovery_schema
        assert application._source_schedule_schema is source_schedule
        assert application._source_gate.scheduled is source_schedule
        assert application._model_execution_schema and application._model_queue_schema
        assert history.strategy is not None and history.translation is not None
        async with application.research(history) as research:
            research.require_available()
            assert research.history is history
            async with application.continuation(research) as continuation:
                continuation.require_available()
                assert continuation.direct is research
    assert not outbound
    assert not application._entered and application._history is None
    assert application._direct is None and not application._daily_product_schema
    assert not application._source_schedule_schema
    assert not application._source_gate.scheduled


def verify(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    profiles(resources, "gml-security-v20-auto-recovery")
    asyncio.run(startup(resources, daily=False))
    before = snapshot_data(admin)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            transaction = connection.begin()
            install(connection)
            transaction.rollback()
        assert snapshot_data(admin) == before
        profiles(resources, "gml-security-v20-auto-recovery")
        asyncio.run(startup(resources, daily=False))
        with migration.connect() as connection:
            install(connection)
        profiles(resources, "gml-security-v21-daily-product")
        asyncio.run(startup(resources, daily=True))
        with admin.connect() as connection:
            assert (
                connection.scalar(
                    text("SELECT active_version FROM gmi.daily_product_control")
                )
                is None
            )
            assert (
                connection.scalar(
                    text("SELECT count(*) FROM gmi.daily_product_attempts")
                )
                == 0
            )
            assert (
                connection.scalar(text("SELECT count(*) FROM gmi.model_recovery_jobs"))
                == 0
            )
        print(
            json.dumps(
                {
                    "candidate_on_sc20": True,
                    "rollback_retains_sc20_startup": True,
                    "candidate_on_sc21": True,
                    "runtime_resources_closed": True,
                    "public_parameters_activated": False,
                    "production_sql": 0,
                    "provider_calls": 0,
                    "paid_execution": False,
                    "browser_acceptance": False,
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
        completed = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.daily_product_startup",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(completed.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output)


if __name__ == "__main__":
    main()
