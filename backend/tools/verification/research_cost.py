"""Exclusive G18M task-PG acceptance. No .env, Neon, or provider access.

This verifier consumes only a newly created, labelled task container and its
synthetic role state. It never provisions real accounts or resets cost rows.
A failed or nonempty prior run is retained and must be reconciled explicitly.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import URL, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.api.bff_application_database import (
    BffDatabaseAdmissionError,
    admit_application_database,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg


def _admission(
    engine: Engine, session_type: type[Session] = Session
) -> ResearchCostAdmission:
    factory = AuthenticatedPostgresqlSessionFactory(
        sessionmaker(bind=engine, class_=session_type, expire_on_commit=False)
    )
    return ResearchCostAdmission(
        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=owner
        )
    )


def _denied(
    action: Callable[[], object], expected: tuple[type[Exception], ...]
) -> None:
    try:
        action()
    except expected:
        return
    raise AssertionError("Required rejection did not occur.")


def _race_worker(url: URL, owner: UUID, start: Any, results: Any) -> None:
    engine = pg.create_postgresql_engine(url)
    try:
        assert start.wait(15)
        try:
            operation = _admission(engine).reserve(owner, "synthetic-model")
        except ResearchCostUnavailable:
            results.put(("denied", None, None))
        else:
            results.put(("reserved", operation.operation_id, owner))
    finally:
        engine.dispose()


def _crash_worker(url: URL, owner: UUID, ready: Any, release: Any) -> None:
    engine = pg.create_postgresql_engine(url)
    try:
        admission = _admission(engine)
        operation = admission.reserve(owner, "synthetic-model")
        admission.dispatch(operation, "extraction")
        ready.put(operation.operation_id)
        assert release.wait(30)
        # The already authorized synthetic attempt may finish after author kill.
        admission.settle(operation, "extraction", 440)
        admission.close(operation)
    finally:
        engine.dispose()


def _race(
    url: URL, owners: tuple[UUID, UUID]
) -> list[tuple[str, UUID | None, UUID | None]]:
    context = multiprocessing.get_context("spawn")
    start, results = context.Event(), context.Queue()
    processes = [
        context.Process(target=_race_worker, args=(url, owner, start, results))
        for owner in owners
    ]
    try:
        for process in processes:
            process.start()
        start.set()
        found = [results.get(timeout=20) for _ in processes]
        for process in processes:
            process.join(10)
            assert process.exitcode == 0
        assert sorted(item[0] for item in found) == ["denied", "reserved"]
        return found
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(5)
        results.close()
        results.join_thread()


def verify(
    url: URL, roles: pg._TaskRoleState, output: Path, bundle: Path
) -> dict[str, Any]:
    from tools.verification.research_cost_runtime import (
        verify_report_io,
        verify_startup,
    )
    from tools.verification.research_cost_sdk import verify_sdk_io

    # Reuse the existing foundation's exclusive-cluster and role authorities.
    assert url.host == "127.0.0.1" and url.database == "gmi_g16w_" + roles.suffix
    assert url.username == "gmi_g16w_admin_" + roles.suffix
    admin = pg.create_postgresql_engine(url)
    runtime = pg._build_role_specific_runtime(url, roles)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    evidence: dict[str, Any] = {
        "gates": [],
        "real_provider_calls": 0,
        "real_neon_writes": 0,
    }

    def passed(name: str) -> None:
        evidence["gates"].append(name)
        print(name + ": passed", flush=True)
        output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    def all_admit() -> None:
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("pre_auth", runtime.pre_auth_engine),
            ("auth", runtime.auth_engine),
        ):
            admit_application_database(engine, category)

    def mutate(sql: str) -> None:
        with admin.begin() as c:
            c.execute(text(sql))

    def state() -> tuple[int, int, int]:
        with runtime.operator_engine.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )

    try:
        with admin.connect() as c:
            version = pg._read_server_version(c)
            # Established synthetic cluster: only the eight capability roles,
            # this task's five logins/admin and its one database may be present.
            assert c.execute(text("SELECT current_user,current_database()")).one() == (
                url.username,
                url.database,
            )
            observed_roles = set(
                c.execute(
                    text("SELECT rolname FROM pg_roles WHERE rolname !~ '^pg_'")
                ).scalars()
            )
            expected_roles = (
                {item.name for item in pg.CAPABILITY_ROLE_SPECIFICATIONS}
                | {item.name for item in roles.principals}
                | {url.username}
            )
            assert observed_roles == expected_roles
            assert set(
                c.execute(
                    text("SELECT datname FROM pg_database WHERE NOT datistemplate")
                ).scalars()
            ) == {url.database, "postgres"}
            assert pg.is_supported_server_version(version)
            revision = (
                c.execute(text("SELECT version_num FROM public.gmi_alembic_version"))
                .scalars()
                .all()
            )
            assert revision in (["g17aj0013"], ["g18m0014"])
            if revision == ["g18m0014"]:
                assert (
                    c.execute(
                        text("SELECT count(*) FROM gmi.research_cost_operations")
                    ).scalar_one()
                    == 0
                )
            else:
                assert (
                    c.execute(
                        text("SELECT to_regclass('gmi.research_cost_operations')")
                    ).scalar_one()
                    is None
                )
        evidence["server_version_num"] = version
        pg._assert_role_attributes_and_memberships(admin, roles)
        # Only empty synthetic state may exercise the lossless downgrade.
        with migration.connect() as c:
            pg._run_alembic(c, "downgrade", "g17aj0013")
        all_admit()
        verify_startup(url, roles, bundle)
        _denied(
            lambda: _admission(runtime.authenticated_engine).reserve(
                uuid4(), "synthetic-model"
            ),
            (ResearchCostUnavailable,),
        )
        passed("old_catalog_three_restricted_logins_and_cost_closed")
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "g18m0014")
        all_admit()
        verify_startup(url, roles, bundle)
        passed("new_catalog_exact_revision_three_restricted_logins")
        changes = (
            (
                "UPDATE public.gmi_alembic_version SET version_num='unknown'",
                "UPDATE public.gmi_alembic_version SET version_num='g18m0014'",
            ),
            (
                "ALTER TABLE gmi.research_cost_owners RENAME TO cost_half_migration",
                "ALTER TABLE gmi.cost_half_migration RENAME TO research_cost_owners",
            ),
            (
                "ALTER TABLE gmi.research_cost_owners NO FORCE ROW LEVEL SECURITY",
                "ALTER TABLE gmi.research_cost_owners FORCE ROW LEVEL SECURITY",
            ),
            (
                "GRANT UPDATE ON gmi.research_cost_owners TO gmi_authenticated_runtime",
                "REVOKE UPDATE ON gmi.research_cost_owners "
                "FROM gmi_authenticated_runtime",
            ),
            (
                "ALTER FUNCTION gmi.research_cost_command"
                "(uuid,uuid,text,text,jsonb,bigint) SET search_path=public",
                "ALTER FUNCTION gmi.research_cost_command"
                "(uuid,uuid,text,text,jsonb,bigint) "
                "SET search_path=pg_catalog,gmi,pg_temp",
            ),
            (
                "CREATE TABLE gmi.cost_unknown_object(id integer)",
                "DROP TABLE gmi.cost_unknown_object",
            ),
            (
                "ALTER TABLE gmi.research_cost_owners "
                "ADD COLUMN unknown_column integer",
                "ALTER TABLE gmi.research_cost_owners DROP COLUMN unknown_column",
            ),
        )
        for before, after in changes:
            mutate(before)
            try:
                _denied(all_admit, (BffDatabaseAdmissionError,))
            finally:
                mutate(after)
            all_admit()
        passed(
            "unknown_revision_partial_catalog_rls_grants_search_path_objects_rejected"
        )
        from tests.unit.test_research_cost_policy import synthetic_policy

        policy = synthetic_policy()
        risk = policy.reserve("extraction") + policy.reserve("synthesis")
        owner_a, _ = pg._seed_sign_in_identity(admin, seed=18001, now=datetime.now(UTC))
        owner_b, _ = pg._seed_sign_in_identity(admin, seed=18002, now=datetime.now(UTC))

        def configure(
            *,
            owner: UUID | None = None,
            enabled: bool = True,
            limit: int = 9_000_000,
            owner_limit: int = 9_000_000,
            eligible: bool = True,
            concurrent: int = 16,
            owner_concurrent: int = 4,
        ) -> None:
            with Session(runtime.operator_engine) as session:
                configure_synthetic_cost(
                    session,
                    policy,
                    limit=limit,
                    concurrent=concurrent,
                    enabled=enabled,
                    owner=owner,
                    owner_limit=owner_limit,
                    owner_concurrent=owner_concurrent,
                    eligible=eligible,
                )
                session.commit()

        admission = _admission(runtime.authenticated_engine)
        _denied(
            lambda: admission.reserve(owner_a, policy.model), (ResearchCostUnavailable,)
        )
        configure(limit=risk)
        _denied(
            lambda: admission.reserve(owner_a, policy.model), (ResearchCostUnavailable,)
        )
        for owner in (owner_a, owner_b):
            configure(owner=owner, owner_limit=risk)
        _denied(
            lambda: admission.reserve(uuid4(), policy.model), (ResearchCostUnavailable,)
        )
        _denied(
            lambda: admission.reserve(owner_a, "unsupported-model"),
            (ResearchCostUnavailable,),
        )
        passed("empty_policy_no_allowlist_ineligible_and_wrong_model_rejected")
        runtime_url = pg._role_specific_url(url, pg._principal(roles, "authenticated"))
        for owners in ((owner_a, owner_b), (owner_a, owner_a)):
            found = _race(runtime_url, owners)
            assert state() == (0, risk, 1)
            winner = next(item for item in found if item[0] == "reserved")
            assert winner[1] is not None and winner[2] is not None
            operation = ResearchCostOperation(winner[1], winner[2], policy)
            admission.close(operation)
            _denied(
                lambda: admission.dispatch(operation, "extraction"),
                (ResearchCostUncertain,),
            )
            assert state() == (0, 0, 0)
            configure(limit=9_000_000)
        passed("two_process_global_and_owner_last_budget_races_and_release_fence")
        for owner in (owner_a, owner_b):
            configure(owner=owner)
        for owners, global_slots, owner_slots in (
            ((owner_a, owner_b), 1, 4),
            ((owner_a, owner_a), 16, 1),
        ):
            configure(concurrent=global_slots)
            configure(owner=owner_a, owner_concurrent=owner_slots)
            found = _race(runtime_url, owners)
            assert state() == (0, risk, 1)
            winner = next(item for item in found if item[0] == "reserved")
            assert winner[1] is not None and winner[2] is not None
            admission.close(ResearchCostOperation(winner[1], winner[2], policy))
            assert state() == (0, 0, 0)
        configure()
        configure(owner=owner_a)
        passed("two_process_global_and_owner_execution_slots_with_ample_funds")
        for sql in (
            "SELECT * FROM gmi.research_cost_owners",
            "UPDATE gmi.research_cost_control SET limit_units=9000000000000000",
            "DELETE FROM gmi.research_cost_operations",
            "SELECT gmi.configure_research_cost(NULL,1,1,true,NULL,1,1,true)",
        ):
            with runtime.authenticated_engine.connect() as c:
                _denied(lambda: c.execute(text(sql)), (SQLAlchemyError,))
        passed("restricted_runtime_cannot_read_other_owner_or_modify_allowance")
        operation = admission.reserve(owner_a, policy.model)
        admission.dispatch(operation, "extraction")
        _denied(
            lambda: admission.dispatch(operation, "extraction"),
            (ResearchCostUncertain,),
        )
        _denied(
            lambda: admission.dispatch(operation, "synthesis"), (ResearchCostUncertain,)
        )
        configure(enabled=False)
        _denied(
            lambda: admission.reserve(owner_b, policy.model), (ResearchCostUnavailable,)
        )
        admission.settle(operation, "extraction", 440)
        _denied(
            lambda: admission.dispatch(operation, "synthesis"), (ResearchCostUncertain,)
        )
        admission.close(operation)
        assert state() == (440, 0, 0)
        configure()
        passed("single_use_stage_order_kill_and_inflight_settlement")

        class CommitUnknown(Session):
            def commit(self) -> None:
                super().commit()
                raise SQLAlchemyError("Synthetic commit acknowledgement lost.")

        uncertain = _admission(runtime.authenticated_engine, CommitUnknown)
        before = state()
        _denied(
            lambda: uncertain.reserve(owner_a, policy.model), (ResearchCostUnavailable,)
        )
        assert state() == (before[0], before[1] + risk, before[2] + 1)
        operation = admission.reserve(owner_a, policy.model)
        _denied(
            lambda: uncertain.dispatch(operation, "extraction"),
            (ResearchCostUncertain,),
        )
        _denied(
            lambda: admission.dispatch(operation, "extraction"),
            (ResearchCostUncertain,),
        )
        before = state()
        _denied(
            lambda: uncertain.settle(operation, "extraction", 440),
            (ResearchCostUncertain,),
        )
        admission.settle(operation, "extraction", 440)
        assert state()[0] == before[0] + 440
        _denied(
            lambda: admission.settle(operation, "extraction", 0),
            (ResearchCostUncertain,),
        )
        admission.close(operation)
        passed("reserve_dispatch_settle_real_commit_acknowledgement_loss_no_replay")
        # A genuinely terminated process leaves a dispatched/unknown operation.
        context = multiprocessing.get_context("spawn")
        ready, release = context.Queue(), context.Event()
        process = context.Process(
            target=_crash_worker, args=(runtime_url, owner_b, ready, release)
        )
        process.start()
        try:
            operation_id = ready.get(timeout=20)
            before = state()
            process.terminate()
            process.join(10)
            assert not process.is_alive()
            runtime.authenticated_engine.dispose()
            restarted = _admission(runtime.authenticated_engine)
            assert state() == before
            crashed = ResearchCostOperation(operation_id, owner_b, policy)
            restarted.close(crashed)
            assert state() == (
                before[0],
                before[1] - policy.reserve("synthesis"),
                before[2],
            )
            _denied(
                lambda: restarted.dispatch(crashed, "extraction"),
                (ResearchCostUncertain,),
            )
        finally:
            if process.is_alive():
                process.terminate()
                process.join(5)
            ready.close()
            ready.join_thread()
        passed("process_kill_restart_preserves_unknown_money_and_slot")
        before = state()
        _denied(lambda: _downgrade(migration), (pg.FoundationVerificationError,))
        assert state() == before
        all_admit()
        passed("nonempty_ledger_downgrade_rejected_compatible_application_retained")
        before = state()
        evidence["fake_model_attempts"] = verify_report_io(
            url, roles, owner_a, admission
        )
        assert state() == (before[0] + 4400, before[1], before[2])
        passed("five_direct_families_real_cost_uow_publication_delete_no_refund")
        evidence["sdk_mock_http_attempts"] = verify_sdk_io(admission, owner_a)
        assert evidence["sdk_mock_http_attempts"] == 3
        passed("installed_sdk_one_http_attempt_success_timeout_503_no_retry")
        configure(enabled=False)
        verify_startup(url, roles, bundle)
        evidence["final_synthetic_totals"] = state()
        evidence["research_enabled"] = False
        passed("author_close_preserves_all_prior_spend_and_unknown_occupancy")
        return evidence
    finally:
        migration.dispose()
        runtime.dispose()
        admin.dispose()


def _downgrade(migration: Engine) -> None:
    with migration.connect() as connection:
        pg._run_alembic(connection, "downgrade", "g17aj0013")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--role-state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    assert not args.output.exists()
    role_value = json.loads(args.role_state.read_text(encoding="utf-8"))
    roles = pg._TaskRoleState(
        role_value["suffix"],
        tuple(pg._TaskLoginPrincipal(**item) for item in role_value["principals"]),
    )
    assert args.container == "gmi-g18m-cost-" + roles.suffix
    # Deliberately request only ownership label, running state and port mapping.
    observed = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}|{{json .State.Running}}|"
            "{{json .NetworkSettings.Ports}}",
            args.container,
        ],
        encoding="utf-8",
    )
    label_raw, running_raw, ports_raw = observed.strip().split("|")
    labels, ports = json.loads(label_raw), json.loads(ports_raw)
    assert json.loads(running_raw) is True
    assert str(labels["gmi.task"]).replace("-", "").startswith(roles.suffix)
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + roles.suffix,
        password="synthetic-g18m-task-only-" + roles.suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + roles.suffix,
        query={"connect_timeout": "5"},
    )
    verify(url, roles, args.output, args.bundle)


if __name__ == "__main__":
    main()
