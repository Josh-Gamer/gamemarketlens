"""SC50 source-wait observation expiry: actual SQL and ordinary worker recovery."""

from __future__ import annotations

import argparse
import asyncio
import os
import traceback
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.product_job_claim import ProductJobVerification
from game_market_intel.storage.postgresql.official_web_wait_store import (
    PostgresqlOfficialWebWaitStore,
)
from game_market_intel.storage.postgresql.product_job_worker import (
    PostgresqlProductJobWorkerStore,
)
from tools.verification.event_product_install_postgresql import save
from tools.verification.official_web_wait_pipeline import workflow
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.product_queue_refresh_cases import expire
from tools.verification.product_status_read_recovery import StatusReadRecovery
from tools.verification.r6_browser_database import database

CLAIM = text("SELECT gmi.claim_product_job(:worker)")
LOOKUP = text("SELECT gmi.claim_official_web_accounting_lookup(:worker)")
WAIT = text(
    "SELECT j.request_id,j.session_id FROM gmi.product_jobs j "
    "WHERE j.owner_user_id=:owner "
    "AND gmi.official_web_accounting_wait_active(j)"
)


def protected_rows(connection, owner):
    """Independent typed database projection; never infer absent fields as zero."""
    job = connection.execute(
        text(
            "SELECT owner_user_id,request_id,request_sha256,session_id,"
            "credential_digest,session_policy,session_deadline,execution_deadline,"
            "wait_deadline,fence,worker_id,execution_checkpoint_content "
            "FROM gmi.product_jobs WHERE owner_user_id=:owner"
        ),
        dict(owner=owner),
    ).one()
    rows = [tuple(job)]
    for table in (
        "official_web_accounting_waits",
        "official_web_accounting_lookups",
        "daily_product_attempts",
        "daily_product_days",
        "daily_product_operations",
        "research_cost_operations",
        "official_web_collection_records",
        "application_sessions",
    ):
        # The exact table names below are fixed proof-owned synthetic inventory.
        key = "user_id" if table == "application_sessions" else "owner_user_id"
        rows.append(
            connection.execute(
                text(
                    f"SELECT to_jsonb(t) FROM gmi.{table} t WHERE {key}=:owner "
                    "ORDER BY to_jsonb(t)::text"
                ),
                dict(owner=owner),
            )
            .scalars()
            .all()
        )
    rows.append(
        connection.execute(
            text("SELECT to_jsonb(c) FROM gmi.research_cost_control c")
        ).all()
    )
    return rows


def rollback_cases(admin, owner):
    cases = []
    with admin.connect() as c:
        c.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
        baseline = protected_rows(c, owner)
        for scenario in ("stale_observation", "revoked_session", "cancelled"):
            point = c.begin_nested()
            row = c.execute(WAIT, dict(owner=owner)).one()
            if scenario == "revoked_session":
                c.execute(
                    text(
                        "UPDATE gmi.application_sessions "
                        "SET revoked_at=clock_timestamp() "
                        "WHERE session_id=:session"
                    ),
                    dict(session=row.session_id),
                )
            elif scenario == "cancelled":
                c.execute(
                    text(
                        "SELECT set_config('app.current_user_id',"
                        "owner_user_id::text,true),"
                        "set_config('app.password_session_id',session_id::text,true),"
                        "set_config('app.password_credential_digest',"
                        "encode(credential_digest,'hex'),true),"
                        "set_config('app.password_policy_version',session_policy,true),"
                        "set_config('app.password_deadline',"
                        "session_deadline::text,true) "
                        "FROM gmi.product_jobs WHERE owner_user_id=:owner "
                        "AND request_id=:request"
                    ),
                    dict(owner=owner, request=row.request_id),
                )
                c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
                cancelled = c.scalar(
                    text("SELECT gmi.cancel_product_job(:owner,:request)"),
                    dict(owner=owner, request=row.request_id),
                )
                assert cancelled["cancellation_requested_at"] is not None
            else:
                expire(c, owner)
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert c.scalar(LOOKUP, dict(worker=uuid4())) is None
            candidate = c.scalar(CLAIM, dict(worker=uuid4()))
            if scenario == "stale_observation":
                parsed = ProductJobVerification.decode(
                    candidate, now=c.scalar(text("SELECT clock_timestamp()"))
                )
                assert parsed.request_id == row.request_id
                assert parsed.authorization.session == row.session_id
                assert not hasattr(parsed, "lease")
                assert c.scalar(CLAIM, dict(worker=uuid4())) is None
            else:
                assert candidate is None
            c.exec_driver_sql("RESET ROLE")
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.official_web_accounting_lookups "
                        "WHERE owner_user_id=:owner"
                    ),
                    dict(owner=owner),
                )
                == 0
            )
            point.rollback()
            assert protected_rows(c, owner) == baseline
            cases.append(scenario)
        c.rollback()
    return cases


