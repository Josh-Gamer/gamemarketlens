"""Fresh, labelled task-PG Luna regression; no Neon or provider authority."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import URL, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from tools.verification import postgresql_foundation as pg
from tools.verification.research_cost import _admission, _denied
from tools.verification.research_cost_luna_sdk import verify_luna_sdk
from tools.verification.research_cost_runtime import verify_startup


def verify(container: str, output: Path) -> None:
    # No ambient authority values are read or retained.
    for name in tuple(os.environ):
        if name.startswith(("GMI_", "OPENAI_")):
            del os.environ[name]
    assert not output.exists()
    output.mkdir()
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
    assert labels["gmi.slice"] == "g18m1"
    assert container == "gmi-g18m1-luna-" + suffix
    assert json.loads(running_raw) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-g18m1-" + suffix,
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
        assert pg.is_supported_server_version(version)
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
    evidence: dict[str, Any] = {
        "server_version_num": version,
        "gates": [],
        "real_model_calls": 0,
        "real_neon_writes": 0,
    }

    def passed(name: str) -> None:
        evidence["gates"].append(name)
        (output / "evidence.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        print(name + ": passed", flush=True)

    def all_admit() -> None:
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("pre_auth", runtime.pre_auth_engine),
            ("auth", runtime.auth_engine),
        ):
            admit_application_database(engine, category)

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

    from tests.unit.test_research_cost_luna import luna_policy, luna_response
    from tests.unit.test_research_cost_policy import response, synthetic_policy
    from tests.unit.test_web_bundle import write_bundle

    bundle = output / "synthetic-bundle"
    bundle.mkdir()
    write_bundle(bundle)
    policy = luna_policy()
    risk = sum(policy.reserve(stage) for stage in ("extraction", "synthesis"))

    def configure(
        *,
        owner: UUID | None = None,
        enabled: bool = True,
        limit: int = 100_000_000_000,
    ) -> None:
        # Published schedule, fictional task budget; restricted operator role.
        with runtime.factories.operator() as session:
            session.execute(
                text(
                    "SELECT gmi.configure_research_cost(CAST(:p AS jsonb),:lim,"
                    "16,:enabled,:owner,:lim,4,true)"
                ),
                {
                    "p": policy.model_dump_json(),
                    "lim": limit,
                    "enabled": enabled,
                    "owner": owner,
                },
            )
            session.commit()

    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "g17aj0013")
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        all_admit()
        verify_startup(url, roles, bundle)
        passed("old_catalog_three_roles_shell_session_fixed503")
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "g18m0014")
        all_admit()
        verify_startup(url, roles, bundle)
        passed("unchanged_new_catalog_three_roles_shell_session_fixed503")
        owner, _ = pg._seed_sign_in_identity(admin, seed=18011, now=datetime.now(UTC))
        admission = _admission(runtime.authenticated_engine)
        configure(limit=risk - 1)
        configure(owner=owner, limit=risk)
        _denied(
            lambda: admission.reserve(owner, LUNA_MODEL),
            (ResearchCostUnavailable,),
        )
        configure(limit=risk)
        operation = admission.reserve(owner, LUNA_MODEL)
        with runtime.operator_engine.connect() as c:
            actual = c.execute(
                text(
                    "SELECT extraction_reserved,synthesis_reserved "
                    "FROM gmi.research_cost_operations WHERE operation_id=:op"
                ),
                {"op": operation.operation_id},
            ).one()
        assert tuple(actual) == (
            policy.reserve("extraction"),
            policy.reserve("synthesis"),
        )
        assert state() == (0, risk, 1)
        _denied(
            lambda: admission.reserve(owner, LUNA_MODEL),
            (ResearchCostUnavailable,),
        )
        admission.close(operation)
        configure()
        configure(owner=owner)
        evidence["stage_reserves"] = list(actual)
        passed("python_equals_sql_reserve_exact_budget_boundary")
        for model in ("synthetic-model", "gpt-4.1-mini-2025-04-14", "gpt-5.6-sol"):
            _denied(
                lambda: admission.reserve(owner, model),
                (ResearchCostUnavailable,),
            )
        for incoming in (271_999, 272_000, 272_001, 922_000):
            operation = admission.reserve(owner, LUNA_MODEL)
            _denied(
                lambda: admission.dispatch(operation, "synthesis"),
                (ResearchCostUnavailable,),
            )
            for stage in ("extraction", "synthesis"):
                admission.dispatch(operation, stage)
                amount = policy.usage_cost(
                    stage,
                    luna_response(
                        incoming,
                        policy.output_limit(stage),
                        0,
                        incoming,
                        policy.output_limit(stage),
                    ),
                )
                assert amount is not None and amount <= policy.reserve(stage)
                admission.settle(operation, stage, amount)
                _denied(
                    lambda: admission.dispatch(operation, stage),
                    (ResearchCostUnavailable,),
                )
            admission.close(operation)
        passed("both_stages_threshold_reasoning_all_writes_upper_bound_one_use")
        extra_owners = tuple(
            pg._seed_sign_in_identity(admin, seed=seed, now=datetime.now(UTC))[0]
            for seed in (18012, 18013, 18014)
        )
        for extra_owner in extra_owners:
            configure(owner=extra_owner)
        before = state()
        evidence["sdk"] = verify_luna_sdk(admission, owner, extra_owners)
        assert state()[0] == before[0] + 6 * 19_850
        assert state()[1] == before[1] + 11 * policy.reserve("extraction")
        assert state()[2] == before[2] + 11
        passed("sdk_real_shape_settlement_parse_failures_unknown_hold_no_retry")
        operation = admission.reserve(owner, LUNA_MODEL)
        admission.dispatch(operation, "extraction")
        before = state()
        configure(enabled=False)
        _denied(
            lambda: admission.reserve(owner, LUNA_MODEL),
            (ResearchCostUnavailable,),
        )
        amount = policy.usage_cost("extraction", luna_response())
        assert amount == 19_850
        admission.settle(operation, "extraction", amount)
        _denied(
            lambda: admission.dispatch(operation, "synthesis"),
            (ResearchCostUnavailable,),
        )
        admission.close(operation)
        assert state() == (before[0] + amount, before[1] - risk, before[2] - 1)
        configure()

        class CommitUnknown(Session):
            def commit(self) -> None:
                super().commit()
                raise SQLAlchemyError("Synthetic acknowledgement lost.")

        uncertain = _admission(runtime.authenticated_engine, CommitUnknown)
        operation = admission.reserve(owner, LUNA_MODEL)
        _denied(
            lambda: uncertain.dispatch(operation, "extraction"),
            (ResearchCostUncertain,),
        )
        _denied(
            lambda: admission.dispatch(operation, "extraction"),
            (ResearchCostUnavailable,),
        )
        _denied(
            lambda: uncertain.settle(operation, "extraction", amount),
            (ResearchCostUncertain,),
        )
        admission.close(operation)
        with runtime.operator_engine.connect() as c:
            assert c.execute(
                text(
                    "SELECT extraction_state,extraction_spent,closed "
                    "FROM gmi.research_cost_operations WHERE operation_id=:op"
                ),
                {"op": operation.operation_id},
            ).one() == ("settled", amount, True)
        passed("kill_and_real_dispatch_settle_ack_loss_no_second_dispatch")

        # A synthetic frozen old receipt, never rewrite a policy or existing row.
        old = synthetic_policy(
            model="gpt-4.1-mini-2025-04-14",
            synthetic=False,
            input_ceiling=1_047_576,
        )
        frozen = ResearchCostOperation(uuid4(), owner, old)
        first, second = old.reserve("extraction"), old.reserve("synthesis")
        with admin.begin() as c:
            c.execute(
                text(
                    "INSERT INTO gmi.research_cost_operations "
                    "(operation_id,owner_user_id,policy,extraction_reserved,"
                    "synthesis_reserved,extraction_state) "
                    "VALUES(:op,:owner,CAST(:p AS jsonb),:first,:second,'dispatched')"
                ),
                {
                    "op": frozen.operation_id,
                    "owner": owner,
                    "p": old.model_dump_json(),
                    "first": first,
                    "second": second,
                },
            )
            c.execute(
                text(
                    "UPDATE gmi.research_cost_control SET "
                    "held_units=held_units+:risk,active_count=active_count+1"
                ),
                {"risk": first + second},
            )
            c.execute(
                text(
                    "UPDATE gmi.research_cost_owners SET "
                    "held_units=held_units+:risk,active_count=active_count+1 "
                    "WHERE owner_user_id=:owner"
                ),
                {"risk": first + second, "owner": owner},
            )
        old_raw = response()
        old_raw["model"] = old.model
        old_amount = old.usage_cost("extraction", old_raw)
        assert old_amount == 420
        _denied(
            lambda: admission.dispatch(frozen, "synthesis"),
            (ResearchCostUnavailable,),
        )
        admission.close(frozen)
        admission.settle(frozen, "extraction", old_amount)
        passed("frozen_legacy_receipt_settlement_close_without_new_execution")
        configure(enabled=False)
        all_admit()
        evidence["final_totals"] = state()
        evidence["research_enabled"] = False
        passed("final_disabled_ledger_keeps_spend_and_unknown_occupancy")
    finally:
        migration.dispose()
        runtime.dispose()
        admin.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verify(args.container, args.output)


if __name__ == "__main__":
    main()
