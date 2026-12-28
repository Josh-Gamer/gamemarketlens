"""SC173. Preserve effective risk ceilings after the last panel withdrawal."""

from functools import partial

from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import continuation_upgrade as prior
from game_market_intel.storage.postgresql import panel_renewal_capacity as renewal
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def exposure(alias: str) -> str:
    """Unknown projections yield NULL, never a zero offset or held backing."""
    if alias not in ("control", "ctl", "c") or UNIT != 255_076_000:
        raise ValueError("Unexpected capacity contract.")
    timely = "pa.decision_pin IS NOT NULL AND pa.assessed_at>=pi.isolated_at"
    return f"""{alias}.held_units+(
        SELECT CASE WHEN count(*)=0 THEN 0
            WHEN count(*)=6 AND count(DISTINCT pi.singleton)=6
                AND count(DISTINCT pa.operation)=6 AND count(DISTINCT pa.owner_id)=1
                AND count(*) FILTER (WHERE pi.singleton BETWEEN 1 AND 5)=5
                AND count(*) FILTER (WHERE pi.singleton=6)=1
                AND count(DISTINCT pa.decision_pin) FILTER (WHERE pi.singleton<6)=1
                AND count(DISTINCT pa.decision_pin)=2
                AND count(DISTINCT pi.decision_pin)=6
                AND NOT (array_agg(pi.decision_pin) && array_agg(pa.decision_pin))
                AND bool_and((pi.singleton=pa.singleton AND pa.units={UNIT}
                    AND {timely}) IS TRUE)
                AND max(pa.assessed_at) FILTER (WHERE pi.singleton<6)
                    <=min(pi.isolated_at) FILTER (WHERE pi.singleton=6)
                AND sum(pa.units)<={alias}.assessed_units
            THEN sum(pa.units) END
        FROM gmi.evaluation_panel_isolations pi
        FULL JOIN gmi.evaluation_panel_assessments pa
            ON pa.singleton=pi.singleton AND pa.operation=pi.operation
            AND pa.owner_id=pi.owner_id AND pa.account_day=pi.account_day)"""


# Match the enclosing guard, including both independent queue branches.
# Only the exposure token changes. In particular due must be covered by
# held units alone, even when the risk limit allows a much greater amount.
_QUEUE = "model_queue_command(uuid,text,uuid,text)"
_CLAIM = ("c", ("c.held_units>=due AND @<=m.max_held_units",))
_RULES: dict[str, tuple[str, tuple[str, ...]]] = {
    "configure_model_risk(text,boolean,integer,integer,bigint)": (
        "control",
        ("(@<=p_held) IS NOT TRUE",),
    ),
    "model_risk_availability(uuid,bigint)": (
        "control",
        ("(@+p_reserve<=risk.max_held_units) IS NOT TRUE",),
    ),
    _QUEUE: (
        "control",
        tuple(
            "IF status='risk_cooldown' AND control.active_count>0\n"
            + " " * indent
            + "AND @<=risk.max_held_units"
            for indent in (11, 7)
        ),
    ),
    "apply_historical_model_risk(uuid,uuid,uuid,text,bigint,text,jsonb)": (
        "control",
        ("@+p_original<=max_held_units",),
    ),
    "project_official_web_money_internal()": (
        "control",
        ("(@+reserve_value<=risk.max_held_units) IS NOT TRUE",),
    ),
    "root_reservation_available(gmi.product_jobs,timestamptz)": (
        "ctl",
        ("@<=risk.max_held_units",),
    ),
    "quality_study_claim(uuid,uuid,text,uuid)": _CLAIM,
    "paired_report_claim(uuid,uuid,text,text,uuid)": _CLAIM,
    "paired_followup_claim(uuid,uuid,text,text,uuid)": _CLAIM,
    prior._MONEY: _CLAIM,
}


def rewrite(signature: str, source: str) -> str:
    """Fail on absent, doubled, reordered queue, mixed or replayed source."""
    name = signature.replace("timestamp with time zone", "timestamptz")
    if name not in _RULES or type(source) is not str:
        raise ValueError("Unknown capacity entry.")
    alias, contexts = _RULES[name]
    old = renewal._exposure(alias)
    new = exposure(alias)
    n = 2 if name == _QUEUE else 1
    if (
        source.count(old) != n
        or new in source
        or len(contexts) != n
        or source.count("FULL JOIN gmi.evaluation_panel_assessments pa") != n
    ):
        raise ValueError("Unexpected exposure cardinality.")
    out = source
    start = -1
    for context in contexts:
        anchor = context.replace("@", old)
        if source.find(anchor) <= start:
            raise ValueError("Unexpected exposure position.")
        start = source.index(anchor)
        out = replace_once(out, anchor, context.replace("@", new))
    if old in out or out.count(new) != n or out.replace(new, old) != source:
        raise ValueError("Unrelated source change.")
    return out


def definitions(c: Connection, *, internal: bool) -> tuple[str, ...]:
    """Use the signing owner of each installed function and keep every ACL."""
    rules: dict[str, prior.Rewrite] = {
        name: partial(rewrite, name)
        for name in _RULES
        if (name == prior._MONEY) == internal
    }
    return prior._definitions(c, rules)
