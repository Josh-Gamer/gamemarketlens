"""SC170. Isolate one stopped SC169 worker, preserving all three liabilities.

The migration verifies a separately reviewed seal and decision. No body is
returned and no posting, receipt or old execution right is rewritten.
"""

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import (
    evaluation_choice_isolation as choice,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_recovery as recovery,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Post-isolation only. This retains the independent source and queue guards.
STUDY_GUARD = replace_once(
    choice.STUDY_GUARD, "WHERE x.operation IS NULL)<>2", "WHERE x.operation IS NULL)<>3"
)

# Keep the exact R4 cell, position four, first sample and confirmed contact
# proof. This execution used the fourth preview and a durable launch intent.
_THIRD = replace_once(choice._CHOICE, "g.singleton=6", "g.singleton=8")
_THIRD = replace_once(_THIRD, "preview.singleton=2", "preview.singleton=4")
_THIRD += """
    JOIN gmi.evaluation_panel_intents launch ON launch.ticket=t.ticket
        AND launch.binding=t.binding AND launch.session_pin=accepted.session_pin
        AND launch.session_deadline=accepted.session_deadline
        AND launch.auth_until=least(g.deadline,t.deadline,launch.idle_deadline)
        AND launch.requested BETWEEN t.opens AND a.recorded
        AND launch.issued_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
        AND accepted.idle_deadline<=launch.auth_until
        AND accepted.generation IN (1,2) AND a.generation<=accepted.generation
        AND (a.generation<accepted.generation OR accepted.worker=a.worker)
        AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=g.release
"""

# Restrict the expensive packet and cell verification to the one old study.
_BOUND = replace_once(
    _THIRD,
    "FROM gmi.evaluation_plans p",
    """FROM (SELECT * FROM gmi.evaluation_plans
          WHERE owner_id=$1 AND study=(
              SELECT study FROM gmi.evaluation_panel_isolations
              WHERE singleton=3 AND owner_id=$1)) p""",
)

# Reproduce the intervening empty execution without calling the recursive
# evaluation_choice_unknown. Only its own ticket must be idle. Its decision
# binds the R6 receipt, which is already independently checked in choice.
_HISTORY = (
    f"""
    ), third_hold AS MATERIALIZED (
        SELECT i.*,g.ledger_pin,g.research_paid
{_BOUND}
{choice._RECEIPT}
        JOIN origin root ON root.owner_id=g.owner_id AND root.trial_id=p.trial_id
          AND root.study=g.old_study AND root.ticket=g.old_task
        JOIN choice earlier ON earlier.owner_id=g.owner_id
          AND earlier.ledger_pin=g.ledger_pin AND earlier.research_paid=g.research_paid
          AND earlier.isolated_at<=r.opens
        WHERE i.singleton=3
          AND i.decision_pin NOT IN (root.decision_pin,earlier.decision_pin)
          AND EXISTS (SELECT 1
{recovery._EMPTY}
              AND retired.owner_id=$1 AND retired.old_study=$2 AND retired.old_task=$3
"""
    "              AND retired.ledger_pin=g.ledger_pin"
    " AND retired.research_paid=g.research_paid\n"
    "              AND plan.trial_id=root.trial_id AND plan.withdrawn<=preview.born\n"
    "              AND original.old_seal=earlier.seal"
    " AND original.decision=earlier.decision_pin\n"
    "              AND original.born>=earlier.isolated_at\n"
    "              AND preview.old_seal=retired.seal"
    f" AND preview.decision={recovery._RECEIPT})\n"
)


def _storage() -> str:
    # Include every unresolved operation in the daily check. At most one
    # reservation can coexist, and only for the separately admitted ninth slot.
    sql = choice.STORAGE
    for old, new in (
        ("CHECK(singleton IN (1,2))", "CHECK(singleton IN (1,2,3))"),
        (
            "    ), pending AS MATERIALIZED (",
            _HISTORY + "    ), pending AS MATERIALIZED (",
        ),
        (
            "SELECT FROM origin o CROSS JOIN choice u",
            """SELECT FROM origin o
        CROSS JOIN choice previous_hold CROSS JOIN third_hold u""",
        ),
        ("g.singleton=7", "g.singleton=9"),
        (
            "x.operation NOT IN (o.operation,u.operation)",
            "x.operation NOT IN (o.operation,previous_hold.operation,u.operation)",
        ),
        (
            "JOIN gmi.evaluation_positions v USING(operation)",
            "LEFT JOIN gmi.evaluation_positions v USING(operation)",
        ),
        (
            "JOIN gmi.evaluation_tickets t USING(ticket)",
            "LEFT JOIN gmi.evaluation_tickets t USING(ticket)",
        ),
        (
            "AND a.accepted<=f.issued AND a.binding=t.binding",
            """AND a.accepted<=f.issued AND a.binding=t.binding
                AND EXISTS (SELECT FROM gmi.evaluation_panel_intents j
                    WHERE j.ticket=t.ticket AND j.binding=t.binding
                      AND j.session_pin=a.session_pin"""
            """ AND j.session_deadline=a.session_deadline
                      AND j.requested BETWEEN t.opens AND a.accepted
                      AND j.auth_until=least(t.deadline,g.deadline,j.idle_deadline)
                      AND a.auth_until=least(t.deadline,g.deadline,a.idle_deadline)
                      AND a.idle_deadline<=j.auth_until AND a.generation IN (1,2))""",
        ),
        (
            f"(b->0->>0)::bigint={UNIT}*(2+live.n)",
            f"(b->0->>0)::bigint={UNIT}*(3+live.n)",
        ),
        (
            f"(b->1->>0)::bigint={UNIT}*(2+live.n)",
            f"(b->1->>0)::bigint={UNIT}*(3+live.n)",
        ),
    ):
        sql = replace_once(sql, old, new)
    return sql


STORAGE = _storage()


def _migration() -> str:
    # Use the original lock order, quiescence, local RLS policy and immutable
    # before/after checks. The permission exists only inside this transaction.
    sql = choice._ISOLATE
    prior, found, tail = sql.partition("    IF gmi.evaluation_panel_isolated(")
    _, end, ledger = tail.partition("        OR evidence.ledger_pin IS DISTINCT FROM")
    if not found or not end or "gmi.evaluation_citation_excluded" not in tail:
        raise ValueError("Missing historical panel admission.")
    # evaluation_choice_unknown includes the combined isolation proof and
    # verified R5 history. Calling it before the insert would reject slot 8.
    sql = (
        prior
        + """
    IF (gmi.evaluation_choice_unknown(v_owner,original_row.study,original_row.ticket)
            ->>'decision') IS DISTINCT FROM earlier.decision_pin
        OR evidence.ledger_pin IS DISTINCT FROM"""
        + ledger
    )
    for old, new in (
        ("WITH CHECK (singleton=2", "WITH CHECK (singleton=3"),
        (
            "    evidence record;",
            """    earlier gmi.evaluation_panel_isolations%ROWTYPE;
    evidence record;""",
        ),
        (
            "SELECT * INTO STRICT original_row FROM gmi.evaluation_panel_isolations;",
            """SELECT * INTO STRICT original_row FROM gmi.evaluation_panel_isolations
        WHERE singleton=1 AND xmin<>pg_current_xact_id()::xid;
    SELECT * INTO STRICT earlier FROM gmi.evaluation_panel_isolations
        WHERE singleton=2 AND owner_id=original_row.owner_id
          AND xmin<>pg_current_xact_id()::xid;""",
        ),
        (
            "OR original_row.decision_pin=v_decision",
            """OR v_decision IN
           (original_row.decision_pin,earlier.decision_pin)
       OR EXISTS (SELECT FROM gmi.evaluation_panel_isolations WHERE singleton=3)
       OR EXISTS (SELECT FROM gmi.evaluation_rosters WHERE stopped IS NULL)""",
        ),
        ("WHERE singleton=7)", "WHERE singleton=9)"),
        (choice._CHOICE, _THIRD),
        ("IF open_count<>2", "IF open_count<>3"),
        (
            "day IN (original_row.account_day,",
            "day IN (original_row.account_day,earlier.account_day,",
        ),
        (
            "1+(original_row.account_day=evidence.account_day)::int)",
            """1+(original_row.account_day=evidence.account_day)::int
               +(earlier.account_day=evidence.account_day)::int)""",
        ),
        (f"{UNIT},before_post->0->1", f"{2 * UNIT},before_post->0->1"),
        (f"{UNIT},before_post->1->1", f"{2 * UNIT},before_post->1->1"),
        (
            f"NOT enabled AND active_count=1 AND held_units={2 * UNIT};",
            f"NOT enabled AND active_count=1 AND held_units={3 * UNIT};",
        ),
        (
            f"owner_user_id=v_owner AND active_count=1 AND held_units={2 * UNIT};",
            f"owner_user_id=v_owner AND active_count=1 AND held_units={3 * UNIT};",
        ),
        ("VALUES (2,v_owner,evidence.study", "VALUES (3,v_owner,evidence.study"),
    ):
        sql = replace_once(sql, old, new)
    return sql.replace("gmi.choice_", "gmi.inline_").replace(
        "evaluation_choice_write", "evaluation_inline_write"
    )


_ISOLATE = _migration()


def isolate(c: Connection, seal: str, decision_pin: str) -> None:
    """After catalog admission and STORAGE. The caller owns rollback and commit."""
    if (
        any(
            type(pin) is not str
            or not re.fullmatch("[a-f0-9]{64}", pin)
            or pin == "0" * 64
            for pin in (seal, decision_pin)
        )
        or seal == decision_pin
        or not c.in_transaction()
    ):
        raise ValueError("Expected distinct execution pins and a transaction.")
    c.execute(
        text(
            "SELECT set_config('gmi.inline_seal',:seal,true),"
            "set_config('gmi.inline_decision',:decision,true)"
        ),
        {"seal": seal, "decision": decision_pin},
    )
    c.exec_driver_sql(_ISOLATE, execution_options={"no_parameters": True})
