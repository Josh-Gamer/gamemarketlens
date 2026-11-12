"""SC52 normal HTTP worker and rollback-only queue expiry; fictional IO only."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text

from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.commercial_product_pipeline import save
from tools.verification.official_web_wait_pipeline import workflow as wait_workflow
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

STATE = text(
    "SELECT s.plan,s.created_at,q.deadline,q.state,s.synthesis_state,s.review_state,"
    "s.synthesis_reserved,s.review_reserved,s.slot_released "
    "FROM gmi.strategy_attempts s JOIN gmi.model_queue q "
    "ON q.operation_id=s.run_id AND q.kind='strategy' WHERE s.run_id=:run"
)
COST = text(
    "SELECT spent_units,held_units,active_count FROM gmi.research_cost_control "
    "WHERE singleton=1"
)


def inspect_dispatch(admin, operation, *, review):
    params = dict(run=operation)
    with admin.connect() as connection:
        connection.exec_driver_sql("SET LOCAL lock_timeout='1s'")
        connection.exec_driver_sql("SET LOCAL statement_timeout='5s'")
        prior = connection.execute(STATE, params).one()
        cost = connection.execute(COST).one()
        assert prior[0]["strategic_wait"] == "strategic-role-wait-v1"
        assert prior[0]["deadline_seconds"] == 960
        assert (prior[2] - prior[1]).total_seconds() == 990
        assert prior[3] == "running" and prior[8] is False
        assert prior[5 if review else 4] == "dispatched"
        if review:
            assert prior[4] == "settled"
            return dict(role="review", queue_seconds=990, synthesis_settled=True)
        assert prior[5] == "reserved"
        # This is an explicit synthetic expiry, not a measured 990-second wait.
        # The saved operation, plan and session remain unmodified. Roll back the
        # ticket/fee recovery before allowing the normal worker to continue.
        with connection.begin_nested() as point:
            connection.execute(
                text(
                    "UPDATE gmi.model_queue SET "
                    "created_at=clock_timestamp()-interval '2 seconds',"
                    "deadline=clock_timestamp()-interval '1 second' "
                    "WHERE kind='strategy' AND operation_id=:run"
                ),
                params,
            )
            assert connection.scalar(text("SELECT gmi.reap_model_queue()")) >= 1
            recovered = connection.execute(STATE, params).one()
            assert recovered[3:6] == ("expired", "dispatched", "released")
            assert recovered[8] is True
            receipt = connection.execute(
                text(
                    "SELECT released_undispatched,retained_unknown "
                    "FROM gmi.model_queue_recoveries "
                    "WHERE kind='strategy' AND operation_id=:run"
                ),
                params,
            ).one()
            assert receipt == (prior[7], prior[6])
            assert connection.execute(COST).one() == (
                cost[0],
                cost[1] - prior[7],
                cost[2] - 1,
            )
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM gmi.model_risk_isolations "
                        "WHERE kind='strategy' AND operation_id=:run "
                        "AND held_units=:held AND stages=ARRAY['extraction']::text[]"
                    ),
                    params | dict(held=prior[6]),
                )
                == 1
            )
            point.rollback()
        assert connection.execute(STATE, params).one() == prior
        assert connection.execute(COST).one() == cost
        return dict(
            role="synthesis",
            queue_seconds=990,
            expiry_injected=True,
            undispatched_released=prior[7],
            dispatched_unknown_retained=prior[6],
            exact_rollback=True,
        )


def workflow(resources, output):
    admin, *_rest = resources
    dispatches = []
    original = NewsWire.create

    def create(client, **request):
        name = request["text"]["format"]["name"]
        if name in {"DraftSynthesis", "DraftReview"}:
            dispatches.append(
                inspect_dispatch(
                    admin,
                    request["metadata"]["gml_operation_id"],
                    review=name == "DraftReview",
                )
            )
        return original(client, **request)

    with patch.object(NewsWire, "create", create):
        wait_workflow(
            resources,
            output,
            wait_verification=True,
            news_recovery=True,
            strategic_wait=True,
        )
    assert [item["role"] for item in dispatches] == ["synthesis", "review"]
    save(output, "strategic-dispatch-readback.json", dispatches)
    save(
        output,
        "strategic-workflow-result.json",
        dict(
            schema="gml-security-v52-strategic-wait",
            passed=True,
            normal_http_worker_save_reopen_fees_counts_isolation=True,
            strategy_queue_fixed_to_operation_start=True,
            injected_expiry_releases_only_undispatched=True,
            provider_calls=0,
            production_changes=0,
            long_observation="virtual clock unit tests, not wall-clock load acceptance",
            cancellation_and_lease="existing guards plus focused unit regression",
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
                "tools.verification.strategic_wait_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=root,
            env=build_offline_child_environment(root),
            timeout=300,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, root)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        workflow(resources, args.output)


if __name__ == "__main__":
    main()
