"""SC55 normal root and saved-parent paths, fixed clocks and rollback-only expiry."""

from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.research_reports.root_provider import RootCostClient
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.commercial_product_pipeline import save
from tools.verification.commercial_regeneration_pipeline import workflow as parent_child
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

STATE = text(
    "SELECT q.deadline,q.state,s.extraction_state,s.synthesis_state,"
    "s.extraction_reserved,s.synthesis_reserved,s.slot_released,j.deadline,"
    "a.state->'execution_budget',a.attempt_id,a.state->>'request_sha256',"
    "s.owner_user_id,j.admitted_at "
    "FROM gmi.research_cost_operations s JOIN gmi.model_queue q "
    "ON q.operation_id=s.operation_id AND q.kind='research' "
    "JOIN gmi.joint_runs j ON j.run_id=s.operation_id "
    "JOIN gmi.daily_product_operations o ON o.operation_id=s.operation_id "
    "AND o.kind='research' AND o.owner_user_id=s.owner_user_id "
    "JOIN gmi.daily_product_attempts a ON a.attempt_id=o.attempt_id "
    "AND a.owner_user_id=o.owner_user_id WHERE s.operation_id=:run"
)
COST = text(
    "SELECT spent_units,held_units,active_count FROM gmi.research_cost_control "
    "WHERE singleton=1"
)


def inspect_dispatch(admin, window, *, synthesis):
    params = dict(run=window.operation_id)
    with admin.connect() as connection:
        connection.exec_driver_sql("SET LOCAL lock_timeout='1s'")
        connection.exec_driver_sql("SET LOCAL statement_timeout='5s'")
        prior = connection.execute(STATE, params).one()
        cost = connection.execute(COST).one()
        assert prior[8]["root_wait"] == window.profile == "root-role-wait-v1"
        assert prior[8]["plan_sha256"] == window.plan_sha256
        assert prior[9:12] == (
            window.request_id,
            window.request_sha256,
            window.owner_user_id,
        )
        assert (prior[0] - window.started_at).total_seconds() == 1140
        assert prior[7] == window.deadline_at
        assert (prior[7] - window.started_at).total_seconds() == 1110
        assert prior[12] >= window.started_at
        assert prior[1] == "running" and prior[6] is False
        assert prior[3 if synthesis else 2] == "dispatched"
        if synthesis:
            assert prior[2] == "settled"
            return dict(role="synthesis", fixed_clock=True, extraction_settled=True)
        assert prior[3] == "reserved"
        try:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "UPDATE gmi.joint_runs SET "
                        "deadline=admitted_at+interval '1111 seconds' "
                        "WHERE run_id=:run"
                    ),
                    params,
                )
        except DBAPIError as error:
            assert getattr(error.orig, "sqlstate", None) == "23514"
            assert "joint_runs_check" in str(error.orig)
        else:
            raise AssertionError("Root joint ceiling was not enforced.")
        assert connection.execute(STATE, params).one() == prior
        # Only this nested synthetic transaction expires the running ticket.
        # The worker continues only after all fee and ticket effects roll back.
        with connection.begin_nested() as point:
            connection.execute(
                text(
                    "UPDATE gmi.model_queue SET "
                    "created_at=clock_timestamp()-interval '2 seconds',"
                    "deadline=clock_timestamp()-interval '1 second' "
                    "WHERE kind='research' AND operation_id=:run"
                ),
                params,
            )
            assert connection.scalar(text("SELECT gmi.reap_model_queue()")) >= 1
            recovered = connection.execute(STATE, params).one()
            assert recovered[1:4] == ("expired", "dispatched", "released")
            assert recovered[6] is True
            receipt = connection.execute(
                text(
                    "SELECT released_undispatched,retained_unknown "
                    "FROM gmi.model_queue_recoveries "
                    "WHERE kind='research' AND operation_id=:run"
                ),
                params,
            ).one()
            assert receipt == (prior[5], prior[4])
            assert connection.execute(COST).one() == (
                cost[0],
                cost[1] - prior[5],
                cost[2] - 1,
            )
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM gmi.model_risk_isolations "
                        "WHERE kind='research' AND operation_id=:run "
                        "AND held_units=:held AND stages=ARRAY['extraction']::text[]"
                    ),
                    params | dict(held=prior[4]),
                )
                == 1
            )
            point.rollback()
        assert connection.execute(STATE, params).one() == prior
        assert connection.execute(COST).one() == cost
        return dict(
            role="extraction",
            fixed_clock=True,
            expiry_injected=True,
            undispatched_released=prior[5],
            dispatched_unknown_retained=prior[4],
            exact_rollback=True,
        )


def workflow(resources, output):
    admin, *_rest = resources
    windows, dispatches, renewals, warnings = {}, [], [], []
    original_bind, original_create = RootCostClient.bind_execution, NewsWire.create
    original_renew = BffProductJobWorker._renew
    logger = logging.getLogger("game_market_intel.api.bff_product_job_worker")
    original_warning = logger.warning

    def warning(message, *args, **kwargs):
        warnings.append(
            dict(time=datetime.now(UTC).isoformat(), message=message % args)
        )
        return original_warning(message, *args, **kwargs)

    def renew(worker, claim):
        receipt = dict(
            time=datetime.now(UTC).isoformat(),
            request=str(claim.lease.request_id),
            fence=claim.lease.fence,
            initial_expiry=claim.lease.expires_at.isoformat(),
        )
        try:
            result = original_renew(worker, claim)
        except BaseException as error:
            receipt["error"] = type(error).__name__
            raise
        else:
            receipt["renewed_expiry"] = (
                None if result is None else result.expires_at.isoformat()
            )
            return result
        finally:
            receipt["finished"] = datetime.now(UTC).isoformat()
            renewals.append(receipt)

    def bind(client, window, check):
        assert window.operation_id not in windows
        original_bind(client, window, check)
        windows[window.operation_id] = window

    def create(client, **request):
        from uuid import UUID

        name = request["text"]["format"]["name"]
        if name in {"JointExtractionContent", "JointSynthesisContent"}:
            window = windows[UUID(request["metadata"]["gml_operation_id"])]
            dispatches.append(
                inspect_dispatch(
                    admin, window, synthesis=name == "JointSynthesisContent"
                )
            )
        return original_create(client, **request)

    with (
        patch.object(RootCostClient, "bind_execution", bind),
        patch.object(NewsWire, "create", create),
        patch.object(BffProductJobWorker, "_renew", renew),
        patch.object(logger, "warning", warning),
    ):
        try:
            parent_child(resources, output, root_wait=True)
        finally:
            save(output, "root-dispatch-progress.json", dispatches)
            save(output, "worker-renewal-diagnostic.json", renewals)
            save(output, "worker-warning-diagnostic.json", warnings)
    assert len(windows) == 2
    assert [item["role"] for item in dispatches] == ["extraction", "synthesis"] * 2
    save(output, "root-dispatch-readback.json", dispatches)
    save(
        output,
        "root-workflow-result.json",
        dict(
            schema="gml-security-v55-root-wait",
            passed=True,
            normal_and_saved_parent_http_worker=True,
            owner_request_plan_fixed_clock=True,
            injected_expiry_preserves_unknown_and_releases_undispatched=True,
            independent_fees_counts_save_reopen_isolation=True,
            provider_calls=0,
            production_changes=0,
            long_wait="separate virtual-clock tests; not a supplier latency claim",
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.root_wait_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=root,
            env=build_offline_child_environment(root),
            timeout=900,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, root)
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        workflow(resources, args.output)


if __name__ == "__main__":
    main()
