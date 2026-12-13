"""Join study source turns to the same scheduler, including unknown risk.

Only for a reviewed catalog upgrade. The public product turn command has
no study purpose. Its original session and product checks remain in place.
There is one provider lock, queue, dispatch guard and allowance balance.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    GROUPS,
)
from game_market_intel.storage.postgresql import closed_web_fee_schedule
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def groups() -> str:
    return ",\n".join(
        f"({start},{last},'{CALLS[start - 1].provider}',{duration})"
        for start, last, duration in GROUPS
    )


def constraints(c: Connection) -> None:
    """Extend just the two closed vocabularies, retaining the full old checks."""
    allowed = " OR ".join(
        f"(provider='{CALLS[first - 1].provider}' AND step='study-{first}')"
        for first, _, _ in GROUPS
    )
    for name in ("source_turns_step_check", "source_turns_purpose_check"):
        old = c.scalar(
            text(
                "SELECT pg_get_expr(conbin,conrelid) FROM pg_constraint "
                "WHERE conrelid='gmi.source_turns'::regclass AND conname=:name"
            ),
            dict(name=name),
        )
        if not isinstance(old, str) or "fee_read" not in old or "experiment" in old:
            raise ValueError("Unexpected source turn constraint.")
        c.exec_driver_sql(
            f"ALTER TABLE gmi.source_turns DROP CONSTRAINT {name}, "
            f"ADD CONSTRAINT {name} CHECK((purpose<>'experiment' AND ({old})) "
            f"OR (purpose='experiment' AND ({allowed})))",
            execution_options={"no_parameters": True},
        )


def scheduler(previous: str) -> str:
    duration = "\n".join(
        f"            WHEN p_purpose='experiment' AND p_step='study-{first}' "
        f"AND p_provider='{CALLS[first - 1].provider}' THEN {seconds}"
        for first, _, seconds in GROUPS
    )
    return replace_once(
        previous,
        "        duration:=CASE\n",
        "        duration:=CASE\n" + duration + "\n",
    )


def parent(previous: str) -> str:
    anchor = "    ELSIF p_purpose='price_refresh' THEN"
    # Keeping the original deadline and session even after withdrawal is
    # necessary for the exact cleanup of an already acquired IGDB token.
    # New turns and non-cleanup permits independently require a live fence.
    return replace_once(
        previous,
        anchor,
        """    ELSIF p_purpose='experiment' THEN
        SELECT t.deadline INTO end_at FROM gmi.evaluation_tickets t
          JOIN gmi.evaluation_rosters r USING(study)
          JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
          WHERE t.ticket=p_operation AND t.lane>0 AND r.owner_id=p_owner
            AND q.owner_user_id=p_owner AND q.session_id=session_value
            AND q.credential_digest=credential AND q.session_policy=
                NULLIF(current_setting('app.password_policy_version',true),'');
"""
        + anchor,
    )


def dispatch(previous: str) -> str:
    anchor = "       OR NOT ((p_family='report' AND item.purpose='report')"
    return replace_once(
        previous,
        anchor,
        anchor
        + """
           OR (p_family='experiment' AND item.purpose='experiment')""",
    )


def unknown(previous: str) -> str:
    # Legacy consumers must also see unobserved work from the same
    # provider. Within one cycle a pending token is expected until cleanup.
    anchor = "    SELECT EXISTS(\n"
    return replace_once(
        previous,
        anchor,
        f"""    SELECT EXISTS(
        SELECT FROM gmi.evaluation_source_calls x
        JOIN gmi.evaluation_source_windows w USING(sample)
        JOIN (VALUES
{groups()}
        ) g(first_pos,last_pos,supplier,seconds)
          ON x.slot BETWEEN g.first_pos AND g.last_pos
        LEFT JOIN gmi.evaluation_source_results y USING(permit)
        WHERE w.trial_id=p_trial AND g.supplier=p_provider AND (
            y.permit IS NULL OR NOT y.complete OR
            (g.supplier='igdb' AND x.slot=g.last_pos AND y.status<>200) OR
            (g.supplier='igdb' AND x.slot=g.first_pos
                AND w.sample IS DISTINCT FROM p_operation AND NOT EXISTS (
                    SELECT FROM gmi.evaluation_source_calls cleanup
                    WHERE cleanup.sample=x.sample AND cleanup.slot=g.last_pos))))
    OR EXISTS(
""",
    )


def definitions(c: Connection) -> tuple[str, ...]:
    return tuple(
        edit(body(c, name))
        for name, edit in (
            (closed_web_fee_schedule.SIGNATURE, scheduler),
            ("source_parent_deadline(uuid,uuid,text)", parent),
            ("source_dispatch_guard(uuid,uuid,text,text,text,boolean)", dispatch),
            ("source_provider_unknown(uuid,text,uuid)", unknown),
        )
    )