def verify(resources, output, *, status_read_conflict=False):
    admin, _runtime, *_rest, owners = resources
    owner = owners[1]
    state = dict(
        injected=False, faults_done=False, verified=False, candidates=0, resumes=0
    )
    cases = []
    baseline = []
    read_recovery = (
        StatusReadRecovery(
            admin, owner, output, lambda: state["verified"], protected_rows
        )
        if status_read_conflict
        else None
    )
    claim_original = PostgresqlProductJobWorkerStore.claim
    resume_original = PostgresqlProductJobWorkerStore.resume_verified
    lookup_original = PostgresqlOfficialWebWaitStore.claim

    from game_market_intel.api.bff_direct_research_http import _service_failure

    def http_failure(error, **kwargs):
        chain = []
        current = error
        while current is not None and len(chain) < 8:
            chain.append(
                dict(
                    error=type(current).__name__,
                    frames=[
                        (Path(f.filename).name, f.lineno, f.name)
                        for f in traceback.extract_tb(current.__traceback__)
                    ],
                )
            )
            current = current.__cause__ or current.__context__
        save(output, "http-failure-diagnostic.json", chain)
        return _service_failure(error, **kwargs)

    def lookup(store, worker):
        # Simulated receipt availability is held until the real worker completes
        # verification. No authority, timeout or paid source call is fabricated.
        if not state["verified"] or (
            read_recovery is not None and not read_recovery.completed
        ):
            return None
        return lookup_original(store, worker)

    def inject():
        with admin.connect() as c:
            waiting = c.execute(WAIT, dict(owner=owner)).first()
        if waiting is None:
            return False
        state["injected"] = True
        cases.extend(rollback_cases(admin, owner))
        save(output, "rollback-cases.json", cases)
        with admin.begin() as c:
            baseline.extend(protected_rows(c, owner))
            expire(c, owner)
        state["faults_done"] = True
        return True

    async def before_status_read():
        if state["injected"]:
            return
        if await asyncio.to_thread(inject):
            # Administrative rollback faults are not ordinary product traffic.
            # Keep HTTP reads out of that transaction and let the real background
            # worker alone refresh; do not let an HTTP auth refresh mask it.
            async with asyncio.timeout(10):
                while not state["verified"]:
                    await asyncio.sleep(0.05)

    def claim(store, worker):
        if (state["injected"] and not state["faults_done"]) or (
            read_recovery is not None and read_recovery.holding
        ):
            return None
        candidate = claim_original(store, worker)
        if isinstance(candidate, ProductJobVerification):
            assert state["faults_done"]
            assert candidate.authorization.owner == owner
            state["candidates"] += 1
        return candidate

    def resume(store, candidate):
        result = resume_original(store, candidate)
        assert result is not None and result.state == "recovering"
        assert resume_original(store, candidate) is None
        with admin.connect() as c:
            assert protected_rows(c, owner) == baseline
            assert (
                c.scalar(
                    text(
                        "SELECT gmi.product_job_authorization_state(j,false) "
                        "FROM gmi.product_jobs j WHERE owner_user_id=:owner"
                    ),
                    dict(owner=owner),
                )
                == "authorized"
            )
            # Fresh password observation still grants no execution during wait.
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert c.scalar(CLAIM, dict(worker=uuid4())) is None
        state["resumes"] += 1
        state["verified"] = True
        save(
            output,
            "refresh-readback.json",
            dict(
                passed=True,
                ordinary_worker=dict(state),
                protected_rows_unchanged=True,
                duplicate_resume_refused=True,
                active_wait_execution_refused=True,
            ),
        )
        return result

    with (
        patch(
            "game_market_intel.api.bff_direct_research_http._service_failure",
            http_failure,
        ),
        patch.object(PostgresqlProductJobWorkerStore, "claim", claim),
        patch.object(PostgresqlProductJobWorkerStore, "resume_verified", resume),
        patch.object(PostgresqlOfficialWebWaitStore, "claim", lookup),
    ):
        workflow(
            resources,
            output,
            wait_verification=True,
            expect_verification_refresh=True,
            before_status_read=before_status_read,
            status_request=read_recovery,
        )
    if read_recovery is not None:
        read_recovery.verify()
    assert state == dict(
        injected=True, faults_done=True, verified=True, candidates=1, resumes=1
    )
    save(
        output,
        "verification-result.json",
        dict(
            passed=True,
            rollback_cases=cases,
            ordinary_worker=state,
            explicit_status_read_recovery=status_read_conflict,
            http_reads_during_administrative_faults="withheld",
            session_and_execution_clocks_unchanged=True,
            fees_and_journals_unchanged=True,
            duplicate_resume_refused=True,
            execution_blocked_until_receipts=True,
            paid_recollection=False,
            live_calls=0,
            production_changes=0,
        ),
    )


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--status-read-conflict", action="store_true")
    args = parser.parse_args()
    assert_canonical_offline_child_environment(
        os.environ, Path(__file__).resolve().parents[2]
    )
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output, status_read_conflict=args.status_read_conflict)


if __name__ == "__main__":
    main()
