"""R4 capacity acceptance on one empty, labelled task PostgreSQL 18.6 cluster.

Reuses the accepted role/migration/fixture and lock-observation helpers.
All reports, identities, costs and model work here are synthetic.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Barrier, Event
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from sqlalchemy import URL, text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import CostStage
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
    AutomaticReportIntegrityError,
)
from tools.verification import postgresql_foundation as pg

if TYPE_CHECKING:
    from test_research_cost_policy import synthetic_policy
else:
    from tests.unit.test_research_cost_policy import synthetic_policy

NOW = datetime(2026, 9, 10, tzinfo=UTC)


def verify(container: str, output: Path) -> None:
    raw = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}|{{json .State.Running}}|"
            "{{json .NetworkSettings.Ports}}",
            container,
        ],
        text=True,
    )
    label_raw, running_raw, ports_raw = raw.strip().split("|")
    labels, ports = json.loads(label_raw), json.loads(ports_raw)
    suffix = UUID(labels["gmi.task"]).hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r4-report-capacity"
    assert container == "gmi-r4-capacity-" + suffix
    assert json.loads(running_raw) is True
    binding = ports["5432/tcp"]
    assert len(binding) == 1 and binding[0]["HostIp"] == "127.0.0.1"
    assert not output.exists()
    output.mkdir(parents=True)
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r4-" + suffix,
        host="127.0.0.1",
        port=int(binding[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = create_postgresql_engine(url)
    with admin.connect() as connection:
        pg._assert_task_cluster_ownership(connection, url, suffix)
        pg._assert_initial_database_empty(connection)
        version = pg._read_server_version(connection)
        assert version == 180006
    roles = pg._new_task_role_state(suffix)
    pg._provision_task_roles(admin, roles)
    pg._configure_schema_owner_database_create(admin, roles)
    pg._configure_migration_bootstrap_privileges(admin, roles, enabled=True)
    migration = create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    runtime = pg._build_role_specific_runtime(url, roles)
    factory = runtime.factories.authenticated
    service = pg._publication_service(factory)
    evidence: dict[str, Any] = {
        "phase": "Phase 6G - R4 five-report capacity hard guard",
        "server_version_num": version,
        "revision": "r4ad0015",
        "production_operations": 0,
        "real_source_calls": 0,
        "real_model_calls": 0,
        "gates": [],
    }

    def passed(name: str) -> None:
        evidence["gates"].append(name)
        (output / "evidence.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        print(name + ": PASS", flush=True)

    def snapshot(owner: UUID) -> tuple[Any, ...]:
        with admin.connect() as connection:
            return tuple(
                tuple(
                    dict(row)
                    for row in connection.execute(
                        text(
                            "SELECT * FROM gmi."
                            + table
                            + " WHERE owner_user_id=:owner ORDER BY report_id"
                            + (",artifact_kind" if table.endswith("artifacts") else "")
                        ),
                        {"owner": owner},
                    ).mappings()
                )
                for table in ("automatic_reports", "automatic_report_artifacts")
            )

    def denied(owner: UUID, number: int) -> str:
        try:
            service.publish(owner, pg._publication_request(number))
        except AutomaticReportCapacityFullError:
            return "full"
        raise AssertionError("Full history unexpectedly admitted a report")

    try:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4ad0015")
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        owners = [
            pg._seed_sign_in_identity(admin, seed=25000 + n, now=NOW)[0]
            for n in range(4)
        ]
        owner, other, corrupt, uncertain = owners
        old = pg._report_fixture(
            owner, "report-000000000001", pg._PUBLICATION_OPERATION
        )
        retired = pg._report_fixture(
            owner, "report-000000000099", pg._PUBLICATION_OPERATION
        )
        with admin.begin() as connection:
            connection.execute(pg._REPORT_TABLE.insert(), old.row)
            connection.execute(pg._ARTIFACT_TABLE.insert(), list(old.artifacts))
            connection.execute(
                pg._REPORT_TABLE.insert(),
                pg._report_tombstone(retired.row, "retention_evicted"),
            )
        original = pg._report_read(factory, owner, old.row["report_id"])
        service.publish(owner, pg._publication_request(2, parent=old.row["report_id"]))
        for n in (3, 4):
            service.publish(owner, pg._publication_request(n))
        assert len(service.list(owner)) == 4
        assert (
            service.reconcile_publication(owner, pg._publication_request(0x99)).outcome
            == "indeterminate"
        )
        assert pg._report_read(factory, owner, old.row["report_id"]) == original
        passed("historical_policy_and_retention_evicted_with_new_root_child")

        before = snapshot(owner)
        first, second = pg._publication_ordered_pair(
            admin,
            factory,
            owner,
            lambda repository: repository.stage_publication(
                prepare_automatic_report_publication(pg._publication_request(5)), NOW
            ),
            lambda waiting: pg._publication_expect(
                AutomaticReportCapacityFullError,
                lambda: waiting.publish(owner, pg._publication_request(6)),
            ),
        )
        assert getattr(first, "outcome") == "created" and second == 1
        assert len(service.list(owner)) == 5
        after = snapshot(owner)
        for index in (0, 1):
            assert all(item in after[index] for item in before[index])
        assert service.publish(owner, pg._publication_request(5)).outcome == "replayed"
        assert snapshot(owner) == after
        barrier = Barrier(2)

        def simultaneous(number: int) -> str:
            barrier.wait(timeout=10)
            return denied(owner, number)

        with ThreadPoolExecutor(max_workers=2) as executor:
            pending = [executor.submit(simultaneous, n) for n in (6, 7)]
            assert [result.result(timeout=20) for result in pending] == ["full", "full"]
        assert snapshot(owner) == after
        passed(
            "independent_connections_last_slot_and_full_races_no_eviction_exact_replay"
        )

        pg._publication_ordered_pair(
            admin,
            factory,
            owner,
            lambda repository: repository._lock_owner(),
            lambda waiting: waiting.publish(other, pg._publication_request(1)),
            same_owner=False,
        )
        assert len(service.list(other)) == 1 and snapshot(owner) == after
        pg._publication_ordered_pair(
            admin,
            factory,
            owner,
            lambda repository: repository.stage_user_delete("report-000000000002", NOW),
            lambda waiting: waiting.publish(owner, pg._publication_request(6)),
        )
        assert len(service.list(owner)) == 5
        assert service.read(owner, old.row["report_id"]).report.parent_report_id is None
        service.delete(owner, "report-000000000003")
        service.publish(owner, pg._publication_request(7, parent=old.row["report_id"]))
        service.delete(owner, old.row["report_id"])
        assert (
            service.read(owner, "report-000000000007").report.parent_report_id
            == old.row["report_id"]
        )
        pg._publication_expect(
            PersistenceConflictError,
            lambda: service.publish(
                owner, pg._publication_request(8, parent=old.row["report_id"])
            ),
        )
        assert len(service.list(owner)) == 4 and len(service.list(other)) == 1
        passed("owner_isolation_delete_publication_lock_order_no_lineage_cascade")

        with admin.begin() as connection:
            for n in range(6):
                fixture = pg._report_fixture(
                    corrupt, f"report-{n:012x}", pg._PUBLICATION_OPERATION
                )
                connection.execute(pg._REPORT_TABLE.insert(), fixture.row)
                connection.execute(pg._ARTIFACT_TABLE.insert(), list(fixture.artifacts))
        broken = snapshot(corrupt)
        for action in (
            lambda: service.require_capacity(corrupt),
            lambda: service.publish(corrupt, pg._publication_request(0)),
            lambda: service.publish(corrupt, pg._publication_request(10)),
        ):
            pg._publication_expect(AutomaticReportIntegrityError, action)
        assert snapshot(corrupt) == broken
        passed("overfull_integrity_rejection_without_repair")
        assert pg._verify_publication_commit_outcomes(admin, factory, uncertain) == 4
        passed("real_commit_uncertainty_reconciliation_and_clean_close_boundaries")

        policy = synthetic_policy()
        # The existing operator contract initializes global state before its owner.
        with Session(runtime.operator_engine) as session:
            configure_synthetic_cost(
                session, policy, limit=9_000_000, concurrent=2, enabled=True
            )
            session.commit()
        with Session(runtime.operator_engine) as session:
            configure_synthetic_cost(
                session,
                policy,
                limit=9_000_000,
                concurrent=2,
                enabled=True,
                owner=owner,
                owner_limit=9_000_000,
                owner_concurrent=2,
                eligible=True,
            )
            session.commit()
        costs = ResearchCostAdmission(
            lambda principal: PostgresqlAuthenticatedPersistenceUnitOfWork(
                factory, owner_user_id=principal
            )
        )
        both_admitted, both_generated = Barrier(3), Barrier(3)
        release, winner_committed = Event(), Event()
        before = snapshot(owner)
        calls: list[int] = []

        def paid(number: int) -> str:
            service.require_capacity(owner)
            both_admitted.wait(timeout=15)
            operation = costs.reserve(owner, policy.model)
            for stage in cast(tuple[CostStage, ...], ("extraction", "synthesis")):
                costs.dispatch(operation, stage)
                calls.append(number)  # Synthetic model response, no SDK or network.
                costs.settle(operation, stage, 440)
            both_generated.wait(timeout=15)
            assert release.wait(timeout=15)
            try:
                if number == 10:
                    result = service.publish(owner, pg._publication_request(number))
                    assert result.outcome == "created"
                    winner_committed.set()
                    return "saved"
                assert winner_committed.wait(timeout=15)
                return denied(owner, number)
            finally:
                costs.close(operation)

        with ThreadPoolExecutor(max_workers=2) as executor:
            pending = [executor.submit(paid, n) for n in (10, 11)]
            both_admitted.wait(timeout=15)
            both_generated.wait(timeout=15)
            try:
                with admin.connect() as connection:
                    assert (
                        connection.scalar(
                            text(
                                "SELECT count(*) FROM pg_stat_activity "
                                "WHERE datname=current_database() "
                                "AND state LIKE 'idle in transaction%'"
                            )
                        )
                        == 0
                    )
            finally:
                release.set()
            assert [result.result(timeout=25) for result in pending] == [
                "saved",
                "full",
            ]
        after = snapshot(owner)
        assert len(service.list(owner)) == 5 and sorted(calls) == [10, 10, 11, 11]
        for index in (0, 1):
            assert all(item in after[index] for item in before[index])
        with admin.connect() as connection:
            totals = connection.execute(
                text(
                    "SELECT spent_units,held_units,active_count "
                    "FROM gmi.research_cost_control"
                )
            ).one()
            operations = connection.execute(
                text(
                    "SELECT extraction_state,synthesis_state,closed,slot_released "
                    "FROM gmi.research_cost_operations WHERE owner_user_id=:owner"
                ),
                {"owner": owner},
            ).all()
        assert tuple(totals) == (1760, 0, 0)
        assert len(operations) == 2
        assert all(
            tuple(row) == ("settled", "settled", True, True) for row in operations
        )
        evidence["synthetic_cost"] = {"spent": 1760, "held": 0, "active": 0}
        passed(
            "two_early_admissions_paid_late_conflict_settles_no_long_report_transaction"
        )
    except Exception as error:
        evidence["failure_type"] = type(error).__name__
        (output / "failure.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        raise
    finally:
        migration.dispose()
        runtime.dispose()
        admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verify(args.container, args.output)
