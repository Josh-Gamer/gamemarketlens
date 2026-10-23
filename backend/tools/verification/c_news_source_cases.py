"""Shared news queue proof with a seeded journal, not registration acceptance.

The preceding root/B/checkpoint is produced by its real restricted interfaces.
Only the C journal is a private synthetic fixture: its automatic binding guard
is still absent and must continue to refuse dispatch. No provider is called.
"""

import json
import time
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.automatic_collection import canonical
from tools.verification.c_phase_handoff_cases import ACCOUNTING, denied
from tools.verification.competition_store_cases import QUEUE
from tools.verification.product_job_execution_cases import LEASE

PARENT = text("SELECT gmi.source_parent_deadline(:owner,:run,'report')")
SOURCE = text("SELECT gmi.require_product_job_source(:owner,:run,:family)")
ROWS = text("SELECT count(*) FROM gmi.source_turns WHERE operation_id=:run")


def verify(c, p, captured, checkpoint):
    accounting = c.execute(ACCOUNTING, p).one()
    now = c.scalar(text("SELECT clock_timestamp()"))
    binding = captured.prepare(
        ProductExecutionContext(
            p["owner"], p["request"], captured.execution.request_sha256
        ),
        captured.execution.policy,
        now=now,
        started_at=checkpoint.current.started_at,
    )
    assert binding.plan is not None and len(binding.plan.sources) == 1
    receipt = NewsCollectionReceipt(
        source_sha256=fingerprint(binding.plan.sources[0].model_dump(mode="json")),
        updated_at=binding.created_at,
    )
    run = uuid4()
    args = p | dict(run=run, family="news")
    denied(c, SOURCE, args, "News source parent unavailable")
    with c.begin_nested() as seeded:
        c.execute(
            text(
                "INSERT INTO gmi.news_collection_runs(run_id,owner_user_id,attempt_id,"
                "request_sha256,report_id,original_sha256,execution_sha256,binding_content,"
                "binding_sha256,binding,collection_receipts,session_id,credential_digest,"
                "session_policy,created_at,updated_at,source_deadline_at) "
                "SELECT :run,j.owner_user_id,j.request_id,j.request_sha256,"
                ":report,:original,:execution,:content,:hash,CAST(:binding AS jsonb),"
                "CAST(:receipts AS jsonb),j.session_id,j.credential_digest,"
                "j.session_policy,:created,:stamp,:cutoff FROM gmi.product_jobs j "
                "WHERE j.owner_user_id=:owner AND j.request_id=:request"
            ),
            args
            | dict(
                report=binding.original.report_id,
                original=binding.original.content_sha256,
                execution=binding.execution_sha256,
                content=canonical(binding),
                hash=binding.sha256,
                binding=binding.model_dump_json(),
                receipts=json.dumps([receipt.model_dump(mode="json")]),
                created=binding.created_at,
                stamp=now,
                cutoff=binding.created_at + timedelta(seconds=98),
            ),
        )
        expected = binding.created_at + timedelta(seconds=98)
        assert c.scalar(PARENT, args) == expected
        assert c.scalar(SOURCE, args) is True
        assert c.scalar(SOURCE, args | dict(family="report")) is True
        denied(c, SOURCE, args | dict(family="joint"), "News source parent unavailable")
        denied(c, SOURCE, args | dict(owner=uuid4()), "Product source context")
        for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
            with c.begin_nested() as stale:
                c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
                denied(c, SOURCE, args, "execution lease")
                stale.rollback()
        queue = dict(
            o=p["owner"],
            run=run,
            ticket=uuid4(),
            provider="steam",
            step="news-0",
            action="enter",
            remaining=98000,
        )
        for change in (
            dict(step="news-1"),
            dict(step="news-6"),
            dict(step="steam_store"),
            dict(provider="itad"),
        ):
            denied(c, QUEUE, queue | change, "News source step unavailable")
            assert c.scalar(ROWS, args) == 0
        assert (
            c.scalar(QUEUE, queue | dict(remaining=7000))["outcome"]
            == "source_budget_insufficient"
        )
        assert c.scalar(ROWS, args) == 0
        assert c.scalar(QUEUE, queue)["outcome"] == "running"
        row = c.execute(
            text(
                "SELECT service_seconds,parent_deadline,lease_until "
                "FROM gmi.source_turns WHERE request_id=:ticket"
            ),
            queue,
        ).one()
        assert row.service_seconds == 8 and row.parent_deadline == expected
        assert row.lease_until <= expected
        assert c.scalar(PARENT, args) == expected
        # Queue admission is not dispatch authority. The not-yet-implemented
        # binding guard stays mandatory; never install a permissive test stub.
        denied(
            c,
            text(
                "SELECT gmi.news_collection_command("
                ":owner,:run,:hash,1,'dispatch',0,NULL)"
            ),
            args | dict(hash=binding.sha256),
            "News dispatch binding unavailable",
        )
        assert (
            c.scalar(
                text(
                    "SELECT collection_receipts->0->>'state' "
                    "FROM gmi.news_collection_runs WHERE run_id=:run"
                ),
                args,
            )
            == "reserved"
        )
        with c.begin_nested() as stale:
            c.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(p["fence"])))
            denied(c, SOURCE, args, "execution lease")
            assert c.scalar(QUEUE, queue | dict(action="cancel"))["outcome"] == "closed"
            stale.rollback()
        expiry_results = []
        if captured.execution.budget.profiles == 1:
            c.execute(
                text("SELECT set_config('app.source_turn_id',:ticket,true)"),
                dict(ticket=str(queue["ticket"])),
            )
            dispatch = text(
                "SELECT gmi.source_dispatch_guard("
                ":owner,:run,'steam','report','news-0',false)"
            )
            c.execute(dispatch, args)
            # Let the real eight-second lease expire; no longer timeout, fake
            # receipt or replacement clock can manufacture this observation.
            left = c.scalar(
                text("SELECT greatest(0,extract(epoch FROM :until-clock_timestamp()))"),
                dict(until=row.lease_until),
            )
            assert 0 <= left <= 8
            time.sleep(float(left) + 0.05)
            denied(c, dispatch, args, "Source dispatch turn expired")
            assert (
                c.scalar(QUEUE, queue | dict(action="claim"))["outcome"]
                == "source_wait_expired"
            )
            assert c.scalar(PARENT, args) == expected
            c.execute(text("SELECT set_config('app.source_turn_id','',true)"))
            expiry_results.append(
                "real eight-second source lease expires; claim cannot renew or dispatch"
            )
        assert c.scalar(QUEUE, queue | dict(action="finish"))["outcome"] == "closed"
        assert (
            c.scalar(QUEUE, queue | dict(ticket=uuid4()))["outcome"]
            == "source_queue_duplicate"
        )
        assert c.execute(ACCOUNTING, p).one() == accounting
        seeded.rollback()
    assert c.scalar(ROWS, args) == 0
    assert c.execute(ACCOUNTING, p).one() == accounting
    return [
        *expiry_results,
        "seeded C journal uses original news phase and 98-second fixed source deadline",
        "shared queue uses eight-second Steam service; too-short wait creates no turn",
        "wrong owner/family/worker/fence/provider/step rejected without queue mutation",
        "lost execution permits cleanup only; duplicate step cannot redispatch",
        "missing binding guard remains fail-closed; no dispatch or fee change",
        "source-only seeded fixture rolled back; registration/full C remain unverified",
    ]
