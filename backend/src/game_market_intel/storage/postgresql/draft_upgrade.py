"""SC140. No new entry or spending right on either historical ticket."""

from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import (
    acquisition_catalog,
    evaluation_actions,
    evaluation_attestation,
    evaluation_budget,
    evaluation_cited,
    evaluation_draft,
    evaluation_journal,
    evaluation_lane,
    evaluation_native_fences,
    evaluation_prefix,
    evaluation_reference_read,
    evaluation_retained,
    evaluation_sealed_sources,
    evaluation_source_review,
    evaluation_supply,
    evaluation_transfer,
    intake_upgrade,
    source_checkpoint,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v140-retained-draft"


def _marker(sql: str) -> str:
    return replace_once(sql, acquisition_catalog.CONTRACT, CONTRACT)


def _transfer(sql: str, *, count: int = 1, claim: bool = False) -> str:
    """Only the second sample has a fresh acquisition on this successor."""
    original = "SELECT FROM gmi.evaluation_transfers x"
    if sql.count(original) != count:
        raise ValueError("Unexpected acquisition clock.")
    return sql.replace(
        original,
        """SELECT FROM (
            SELECT ticket,approved_tx FROM gmi.evaluation_transfers
            UNION ALL
            SELECT ticket,approved_tx FROM gmi.evaluation_drafts"""
        + (" WHERE t.lane>1" if claim else "")
        + ") x",
    )


def _headroom(sql: str) -> str:
    anchor = "v(pos,name,grp,stage,cap) ON path.slot=v.pos"
    return replace_once(
        sql,
        anchor,
        anchor + "\n    WHERE i<>1 OR wire#>'{continuation,draft}' IS NULL",
    )


def _enter(sql: str) -> str:
    sql = replace_once(
        sql,
        "position_no:=3;",
        "position_no:=CASE WHEN packet#>'{continuation,draft}' "
        "IS NULL THEN 3 ELSE 4 END;",
    )
    return replace_once(
        sql,
        f"WHEN 3 THEN {charges()[2]} ELSE",
        f"WHEN 3 THEN {charges()[2]} WHEN 4 THEN {charges()[3]} ELSE",
    )


def _endorse(sql: str) -> str:
    """A retained ticket has no physical response at position three."""
    return replace_once(
        sql,
        """WHERE ticket=p_task AND head=p_head AND kind='response'
              AND position=3 AND recorded<=born)""",
        """WHERE ticket=p_task AND head=p_head AND recorded<=born AND (
            (kind='response' AND position=3
              AND gmi.evaluation_prefix_count(p_owner,p_task)<>3)
            OR (t.lane=1 AND kind='strategy' AND position=2 AND seq=2
              AND gmi.evaluation_prefix_count(p_owner,p_task)=3
              AND NOT EXISTS (SELECT FROM gmi.evaluation_positions
                  WHERE ticket=p_task)
              AND v#>>'{review,upstream}'=encode(sha256(convert_to(replace(
                  jsonb_build_array('cited-draft-v1',p_seal,v->>'root',
                      evidence,p_head)::text,', ',','),'UTF8')),'hex')
              AND EXISTS (
                  SELECT FROM gmi.evaluation_drafts picked
                  JOIN gmi.evaluation_packets k ON k.study=t.study
                  CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb
                      #>'{continuation,draft}' AS saved) material
                  WHERE picked.ticket=p_task
                    AND v#>>'{schedule,version}'='paired-complete-uses-v2'
                    AND v#>>'{schedule,sources}'=saved->>'trace'
                    AND v#>>'{schedule,strategy}' ~ '^[a-f0-9]{64}$'
                    AND saved->>'strategy_proof'=encode(sha256(convert_to(replace(
                        jsonb_build_array('cited-strategy-v1',saved->>'root',
                            v#>>'{schedule,strategy}')::text,', ',','),'UTF8')),'hex')
              ))))""",
    )


def _reference(sql: str) -> str:
    return replace_once(
        sql,
        "gmi.evaluation_prefix_count(p_owner,first_ticket) IS DISTINCT FROM 2",
        "coalesce(gmi.evaluation_prefix_count(p_owner,first_ticket),0) NOT IN (2,3)",
    )


# The two initial marks are citations on this ticket, not new source work.
# Recompute both from the approved packet and the current ticket binding.
_MARKS = """
    IF t.lane=1 AND tag IN ('collection','strategy')
       AND gmi.evaluation_prefix_count(who,task)=3 THEN
        IF cnt<>0 OR EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=task)
           OR EXISTS (SELECT FROM gmi.evaluation_source_calls WHERE sample=target_id)
           OR EXISTS (SELECT FROM gmi.evaluation_projections WHERE ticket=task)
           OR payload IS DISTINCT FROM convert_to(proof,'UTF8')
           OR NOT EXISTS (
                SELECT FROM gmi.evaluation_plans p
                JOIN gmi.evaluation_packets k USING(study)
                CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb
                    #>'{continuation,draft}' AS saved) source
                CROSS JOIN LATERAL (SELECT encode(sha256(convert_to(replace(
                    jsonb_build_array('retained-root-v1',p.seal,bound,
                        saved->>'root',saved->>'head')::text,', ',','),'UTF8')),'hex')
                    AS root) pin
                WHERE p.study=t.study AND (
                    (tag='collection' AND proof=root AND expected=bound
                        AND NOT EXISTS (SELECT FROM gmi.evaluation_entries
                            WHERE ticket=task))
                    OR (tag='strategy' AND proof=encode(sha256(convert_to(replace(
                        jsonb_build_array('retained-strategy-v1',root,
                            saved->>'strategy_proof')::text,', ',','),'UTF8')),'hex')
                        AND EXISTS (SELECT FROM gmi.evaluation_entries e
                            WHERE e.ticket=task AND e.seq=1 AND e.head=expected
                                AND e.kind='collection' AND e.evidence=root
                                AND e.prior=bound AND e.position=0))))
        THEN RAISE EXCEPTION 'Incorrect retained citation'; END IF;
        IF tag='strategy' THEN
            UPDATE gmi.evaluation_source_windows SET stopped_at=clock_timestamp()
                WHERE sample=target_id AND study=t.study AND stopped_at IS NULL;
            IF NOT FOUND THEN RAISE EXCEPTION 'Source window closed'; END IF;
        END IF;
        RETURN gmi.evaluation_put(task,expected,tag,
            CASE WHEN tag='collection' THEN 0 ELSE 2 END,proof,payload);
    END IF;
"""


def _checkpoint(sql: str) -> str:
    anchor = "IF cnt<>(SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=task)"
    return replace_once(_transfer(sql), anchor, _MARKS + anchor)


def install(c: Connection) -> None:
    """Upgrade an idle deployment under the existing role and catalog checks."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    acquisition_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            evaluation_transfer.TRANSFER: evaluation_draft.ordinary,
            evaluation_prefix.ENDORSE: evaluation_draft.ordinary,
            evaluation_attestation.ENDORSE: _endorse,
            evaluation_cited.CITED: evaluation_retained.protect,
            evaluation_reference_read.REFERENCE: _reference,
            evaluation_sealed_sources.SEALED: _transfer,
            evaluation_source_review.PROPOSE: _transfer,
            evaluation_source_review.ENDORSE: lambda sql: _transfer(sql, count=2),
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_transfer.RESOLVED: evaluation_draft.resolve,
            evaluation_budget.WITHIN: evaluation_draft.within,
            evaluation_prefix.CREDIT: evaluation_draft.credit,
            evaluation_lane.HEADROOM: _headroom,
            evaluation_lane.ENTER: _enter,
            evaluation_journal.CLAIM: lambda sql: _transfer(sql, claim=True),
            evaluation_supply.TURN: _transfer,
            evaluation_actions.CHECKPOINT: _checkpoint,
            source_checkpoint.ACCESS: _transfer,
            evaluation_native_fences.FENCE: _transfer,
        },
    )
    sql(
        ";\n".join(
            (
                evaluation_draft.storage(),
                *internal,
                f"ALTER FUNCTION gmi.{evaluation_prefix.CREDIT} SET timezone='UTC'",
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                evaluation_draft.gateway(),
                evaluation_retained.gateway(),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
