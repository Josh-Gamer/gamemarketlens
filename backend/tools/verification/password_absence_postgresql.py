"""Task-owned PG18.6 typed-absence migration and acceptance; no live input."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import traceback
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import URL, text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.storage.postgresql.password_capacity_transition import (
    expand_password_revalidation,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
    password_catalog_snapshot,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.research_session_transition import (
    PasswordRevalidationAdoption,
    transition_research_session_policy,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_revalidation_cases import CONFIG, ISSUER, MANAGEMENT

BACKEND = Path(__file__).resolve().parents[2]


def verify(container: str, output: Path, discover: bool) -> None:
    raw = subprocess.check_output(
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
    labels_raw, running, ports_raw = raw.strip().split("|")
    labels, ports = json.loads(labels_raw), json.loads(ports_raw)
    suffix = UUID(labels["gmi.task"]).hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r5-password-absence"
    assert container == "gmi-r5-absence-" + suffix and json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert output.is_absolute() and not output.exists()
    output.mkdir(parents=True)
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r5absence-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5", "sslmode": "disable"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = runtime = None
    extras = []
    gates = []

    def passed(name):
        gates.append(name)
        print("PASS: " + name, flush=True)

    try:
        with admin.connect() as connection:
            pg._assert_task_cluster_ownership(connection, url, suffix)
            pg._assert_initial_database_empty(connection)
            assert pg._read_server_version(connection) == 180006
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
        for seed in (930, 931, 932, 933, 934, 935):
            owner, identity = pg._seed_sign_in_identity(
                admin, seed=seed, now=datetime.now(UTC) - timedelta(hours=1)
            )
            with admin.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE gmi.external_identities SET issuer=:i,subject=:s "
                        "WHERE external_identity_id=:e"
                    ),
                    dict(i=ISSUER, s="auth0|independent-" + str(seed), e=identity),
                )
            owners.append((owner, identity, seed))
        with runtime.operator_engine.begin() as connection:
            assert connection.scalar(
                text("SELECT gmi.configure_password_security(:i,:t,:c,:o,true)"),
                dict(
                    i=ISSUER,
                    t=CONFIG.tenant,
                    c=CONFIG.connection_id,
                    o=CONFIG.target_origin,
                ),
            )
        predecessor = uuid4()
        with Session(runtime.operator_engine) as transaction:
            transition_research_session_policy(
                transaction,
                predecessor,
                CONFIG,
                revalidation=PasswordRevalidationAdoption(
                    MANAGEMENT.client_id,
                    MANAGEMENT.connection,
                    tuple(item[0] for item in owners[:2]),
                    320,
                    24,
                ),
            )
            transaction.commit()
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5pt0024")
        with Session(runtime.operator_engine) as transaction:
            expand_password_revalidation(
                transaction,
                request_id=uuid4(),
                expected_request_id=predecessor,
            )
            transaction.commit()
        for purpose, capability in (
            ("receiver", "gmi_password_receiver_runtime"),
            ("checker", "gmi_password_revalidation_runtime"),
        ):
            login = "gmi_ae_" + purpose + "_" + suffix
            password = "synthetic-ae-" + purpose + "-" + suffix
            with admin.begin() as connection:
                connection.exec_driver_sql(
                    f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    f"NOREPLICATION NOBYPASSRLS PASSWORD '{password}'"
                )
                connection.exec_driver_sql(
                    f"GRANT {capability} TO {login} "
                    "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
                )
            extras.append(
                pg.create_postgresql_engine(url.set(username=login, password=password))
            )

        def admission(revision):
            for category, engine in (
                ("authenticated", runtime.authenticated_engine),
                ("auth", runtime.auth_engine),
                ("pre_auth", runtime.pre_auth_engine),
            ):
                assert admit_application_database(engine, category) == revision
            admit_password_receiver(extras[0])
            admit_revalidation_principal(extras[1])

        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5ri0026")
        admission("r5ri0026")
        passed("code_first_r5ri0026_all_five_principals")
        from tools.verification.password_absence_compat import (
            export,
            history,
            seed_numeric,
        )

        seed_numeric(extras[1], owners[1][0], owners[1][2], passed)
        export(admin, owners[1][0], "r5ri0026", output, passed)
        old_history = history(admin)
        with admin.connect() as connection:
            before = password_catalog_snapshot(connection, revision="r5ri0026")
            policy = connection.scalar(
                text("SELECT row_to_json(p) FROM gmi.password_revalidation_policy p")
            )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5na0027")
        from game_market_intel.storage.postgresql.password_recovery_catalog import (
            USABILITY_FUNCTIONS,
            USABILITY_TABLES,
        )
        from game_market_intel.storage.postgresql.password_revalidation_catalog import (
            REVALIDATION_FUNCTIONS,
            REVALIDATION_TABLES,
        )
        from game_market_intel.storage.postgresql.research_cost_catalog import (
            _CATALOG_TEMPLATE,
            CatalogLimits,
        )

        with admin.connect() as connection:
            catalog = connection.execute(
                text(
                    _CATALOG_TEMPLATE.format(
                        **CatalogLimits(40, 400, 600, 100, 120, 70)._asdict()
                    )
                ),
                dict(
                    tables=sorted(
                        USABILITY_TABLES
                        | REVALIDATION_TABLES
                        | {"password_first_bindings", "password_change_signals"}
                    ),
                    functions=sorted(
                        USABILITY_FUNCTIONS
                        | REVALIDATION_FUNCTIONS
                        | {"password_absence_eligible", "adopt_password_absence"}
                    ),
                ),
            ).scalar_one()
            triggers = connection.execute(
                text(
                    "SELECT c.relname,t.tgname,pg_get_triggerdef(t.oid) "
                    "FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname='gmi' AND NOT t.tgisinternal "
                    "ORDER BY c.relname,t.tgname LIMIT 4"
                )
            ).all()
            after = dict(catalog=catalog, triggers=[list(row) for row in triggers])
            assert after["triggers"] == before["triggers"]
            adopted = connection.scalar(
                text("SELECT row_to_json(p) FROM gmi.password_revalidation_policy p")
            )
            assert adopted.pop("absence_request_id") is None
            assert adopted.pop("absence_adopted_at") is None
            assert adopted == policy
        assert history(admin) == old_history
        with admin.connect() as connection:
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM gmi.password_revalidation_observations "
                        "WHERE observation_kind='present' AND reset_value IS NOT NULL"
                    )
                )
                == 1
            )
        passed("old_numeric_observation_cutoff_and_receipts_preserved")
        digest = catalog_fingerprint(after)
        (output / "catalog.json").write_text(
            json.dumps(after, indent=2) + "\n", encoding="utf-8"
        )
        print("ABSENCE CATALOG: " + digest, flush=True)
        print(
            "COUNTS: "
            + str({k: len(v) for k, v in catalog.items() if isinstance(v, list)}),
            flush=True,
        )
        passed("additive_schema_default_closed_prior_policy_preserved")
        if discover:
            from tools.verification.password_absence_cases import verify as cases

            cases(admin, runtime, extras[0], extras[1], owners, passed)
            return
        from game_market_intel.storage.postgresql.password_revalidation_catalog import (
            ABSENCE_CATALOG_SHA256,
        )

        assert digest == ABSENCE_CATALOG_SHA256
        admission("r5na0027")
        passed("r5na0027_all_five_principals")
        from tools.verification.password_absence_cases import verify as cases

        cases(admin, runtime, extras[0], extras[1], owners, passed)
        with admin.connect() as connection:
            new_owner = connection.scalar(
                text("SELECT user_id FROM gmi.external_identities WHERE subject=:s"),
                dict(s="auth0|new-1505"),
            )
        export(admin, new_owner, "r5na0027", output, passed)
        from tools.verification.password_absence_flows import age
        from tools.verification.password_absence_flows import verify as flows
        from tools.verification.password_absence_limits import verify as limits

        flows(admin, runtime, extras[0], extras[1], owners, url, roles, output, passed)
        limits(admin, extras[1], lambda owner: age(admin, owner), passed)
    finally:
        (output / "gates.json").write_text(
            json.dumps(gates, indent=2) + "\n", encoding="utf-8"
        )
        for engine in extras:
            engine.dispose()
        if runtime is not None:
            runtime.dispose()
        if migration is not None:
            migration.dispose()
        admin.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--discover", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        try:
            assert_canonical_offline_child_environment(os.environ, BACKEND)
            with installed_offline_cli_guards():
                attest_offline_cli_guards()
                verify(args.container, args.output, args.discover)
        except Exception as error:
            while error is not None:
                print("FAIL: " + type(error).__name__, flush=True)
                for frame in traceback.extract_tb(error.__traceback__):
                    path = Path(frame.filename)
                    if path.is_relative_to(BACKEND):
                        print(
                            f"{path.relative_to(BACKEND)}:{frame.lineno} {frame.name}",
                            flush=True,
                        )
                error = error.__context__
            raise SystemExit(1) from None
        return
    command = [
        sys.executable,
        "-m",
        "tools.verification.password_absence_postgresql",
        "--child",
        "--container",
        args.container,
        "--output",
        str(args.output),
    ]
    if args.discover:
        command.append("--discover")
    result = subprocess.run(
        command,
        cwd=BACKEND,
        env=build_offline_child_environment(BACKEND),
        timeout=240,
        check=False,
    )
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
