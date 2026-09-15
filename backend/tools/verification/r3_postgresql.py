"""R3 focused acceptance on one new labelled PostgreSQL container only."""

from __future__ import annotations

import argparse
import json
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import URL, text
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.research_reports.controlled_research import (
    R3_POLICY_VERSION,
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
    r3_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from tools.verification import postgresql_foundation as pg
from tools.verification.r3_operator import R3Operator, R3OperatorUnavailable
from tools.verification.research_cost import _admission, _denied


def verify(container: str, output: Path) -> None:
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
    )
    label_raw, running_raw, ports_raw = observed.strip().split("|")
    labels, ports = json.loads(label_raw), json.loads(ports_raw)
    task = UUID(labels["gmi.task"])
    suffix = task.hex[:12]
    assert labels["gmi.slice"] == "r3" and container == "gmi-r3-" + suffix
    assert json.loads(running_raw) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert not output.exists()
    output.mkdir()
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r3-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    with admin.connect() as connection:
        pg._assert_task_cluster_ownership(connection, url, suffix)
        pg._assert_initial_database_empty(connection)
        version = pg._read_server_version(connection)
    roles = pg._new_task_role_state(suffix)
    (output / "synthetic-roles.json").write_text(
        json.dumps(asdict(roles)), encoding="utf-8"
    )
    pg._provision_task_roles(admin, roles)
    pg._assert_role_attributes_and_memberships(admin, roles)
    pg._configure_schema_owner_database_create(admin, roles)
    pg._configure_migration_bootstrap_privileges(admin, roles, enabled=True)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    runtime = pg._build_role_specific_runtime(url, roles)
    receipts: list[dict[str, Any]] = []
    evidence: dict[str, Any] = {
        "server_version_num": version,
        "real_neon_writes": 0,
        "real_provider_calls": 0,
        "gates": [],
    }

    def record(row: dict[str, Any]) -> None:
        receipts.append(row)
        with (output / "operator.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, sort_keys=True) + "\n")

    def passed(name: str) -> None:
        evidence["gates"].append(name)
        (output / "evidence.json").write_text(
            json.dumps(evidence, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
        print(name + ": passed", flush=True)

    try:
        # Fresh synthetic foundation only; never a production R2 rerun.
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "g18m0014")
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("pre_auth", runtime.pre_auth_engine),
            ("auth", runtime.auth_engine),
        ):
            admit_application_database(engine, category)
        passed("g18m0014_existing_catalog_three_restricted_runtime_admissions")
        owner, _ = pg._seed_sign_in_identity(admin, seed=18301, now=datetime.now(UTC))
        operator = R3Operator(runtime.factories.operator, owner, record)
        assert operator.snapshot()["counts"] == [0, 0, 0]
        operator.apply("global_init")
        operator.apply("owner_init")
        base = _admission(runtime.authenticated_engine)
        _denied(lambda: base.reserve(owner, "gpt-5.6-luna"), (ResearchCostUnavailable,))
        operator.apply("owner_enable")
        _denied(lambda: base.reserve(owner, "gpt-5.6-luna"), (ResearchCostUnavailable,))
        operator.apply("global_enable")
        _denied(lambda: operator.apply("global_enable"), (R3OperatorUnavailable,))
        passed("exact_author_budget_concurrency_six_step_helper_no_reenable")

        now = [datetime.now(UTC)]
        config = ControlledResearchConfiguration(
            mode="igdb_only",
            owner=owner,
            starts_at=now[0],
            ends_at=now[0] + timedelta(minutes=60),
            policy_version=R3_POLICY_VERSION,
            query="Hades",
            language="en",
            igdb_id=1942,
        )
        gate = ControlledResearchAdmission(config, lambda: now[0])
        protected = ResearchCostAdmission(base._uow_factory, controlled=gate)
        _denied(
            lambda: protected.reserve(owner, "gpt-5.6-luna"), (ResearchCostUnavailable,)
        )
        bound = protected.for_execution(gate.igdb(owner, 1942, "Hades", 1))
        policy = r3_cost_policy()
        risk = sum(policy.reserve(stage) for stage in ("extraction", "synthesis"))
        from tests.unit.test_research_cost_luna import luna_response

        for _ in range(2):
            operation = bound.reserve(owner, policy.model)
            state = operator.snapshot()
            assert state["global"]["held_units"] == risk
            assert state["owner"]["held_units"] == risk
            assert (
                state["global"]["active_count"] == state["owner"]["active_count"] == 1
            )
            with runtime.operator_engine.connect() as connection:
                row = connection.execute(
                    text(
                        "SELECT extraction_reserved,synthesis_reserved "
                        "FROM gmi.research_cost_operations WHERE operation_id=:op"
                    ),
                    {"op": operation.operation_id},
                ).one()
            assert tuple(row) == (532372800, 536059200)
            _denied(
                lambda: bound.reserve(owner, policy.model), (ResearchCostUnavailable,)
            )
            for stage in ("extraction", "synthesis"):
                bound.dispatch(operation, stage)
                amount = policy.usage_cost(stage, luna_response())
                assert amount == 43700
                bound.settle(operation, stage, amount)
                _denied(
                    lambda: bound.dispatch(operation, stage), (ResearchCostUncertain,)
                )
            bound.close(operation)
        assert operator.snapshot()["global"]["spent_units"] == 174800
        passed("python_pg_exact_reserves_four_one_use_stages_real_shaped_usage")

        unknown = bound.reserve(owner, policy.model)
        bound.dispatch(unknown, "extraction")
        bound.close(unknown)
        held = operator.snapshot()
        assert held["global"]["held_units"] == 532372800
        assert held["global"]["active_count"] == 1
        assert held["owner"]["held_units"] == 532372800

        class CommitUnknown(Session):
            def commit(self) -> None:
                super().commit()
                raise OSError("Synthetic lost COMMIT acknowledgement")

        operator._factory = sessionmaker(
            bind=runtime.operator_engine, class_=CommitUnknown
        )
        _denied(lambda: operator.apply("global_close"), (R3OperatorUnavailable,))
        # Read-only reconciliation after an actual committed but unacknowledged write.
        assert operator.snapshot()["global"]["enabled"] is False
        _denied(lambda: operator.apply("global_close"), (R3OperatorUnavailable,))
        operator._factory = runtime.factories.operator
        operator.apply("owner_close")
        _denied(lambda: bound.reserve(owner, policy.model), (ResearchCostUnavailable,))
        now[0] = config.ends_at
        restarted = ControlledResearchAdmission(config, lambda: now[0])
        _denied(
            lambda: restarted.search(owner, "Hades", "en", (None, None, None)),
            (ResearchCostUnavailable,),
        )
        _denied(lambda: bound.dispatch(unknown, "synthesis"), (ResearchCostUncertain,))
        bound.close(unknown)
        final = operator.snapshot()
        assert (
            final["global"]["enabled"] is False and final["owner"]["eligible"] is False
        )
        assert final["global"]["spent_units"] == 174800
        assert (
            final["global"]["held_units"] == final["owner"]["held_units"] == 532372800
        )
        assert final["global"]["active_count"] == final["owner"]["active_count"] == 1
        attempts = [row for row in receipts if row["phase"] == "attempted"]
        assert len(attempts) == 6 and len({row["action"] for row in attempts}) == 6
        evidence["final"] = final
        evidence["configure_calls"] = len(attempts)
        evidence["global_close"] = "COMMIT_UNKNOWN_READBACK_DISABLED_NO_REPLAY"
        passed("fixed_deadline_kill_unknown_commit_and_unknown_hold_preserved")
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
