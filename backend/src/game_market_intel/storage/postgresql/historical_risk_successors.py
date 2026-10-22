"""Separate the original usage bound from the amount still held at settlement."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# ruff: noqa: E501


def successor(definition: str, replacements: tuple[tuple[str, str], ...]) -> str:
    """The admitted live definition already uses CREATE OR REPLACE FUNCTION."""
    for old, new in replacements:
        definition = replace_once(definition, old, new)
    return definition


def reconciliation(definition: str) -> str:
    """Apply to the exact admitted operator and bound-settlement definitions."""
    return successor(
        definition,
        (
            (
                "    released bigint;\n    owner_id uuid;",
                "    released bigint;\n    original_reserved bigint;\n    historical_hold jsonb;\n    owner_id uuid;",
            ),
            (
                "    IF amount IS NULL OR amount IS DISTINCT FROM (p_evidence->>'amount_usd_nano')::bigint\n       OR released IS NULL OR released<1 OR amount<0 OR amount>released",
                """    original_reserved:=released;
    historical_hold:=gmi.historical_model_hold(p_kind,p_operation,p_stage,original_reserved);
    released:=(historical_hold->>'held_units')::bigint;
    IF amount IS NULL OR amount IS DISTINCT FROM (p_evidence->>'amount_usd_nano')::bigint
       OR original_reserved IS NULL OR original_reserved<1 OR amount<0 OR amount>original_reserved
       OR released IS NULL OR released<0 OR released>original_reserved
       OR (released=0 AND (historical_hold->'disposition'->>'action' IS DISTINCT FROM 'close'
            OR NOT slot_previously_released))""",
            ),
            (
                "        actor_sha256)\n    VALUES(p_kind,p_operation,p_stage,owner_id,p_expected_sha256,item,p_evidence,\n        p_evidence->>'response_id',amount,released,\n        encode(sha256(convert_to(session_user,'UTF8')),'hex'))",
                """        actor_sha256,historical_risk_revision)
    VALUES(p_kind,p_operation,p_stage,owner_id,p_expected_sha256,item,p_evidence,
        p_evidence->>'response_id',amount,released,
        encode(sha256(convert_to(session_user,'UTF8')),'hex'),
        (historical_hold->'disposition'->>'revision')::integer)""",
            ),
        ),
    )


def incident_state(definition: str) -> str:
    """Keep actual unknown; only a bound audit receipt permits a smaller hold."""
    return successor(
        definition,
        (
            (
                """                'actual_units',s.spent,'held_units',CASE
                    WHEN s.state IN ('reserved','dispatched','uncertain') AND s.spent IS NULL
                    THEN s.reserved ELSE 0 END) ORDER BY s.stage)) AS value""",
                """                'actual_units',s.spent,'held_units',CASE
                    WHEN s.state IN ('reserved','dispatched','uncertain') AND s.spent IS NULL
                    THEN (gmi.historical_model_hold(r.kind,r.operation_id,s.stage,s.reserved)->>'held_units')::bigint
                    ELSE 0 END,
                'risk_disposition',gmi.historical_model_hold(r.kind,r.operation_id,s.stage,s.reserved)->'disposition'
                ) ORDER BY s.stage)) AS value""",
            ),
        ),
    )
