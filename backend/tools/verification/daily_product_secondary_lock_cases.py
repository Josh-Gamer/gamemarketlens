"""Observed PostgreSQL row ordering during model completion; synthetic only."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from tools.verification.native_identity_pg import snapshot_data


def source(resources, proofs, output):
    from uuid import uuid4

    from game_market_intel.storage.postgresql.unit_of_work import (
        PostgresqlAuthenticatedPersistenceUnitOfWork,
    )

    admin, runtime, *_, owners = resources
    owner, proof = owners[0], proofs[0]
    with admin.connect() as c:
        trial = c.scalar(
            text(
                "SELECT trial_id FROM gmi.private_research_members "
                "WHERE owner_user_id=:o ORDER BY trial_id LIMIT 1"
            ),
            {"o": owner},
        )
    assert trial is not None
    before = snapshot_data(admin)
    started = Event()
    worker_pid = []

    def mark(connection, cursor, statement, parameters, ctx, many):
        if statement.startswith("SELECT gmi.research_trial_discovery_command("):
            worker_pid.append(
                connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            )
            started.set()

    def discover():
        with (
            authorization_scope(proof),
            PostgresqlAuthenticatedPersistenceUnitOfWork(
                runtime.factories.authenticated, owner_user_id=owner
            ) as u,
        ):
            assert u._session.scalar(text("SHOW lock_timeout")) == "1s"
            assert u._session.scalar(text("SHOW statement_timeout")) == "5s"
            result = u.research_trial.command(
                trial,
                "discovery",
                "begin",
                {
                    "operation": uuid4(),
                    "permit": None,
                    "key": None,
                    "bytes": None,
                    "failed": None,
                },
            )
            assert result == {"outcome": "admitted"}
            u.rollback()

    outcome = {"provider_calls": 0, "production_sql": 0}
    event.listen(runtime.authenticated_engine, "before_cursor_execute", mark)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            with admin.begin() as c:
                c.execute(
                    text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
                    {"o": owner},
                )
                future = pool.submit(discover)
                assert started.wait(5), "Discovery did not reach its command."
                deadline = monotonic() + 0.75
                while not c.scalar(
                    text("SELECT pg_backend_pid()=ANY(pg_blocking_pids(:pid))"),
                    {"pid": worker_pid[0]},
                ):
                    assert monotonic() < deadline, "Discovery did not wait on owner."
                    sleep(0.01)
                try:
                    with c.begin_nested():
                        # Publication first authorizes/locks the owner, then
                        # joint_source_command takes this shared trial row.
                        c.execute(
                            text(
                                "SELECT trial_id FROM gmi.research_trials "
                                "WHERE trial_id=:t FOR SHARE NOWAIT"
                            ),
                            {"t": trial},
                        )
                    outcome["publication_trial_available_while_discovery_waits"] = True
                except DBAPIError as error:
                    outcome["publication_trial_available_while_discovery_waits"] = False
                    outcome["sqlstate"] = error.orig.sqlstate
            future.result(timeout=5)
    finally:
        event.remove(runtime.authenticated_engine, "before_cursor_execute", mark)
        (output / "daily-source-lock.json").write_text(
            json.dumps(outcome, indent=2) + "\n", encoding="utf-8"
        )
    assert snapshot_data(admin) == before
    assert outcome["publication_trial_available_while_discovery_waits"], outcome
    print(json.dumps(outcome), flush=True)


def completion(resources, proof, factory, original, operation, policy, context, output):
    admin, runtime, *_ = resources
    owner = proof.owner
    before = snapshot_data(admin)
    started = Event()
    worker_pid = []

    def mark(connection, cursor, statement, parameters, ctx, many):
        if statement.startswith("SELECT gmi.lock_daily_product_execution("):
            if not worker_pid:
                worker_pid.append(
                    connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
                )
                started.set()

    def settle():
        with authorization_scope(proof), completion_scope(True), factory(owner) as u:
            u.daily_products.lock_execution()
            result = u.report_translation.command(
                original.report_id,
                operation,
                "settle",
                binding=original,
                policy=policy,
                amount=0,
            )
            assert result.receipt.progress == "settled"
            u.daily_products.settle_bound(
                context, "translation", operation, "translation", 0
            )
            # Roll back the probe, including fee and product events. The original
            # dispatch remains available for the independent abandonment case.
            u.rollback()

    outcome = {"provider_calls": 0, "production_sql": 0}
    event.listen(runtime.authenticated_engine, "before_cursor_execute", mark)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            with admin.begin() as c:
                c.execute(
                    text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
                    {"o": owner},
                )
                future = pool.submit(settle)
                assert started.wait(5), "Completion did not reach its lock boundary."
                deadline = monotonic() + 0.75
                while not c.scalar(
                    text("SELECT pg_backend_pid()=ANY(pg_blocking_pids(:pid))"),
                    {"pid": worker_pid[0]},
                ):
                    assert monotonic() < deadline, "Completion did not wait on owner."
                    sleep(0.01)
                try:
                    with c.begin_nested():
                        c.execute(
                            text(
                                "SELECT report_id FROM gmi.automatic_reports "
                                "WHERE owner_user_id=:o AND report_id=:r "
                                "FOR UPDATE NOWAIT"
                            ),
                            {"o": owner, "r": original.report_id},
                        )
                    outcome["report_available_while_completion_waits_for_owner"] = True
                except DBAPIError as error:
                    outcome["report_available_while_completion_waits_for_owner"] = False
                    outcome["sqlstate"] = error.orig.sqlstate
            future.result(timeout=5)
    finally:
        event.remove(runtime.authenticated_engine, "before_cursor_execute", mark)
        (output / "daily-completion-lock.json").write_text(
            json.dumps(outcome, indent=2) + "\n", encoding="utf-8"
        )
    assert snapshot_data(admin) == before
    assert outcome["report_available_while_completion_waits_for_owner"], outcome
    print(json.dumps(outcome), flush=True)
