"""Exact settled observation lookup for a separately approved historical read."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import LiteralString

import psycopg

from game_market_intel.research_reports.quality_pair.core import MODEL
from game_market_intel.research_reports.quality_pair.coverage_manifest import SAMPLES
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256
from game_market_intel.services.experiment_archive import _ORDER, Settled
from tools.database_diagnostics import Denied, Role
from tools.database_plan import digest
from tools.database_readback import (
    _AUDIT,
    _MARKER,
    _REVISION,
    _SESSION,
    CONTRACT,
    REVISION,
)
from tools.database_resolution import ResolutionChannel
from tools.database_session import Permit, _address, _open
from tools.project_credentials import _use

_QUERY: LiteralString = """
WITH subject AS (
 SELECT r.owner_user_id,r.report_id,a.sha256,r.safe_operation_metadata->>'run_id' AS run
 FROM gmi.automatic_reports r
 JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
 WHERE encode(sha256(convert_to(r.owner_user_id::text,'UTF8')),'hex')=%s
   AND r.report_id=%s AND r.lifecycle_state='active'
   AND r.report_family='joint_game_evidence'
   AND a.artifact_kind='json' AND a.sha256=%s
), steps(owner_user_id,operation_id,kind,stage,slot,cost,nano) AS (
 SELECT o.owner_user_id,o.operation_id,'research',p.stage,p.n,o.policy,
        CASE p.n WHEN 1 THEN o.extraction_spent ELSE o.synthesis_spent END
 FROM subject r JOIN gmi.research_cost_operations o USING(owner_user_id)
 CROSS JOIN (VALUES ('extraction',1),('synthesis',2)) p(stage,n)
 WHERE o.operation_id::text=r.run AND o.closed AND o.extraction_state='settled'
   AND o.synthesis_state='settled'
 UNION ALL
 SELECT s.owner_user_id,s.run_id,'strategy',p.stage,p.n,s.plan->'cost',
        CASE p.n WHEN 3 THEN s.synthesis_spent ELSE s.review_spent END
 FROM subject r JOIN gmi.strategy_attempts s USING(owner_user_id,report_id)
 JOIN gmi.strategy_inputs i USING(owner_user_id,report_id,run_id)
 JOIN gmi.strategy_artifacts a USING(owner_user_id,run_id)
 CROSS JOIN (VALUES ('extraction',3),('synthesis',4)) p(stage,n)
 WHERE s.state='completed' AND s.synthesis_state='settled' AND s.review_state='settled'
   AND i.original_sha256=r.sha256 AND s.artifact_sha256=a.sha256 AND a.sha256=%s
 UNION ALL
 SELECT v.owner_user_id,v.attempt_id,'translation','translation',p.n,
        v.policy,v.settled_usd_nano
 FROM subject r JOIN gmi.report_translation_attempts v USING(owner_user_id,report_id)
 JOIN (VALUES ('en',5),('zh-CN',6),('zh-TW',7)) p(lang,n)
   ON p.lang=v.binding->>'language'
 WHERE v.progress='completed' AND v.slot_released AND v.artifact_sha256=%s
   AND v.binding->>'owner_user_id'=r.owner_user_id::text
   AND v.binding->>'report_id'=r.report_id AND v.binding->>'canonical_sha256'=r.sha256
)
SELECT s.cost,s.nano,m.observation
FROM steps s JOIN gmi.model_executions m USING(owner_user_id,operation_id,kind,stage)
WHERE s.slot=%s AND m.remote_status='completed' AND m.response_id IS NOT NULL
  AND m.observation->>'status'=m.remote_status AND m.observation->'binding'=m.binding
  AND m.observation->>'response_id'=m.response_id AND s.nano IS NOT NULL
  AND m.binding->>'operation_id'=m.operation_id::text AND m.binding->>'stage'=m.stage
LIMIT 2
"""


async def _lookup(
    db: psycopg.AsyncConnection[tuple[object, ...]],
    subject: int,
    ordinal: int,
    edition: str | None,
    pin: str,
) -> Settled:
    async def require(sql: LiteralString, *params: object) -> None:
        cursor = await db.execute(sql, params)
        if await cursor.fetchall() != [(True,)]:
            raise Denied

    await db.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
    await require(_SESSION, db.info.dbname, db.info.user)
    await require(_AUDIT)
    await require(_MARKER, CONTRACT)
    await require(_REVISION, REVISION)
    sample = SAMPLES[subject - 1]
    cursor = await db.execute(
        _QUERY,
        (
            OWNER_SHA256,
            sample.report,
            sample.original,
            sample.analysis,
            edition,
            ordinal,
        ),
    )
    rows = await cursor.fetchall()
    await db.execute("ROLLBACK")
    if (
        db.info.transaction_status != psycopg.pq.TransactionStatus.IDLE
        or len(rows) != 1
    ):
        raise Denied
    policy, amount, obs = rows[0]
    source, stage = _ORDER[ordinal - 1]
    row = Settled.model_validate_json(
        json.dumps(
            dict(source=source, remote=obs, policy=policy, nano=amount), allow_nan=False
        )
    )
    remote = row.remote
    if (
        digest(row.model_dump(mode="json")) != pin
        or remote.status != "completed"
        or remote.binding.stage != stage
        or not remote.binding.operation_id.int
        or row.policy.synthetic
        or row.policy.model != MODEL
        or remote.binding.model != MODEL
        or row.nano > row.policy.reserve(stage)
    ):
        raise Denied
    row.policy.check_execution()
    return row


async def _binding(
    permit: Permit,
    subject: int,
    ordinal: int,
    edition: str | None,
    pin: str,
    check: Callable[[], None],
    resolution: ResolutionChannel | None = None,
) -> Settled:
    """Only called inside the restricted historical ticket."""
    target = permit.target
    check()
    if (
        permit.role is not Role.OWNER
        or permit.remaining() <= permit.wait
        or psycopg.pq.version() < 180000
    ):
        raise Denied
    async with asyncio.timeout(permit.remaining()):
        until = asyncio.get_running_loop().time() + permit.wait
        async with asyncio.timeout_at(until):
            address = await _address(target.host, "neon-production", resolution)
            check()
            with _use(target, Role.OWNER) as password:
                if (
                    asyncio.get_running_loop().time() >= until
                    or permit.remaining() <= 0
                ):
                    raise TimeoutError
                db = await _open(permit, address, password)
        try:
            check()
            info = db.info
            if (
                not db.pgconn.ssl_in_use
                or info.host != target.host
                or info.hostaddr != address
                or info.port != 5432
                or info.dbname != target.database
                or info.user != target.owner
                or info.transaction_status != psycopg.pq.TransactionStatus.IDLE
            ):
                raise Denied
            return await _lookup(db, subject, ordinal, edition, pin)
        finally:
            await db.close()
