"""Owner-only SC125 metadata snapshot. No artifact bytes, provider calls or writes."""

from __future__ import annotations

from typing import LiteralString

import psycopg

from game_market_intel.research_reports.quality_pair.coverage_manifest import (
    ROOT,
    SAMPLES,
)
from game_market_intel.research_reports.quality_pair.graph import LANGUAGES
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256
from tools.database_diagnostics import Denied, Role

BATCH = ROOT
CHECKS = (
    "original",
    "research_settled",
    "strategy_settled",
    "translations_settled",
    "upstream_observations",
    "control_observations",
    "unique_observations",
    "no_legacy_case",
    "closed_catalog",
)
type Inventory = tuple[tuple[bool, ...], ...]

# The manifest identifies the saved artifacts, not a grant to run its old plan.
# Check for observations only. Availability, provenance and reuse rights of
# response bodies must be independently established before admission.
_QUERY: LiteralString = """
WITH original AS (
 SELECT r.owner_user_id,r.report_id,a.sha256,r.safe_operation_metadata->>'run_id' AS run
 FROM gmi.automatic_reports r
 JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
 WHERE encode(sha256(convert_to(r.owner_user_id::text,'UTF8')),'hex')=%s
   AND r.report_id=%s AND r.lifecycle_state='active'
   AND r.report_family='joint_game_evidence'
   AND a.artifact_kind='json' AND a.sha256=%s
), research AS (
 SELECT o.owner_user_id,o.operation_id
 FROM original r JOIN gmi.research_cost_operations o USING(owner_user_id)
 WHERE o.operation_id::text=r.run AND o.closed
   AND o.extraction_state='settled' AND o.extraction_spent IS NOT NULL
   AND o.synthesis_state='settled' AND o.synthesis_spent IS NOT NULL
), strategy AS (
 SELECT s.owner_user_id,s.run_id
 FROM original r JOIN gmi.strategy_attempts s USING(owner_user_id,report_id)
 JOIN gmi.strategy_inputs i USING(owner_user_id,report_id,run_id)
 JOIN gmi.strategy_artifacts a USING(owner_user_id,run_id)
 WHERE s.state='completed' AND s.synthesis_state='settled' AND s.review_state='settled'
   AND s.synthesis_spent IS NOT NULL AND s.review_spent IS NOT NULL
   AND i.original_sha256=r.sha256 AND s.artifact_sha256=a.sha256 AND a.sha256=%s
), translations AS (
 SELECT t.owner_user_id,t.attempt_id,e.lang
 FROM original r JOIN gmi.report_translation_attempts v USING(owner_user_id,report_id)
 JOIN gmi.report_translation_artifacts t USING(owner_user_id,report_id,attempt_id)
 JOIN unnest(%s::text[],%s::text[]) e(lang,hash)
   ON e.lang=v.binding->>'language' AND e.hash=t.sha256
 WHERE v.progress='completed' AND v.settled_usd_nano IS NOT NULL
   AND t.sha256=v.artifact_sha256
), expected(owner_user_id,operation_id,kind,stage,shared) AS (
 SELECT owner_user_id,operation_id,'research',step,true
 FROM research CROSS JOIN (VALUES ('extraction'),('synthesis')) p(step)
 UNION ALL
 SELECT owner_user_id,run_id,'strategy',step,step='extraction'
 FROM strategy CROSS JOIN (VALUES ('extraction'),('synthesis')) p(step)
 UNION ALL
 SELECT owner_user_id,attempt_id,'translation','translation',false FROM translations
), observed AS (
 SELECT e.shared,m.response_id,m.binding->>'request_sha256' AS request,
        m.observation->>'response_sha256' AS response
 FROM expected e JOIN gmi.model_executions m
   USING(owner_user_id,operation_id,kind,stage)
 WHERE m.remote_status='completed' AND m.response_id IS NOT NULL
   AND m.observation->>'status'=m.remote_status AND m.observation->'binding'=m.binding
   AND m.observation->>'response_id'=m.response_id
   AND m.binding->>'operation_id'=m.operation_id::text AND m.binding->>'stage'=m.stage
   AND m.binding->>'request_sha256' ~ '^[0-9a-f]{64}$'
   AND m.observation->>'response_sha256' ~ '^[0-9a-f]{64}$'
)
SELECT (SELECT count(*)=1 FROM original),
       (SELECT count(*)=1 FROM research),
       (SELECT count(*)=1 FROM strategy),
       (SELECT count(*)=3 AND count(DISTINCT lang)=3 FROM translations),
       (SELECT count(*)=3 FROM observed WHERE shared),
       (SELECT count(*)=4 FROM observed WHERE NOT shared),
       (SELECT count(*)=7 AND count(DISTINCT response_id)=7
         AND count(DISTINCT request)=7 AND count(DISTINCT response)=7 FROM observed),
       EXISTS(SELECT FROM original) AND NOT EXISTS(
         SELECT FROM gmi.paired_followup_cases p JOIN original r
           ON p.owner_id=r.owner_user_id
         WHERE p.ordinal=ANY(%s::integer[]) OR p.operation_id=ANY(%s::uuid[])),
       NOT EXISTS(SELECT FROM pg_proc WHERE pronamespace='gmi'::regnamespace
         AND proname IN ('register_experiment_sample','decide_experiment_sample',
                         'lab_command'))
       AND NOT EXISTS(SELECT FROM pg_class WHERE relnamespace='gmi'::regnamespace
         AND relname IN ('experiment_samples','lab_runs','lab_events'))
"""


def checked(rows: Inventory, action: str = "archive") -> Inventory:
    if action == "origin":
        from tools.database_origin import ORIGIN_CHECKS

        width = len(ORIGIN_CHECKS)
    elif action == "archive":
        width = len(CHECKS)
    else:
        raise Denied
    if (
        type(rows) is not tuple
        or len(rows) != 2
        or any(
            type(row) is not tuple
            or len(row) != width
            or any(type(value) is not bool for value in row)
            for row in rows
        )
    ):
        raise Denied
    return rows


async def inspect_archive(
    db: psycopg.AsyncConnection[tuple[object, ...]], role: Role
) -> Inventory:
    if role is not Role.OWNER:
        raise Denied
    result: list[tuple[bool, ...]] = []
    for spec in SAMPLES:
        cursor = await db.execute(
            _QUERY,
            (
                OWNER_SHA256,
                spec.report,
                spec.original,
                spec.analysis,
                list(LANGUAGES),
                list(spec.translations),
                [n.ordinal for n in spec.nodes],
                [n.operation for n in spec.nodes],
            ),
        )
        rows = await cursor.fetchall()
        if len(rows) != 1 or type(rows[0]) is not tuple:
            raise Denied
        row: list[bool] = []
        for flag in rows[0]:
            if type(flag) is not bool:
                raise Denied
            row.append(flag)
        result.append(tuple(row))
    return checked(tuple(result))
