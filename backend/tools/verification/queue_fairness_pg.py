"""SC21 mixed-stage eligible FIFO using restricted task PostgreSQL only.

Tickets and actual root reservations exercise production queue code. No model
dispatch occurs. This is finite fairness acceptance, not sustained hosted load.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_recovery_pg import verify as bootstrap
from tools.verification.daily_product_pg import install
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.report_translation_cases import prepare

BACKEND = Path(__file__).resolve().parents[2]
KINDS = ("research", "translation", "strategy")


def verify(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, _, _, owners = resources
    with admin.begin() as connection:
        for index, owner in enumerate(owners):
            connection.execute(
                text("UPDATE gmi.external_identities SET subject=:s WHERE user_id=:o"),
                {"s": "auth0|independent-" + str(931 + index), "o": owner},
            )
    proofs, originals = prepare(resources)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            install(connection)
    finally:
        migration.dispose()
    cost = ResearchCostPolicy(
        version="queue-fairness-synthetic-v1",
        model="synthetic-model",
        currency="USD",
        unit="usd_nano",
        synthetic=True,
        bound_method="responses-full-context-v1",
        input_ceiling=4096,
        extraction_output=512,
        synthesis_output=512,
        request_bytes=1048576,
        input_rate=4,
        cached_input_rate=1,
        output_rate=2,
        service_tier="default",
        source_policy="existing-free-sources-v1",
    )
    with Session(runtime.operator_engine) as session:
        configure_synthetic_cost(
            session, cost, limit=1000000, concurrent=2, enabled=False
        )
        for owner in owners:
            configure_synthetic_cost(
                session,
                cost,
                limit=1000000,
                concurrent=2,
                enabled=False,
                owner=owner,
                owner_limit=1000000,
                owner_concurrent=1,
                eligible=True,
            )
        digest = session.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        assert session.scalar(
            text("SELECT gmi.configure_model_risk(:d,true,2,3,1000000)"),
            {"d": digest},
        )
        configure_synthetic_cost(
            session, cost, limit=1000000, concurrent=2, enabled=True
        )
        session.commit()

    def factory(owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        )

    admission = ResearchCostAdmission(factory, queue=PostgresqlModelQueue(factory))

    def command(index, kind, operation, action="enter"):
        with authorization_scope(proofs[index]), factory(owners[index]) as unit:
            result = unit.model_queue.command(kind, operation, action)
            unit.commit()
            return result

    def counts():
        with admin.connect() as connection:
            return tuple(
                connection.execute(
                    text(
                        "SELECT spent_units,held_units,active_count,"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='ready'),"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='waiting') "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )

    rows = []
    for wave, kinds in enumerate(itertools.permutations(KINDS)):
        started = time.perf_counter()
        active = []
        for index in (0, 1):
            with authorization_scope(proofs[index]):
                active.append(admission.reserve(owners[index], cost.model))
        assert counts()[2:] == (2, 0, 0)
        tickets = [uuid4() for _ in owners]
        # A continuation precedes C, but A already owns an execution. C may
        # use the next free slot; active A must not block eligible C.
        for index in (0, 2, 1):
            assert command(index, kinds[index], tickets[index]) == "waiting"
        held = counts()
        assert held[2:] == (2, 0, 3)
        for index in range(3):
            assert command(index, KINDS[(index + 1) % 3], uuid4()) == "queue_duplicate"
        assert command(1, kinds[0], tickets[0], "cancel") == "authentication_required"
        assert counts() == held
        # Waiting and inspection leave shared control rows unlocked between calls.
        with admin.begin() as connection:
            connection.exec_driver_sql("SET LOCAL lock_timeout='1s'")
            connection.exec_driver_sql(
                "SELECT singleton FROM gmi.research_cost_control FOR UPDATE NOWAIT"
            )
        admission.close(active[1])
        assert counts()[2:] == (1, 0, 3)
        # Concurrent claimers cannot let newer B overtake eligible C.
        barrier = Barrier(2)

        def claim(index):
            barrier.wait(timeout=5)
            return command(index, kinds[index], tickets[index], "claim")

        with ThreadPoolExecutor(max_workers=2) as pool:
            b, c = pool.submit(claim, 1), pool.submit(claim, 2)
            assert b.result(timeout=10) == "waiting"
            assert c.result(timeout=10) == "ready"
        assert counts()[2:] == (1, 1, 2)
        assert command(2, kinds[2], tickets[2], "claim") == "ready"
        assert counts()[2:] == (1, 1, 2)  # Repeat poll cannot add occupancy.
        assert command(2, kinds[2], tickets[2], "cancel") == "cancelled"
        # A is still active: older ineligible A cannot block B either.
        assert command(1, kinds[1], tickets[1], "claim") == "ready"
        assert command(1, kinds[1], tickets[1], "cancel") == "cancelled"
        admission.close(active[0])
        assert command(0, kinds[0], tickets[0], "claim") == "ready"
        assert command(0, kinds[0], tickets[0], "cancel") == "cancelled"
        assert counts() == (0, 0, 0, 0, 0)
        with authorization_scope(proofs[0]), factory(owners[0]) as unit:
            for original in originals:
                report_id = json.loads(original)["report"]["report_id"]
                assert (
                    unit.automatic_reports.read_active(report_id).report_json_bytes
                    == original
                )
        rows.append(
            {
                "wave": wave + 1,
                "owner_ticket_kinds": kinds,
                "eligible_claim_order": [2, 1, 0],
                "seconds": time.perf_counter() - started,
            }
        )

    # A ready permit that was never consumed expires without a fee operation.
    expired = uuid4()
    assert command(0, "strategy", expired) == "ready"
    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.model_queue "
                "SET created_at=clock_timestamp()-interval '61 seconds',"
                "deadline=clock_timestamp()-interval '1 second' "
                "WHERE kind='strategy' AND operation_id=:o"
            ),
            {"o": expired},
        )
    assert command(0, "strategy", expired, "claim") == "queue_expired"
    with admin.connect() as connection:
        recovery = tuple(
            connection.execute(
                text(
                    "SELECT released_undispatched,retained_unknown "
                    "FROM gmi.model_queue_recoveries "
                    "WHERE kind='strategy' AND operation_id=:o"
                ),
                {"o": expired},
            ).one()
        )
        assert recovery == (0, 0)
        assert connection.scalar(text("SELECT count(*) FROM gmi.model_executions")) == 0
        assert (
            connection.scalar(text("SELECT count(*) FROM gmi.daily_product_attempts"))
            == 0
        )
        assert connection.scalar(text("SELECT gmi.security_contract_version()")) == (
            "gml-security-v21-daily-product"
        )
    assert counts() == (0, 0, 0, 0, 0)
    receipt = {
        "schema": "SC21",
        "owners": 3,
        "active_limit": 2,
        "waves": rows,
        "mixed_kind_permutations": len(rows),
        "same_owner_duplicate_rejected": True,
        "cross_owner_cancel_rejected": True,
        "concurrent_claim_order_verified": True,
        "waiting_holds_no_transaction_lock": True,
        "ready_expiry_zero_fee_verified": True,
        "saved_originals_unchanged": True,
        "final_spent_held_active_ready_waiting": counts(),
        "live_calls": 0,
        "production_sql": 0,
        "scope": "restricted SQL tickets and undispatched root reservations",
        "not_claimed": [
            "hosted sustained capacity",
            "real model latency",
            "new translation/strategy publication",
            "production SLA",
        ],
    }
    (output / "fairness-results.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(receipt), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.queue_fairness_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output)


if __name__ == "__main__":
    main()
