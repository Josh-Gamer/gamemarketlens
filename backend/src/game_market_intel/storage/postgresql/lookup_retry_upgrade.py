"""SC150. One independently bound successor for a cancelled lookup.

Keep the global unknown fence and every occupation intact. Only the two
study checks consider the single gap named in the approved packet.
"""

from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_TURN_SECONDS,
)
from game_market_intel.storage.postgresql import (
    closed_web_fee_schedule,
    evaluation_lane,
    evaluation_native_fences,
    evaluation_prefix,
    intake_upgrade,
    lookup_history,
    sealed_pair_catalog,
    sealed_pair_gateway,
    sealed_pair_history,
    sealed_pair_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v150-lookup-retry"
_UNKNOWN = "evaluation_lookup_unknown(uuid,text,uuid)"

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN lookup_retry boolean NOT NULL DEFAULT false
        CHECK (NOT lookup_retry OR sealed_pair),
    DROP CONSTRAINT evaluation_drafts_sealed_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_sealed_third_key,
    ADD CONSTRAINT evaluation_drafts_lookup_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,
               reviewed,verified12,rechecked19,sealed_pair,lookup_retry),
    ADD CONSTRAINT evaluation_drafts_lookup_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,
               reviewed,verified12,rechecked19,sealed_pair,lookup_retry)
"""


def _inventory(original: str, retry: str) -> str:
    # Same canonical, sorted UUID list as the independent read. Includes
    # the missing response. The earlier eight always belong to the sealed pair.
    return f"""(
        SELECT encode(sha256(convert_to('['||
            string_agg('"'||c.permit::text||'"',',' ORDER BY c.permit)||']',
            'UTF8')),'hex')
        FROM gmi.evaluation_source_calls c
        WHERE c.sample={original} OR c.sample::text={retry}
        HAVING count(*)=CASE WHEN {retry} IS NULL THEN 8 ELSE 14 END)"""


_ELIGIBLE = lookup_history.eligible(
    "p_owner", "b.trial_id", "new_plan.study", "interrupted.permit"
)
_RETRY = "fresh#>>'{continuation,lookup_retry,sample}'"
_PERMIT = "fresh#>>'{continuation,lookup_retry,permit}'"
_HISTORY = (
    replace_once(
        sealed_pair_history.HISTORY,
        "ARRAY['ticket','terms','allocation','until','sealed']",
        "ARRAY['ticket','terms','allocation','until','sealed','lookup_retry']",
    )
    + f"""
    AND (NOT (fresh->'continuation' ? 'lookup_retry') OR (
        fresh#>>'{{continuation,lookup_retry,history}}'={_inventory("w.sample", _RETRY)}
        AND EXISTS (
            SELECT FROM gmi.evaluation_source_calls interrupted
            WHERE interrupted.permit::text={_PERMIT}
            AND {_ELIGIBLE}
        )))
