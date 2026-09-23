"""Task-owned PostgreSQL 18 GPT-6 cost policy transition acceptance."""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError

from alembic import command
from tools.verification import postgresql_foundation as pg


def verify(container: str) -> None:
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
    assert labels["gmi.slice"] == "phase-6g-r1-r4-gpt6-luna"
    assert container == "gmi-r1r4-luna-" + suffix and json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r1r4-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = None
    runtime = None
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
        from game_market_intel.api.bff_application_database import (
            admit_application_database,
        )
        from game_market_intel.research_reports.cost_policy import (
            HISTORIC_MODEL,
            LUNA_MODEL,
        )
        from game_market_intel.storage.postgresql.password_recovery_catalog import (
            require_policy_configuration,
        )
        from tests.unit.test_web_bundle import write_bundle
        from tools.verification.research_cost_runtime import verify_startup

        legacy = pg._build_role_specific_runtime(url, roles)
        try:
            for category, engine in (
                ("authenticated", legacy.authenticated_engine),
                ("pre_auth", legacy.pre_auth_engine),
                ("auth", legacy.auth_engine),
            ):
                assert admit_application_database(engine, category) == "r4it0016"
                assert require_policy_configuration(engine, None) is False
            with TemporaryDirectory(prefix="gmi-r1r4-startup-") as temporary:
                bundle = Path(temporary) / "bundle"
                bundle.mkdir()
                write_bundle(bundle)
                verify_startup(url, roles, bundle, HISTORIC_MODEL)
                verify_startup(url, roles, bundle, LUNA_MODEL)
        finally:
            legacy.dispose()
        print("PASS: r4it0016 closed old/new model startup", flush=True)
        with admin.begin() as connection:
            for role in (
                "gmi_password_function_owner",
                "gmi_password_receiver_runtime",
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
            command.upgrade(pg._alembic_config(connection), "r5ps0017")
        print("PASS: r5ps0017 predecessor", flush=True)
        with migration.connect() as connection:
            command.upgrade(pg._alembic_config(connection), "r1lm0018")
        print("PASS: r1lm0018 additive migration", flush=True)
        receiver_name = "gmi_r1_receiver_" + suffix
        receiver_password = "synthetic-r1-receiver-" + suffix
        with admin.begin() as connection:
            connection.exec_driver_sql(
                f"CREATE ROLE {receiver_name} LOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOREPLICATION NOBYPASSRLS "
                f"PASSWORD '{receiver_password}'"
            )
            connection.exec_driver_sql(
                f"GRANT gmi_password_receiver_runtime TO {receiver_name} "
                "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
            )
        receiver = pg.create_postgresql_engine(
            url.set(username=receiver_name, password=receiver_password)
        )
        try:
            from game_market_intel.storage.postgresql.password_recovery_catalog import (
                admit_password_receiver,
            )

            admit_password_receiver(receiver)
        finally:
            receiver.dispose()
        print("PASS: r1lm0018 four-function receiver admission", flush=True)
        from game_market_intel.storage.postgresql.password_recovery_catalog import (
            password_catalog_snapshot,
        )
        from game_market_intel.storage.postgresql.research_cost_catalog import (
            catalog_fingerprint,
        )

        with admin.connect() as connection:
            assert (
                connection.execute(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                ).scalar_one()
                == "r1lm0018"
            )
            assert (
                connection.execute(
                    text("SELECT count(*) FROM gmi.research_cost_policy_transitions")
                ).scalar_one()
                == 0
            )
            snapshot = password_catalog_snapshot(connection)
        print("CATALOG: " + catalog_fingerprint(snapshot), flush=True)
        print(
            "COUNTS: "
            + json.dumps(
                {
                    name: len(value) if isinstance(value, list) else value
                    for name, value in snapshot["catalog"].items()
                }
            ),
            flush=True,
        )
        from game_market_intel.api.bff_application_database import (
            admit_application_database,
        )
        from game_market_intel.research_reports.controlled_research import (
            current_cost_policy,
            r3_cost_policy,
        )
        from game_market_intel.research_reports.cost_policy import (
            ResearchCostUnavailable,
        )
        from game_market_intel.storage.postgresql.password_recovery_catalog import (
            require_policy_configuration,
        )
        from game_market_intel.storage.postgresql.research_cost_transition import (
            apply_transition,
            inspect_transition,
        )

        runtime = pg._build_role_specific_runtime(url, roles)
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("pre_auth", runtime.pre_auth_engine),
            ("auth", runtime.auth_engine),
        ):
            assert admit_application_database(engine, category) == "r1lm0018"
            assert require_policy_configuration(engine, None) is False
        from game_market_intel.account_disablement import (
            DisablementRequest,
            DisablementTarget,
        )
        from game_market_intel.storage.postgresql.account_disablement import (
            admit_operator,
        )

        operator_url = runtime.operator_engine.url
        assert operator_url.username and operator_url.password and operator_url.database
        now = datetime.now(UTC)
        request = DisablementRequest(
            operation_id=uuid4(),
            owner=uuid4(),
            target=DisablementTarget(
                host="task.synthetic",
                port=operator_url.port or 5432,
                database=operator_url.database,
                operator=operator_url.username,
                ca_file=Path.cwd() / ".synthetic-ca",
            ),
            action="disable_preserve_data",
            reason="author_verified_request",
            authorization_basis="Synthetic catalog admission only.",
            valid_from=now - timedelta(minutes=1),
            valid_until=now + timedelta(minutes=1),
        )
        with psycopg.connect(
            host="127.0.0.1",
            port=operator_url.port,
            dbname=operator_url.database,
            user=operator_url.username,
            password=operator_url.password,
            connect_timeout=5,
            row_factory=dict_row,
        ) as operator_connection:
            admit_operator(operator_connection, request)
        print("PASS: exact three-role and operator admission; R5 inactive", flush=True)

        old = r3_cost_policy()
        new = current_cost_policy()
        old_json = old.model_dump_json()
        new_json = new.model_dump_json()
        old_risk = old.reserve("extraction") + old.reserve("synthesis")
        new_risk = new.reserve("extraction") + new.reserve("synthesis")
        assert (old_risk, new_risk) == (1_068_432_000, 532_680_000)
        with runtime.operator_engine.begin() as connection:
            connection.execute(
                text(
                    "SELECT gmi.configure_research_cost(CAST(:p AS jsonb),"
                    ":lim,1,false,NULL,NULL,NULL,NULL)"
                ),
                {"p": old_json, "lim": old_risk + 1000},
            )
        with runtime.operator_engine.connect() as connection:
            assert connection.execute(
                text("SELECT policy FROM gmi.research_cost_control")
            ).scalar_one() == old.model_dump(mode="json")
        request_id = uuid4()
        with runtime.operator_engine.connect() as connection:
            assert (
                inspect_transition(connection, request_id)["outcome"] == "not_committed"
            )
        print(
            "PASS: migration does not switch existing policy or enable research",
            flush=True,
        )

        def rejected(action: object) -> None:
            try:
                action()
            except (DBAPIError, ValueError, ResearchCostUnavailable):
                return
            raise AssertionError("Transition was expected to fail closed.")

        with runtime.authenticated_engine.connect() as connection:
            rejected(lambda: apply_transition(connection, uuid4()))
        with runtime.operator_engine.begin() as connection:
            rejected(
                lambda: connection.execute(
                    text(
                        "SELECT gmi.transition_research_cost_policy("
                        ":id,CAST(:old AS jsonb),CAST(:new AS jsonb))"
                    ),
                    {
                        "id": uuid4(),
                        "old": old_json.replace("gpt-5.6-luna", "synthetic-model"),
                        "new": new_json,
                    },
                )
            )
        print("PASS: wrong principal and expected-old mismatch denied", flush=True)

        owner, _ = pg._seed_sign_in_identity(admin, seed=19321, now=datetime.now(UTC))
        with runtime.operator_engine.begin() as connection:
            connection.execute(
                text(
                    "SELECT gmi.configure_research_cost(CAST(:p AS jsonb),"
                    ":lim,1,false,:owner,:lim,1,false)"
                ),
                {"p": old_json, "lim": old_risk + 1000, "owner": owner},
            )
        historic_id = uuid4()
        with admin.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO gmi.research_cost_operations("
                    "operation_id,owner_user_id,policy,closed,slot_released,"
                    "extraction_state,synthesis_state,extraction_reserved,"
                    "synthesis_reserved,extraction_spent) VALUES("
                    ":id,:owner,CAST(:policy AS jsonb),true,true,"
                    "'settled','released',:first,:second,1000)"
                ),
                {
                    "id": historic_id,
                    "owner": owner,
                    "policy": old_json,
                    "first": old.reserve("extraction"),
                    "second": old.reserve("synthesis"),
                },
            )
            connection.execute(
                text("UPDATE gmi.research_cost_control SET spent_units=1000")
            )
            connection.execute(
                text("UPDATE gmi.research_cost_owners SET spent_units=1000")
            )
        held_id = uuid4()
        with admin.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO gmi.research_cost_operations("
                    "operation_id,owner_user_id,policy,extraction_reserved,"
                    "synthesis_reserved) VALUES(:id,:owner,CAST(:policy AS jsonb),"
                    ":first,:second)"
                ),
                {
                    "id": held_id,
                    "owner": owner,
                    "policy": old_json,
                    "first": old.reserve("extraction"),
                    "second": old.reserve("synthesis"),
                },
            )
            connection.execute(
                text(
                    "UPDATE gmi.research_cost_control SET held_units=:risk,"
                    "active_count=1"
                ),
                {"risk": old_risk},
            )
            connection.execute(
                text(
                    "UPDATE gmi.research_cost_owners SET held_units=:risk,"
                    "active_count=1"
                ),
                {"risk": old_risk},
            )
        with runtime.operator_engine.begin() as connection:
            rejected(lambda: apply_transition(connection, request_id))
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.research_cost_operations SET "
                    "extraction_state='dispatched',synthesis_state='released',"
                    "closed=true WHERE operation_id=:id"
                ),
                {"id": held_id},
            )
            connection.execute(
                text("UPDATE gmi.research_cost_control SET held_units=:held"),
                {"held": old.reserve("extraction")},
            )
            connection.execute(
                text("UPDATE gmi.research_cost_owners SET held_units=:held"),
                {"held": old.reserve("extraction")},
            )
        with runtime.operator_engine.begin() as connection:
            rejected(lambda: apply_transition(connection, request_id))
        with admin.begin() as connection:
            connection.execute(
                text("DELETE FROM gmi.research_cost_operations WHERE operation_id=:id"),
                {"id": held_id},
            )
            connection.execute(
                text("UPDATE gmi.research_cost_control SET held_units=0,active_count=0")
            )
            connection.execute(
                text("UPDATE gmi.research_cost_owners SET held_units=0,active_count=0")
            )
        print("PASS: held, active, and unknown work block transition", flush=True)

        with runtime.operator_engine.connect() as connection:
            provisional = apply_transition(connection, request_id)
            assert provisional["spent_units"] == 1000
            connection.rollback()
        with runtime.operator_engine.connect() as connection:
            assert (
                inspect_transition(connection, request_id)["outcome"] == "not_committed"
            )
        with runtime.operator_engine.begin() as connection:
            receipt = apply_transition(connection, request_id)
        with runtime.operator_engine.connect() as connection:
            assert inspect_transition(connection, request_id) == receipt
        with runtime.operator_engine.begin() as connection:
            assert apply_transition(connection, request_id) == receipt
            rejected(lambda: apply_transition(connection, uuid4()))
            rejected(
                lambda: connection.execute(
                    text(
                        "SELECT gmi.inspect_research_cost_transition("
                        ":id,CAST(:old AS jsonb),CAST(:new AS jsonb))"
                    ),
                    {"id": request_id, "old": old_json, "new": old_json},
                )
            )
        with runtime.operator_engine.connect() as connection:
            state = connection.execute(
                text(
                    "SELECT policy,enabled,limit_units,spent_units,held_units,"
                    "active_count,max_active FROM gmi.research_cost_control"
                )
            ).one()
            assert tuple(state) == (
                new.model_dump(mode="json"),
                False,
                old_risk + 1000,
                1000,
                0,
                0,
                1,
            )
            operation = connection.execute(
                text(
                    "SELECT policy,extraction_spent,closed,slot_released "
                    "FROM gmi.research_cost_operations WHERE operation_id=:id"
                ),
                {"id": historic_id},
            ).one()
            assert tuple(operation) == (old.model_dump(mode="json"), 1000, True, True)
            assert connection.execute(
                text(
                    "SELECT spent_units,held_units,active_count,eligible "
                    "FROM gmi.research_cost_owners WHERE owner_user_id=:owner"
                ),
                {"owner": owner},
            ).one() == (1000, 0, 0, False)
        with admin.connect() as connection:
            assert (
                connection.execute(
                    text("SELECT count(*) FROM gmi.password_change_receipts")
                ).scalar_one()
                == 0
            )
        with runtime.operator_engine.begin() as connection:
            rejected(
                lambda: connection.execute(
                    text(
                        "SELECT gmi.configure_research_cost(CAST(:p AS jsonb),"
                        ":lim,1,true,NULL,NULL,NULL,NULL)"
                    ),
                    {"p": old_json, "lim": old_risk + 1000},
                )
            )
        print(
            "PASS: rollback, committed receipt, idempotency, CAS, "
            "and ledger preservation",
            flush=True,
        )
    finally:
        if runtime is not None:
            runtime.dispose()
        if migration is not None:
            migration.dispose()
        admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    args = parser.parse_args()
    verify(args.container)
