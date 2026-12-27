"""SC172. Preserve only the withdrawn panel's risk in the shared hold ceiling.

The caller owns SC171 catalog admission, migration locks and role selection.
Ordinary monetary limits already count *all* assessments. The hard risk limit
counts only the five reclassified panel holds in addition to current holds.
"""

from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def _exposure(control: str) -> str:
    # A new database has neither set. A one-sided, partial or mismatched
    # projection yields NULL, which must never pass a positive or negative gate.
    return f"""{control}.held_units+(
        SELECT CASE WHEN count(*)=0 THEN 0
            WHEN count(*)=5 AND count(DISTINCT pa.owner_id)=1
                AND count(DISTINCT pa.decision_pin)=1
                AND count(*) FILTER (WHERE pi.singleton BETWEEN 1 AND 5
                    AND pa.decision_pin<>pi.decision_pin
                    AND pa.units={UNIT} AND pa.assessed_at>=pi.isolated_at)=5
                AND sum(pa.units)<={control}.assessed_units
            THEN sum(pa.units) END
        FROM gmi.evaluation_panel_isolations pi
        FULL JOIN gmi.evaluation_panel_assessments pa
            ON pa.singleton=pi.singleton AND pa.operation=pi.operation
            AND pa.owner_id=pi.owner_id AND pa.account_day=pi.account_day)"""


_CONTROL = _exposure("control")


def _configure(sql: str) -> str:
    return replace_once(
        sql, "p_held<control.held_units", f"({_CONTROL}<=p_held) IS NOT TRUE"
    )


def _availability(sql: str) -> str:
    return replace_once(
        sql,
        "control.held_units+p_reserve>risk.max_held_units",
        f"({_CONTROL}+p_reserve<=risk.max_held_units) IS NOT TRUE",
    )


def _queue(sql: str) -> str:
    # Both enter and subsequent claim distinguish a finite cooldown from
    # permanent exhaustion. Match each original branch exactly once.
    for indent in ("           ", "       "):
        start = f"IF status='risk_cooldown' AND control.active_count>0\n{indent}AND "
        sql = replace_once(
            sql,
            start + "control.held_units<=risk.max_held_units",
            start + _CONTROL + "<=risk.max_held_units",
        )
    return sql


def _restore(sql: str) -> str:
    return replace_once(
        sql,
        "control.held_units+p_original<=max_held_units",
        f"{_CONTROL}+p_original<=max_held_units",
    )


def _web(sql: str) -> str:
    return replace_once(
        sql,
        "control.held_units+reserve_value>risk.max_held_units",
        f"({_CONTROL}+reserve_value<=risk.max_held_units) IS NOT TRUE",
    )


def _handoff(sql: str) -> str:
    return replace_once(
        sql,
        "ctl.held_units<=risk.max_held_units",
        _exposure("ctl") + "<=risk.max_held_units",
    )


def confirm(sql: str) -> str:
    """Protect claim functions and the confirmation copied into evaluation_money."""
    # Assessments are not cash backing the reservation being confirmed.
    return replace_once(
        sql,
        "c.held_units BETWEEN due AND m.max_held_units",
        "c.held_units>=due AND " + _exposure("c") + "<=m.max_held_units",
    )


def definitions(c: Connection) -> tuple[str, ...]:
    """Read the locked gmi_auth_function_owner definitions without installing."""
    if not c.in_transaction():
        raise ValueError("Panel capacity requires the migration transaction.")
    return _definitions(
        c,
        {
            "configure_model_risk(text,boolean,integer,integer,bigint)": _configure,
            "model_risk_availability(uuid,bigint)": _availability,
            "model_queue_command(uuid,text,uuid,text)": _queue,
            "apply_historical_model_risk(uuid,uuid,uuid,text,bigint,text,jsonb)": (
                _restore
            ),
            "project_official_web_money_internal()": _web,
            "root_reservation_available(gmi.product_jobs,timestamptz)": _handoff,
            "quality_study_claim(uuid,uuid,text,uuid)": confirm,
            "paired_report_claim(uuid,uuid,text,text,uuid)": confirm,
            "paired_followup_claim(uuid,uuid,text,text,uuid)": confirm,
        },
    )