"""
)
# The external reader also checks SC149 before migration. Its parser must
# resolve both aliases even when the old packet has no lookup_retry member.
_READER = _HISTORY
for _alias in ("cited", "used"):
    _READER = replace_once(
        _READER,
        f"{_alias}.lookup_retry",
        f"coalesce((to_jsonb({_alias})->>'lookup_retry')::boolean,false)",
    )
HISTORY_QUERY = replace_once(
    sealed_pair_history.HISTORY_QUERY, sealed_pair_history.HISTORY, _READER
)


def _marker(sql: str) -> str:
    return replace_once(sql, sealed_pair_upgrade.CONTRACT, CONTRACT)


def _credit(sql: str) -> str:
    return replace_once(sql, sealed_pair_history.HISTORY, _HISTORY)


def _link(sql: str) -> str:
    retry = "(wire->'continuation' ? 'lookup_retry')"
    sql = replace_once(
        _credit(sql),
        "d.predecessor=prior.predecessor AND d.sealed_pair)",
        "d.predecessor=prior.predecessor AND d.sealed_pair\n"
        f"              AND (d.lookup_retry OR NOT {retry}))",
    )
    sql = replace_once(
        sql,
        "reviewed,verified12,rechecked19,sealed_pair)",
        "reviewed,verified12,rechecked19,sealed_pair,lookup_retry)",
    )
    values = "stamp,p_expires," + "true," * 7 + "true"
    return replace_once(sql, values + ");", values + f",{retry});")


def _frames(sql: str) -> str:
    old = """(
        SELECT encode(sha256(convert_to('['||
            string_agg('"'||c.permit::text||'"',',' ORDER BY c.permit)||']',
            'UTF8')),'hex')
        FROM gmi.evaluation_source_calls c WHERE c.sample=old_roster.samples[2]
        HAVING count(*)=8)"""
    retry = """(SELECT convert_from(k.packet,'UTF8')::jsonb
            #>>'{continuation,lookup_retry,sample}'
            FROM gmi.evaluation_packets k WHERE k.study=p_study)"""
    return replace_once(sql, old, _inventory("old_roster.samples[2]", retry))


def _unknown(sql: str) -> str:
    # A private copy of the exact SC149 predicate. Ordinary consumers must
    # still see the unconfirmed request, even if given the same sample UUID.
    sql = replace_once(
        sql,
        "CREATE OR REPLACE FUNCTION gmi.source_provider_unknown(",
        "CREATE FUNCTION gmi.evaluation_lookup_unknown(",
    )
    return replace_once(
        sql,
        "WHERE w.trial_id=p_trial AND g.supplier=p_provider AND (",
        """WHERE w.trial_id=p_trial AND g.supplier=p_provider
          AND NOT (p_provider='itad' AND x.slot=47 AND y.permit IS NULL
            AND EXISTS (
              SELECT FROM gmi.evaluation_rosters r
              JOIN gmi.evaluation_plans p USING(study)
              JOIN gmi.evaluation_packets k USING(study)
              JOIN gmi.evaluation_tickets t ON t.study=r.study AND t.lane=1
              JOIN gmi.evaluation_drafts d ON d.ticket=t.ticket
                AND d.lookup_retry AND d.approved=t.stopped AND d.expires=p.deadline
              JOIN gmi.evaluation_plans old ON old.study=w.study
              CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb
                  #>'{continuation,lookup_retry}' pin) proof
              WHERE p.owner_id=w.owner_id AND r.owner_id=p.owner_id
                AND r.trial_id=p_trial AND p.trial_id=p_trial
                AND p.withdrawn IS NULL AND r.stopped IS NULL
                AND r.samples[2]=p_operation AND p.deadline>clock_timestamp()
                AND p.seal=encode(sha256(k.packet),'hex')
                AND pin->>'prior_seal'=old.seal AND old.withdrawn=w.stopped_at
                AND pin->>'sample'=x.sample::text AND pin->>'permit'=x.permit::text))
          AND (""",
    )


def _study(sql: str) -> str:
    return replace_once(
        sql, "gmi.source_provider_unknown(", "gmi.evaluation_lookup_unknown("
    )


def _schedule(sql: str) -> str:
    old = "WHEN p_purpose='experiment' AND p_step='study-47' AND p_provider='itad'"
    return replace_once(
        sql,
        old + " THEN 22",
        f"""{old} AND EXISTS (
                SELECT FROM gmi.evaluation_tickets target
                JOIN gmi.evaluation_tickets first_case USING(study)
                JOIN gmi.evaluation_drafts link ON link.ticket=first_case.ticket
                WHERE target.ticket=p_operation AND target.lane=2
                  AND first_case.lane=1 AND link.lookup_retry)
                THEN {LOOKUP_TURN_SECONDS}
            {old} THEN 22""",
    )


def install(c: Connection) -> None:
    """Require the exact idle predecessor. No grant of live execution."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    sealed_pair_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            sealed_pair_gateway.SEALED: _link,
            sealed_pair_gateway.FRAMES: _frames,
            evaluation_native_fences.UNKNOWN: _unknown,
            closed_web_fee_schedule.SIGNATURE: _schedule,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_prefix.CREDIT: _credit,
            evaluation_lane.HEADROOM: _study,
            evaluation_native_fences.FENCE: _study,
        },
    )
    sql(
        ";\n".join(
            (
                _STORAGE,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                f"REVOKE ALL ON FUNCTION gmi.{_UNKNOWN} FROM PUBLIC",
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                *internal,
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
