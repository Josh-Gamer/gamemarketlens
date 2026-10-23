"""Known source failure and independent history progress through real queue gates."""

import json
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from tools.verification.competition_store_cases import COMMAND, QUEUE


def settle(c, p, receipt, call, *, provider, step, status):
    ticket = uuid4()
    args = dict(
        o=p["owner"],
        ticket=ticket,
        run=receipt.run_id,
        provider=provider,
        step=step,
        action="enter",
        remaining=114000 if provider == "igdb" else 102000,
    )
    assert c.scalar(QUEUE, args)["outcome"] == "running"
    c.execute(
        text("SELECT set_config('app.source_turn_id',:t,true)"), dict(t=str(ticket))
    )
    command = dict(
        o=p["owner"],
        r=receipt.report_id,
        run=receipt.run_id,
        stage=call,
        binding=receipt.binding_sha256,
        plan=receipt.plan.model_dump_json(),
        payload=None,
    )
    c.scalar(COMMAND, command | dict(action="source_dispatch"))
    observation = json.dumps(
        dict(status_code=status, received_bytes=0, body_complete=True, elapsed_ms=1)
    ).encode()
    c.scalar(COMMAND, command | dict(action="source_return", payload=observation))
    result = AutomaticCollectionRun.model_validate_json(
        json.dumps(c.scalar(COMMAND, command | dict(action="source_settle")))
    )
    assert c.scalar(QUEUE, args | dict(action="finish"))["outcome"] == "closed"
    c.execute(text("SELECT set_config('app.source_turn_id','',true)"))
    saved = next(row for row in result.collection_receipts if row.call.call_id == call)
    assert saved.state == "settled" and saved.spent_usd_nano == 0
    assert saved.observation.status_code == status
    return result
