"""SC15 successor: held money can settle after execution has already ended."""

# Literal predecessor SQL is kept byte-exact for count-checked substitution.
# ruff: noqa: E501
from game_market_intel.storage.postgresql.model_recovery_schema import RECONCILE
from game_market_intel.storage.postgresql.private_research_upgrade import successor

RECONCILE_AFTER_EXECUTION = successor(
    RECONCILE,
    (
        (
            "    slot_done boolean;\n    key text;",
            "    slot_done boolean;\n    slot_previously_released boolean;\n    key text;",
        ),
        (
            """    IF review->>'sha256' IS DISTINCT FROM p_expected_sha256
       OR item->>'slot_released' IS DISTINCT FROM 'false'
    THEN RAISE EXCEPTION 'Model recovery review changed.'; END IF;
    owner_id:=(item->>'owner_user_id')::uuid;""",
            """    IF review->>'sha256' IS DISTINCT FROM p_expected_sha256
    THEN RAISE EXCEPTION 'Model recovery review changed.'; END IF;
    owner_id:=(item->>'owner_user_id')::uuid;
    slot_previously_released:=(item->>'slot_released')::boolean;
    IF slot_previously_released AND NOT EXISTS(
        SELECT 1 FROM gmi.model_execution_releases e
        WHERE e.kind=p_kind AND e.operation_id=p_operation
            AND e.owner_user_id=owner_id)
    THEN RAISE EXCEPTION 'Model execution release evidence unavailable.'; END IF;
    IF EXISTS(
        SELECT 1 FROM gmi.model_executions e
        WHERE e.kind=p_kind AND e.operation_id=p_operation AND e.stage=p_stage
            AND (e.binding->>'request_sha256' IS DISTINCT FROM
                    p_evidence->>'request_sha256'
                OR (e.response_id IS NOT NULL AND e.response_id IS DISTINCT FROM
                    p_evidence->>'response_id')
                OR (e.remote_status IN ('completed','failed','incomplete','cancelled')
                    AND e.remote_status IS DISTINCT FROM p_evidence->>'status')))
    THEN RAISE EXCEPTION 'Model recovery execution binding changed.'; END IF;""",
        ),
        (
            """    IF account.owner_user_id IS NULL OR account.active_count<1 OR control.active_count<1
    THEN RAISE EXCEPTION 'Model recovery accounting unavailable.'; END IF;""",
            """    IF account.owner_user_id IS NULL OR (NOT slot_previously_released
        AND (account.active_count<1 OR control.active_count<1))
    THEN RAISE EXCEPTION 'Model recovery accounting unavailable.'; END IF;""",
        ),
        (
            """        spent_units=spent_units+amount,active_count=active_count-CASE WHEN slot_done THEN 1 ELSE 0 END
        WHERE singleton=1;""",
            """        spent_units=spent_units+amount,active_count=active_count-
            CASE WHEN slot_done AND NOT slot_previously_released THEN 1 ELSE 0 END
        WHERE singleton=1;""",
        ),
        (
            """        spent_units=spent_units+amount,active_count=active_count-CASE WHEN slot_done THEN 1 ELSE 0 END
        WHERE owner_user_id=owner_id;""",
            """        spent_units=spent_units+amount,active_count=active_count-
            CASE WHEN slot_done AND NOT slot_previously_released THEN 1 ELSE 0 END
        WHERE owner_user_id=owner_id;""",
        ),
        (
            "extraction_spent=amount,slot_released=slot_done WHERE operation_id=p_operation;",
            "extraction_spent=amount,slot_released=slot_done OR slot_previously_released "
            "WHERE operation_id=p_operation;",
        ),
        (
            "synthesis_spent=amount,slot_released=slot_done WHERE operation_id=p_operation;",
            "synthesis_spent=amount,slot_released=slot_done OR slot_previously_released "
            "WHERE operation_id=p_operation;",
        ),
        (
            """            UPDATE gmi.strategy_attempts SET synthesis_state='settled',synthesis_spent=amount,
                state=CASE WHEN slot_done THEN 'failed' ELSE 'uncertain' END,
                slot_released=slot_done,updated_at=greatest(clock_timestamp(),updated_at)""",
            """            UPDATE gmi.strategy_attempts SET synthesis_state='settled',synthesis_spent=amount,
                state=CASE WHEN slot_done THEN 'failed' ELSE 'uncertain' END,
                slot_released=slot_done OR slot_previously_released,
                updated_at=greatest(clock_timestamp(),updated_at)""",
        ),
        (
            """            UPDATE gmi.strategy_attempts SET review_state='settled',review_spent=amount,
                state=CASE WHEN slot_done THEN 'failed' ELSE 'uncertain' END,
                slot_released=slot_done,updated_at=greatest(clock_timestamp(),updated_at)""",
            """            UPDATE gmi.strategy_attempts SET review_state='settled',review_spent=amount,
                state=CASE WHEN slot_done THEN 'failed' ELSE 'uncertain' END,
                slot_released=slot_done OR slot_previously_released,
                updated_at=greatest(clock_timestamp(),updated_at)""",
        ),
    ),
)  # noqa: E501
