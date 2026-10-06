"""Fence late strategy writes after an evidence-backed execution release."""

from game_market_intel.storage.postgresql.private_research_upgrade import successor
from game_market_intel.storage.postgresql.strategy_commands import COMMAND

STRATEGY_COMMAND = successor(
    COMMAND,
    (
        (
            "        stamp:=greatest(stamp,item.updated_at);",
            """        IF item.slot_released AND EXISTS(
            SELECT 1 FROM gmi.model_execution_releases e
            WHERE e.kind='strategy' AND e.operation_id=p_run
                AND e.owner_user_id=p_owner) THEN
            IF p_action='fail' THEN
                RETURN to_jsonb(item)-ARRAY[
                    'session_id','credential_digest','session_policy'];
            END IF;
            RAISE EXCEPTION 'Strategic execution is closed for reconciliation.';
        END IF;
        stamp:=greatest(stamp,item.updated_at);""",
        ),
    ),
)
