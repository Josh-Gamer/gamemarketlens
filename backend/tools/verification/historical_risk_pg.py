"""Isolated historical hold closure; synthetic records, no provider traffic."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.research_reports.model_recovery import reviewed_usage
from game_market_intel.storage.postgresql.historical_risk_catalog import (
    CONTRACT,
    REVISION,
    admit_historical_risk_catalog,
    historical_risk_snapshot,
)
from game_market_intel.storage.postgresql.historical_risk_upgrade import (
    install as install_components,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_model_capacity_catalog,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.model_capacity_pg import Cases, upgrade
from tools.verification.model_recovery_cases import response
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as verify_profiles

INSPECT = text("SELECT gmi.inspect_historical_model_risk(:operation)")
APPLY = text(
    "SELECT gmi.apply_historical_model_risk("
    ":request,:owner,:operation,:action,:original,:digest,CAST(:authority AS jsonb))"
)
AUTHORITY = json.dumps(
    dict(
        version="historical-risk-disposition-v1",
        approval_reference="synthetic-offline-closure",
        failure_reason="usage_unverifiable_after_recovery",
        evidence_sha256="b" * 64,
    )
)


def verify(resources, output):
    admin, runtime, url, roles, receiver, checker, owners = resources
    prepared = prepare(resources, output / "foundation", schema_preparation=upgrade)
    _, _, _, policy, _ = prepared
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    operations = [uuid4(), uuid4()]
    reserve = policy.reserve("extraction")
    assert policy.synthetic
    with Session(runtime.operator_engine) as s:
        configure_synthetic_cost(
            s, policy, limit=10_000_000_000, concurrent=2, enabled=True
        )
        for owner in owners:
            configure_synthetic_cost(
                s,
                policy,
                limit=10_000_000_000,
                concurrent=2,
                enabled=True,
                owner=owner,
                owner_limit=10_000_000_000,
                owner_concurrent=1,
                eligible=True,
            )
        queue_control = dict(
            revision=2,
            accepting=False,
            claiming=False,
            maximum_nonterminal=20,
            maximum_progress=2,
            accepted_per_minute=20,
            accepted_per_owner_minute=3,
            wait_seconds=1800,
            lease_seconds=30,
            recovery_batch=10,
        )
        configured = s.scalar(
            text(
                "SELECT gmi.configure_product_queue_control("
                ":request,1,CAST(:config AS jsonb))"
            ),
            dict(request=uuid4(), config=json.dumps(queue_control)),
        )
        assert configured == queue_control
        s.commit()
    # Use the normal admitted queue/reservation and bind a synthetic dispatch.
    # Only the fresh fixture's closure/clock is advanced to historical custody;
    # no trigger is disabled and no production record is accessed.
    cases = Cases(resources, prepared, output)
    cases.configure(active=2, unresolved=3)
    for index, owner in enumerate(owners):
        pending = cases.reserve(index)
        cases.bind(pending)
        operation = pending.operation_id
        operations[index] = operation
        params = dict(
            operation=operation,
            owner=owner,
            reserve=reserve,
            synthesis=policy.reserve("synthesis"),
        )
        with admin.begin() as c:
            c.execute(
                text("""UPDATE gmi.research_cost_operations
                SET closed=true,slot_released=true,synthesis_state='released'
                WHERE operation_id=:operation"""),
                params,
            )
            c.execute(
                text("""UPDATE gmi.model_executions SET
                created_at=clock_timestamp()-interval '25 hours 1 minute',
                updated_at=clock_timestamp()-interval '25 hours 1 minute'
                WHERE operation_id=:operation"""),
                params,
            )
            c.execute(
                text("""INSERT INTO gmi.model_risk_isolations(
                kind,operation_id,owner_user_id,stages,prior_state_sha256,
                held_units,isolated_at) VALUES('research',:operation,:owner,
                ARRAY['extraction'],repeat('a',64),:reserve,
                clock_timestamp()-interval '25 hours')"""),
                params,
            )
            c.execute(
                text("""INSERT INTO gmi.model_recovery_jobs(
                kind,operation_id,stage,owner_user_id,held_units,isolated_at,
                deadline,next_at,state,provisioned_at,provisioned_units)
                SELECT 'research',:operation,'extraction',:owner,:reserve,isolated_at,
                    isolated_at+interval '24 hours',
                    isolated_at+interval '24 hours','provisioned',
                    isolated_at+interval '24 hours',:reserve
                    FROM gmi.model_risk_isolations
                    WHERE operation_id=:operation"""),
                params,
            )
            c.execute(
                text(
                    "UPDATE gmi.research_cost_owners "
                    "SET held_units=held_units-:synthesis,active_count=active_count-1 "
                    "WHERE owner_user_id=:owner"
                ),
                params,
            )
            c.execute(
                text(
                    "UPDATE gmi.research_cost_control "
                    "SET held_units=held_units-:synthesis,active_count=active_count-1"
                ),
                params,
            )
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    before = snapshot_data(admin)
    try:
        with migration.connect() as c:
            admit_model_capacity_catalog(c)
            c.rollback()
            tx = c.begin()
            install_components(c)
            tx.rollback()
            admit_model_capacity_catalog(c)
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", REVISION)
            admit_historical_risk_catalog(c)
        verify_profiles(resources, CONTRACT)
        after = snapshot_data(admin)
        for table, rows in before.items():
            if table == "model_cost_recoveries":
                assert [
                    {k: v for k, v in row.items() if k != "historical_risk_revision"}
                    for row in after[table]
                ] == rows
            elif table == "alembic_version":
                assert after[table] == [{"version_num": REVISION}]
            else:
                assert after[table] == rows, table  # Immutable pre-existing rows.
        assert after.keys() - before.keys() == {"historical_model_risk_dispositions"}
        with migration.connect() as c:
            full = historical_risk_snapshot(c)
            compact = historical_risk_snapshot(c, compact=True)
            with admin.connect() as independent:
                assert full == historical_risk_snapshot(independent)
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql(
                "GRANT SELECT ON gmi.historical_model_risk_dispositions TO PUBLIC"
            )
            try:
                admit_historical_risk_catalog(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Expanded historical risk access admitted.")
            c.rollback()
            admit_historical_risk_catalog(c)
            manifest = dict(
                full_sha256=catalog_fingerprint(full),
                compact_sha256=catalog_fingerprint(compact),
                counts=compact["catalog"]["counts"],
                relations=len(full["relations"]),
                triggers=len(full["triggers"]),
            )
            (output / "catalog.json").write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
            )
            (output / "full-catalog.json").write_text(
                json.dumps(full, indent=2) + "\n", encoding="utf-8"
            )

        def snapshot(label):
            with admin.connect() as c:
                c.exec_driver_sql("SET TRANSACTION READ ONLY")
                result = c.scalar(
                    text("""SELECT jsonb_build_object(
                    'cost',(SELECT to_jsonb(t) FROM gmi.research_cost_control t),
                    'owners',(SELECT jsonb_agg(to_jsonb(t) ORDER BY owner_user_id)
                        FROM gmi.research_cost_owners t),
                    'operations',(SELECT jsonb_agg(to_jsonb(t) ORDER BY operation_id)
                        FROM gmi.research_cost_operations t),
                    'dispositions',coalesce((SELECT jsonb_agg(to_jsonb(t)
                        ORDER BY operation_id,revision)
                        FROM gmi.historical_model_risk_dispositions t),'[]'::jsonb),
                    'settlements',coalesce((SELECT jsonb_agg(to_jsonb(t)
                        ORDER BY operation_id,stage)
                        FROM gmi.model_cost_recoveries t),'[]'::jsonb),
                    'reports',(SELECT count(*) FROM gmi.automatic_reports),
                    'attempts',(SELECT count(*) FROM gmi.daily_product_attempts),
                    'products',(SELECT count(*) FROM gmi.product_jobs))""")
                )
            (output / (label + ".json")).write_text(
                json.dumps(result, indent=2) + "\n", encoding="utf-8"
            )
            return result

        def review(index=0):
            with runtime.operator_engine.connect() as c:
                return c.scalar(INSPECT, dict(operation=operations[index]))

        def parameters(index=0, action="close"):
            return dict(
                request=uuid4(),
                owner=owners[index],
                operation=operations[index],
                action=action,
                original=reserve,
                digest=review(index)["sha256"],
                authority=AUTHORITY,
            )

        def apply(params, engine=None):
            with (engine or runtime.operator_engine).begin() as c:
                return c.scalar(APPLY, params)

        denied = []

        def rejected(params, label, engine=None, statement=APPLY):
            initial = snapshot("before-" + label)
            try:
                with (engine or runtime.operator_engine).begin() as c:
                    c.execute(statement, params)
            except DBAPIError as error:
                assert error.orig.sqlstate in {"P0001", "42501", "23503", "23514"}, (
                    error.orig.sqlstate
                )
                denied.append(dict(case=label, sqlstate=error.orig.sqlstate))
            else:
                raise AssertionError("Protected action admitted: " + label)
            assert snapshot("after-" + label) == initial

        baseline = snapshot("baseline")
        params = parameters()
        rejected({**params, "digest": "0" * 64}, "stale-review")
        rejected({**params, "owner": owners[1]}, "wrong-owner")
        rejected({**params, "original": reserve + 1}, "wrong-amount")
        rejected({**params, "authority": "{}"}, "missing-authority")
        for label, engine in (
            ("runtime", runtime.authenticated_engine),
            ("auth", runtime.auth_engine),
            ("preauth", runtime.pre_auth_engine),
            ("receiver", receiver),
            ("checker", checker),
            ("admin", admin),
        ):
            rejected(params, "denied-" + label, engine)
        # Committed synthetic faults prove refusal independently from stale CAS.
        for label, table, change, restore in (
            (
                "admission-open",
                "research_cost_control",
                "enabled=true",
                "enabled=false",
            ),
            (
                "active-execution",
                "research_cost_control",
                "active_count=1",
                "active_count=0",
            ),
            (
                "queue-claiming",
                "product_queue_control",
                "claiming=true",
                "claiming=false",
            ),
        ):
            with admin.begin() as c:
                c.exec_driver_sql(f"UPDATE gmi.{table} SET {change}")
            try:
                rejected(parameters(), label)
            finally:
                with admin.begin() as c:
                    c.exec_driver_sql(f"UPDATE gmi.{table} SET {restore}")
        assert snapshot("guards-restored") == baseline
        with runtime.operator_engine.connect() as c:
            tx = c.begin()
            c.scalar(APPLY, params)
            tx.rollback()
        assert snapshot("rolled-back-close") == baseline
        with ThreadPoolExecutor(max_workers=2) as pool:
            receipts = list(pool.map(apply, [params, params]))
        assert receipts[0] == receipts[1]
        closed = snapshot("closed-independent-readback")
        assert closed["cost"]["spent_units"] == baseline["cost"]["spent_units"]
        assert closed["cost"]["held_units"] == baseline["cost"]["held_units"] - reserve
        assert closed["cost"]["active_count"] == 0
        assert len(closed["dispositions"]) == 1
        assert closed["operations"] == baseline["operations"]
        assert closed["settlements"] == baseline["settlements"]
        assert review()["state"]["hold"]["held_units"] == 0
        rejected({**params, "request": uuid4()}, "second-close-stale")
        rejected(parameters(), "second-close-fresh")
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.research_cost_owners SET limit_units=:limit "
                    "WHERE owner_user_id=:owner"
                ),
                dict(limit=reserve - 1, owner=owners[0]),
            )
        try:
            rejected(parameters(action="reinstate"), "restore-owner-budget")
        finally:
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.research_cost_owners SET limit_units=10000000000 "
                        "WHERE owner_user_id=:owner"
                    ),
                    dict(owner=owners[0]),
                )
        restored = apply(parameters(action="reinstate"))
        assert restored["revision"] == 2
        assert snapshot("reinstated")["cost"] == baseline["cost"]
        apply(parameters())
        with runtime.operator_engine.connect() as c:
            recovery = c.scalar(
                text("SELECT gmi.inspect_model_cost_recovery('research',:o)"),
                dict(o=operations[0]),
            )
        evidence = reviewed_usage(
            policy,
            "extraction",
            response(policy, "resp_late_historical"),
            request_sha256="a" * 64,
            binding_review_sha256="b" * 64,
        )
        settlement_params = dict(
            o=operations[0],
            h=recovery["sha256"],
            e=evidence.model_dump_json(),
        )
        statement = text(
            "SELECT gmi.reconcile_model_cost("
            "'research',:o,'extraction',:h,CAST(:e AS jsonb))"
        )
        with runtime.operator_engine.begin() as c:
            receipt = c.scalar(statement, settlement_params)
            assert c.scalar(statement, settlement_params) == receipt
        assert receipt["released_units"] == 0
        assert receipt["historical_risk_revision"] == 3
        final = snapshot("late-settlement-independent-readback")
        assert final["cost"]["held_units"] == baseline["cost"]["held_units"] - reserve
        assert final["cost"]["spent_units"] == (
            baseline["cost"]["spent_units"] + evidence.amount_usd_nano
        )
        rejected(parameters(action="reinstate"), "settled-reinstatement")
        for label, action in (
            (
                "update",
                "UPDATE gmi.historical_model_risk_dispositions SET action='reinstate'",
            ),
            ("delete", "DELETE FROM gmi.historical_model_risk_dispositions"),
        ):
            rejected({}, "operator-" + label, statement=text(action))
        race_close = parameters(index=1)
        with runtime.operator_engine.connect() as c:
            recovery2 = c.scalar(
                text("SELECT gmi.inspect_model_cost_recovery('research',:o)"),
                dict(o=operations[1]),
            )
        evidence2 = reviewed_usage(
            policy,
            "extraction",
            response(policy, "resp_historical_race"),
            request_sha256=review(1)["state"]["execution"]["binding"]["request_sha256"],
            binding_review_sha256="d" * 64,
        )
        wrong_binding = evidence2.model_copy(update={"request_sha256": "c" * 64})
        rejected(
            dict(
                o=operations[1],
                h=recovery2["sha256"],
                e=wrong_binding.model_dump_json(),
            ),
            "late-usage-wrong-binding",
            statement=statement,
        )

        def settle_race():
            with runtime.operator_engine.begin() as c:
                return c.scalar(
                    statement,
                    dict(
                        o=operations[1],
                        h=recovery2["sha256"],
                        e=evidence2.model_dump_json(),
                    ),
                )

        def close_race():
            try:
                return apply(race_close)
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001"
                return "closed target already settled"

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(close_race), pool.submit(settle_race)]
            race_outcomes = [future.result() for future in futures]
        race_final = snapshot("closure-settlement-race-readback")
        assert race_final["cost"]["held_units"] == 0
        assert race_final["cost"]["spent_units"] == (
            baseline["cost"]["spent_units"]
            + evidence.amount_usd_nano
            + evidence2.amount_usd_nano
        )
        assert len(race_final["settlements"]) == 2
        for key in ("reports", "attempts", "products"):
            assert race_final[key] == baseline[key]
        result = dict(
            closure_settlement_race="passed",
            race_outcomes=race_outcomes,
            component_install_and_rollback="passed",
            historical_closure="passed",
            idempotent_concurrent_replay="passed",
            reinstatement="passed",
            late_exact_settlement="passed",
            original_reservations_preserved=True,
            actual_unknown_at_closure=True,
            rejected=denied,
            production_sql=0,
            real_provider_calls=0,
            frozen_migration="passed",
            principal_admission="passed",
            expanded_acl_rejected=True,
        )
        (output / "result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()
