"""Fresh, labelled R6 browser-only PostgreSQL bootstrap; never production input."""

from __future__ import annotations

import json
import subprocess
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import URL, text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.storage.postgresql.password_capacity_transition import (
    expand_password_revalidation,
)
from game_market_intel.storage.postgresql.research_session_transition import (
    PasswordRevalidationAdoption,
    transition_research_session_policy,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.password_revalidation_cases import CONFIG, ISSUER, MANAGEMENT
from tools.verification.product_queue_linux_boundary import namespace_suffix
from tools.verification.r6_browser_contract import ORIGIN


@contextmanager
def database(
    container,
    *,
    owner_seeds=(931, 932),
    namespace_task: UUID | None = None,
    server_version=180006,
):
    assert server_version in (180006, 180007)
    # Exact synthetic cohorts: existing browser fixtures and five-owner queue
    # claim/permission tests. Invalid cohorts fail before bootstrap writes.
    assert owner_seeds in ((931, 932), (931, 932, 933), (931, 932, 933, 934, 935))
    if namespace_task is not None:
        # Only the host-attested Linux bootstrap uses the database namespace.
        # No URL input, Docker socket, published port or provider access is added.
        suffix = namespace_suffix(container, namespace_task)
        port = 5432
    else:
        observed = subprocess.check_output(
            [
                "docker",
                "inspect",
                "--format",
                "{{json .Config.Labels}}|{{json .State.Running}}|"
                "{{json .NetworkSettings.Ports}}",
                container,
            ],
            encoding="utf-8",
            timeout=15,
        )
        labels_raw, running, ports_raw = observed.strip().split("|")
        labels, ports = json.loads(labels_raw), json.loads(ports_raw)
        suffix = UUID(labels["gmi.task"]).hex[:12]
        assert labels["gmi.slice"] == "phase-6g-r6"
        assert container == "gmi-r6-" + suffix and json.loads(running) is True
        bindings = ports.get("5432/tcp") or []
        assert len(bindings) == 1, "No actual loopback port; use isolated bootstrap."
        (binding,) = bindings
        assert binding["HostIp"] == "127.0.0.1"
        port = int(binding["HostPort"])
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r6-" + suffix,
        host="127.0.0.1",
        port=port,
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5", "sslmode": "disable"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = runtime = None
    extras = []
    config = replace(CONFIG, target_origin=ORIGIN)
    try:
        with admin.connect() as connection:
            pg._assert_task_cluster_ownership(connection, url, suffix)
            pg._assert_initial_database_empty(connection)
            assert pg._read_server_version(connection) == server_version
        roles = pg._new_task_role_state(suffix)
        pg._provision_task_roles(admin, roles)
        pg._configure_schema_owner_database_create(admin, roles)
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=True)
        migration = pg.create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4it0016")
        with admin.begin() as connection:
            for role in (
                "gmi_password_function_owner",
                "gmi_password_receiver_runtime",
                "gmi_password_revalidation_runtime",
            ):
                connection.exec_driver_sql(
                    f"CREATE ROLE {role} NOLOGIN NOSUPERUSER NOCREATEDB "
                    "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                )
            connection.exec_driver_sql(
                "GRANT gmi_password_function_owner TO gmi_schema_owner "
                "WITH INHERIT FALSE, SET TRUE, ADMIN FALSE"
            )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5ir0022")
        runtime = pg._build_role_specific_runtime(url, roles)
        owners = []
        for seed in owner_seeds:
            owner, identity = pg._seed_sign_in_identity(
                admin,
                seed=seed,
                now=datetime.now(UTC) - timedelta(hours=1),
                normalized_email=f"r6-{seed}@example.invalid",
            )
            with admin.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE gmi.external_identities SET issuer=:i,subject=:s "
                        "WHERE external_identity_id=:e"
                    ),
                    dict(i=ISSUER, s=f"auth0|r6-{seed}", e=identity),
                )
            owners.append(owner)
        with runtime.operator_engine.begin() as connection:
            assert connection.scalar(
                text("SELECT gmi.configure_password_security(:i,:t,:c,:o,true)"),
                dict(i=ISSUER, t=config.tenant, c=config.connection_id, o=ORIGIN),
            )
        predecessor = uuid4()
        with Session(runtime.operator_engine) as transaction:
            transition_research_session_policy(
                transaction,
                predecessor,
                config,
                revalidation=PasswordRevalidationAdoption(
                    MANAGEMENT.client_id, MANAGEMENT.connection, tuple(owners), 320, 24
                ),
            )
            transaction.commit()
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5pt0024")
        with Session(runtime.operator_engine) as transaction:
            expand_password_revalidation(
                transaction, request_id=uuid4(), expected_request_id=predecessor
            )
            transaction.commit()
        for purpose, capability in (
            ("receiver", "gmi_password_receiver_runtime"),
            ("checker", "gmi_password_revalidation_runtime"),
        ):
            login = "gmi_r6_" + purpose + "_" + suffix
            password = "synthetic-r6-" + purpose + "-" + suffix
            with admin.begin() as connection:
                connection.exec_driver_sql(
                    f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB "
                    "NOCREATEROLE NOREPLICATION NOBYPASSRLS "
                    f"PASSWORD '{password}'"
                )
                connection.exec_driver_sql(
                    f"GRANT {capability} TO {login} "
                    "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
                )
            extras.append(
                pg.create_postgresql_engine(url.set(username=login, password=password))
            )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5na0027")
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        # The caller owns its own migration engine. Do not keep this private
        # bootstrap pool connected across recovery or database-copy checks.
        migration.dispose()
        migration = None
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("auth", runtime.auth_engine),
            ("pre_auth", runtime.pre_auth_engine),
        ):
            assert admit_application_database(engine, category) == "r5na0027"
        print(
            "R6 task PostgreSQL: r5na0027; restricted application principals admitted.",
            flush=True,
        )
        yield admin, runtime, url, roles, extras[0], extras[1], owners
    finally:
        for engine in extras:
            engine.dispose()
        if runtime is not None:
            runtime.dispose()
        if migration is not None:
            migration.dispose()
        admin.dispose()
