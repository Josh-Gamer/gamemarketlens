"""Real restricted history outcomes; every synthetic attempt is rolled back."""

import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from tools.verification.competition_store_cases import COMMAND, QUEUE
from tools.verification.product_job_execution_cases import LEASE


def verify(c, p, receipt):
    command = dict(
        o=p["owner"],
        r=receipt.report_id,
        run=receipt.run_id,
        stage="history-0",
        binding=receipt.binding_sha256,
        plan=receipt.plan.model_dump_json(),
        payload=None,
    )

    def inspect():
        return c.scalar(COMMAND, command | dict(action="inspect", stage=None))

    def denied(changes):
        before = inspect()
        try:
            with c.begin_nested():
                c.scalar(COMMAND, command | changes)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Invalid history terminal accepted")
        assert inspect() == before

    def consumed(action):
        ticket = uuid4()
        queue = dict(
            o=p["owner"],
            ticket=ticket,
            run=receipt.run_id,
            provider="itad",
            step="competition-history-0",
            action="enter",
            remaining=102000,
        )
        assert c.scalar(QUEUE, queue)["outcome"] == "running"
        c.execute(
            text("SELECT set_config('app.source_turn_id',:t,true)"),
            dict(t=str(ticket)),
        )
        denied(dict(action=action))
        c.scalar(COMMAND, command | dict(action="source_dispatch"))
        dispatched = inspect()
        history = dispatched["collection_receipts"][-1]
        assert history["state"] == "dispatched"
        assert history["observation"] is history["spent_usd_nano"] is None
        for changes in (
            dict(action=action, o=uuid4()),
            dict(action=action, binding="0" * 64),
            dict(action=action, run=uuid4()),
            dict(action=action, stage=receipt.plan.calls[0].call_id),
            dict(action=action, payload=b"{}"),
            dict(action=action, plan=json.dumps({})),
        ):
            denied(changes)
        with c.begin_nested() as point:
            c.scalar(COMMAND, command | dict(action="fail", stage=None))
            assert inspect()["state"] == "uncertain"
            denied(dict(action=action))
            point.rollback()
        with c.begin_nested() as point:
            c.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(p["fence"] + 1)))
            # Existing completion authority may retain the exact consumed call
            # after lease loss. It cannot grant new dispatch or phase progress.
            late = c.scalar(COMMAND, command | dict(action=action))
            assert late["collection_receipts"][-1]["spent_usd_nano"] == 0
            denied(dict(action="source_dispatch"))
            try:
                with c.begin_nested():
                    c.scalar(QUEUE, queue | dict(ticket=uuid4(), action="enter"))
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001"
                assert "execution lease" in str(error.orig)
            else:
                raise AssertionError("Lost execution lease obtained a source turn")
            point.rollback()
        assert inspect() == dispatched
        result = AutomaticCollectionRun.model_validate_json(
            json.dumps(c.scalar(COMMAND, command | dict(action=action)))
        )
        row = result.collection_receipts[-1]
        expected = {
            "source_timeout": "transport_timeout",
            "source_failure": "transport_failure",
        }[action]
        assert row.state == expected and row.observation is None
        assert row.spent_usd_nano == 0 and row.call == receipt.plan.calls[-1]
        for replay in (action, "source_dispatch", "source_settle", "source_release"):
            denied(dict(action=replay))
        denied(
            dict(
                action="source_return",
                payload=json.dumps(
                    dict(
                        status_code=200,
                        received_bytes=0,
                        body_complete=True,
                        elapsed_ms=1,
                    )
                ).encode(),
            )
        )
        assert c.scalar(QUEUE, queue | dict(action="finish"))["outcome"] == "closed"
        c.execute(text("SELECT set_config('app.source_turn_id','',true)"))
        return result

    # Both classifications exercise real dispatch and immutable terminal guards.
    # Savepoint rollback is fixture isolation, never a production refund/retry.
    for action in ("source_timeout", "source_failure"):
        with c.begin_nested() as point:
            consumed(action)
            point.rollback()
    return consumed("source_timeout")
