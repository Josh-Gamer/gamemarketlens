"""Literal SC16 successors; timeout isolation never asserts remote completion."""

from game_market_intel.storage.postgresql.model_execution_fencing import (
    STRATEGY_COMMAND,
)
from game_market_intel.storage.postgresql.model_execution_reconciliation import (
    RECONCILE_AFTER_EXECUTION,
)
from game_market_intel.storage.postgresql.model_execution_release import RELEASE
from game_market_intel.storage.postgresql.model_execution_schema import RECORD
from game_market_intel.storage.postgresql.model_recovery_schema import AVAILABILITY
from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

# Frozen predecessor literals are retained for count-checked substitutions.
# ruff: noqa: E501
RELEASE_WITH_ISOLATION = successor(
    RELEASE,
    (
        (
            "    observation jsonb;\nBEGIN",
            """    observation jsonb;
    unknown_remote boolean:=false;
    dispatched_stages text[]:=ARRAY[]::text[];
    isolated_hold bigint:=0;
BEGIN""",
        ),
        (
            "    IF item->>'slot_released'='true' THEN RETURN false; END IF;",
            """    IF item->>'slot_released'='true' THEN
        PERFORM gmi.refresh_model_risk(p_kind,p_operation);
        RETURN false;
    END IF;""",
        ),
        (
            """            IF observation IS NULL THEN RETURN false; END IF;
            evidence:=evidence || jsonb_build_array(observation);""",
            """            dispatched_stages:=array_append(dispatched_stages,selected_stage);
            isolated_hold:=isolated_hold+CASE
                WHEN p_kind='translation' THEN (item->>'reserved_units')::bigint
                WHEN p_kind='research' THEN (item->>(selected_stage || '_reserved'))::bigint
                ELSE (item->>(CASE selected_stage WHEN 'extraction'
                    THEN 'synthesis_reserved' ELSE 'review_reserved' END))::bigint END;
            IF observation IS NULL THEN unknown_remote:=true;
            ELSE evidence:=evidence || jsonb_build_array(observation); END IF;""",
        ),
        (
            "    IF jsonb_array_length(evidence)=0 THEN RETURN false; END IF;",
            """    IF cardinality(dispatched_stages)=0 THEN RETURN false; END IF;
    IF unknown_remote AND NOT EXISTS(SELECT 1 FROM gmi.model_risk_control
        WHERE singleton=1 AND enabled) THEN RETURN false; END IF;""",
        ),
        (
            """    INSERT INTO gmi.model_execution_releases(kind,operation_id,owner_user_id,
        prior_state_sha256,terminal_evidence)
    VALUES(p_kind,p_operation,p_owner,
        encode(sha256(convert_to((item-ARRAY['session_id','credential_digest',
            'session_policy'])::text,'UTF8')),'hex'),evidence);""",
            """    IF unknown_remote THEN
        INSERT INTO gmi.model_risk_isolations(kind,operation_id,owner_user_id,
            stages,prior_state_sha256,held_units)
        VALUES(p_kind,p_operation,p_owner,dispatched_stages,
            encode(sha256(convert_to((item-ARRAY['session_id','credential_digest',
                'session_policy'])::text,'UTF8')),'hex'),isolated_hold);
    ELSE
        INSERT INTO gmi.model_execution_releases(kind,operation_id,owner_user_id,
            prior_state_sha256,terminal_evidence)
        VALUES(p_kind,p_operation,p_owner,
            encode(sha256(convert_to((item-ARRAY['session_id','credential_digest',
                'session_policy'])::text,'UTF8')),'hex'),evidence);
    END IF;""",
        ),
    ),
)

_RECORD_END = """    RETURN true;
END;
$execution_record$;"""
RECORD_WITH_REFRESH = successor(
    RECORD,
    (
        (
            _RECORD_END,
            """    PERFORM gmi.refresh_model_risk(p_kind,p_operation);
"""
            + _RECORD_END,
        ),
    ),
)

STRATEGY_WITH_ISOLATION = replace_once(
    STRATEGY_COMMAND,
    """            WHERE e.kind='strategy' AND e.operation_id=p_run
                AND e.owner_user_id=p_owner) THEN""",
    """            WHERE e.kind='strategy' AND e.operation_id=p_run
                AND e.owner_user_id=p_owner) OR (item.slot_released AND EXISTS(
            SELECT 1 FROM gmi.model_risk_isolations e
            WHERE e.kind='strategy' AND e.operation_id=p_run
                AND e.owner_user_id=p_owner)) THEN""",
)

RECONCILE_WITH_ISOLATION = replace_once(
    RECONCILE_AFTER_EXECUTION,
    """            AND e.owner_user_id=owner_id)
    THEN RAISE EXCEPTION 'Model execution release evidence unavailable.'; END IF;""",
    """            AND e.owner_user_id=owner_id)
        AND NOT EXISTS(SELECT 1 FROM gmi.model_risk_isolations e
            WHERE e.kind=p_kind AND e.operation_id=p_operation
                AND e.owner_user_id=owner_id)
    THEN RAISE EXCEPTION 'Model execution release evidence unavailable.'; END IF;""",
)
RECONCILE_WITH_ISOLATION = replace_once(
    RECONCILE_WITH_ISOLATION,
    """    RETURN to_jsonb(receipt);
END;
$model_reconcile$;""",
    """    PERFORM gmi.refresh_model_risk(p_kind,p_operation);
    RETURN to_jsonb(receipt);
END;
$model_reconcile$;""",
)

AVAILABILITY_WITH_ISOLATION = successor(
    AVAILABILITY,
    (
        (
            "    account gmi.research_cost_owners%ROWTYPE;\nBEGIN",
            "    account gmi.research_cost_owners%ROWTYPE;\n    risk_state text;\nBEGIN",
        ),
        (
            """    IF NOT control.enabled OR NOT account.eligible THEN RETURN 'disabled'; END IF;
    IF control.active_count>=control.max_active""",
            """    IF NOT control.enabled OR NOT account.eligible THEN RETURN 'disabled'; END IF;
    risk_state:=gmi.model_risk_availability(p_owner,0);
    IF risk_state<>'available' THEN RETURN risk_state; END IF;
    IF control.active_count>=control.max_active""",
        ),
    ),
)
