"""SC18 finite admission pauses; expired quarantine never erases liability."""

from game_market_intel.storage.postgresql.model_queue_schema import COMMAND
from game_market_intel.storage.postgresql.model_risk_schema import (
    AVAILABILITY,
    CONFIGURE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import successor

# Exact, reviewed SQL successors leave all prior migration bytes unchanged.
# ruff: noqa: E501
AVAILABILITY_FINITE = successor(
    AVAILABILITY,
    (
        (
            """    IF EXISTS(SELECT 1 FROM gmi.model_risk_isolations
        WHERE owner_user_id=p_owner AND resolved_at IS NULL)
    THEN RETURN 'owner_risk_pending'; END IF;
    IF control.active_count+(SELECT count(*) FROM gmi.model_risk_isolations
            WHERE resolved_at IS NULL)>=risk.max_unresolved
       OR control.held_units+p_reserve>risk.max_held_units
    THEN RETURN 'risk_capacity'; END IF;""",
            """    -- Money remains reserved at its full bound until independent reconciliation.
    -- This is a budget refusal, not an execution wait or a zero-cost conclusion.
    IF control.held_units+p_reserve>risk.max_held_units
    THEN RETURN 'risk_budget'; END IF;
    -- Only recent unknown work contributes to execution quarantine. Database time
    -- makes admission recover without a worker, scheduler, support reply or write.
    IF EXISTS(SELECT 1 FROM gmi.model_risk_isolations
        WHERE owner_user_id=p_owner AND resolved_at IS NULL
            AND isolated_at>statement_timestamp()-interval '60 seconds')
    THEN RETURN 'owner_risk_cooldown'; END IF;
    -- Ordinary accounts have a finite repeated-failure limit. The authoritative
    -- designated-account policy exempts personal product quotas, never shared
    -- monetary bounds, active-slot fairness or short execution quarantine.
    IF NOT gmi.designated_test_account(p_owner) AND EXISTS(
        SELECT 1 FROM gmi.model_risk_isolations trigger_event
        WHERE trigger_event.owner_user_id=p_owner
            AND trigger_event.isolated_at>statement_timestamp()-interval '3 hours'
            AND (SELECT count(*) FROM gmi.model_risk_isolations prior_event
                WHERE prior_event.owner_user_id=p_owner
                    AND prior_event.isolated_at<=trigger_event.isolated_at
                    AND prior_event.isolated_at>trigger_event.isolated_at-interval '1 hour')>=3)
    THEN RETURN 'owner_risk_rate_limit'; END IF;
    IF control.active_count+(SELECT count(*) FROM gmi.model_risk_isolations
        WHERE resolved_at IS NULL
            AND isolated_at>statement_timestamp()-interval '60 seconds')>=risk.max_unresolved
    THEN RETURN 'risk_cooldown'; END IF;""",
        ),
    ),
)

CONFIGURE_FINITE = successor(
    CONFIGURE,
    (
        (
            """       OR p_unresolved<(SELECT count(*) FROM gmi.model_risk_isolations
            WHERE resolved_at IS NULL)""",
            """       OR p_unresolved<(SELECT count(*) FROM gmi.model_risk_isolations
            WHERE resolved_at IS NULL
                AND isolated_at>statement_timestamp()-interval '60 seconds')""",
        ),
    ),
)

COMMAND_FINITE = successor(
    COMMAND,
    (
        (
            """        IF status='risk_capacity' AND control.active_count>0""",
            """        IF status='risk_cooldown' AND control.active_count>0""",
        ),
        (
            """    IF status='risk_capacity' AND control.active_count>0""",
            """    IF status='risk_cooldown' AND control.active_count>0""",
        ),
        (
            """            AND NOT EXISTS(SELECT 1 FROM gmi.model_risk_isolations i
                WHERE i.owner_user_id=q.owner_user_id AND i.resolved_at IS NULL)""",
            """            AND gmi.model_risk_availability(q.owner_user_id,0)='available'""",
        ),
        (
            """            +(SELECT count(*) FROM gmi.model_risk_isolations WHERE resolved_at IS NULL)>=risk.max_unresolved""",
            """            +(SELECT count(*) FROM gmi.model_risk_isolations
                WHERE resolved_at IS NULL
                    AND isolated_at>statement_timestamp()-interval '60 seconds')>=risk.max_unresolved""",
        ),
    ),
)
