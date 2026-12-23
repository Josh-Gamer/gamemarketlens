"""SC149. Cite one closed pair under a new, independent use decision.

Only the second sample and the blind panel can receive execution tickets.
All historical rows keep their original deadlines, costs and outcomes.
"""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    evaluation_admission,
    evaluation_lane,
    evaluation_prefix,
    evaluation_reference_read,
    intake_upgrade,
    inventory_transfer_upgrade,
    sealed_pair_gateway,
    standing_delivery_catalog,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.sealed_pair_history import (
    BASIS_QUERY as BASIS_QUERY,
)
from game_market_intel.storage.postgresql.sealed_pair_history import (
    HISTORY,
)
from game_market_intel.storage.postgresql.sealed_pair_history import (
    HISTORY_QUERY as HISTORY_QUERY,
)

CONTRACT = "gml-security-v149-sealed-pair"
SEALED = sealed_pair_gateway.SEALED
FRAMES = sealed_pair_gateway.FRAMES

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN sealed_pair boolean NOT NULL DEFAULT false
        CHECK (NOT sealed_pair OR rechecked19),
    DROP CONSTRAINT evaluation_drafts_scoped_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_scoped_third_key,
    ADD CONSTRAINT evaluation_drafts_sealed_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,
               reviewed,verified12,rechecked19,sealed_pair),
    ADD CONSTRAINT evaluation_drafts_sealed_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,
               reviewed,verified12,rechecked19,sealed_pair)
"""


def _marker(sql: str) -> str:
    return replace_once(sql, standing_delivery_catalog.CONTRACT, CONTRACT)


def _reference(sql: str) -> str:
    # This entry still requires a real active ticket and its logged-in session.
    return replace_once(sql, "NOT IN (2,3,11,12,18)", "NOT IN (2,3,11,12,18,23)")


def _control(sql: str) -> str:
    # Existing earlier-lane count must see 23 before allowing lane 2, and
    # 46 before allowing the panel. Neither action permits a lane-1 decision.
    anchor = "n:=cardinality(roster.samples);"
    return replace_once(
        sql,
        anchor,
        anchor
        + """
            IF EXISTS (SELECT FROM gmi.evaluation_packets k
                WHERE k.study=p_study AND convert_from(k.packet,'UTF8')::jsonb
                    #>'{continuation,sealed}' IS NOT NULL)
              AND (p_lane NOT IN (0,2) OR n<>2 OR NOT EXISTS (
                SELECT FROM gmi.evaluation_tickets t
                JOIN gmi.evaluation_drafts d ON d.ticket=t.ticket AND d.sealed_pair
                WHERE t.study=p_study AND t.lane=1 AND t.stopped=d.approved))
            THEN RAISE EXCEPTION 'No executable case reference'; END IF;""",
    )


def _enter(sql: str) -> str:
    anchor = "k:=approved.lane;"
    return replace_once(
        sql,
        anchor,
        anchor
        + """
    IF packet#>'{continuation,sealed}' IS NOT NULL AND (
        k NOT IN (0,2) OR n<>2 OR NOT EXISTS (
          SELECT FROM gmi.evaluation_tickets first_lane
          WHERE first_lane.study=study_id AND first_lane.lane=1
            AND first_lane.stopped IS NOT NULL
            AND gmi.evaluation_prefix_count(who,first_lane.ticket)=23))
    THEN RAISE EXCEPTION 'No approved case reference'; END IF;""",
    )


def _credit(sql: str) -> str:
    # Keep the ordinary current authority, commit, paid root and basis checks.
    # A reference has no new first-lane work, including after the panel starts.
    anchor = "IF packet#>'{continuation,recheck}' IS NOT NULL AND ("
    return replace_once(
        sql,
        anchor,
        f"""IF packet#>'{{continuation,sealed}}' IS NOT NULL THEN
        IF NOT EXISTS (
          SELECT FROM gmi.evaluation_drafts proof
          JOIN gmi.evaluation_tickets ref ON ref.ticket=proof.ticket AND ref.lane=1
          JOIN gmi.evaluation_plans plan ON plan.study=ref.study
          JOIN gmi.evaluation_rosters reg ON reg.study=ref.study
          JOIN gmi.evaluation_source_windows closed ON closed.study=ref.study
              AND closed.sample=reg.samples[1] AND closed.approval=reg.approval
              AND closed.owner_id=who AND closed.trial_id=plan.trial_id
              AND closed.activated_at IS NULL AND closed.stopped_at=ref.stopped
          JOIN gmi.evaluation_drafts src ON src.predecessor=proof.predecessor
              AND src.third_op=proof.third_op AND src.rechecked19
              AND NOT src.sealed_pair
          CROSS JOIN LATERAL (SELECT src.ticket p_previous,who p_owner,
              ref.ticket p_task,ref.binding p_head,plan.seal p_seal,
              proof.basis p_basis,proof.rights p_rights,proof.carry p_carry) params
          CROSS JOIN LATERAL ({HISTORY}) witness(fingerprint)
          WHERE proof.ticket=first_ticket AND proof.sealed_pair
            AND proof.approved=ref.stopped AND proof.expires=plan.deadline
            AND ref.opens=reg.opens AND ref.stopped<ref.deadline
            AND closed.opens=ref.opens AND closed.deadline=ref.deadline
            AND proof.history=witness.fingerprint
            AND NOT EXISTS (SELECT FROM gmi.evaluation_decisions d
                WHERE d.study=ref.study AND d.lane=1)
            AND NOT EXISTS (SELECT FROM gmi.model_queue q
                WHERE q.operation_id=ref.ticket)
            AND NOT EXISTS (SELECT FROM gmi.evaluation_positions v
                WHERE v.ticket=ref.ticket)
            AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e
                WHERE e.ticket=ref.ticket)
            AND NOT EXISTS (SELECT FROM gmi.evaluation_leases l
                WHERE l.ticket=ref.ticket)
            AND NOT EXISTS (SELECT FROM gmi.evaluation_attestations a
                WHERE a.ticket=ref.ticket)
            AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks h
                WHERE h.ticket=ref.ticket)
            AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls c
                WHERE c.sample=closed.sample)
        ) OR row_data.expires<=clock_timestamp()
        THEN RAISE EXCEPTION 'Unconfirmed sealed case'; END IF;
        RETURN CASE WHEN lane_no=1 THEN 23 ELSE 0 END;
    END IF;
    {anchor}""",
    )


def install(c: Connection) -> None:
    """Upgrade the idle SC148 contract atomically. No live mandate is installed."""
    sql = c.exec_driver_sql
    options = dict(no_parameters=True)
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    standing_delivery_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            evaluation_reference_read.REFERENCE: _reference,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_prefix.CREDIT: _credit,
            evaluation_admission.CONTROL: _control,
            evaluation_lane.ENTER: _enter,
        },
    )
    sql(
        ";\n".join(
            (
                _STORAGE,
                *internal,
                *inventory_transfer_upgrade._planning(evaluation_prefix.CREDIT),
                f"ALTER FUNCTION gmi.{evaluation_prefix.CREDIT} SET timezone TO 'UTC'",
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                sealed_pair_gateway.gateway(),
                sealed_pair_gateway.reader(),
                *inventory_transfer_upgrade._planning(SEALED),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
