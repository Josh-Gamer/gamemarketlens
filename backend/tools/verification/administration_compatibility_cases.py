"""SC25/SC26 rollout and independently owned management pool, synthetic only."""

import asyncio
import json
from dataclasses import replace
from uuid import uuid4

import httpx
from sqlalchemy import event, text

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationResources
from game_market_intel.storage.postgresql.administration_catalog import (
    CONTRACT,
    REVISION,
    admit_administration_catalog,
)
from game_market_intel.storage.postgresql.administration_principal import RUNTIME
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_product_execution_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    admit_cost_catalog,
)
from game_market_intel.storage.postgresql.test_account_catalog import (
    admit_test_account_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.daily_product_startup import startup as research_startup
from tools.verification.issuer_cutover_pg import NEW
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_revalidation_cases import ISSUER
from tools.verification.password_revalidation_http import configured_values
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_cost_runtime import closed_factories
from tools.verification.research_trial_profiles import verify as profiles


async def startup(
    resources, web_url, *, adopted, enabled, fault=None, notifications=None
):
    _, _, url, roles, receiver, checker, _ = resources
    values = configured_values(url, roles, receiver, checker)
    values.update(
        GMI_BFF_ISSUER=NEW,
        GMI_BFF_EXPECTED_ORIGIN=ORIGIN,
        GMI_BFF_CALLBACK_URI=ORIGIN + "/api/v1/auth/callback",
        GMI_BFF_C1_CLAIM=ORIGIN + "/claims/auth0-session-attestation",
        GMI_BFF_OIDC_ORIGINS=json.dumps([NEW.rstrip("/")]),
        GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER=ISSUER,
        GMI_BFF_REPORT_MODEL="gpt-6-luna",
    )
    if enabled:
        values.update(
            GMI_BFF_ADMINISTRATION_MODE="candidate",
            GMI_BFF_ADMINISTRATION_DATABASE_URL=web_url.render_as_string(
                hide_password=False
            ),
        )
    config = load_bff_application_configuration(values)
    assert config is not None
    engines, closed, outbound = [], [], []

    def acquire(selected):
        if fault == "duplicate" and selected.username == web_url.username:
            return engines[0]
        engine = pg.create_postgresql_engine(selected)
        engines.append(engine)
        event.listen(engine, "engine_disposed", lambda _: closed.append(engine))
        return engine

    def deny(_request):
        outbound.append("provider")
        raise AssertionError("Startup attempted external IO.")

    def no_lookup(_settings):
        outbound.append("response-lookup")
        raise AssertionError("Passive startup created a response client.")

    def oidc():
        if fault == "after-admission":
            raise RuntimeError("Synthetic post-admission acquisition failure.")
        return httpx.MockTransport(deny)

    factories = replace(
        closed_factories(),
        engine=acquire,
        oidc_transport=oidc,
        management_transport=lambda: httpx.MockTransport(deny),
        private_visual_transport=lambda: httpx.MockTransport(deny),
        recovery_lookup=no_lookup,
    )
    application = BffApplicationResources(config, factories)
    expected_failure = bool(fault) or (enabled and not adopted)
    rejected = False
    try:
        async with application.history() as history:
            assert not expected_failure, "Unsafe startup was admitted."
            history.require_available()
            assert (history.authentication.administration is not None) is enabled
            if notifications is not None:
                assert history.authentication.administration is not None
                assert (
                    history.authentication.administration.notifications_enabled
                    is notifications
                )
            assert (history.authentication.allowance_notices is not None) is adopted
            assert history.products is not None
            assert history.strategy is not None and history.translation is not None
            assert application._source_gate.scheduled
            assert application._model_queue_schema
            assert application._model_execution_schema
    except (RuntimeError, ValueError) as error:
        assert expected_failure, "Compatible application startup failed."
        expected = {
            None: (RuntimeError, "Administration migration is required."),
            "duplicate": (
                RuntimeError,
                "Administration database ownership is invalid.",
            ),
            "after-admission": (
                RuntimeError,
                "Synthetic post-admission acquisition failure.",
            ),
            "broad-principal": (
                ValueError,
                "Administration database admission failed.",
            ),
        }[fault]
        assert (type(error), str(error)) == expected
        rejected = True
    assert rejected is expected_failure
    assert not outbound
    assert len(engines) == len(closed) == len(set(closed))
    assert closed == list(reversed(engines))
    assert not application._entered and application._history is None
    assert application._direct is None
    assert not application._source_gate.scheduled
    if not enabled or not adopted:
        assert len(engines) == 5
    elif fault != "duplicate":
        assert len(engines) == 6


def consumers(resources):
    profiles(resources, CONTRACT)
    _, runtime, *_ = resources
    with runtime.authenticated_engine.connect() as c:
        admit_cost_catalog(c)
        admit_test_account_catalog(c)
        assert admit_product_execution_catalog(c) == CONTRACT
    # These callers must refuse a changed full projection, not merely its marker.
    admin = resources[0]
    with admin.connect() as c:
        tx = c.begin()
        c.execute(text("GRANT SELECT(user_id) ON gmi.users TO PUBLIC"))
        for check in (
            admit_cost_catalog,
            admit_test_account_catalog,
            admit_product_execution_catalog,
        ):
            try:
                check(c)
            except ValueError:
                pass
            else:
                raise AssertionError("A consumer admitted changed permissions.")
        tx.rollback()
        admit_administration_catalog(c)


def verify(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    suffix = uuid4().hex[:12]
    login, password = "gmi_web_" + suffix, "synthetic-web-" + suffix
    web_url = url.set(username=login, password=password).update_query_dict(
        {"sslmode": "disable", "connect_timeout": "5"}
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5si0056")
        with admin.begin() as c:
            c.exec_driver_sql(
                f"CREATE ROLE {RUNTIME} NOLOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
            c.exec_driver_sql(
                f"CREATE ROLE {login} LOGIN PASSWORD '{password}' "
                "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
            c.exec_driver_sql(
                f"GRANT {RUNTIME} TO {login} WITH INHERIT TRUE,SET FALSE,ADMIN FALSE"
            )
        profiles(resources, "gml-security-v25-session-idle60")
        asyncio.run(research_startup(resources, daily=True, source_schedule=True))
        asyncio.run(startup(resources, web_url, adopted=False, enabled=True))
        before = snapshot_data(admin)
        with migration.connect() as c:
            tx = c.begin()
            pg._run_alembic(c, "upgrade", REVISION)
            tx.rollback()
        assert snapshot_data(admin) == before
        profiles(resources, "gml-security-v25-session-idle60")
        asyncio.run(startup(resources, web_url, adopted=False, enabled=False))
        with migration.begin() as c:
            pg._run_alembic(c, "upgrade", REVISION)
        consumers(resources)
        asyncio.run(research_startup(resources, daily=True, source_schedule=True))
        asyncio.run(startup(resources, web_url, adopted=True, enabled=False))
        asyncio.run(startup(resources, web_url, adopted=True, enabled=True))
        for fault in ("duplicate", "after-admission"):
            asyncio.run(
                startup(resources, web_url, adopted=True, enabled=True, fault=fault)
            )
        with admin.begin() as c:
            c.exec_driver_sql(f"GRANT gmi_operator_runtime TO {login}")
        try:
            asyncio.run(
                startup(
                    resources,
                    web_url,
                    adopted=True,
                    enabled=True,
                    fault="broad-principal",
                )
            )
        finally:
            with admin.begin() as c:
                c.exec_driver_sql(f"REVOKE gmi_operator_runtime FROM {login}")
        assert {k: v for k, v in snapshot_data(admin).items() if k in before} == before
        result = dict(
            scope="SC25/SC26 consumers and owned application startup",
            predecessor_and_rollback_startup=True,
            early_management_enablement_refused=True,
            sc26_research_graph_and_password_consumers=True,
            sc26_disabled_and_enabled_management=True,
            ordinary_allowance_notifications_on_sc26=True,
            duplicate_pool_broad_principal_late_failure_refused=True,
            reverse_order_exactly_once_disposal=True,
            passive_response_clients=0,
            prior_data_preserved=True,
            production_sql=0,
            live_provider_calls=0,
        )
        (output / "administration-compatibility-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()
