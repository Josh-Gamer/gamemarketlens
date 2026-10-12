"""SC28/SC29 atomic migration and real restricted-pool startup, isolated only."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.administration_incidents import IncidentQuery
from game_market_intel.administration_notifications import (
    ApplyNotificationBatch,
    NotificationBatchQuery,
    PrepareNotificationBatch,
)
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.postgresql.account_restoration_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.account_restoration_catalog import (
    admit_restoration_catalog,
)
from game_market_intel.storage.postgresql.administration import PostgresqlAdministration
from game_market_intel.storage.postgresql.administration_database import (
    admit_administration_database,
)
from game_market_intel.storage.postgresql.administration_notification_catalog import (
    CONTRACT,
    REVISION,
    admit_notification_catalog,
)
from game_market_intel.storage.postgresql.administration_principal import RUNTIME
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_product_execution_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    admit_cost_catalog,
)
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)
from game_market_intel.storage.postgresql.session_families import (
    OperatorPostgresqlSessionFactory,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.administration_attention_cases import seed
from tools.verification.administration_compatibility_cases import startup
from tools.verification.administration_identity_cases import verify as identities
from tools.verification.administration_notification_cases import CHANGES
from tools.verification.administration_principal_cases import refused_sql
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.research_trial_profiles import verify as profiles


def drift(admin):
    changes = (
        "ALTER TABLE gmi.administration_notification_batches "
        "DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.administration_notifications NO FORCE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.administration_notifications ADD COLUMN drift text",
        "GRANT SELECT ON gmi.administration_notification_batches "
        "TO gmi_administration_runtime",
        "GRANT EXECUTE ON FUNCTION gmi.administration_notification_states"
        "(uuid,uuid[],timestamptz) TO gmi_administration_runtime",
        "ALTER FUNCTION gmi.read_administration_notification_summary(uuid) "
        "SET search_path=public",
    )
    for change in changes:
        with admin.connect() as c:
            tx = c.begin()
            c.exec_driver_sql(change)
            for consumer in (
                admit_notification_catalog,
                admit_cost_catalog,
                admit_product_execution_catalog,
            ):
                try:
                    consumer(c)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Notification metadata drift was admitted.")
            tx.rollback()
            admit_notification_catalog(c)
    return len(changes)


def verify(resources, migration, proofs):
    admin, runtime, url, _, receiver, checker, _ = resources
    suffix = uuid4().hex[:12]
    login, password = "gmi_web_" + suffix, "synthetic-web-" + suffix
    web_url = url.set(username=login, password=password)
    with admin.begin() as c:
        c.exec_driver_sql(
            f"CREATE ROLE {login} LOGIN PASSWORD '{password}' "
            "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
        )
        c.exec_driver_sql(
            f"GRANT {RUNTIME} TO {login} WITH INHERIT TRUE,SET FALSE,ADMIN FALSE"
        )
    web = pg.create_postgresql_engine(web_url)
    try:
        profiles(resources, PREDECESSOR)
        assert admit_administration_database(web) == PREDECESSOR
        asyncio.run(
            startup(resources, web_url, adopted=True, enabled=True, notifications=False)
        )
        elevated = identities(resources, proofs)
        with admin.begin() as c:
            seed(c, proofs[2].owner, datetime.now(UTC))
        before = snapshot_data(admin)
        with migration.connect() as c:
            tx = c.begin()
            pg._run_alembic(c, "upgrade", REVISION)
            admit_notification_catalog(c)
            tx.rollback()
            admit_restoration_catalog(c)
            assert c.scalar(
                text("SELECT version_num FROM public.gmi_alembic_version")
            ) == ("r4ar0059")
        assert snapshot_data(admin) == before
        with migration.begin() as c:
            pg._run_alembic(c, "upgrade", REVISION)
        with migration.connect() as c:
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == REVISION
            )
        after = snapshot_data(admin)
        assert {k: v for k, v in after.items() if k in before} == before
        for engine in (
            migration,
            runtime.auth_engine,
            runtime.authenticated_engine,
            runtime.pre_auth_engine,
            runtime.operator_engine,
            receiver,
            checker,
            web,
        ):
            with engine.connect() as c:
                admit_notification_catalog(c)
        profiles(resources, CONTRACT)
        assert admit_administration_database(web) == CONTRACT
        asyncio.run(startup(resources, web_url, adopted=True, enabled=False))
        asyncio.run(
            startup(resources, web_url, adopted=True, enabled=True, notifications=True)
        )
        store = PostgresqlAdministration(
            OperatorPostgresqlSessionFactory(create_postgresql_session_factory(web)),
            notifications=True,
        )
        before_read = snapshot_data(admin)
        with authorization_scope(elevated[0]):
            assert store.read_access(uuid4()).notifications_enabled
            first = store.notifications.read_page(IncidentQuery())
            assert first.states and first.summary.has_unread
            captured = store.notifications.prepare(
                PrepareNotificationBatch(request_id=uuid4(), scope="all", items=())
            )
            request = ApplyNotificationBatch(
                snapshot_id=captured.snapshot.snapshot_id, request_id=uuid4()
            )
            receipt = store.notifications.apply(request)
            replay = store.notifications.apply(request)
            assert receipt.receipt == replay.receipt
            readback = store.notifications.read_batch(
                NotificationBatchQuery(snapshot_id=request.snapshot_id)
            )
            assert readback.receipt == receipt.receipt
            assert not store.notifications.read_summary().has_unread
            assert not store.notifications.read_page(IncidentQuery()).summary.has_unread
        with authorization_scope(elevated[1]):
            assert store.notifications.read_summary().has_unread
        after_read = snapshot_data(admin)
        assert {k: v for k, v in after_read.items() if k not in CHANGES} == {
            k: v for k, v in before_read.items() if k not in CHANGES
        }
        return dict(
            scope="isolated SC28/SC29 migration, startup and restricted adapter",
            migration_rollback_exact_sc28=True,
            predecessor_rows_preserved=True,
            exact_metadata_principals=8,
            predecessor_and_successor_startup=True,
            database_capability_gates_ui=True,
            typed_batch_and_independent_receipt=True,
            other_administrator_remains_unread=True,
            business_rows_unchanged=True,
            non_web_sql_refused=refused_sql(web),
            metadata_mutations_refused=drift(admin),
            live_provider_calls=0,
        )
    finally:
        web.dispose()
