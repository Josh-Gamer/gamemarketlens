"""Inactive web money projection into the existing shared and owner ledgers.

This is not product admission or a supplier-credit allowance. The eventual owner
must bind the formal plan, daily risk, session, lease, rights and verified quote.
No migration, runtime route or grant installs this candidate. Short transactions
only; source scheduling, HTTP and response parsing never hold these money locks.
"""

from game_market_intel.storage.postgresql import (
    official_web_collection_schema as journal,
)
from game_market_intel.storage.postgresql.private_research_upgrade import successor

# Reviewed, fixed SQL successors; predecessor bytes remain unchanged.
# ruff: noqa: E501
LOCK_SIGNATURE = "lock_official_web_money_internal(uuid)"
PROJECT_SIGNATURE = "project_official_web_money_internal()"

LOCK = """
CREATE FUNCTION gmi.lock_official_web_money_internal(p_owner uuid)
RETURNS void LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_money_lock$
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR current_setting('transaction_isolation') IS DISTINCT FROM 'read committed'
    THEN RAISE EXCEPTION 'Web money owner unavailable.'; END IF;
    -- Same order as existing model reservations. Before the web journal row.
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web shared money control unavailable.'; END IF;
    PERFORM owner_user_id FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web owner money control unavailable.'; END IF;
END;
$web_money_lock$;
"""

PROJECT = """
CREATE FUNCTION gmi.project_official_web_money_internal()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_money_project$
DECLARE control gmi.research_cost_control%ROWTYPE; account gmi.research_cost_owners%ROWTYPE;
    risk gmi.model_risk_control%ROWTYPE;
    previous_hold bigint:=0; previous_spent bigint:=0; next_hold bigint; next_spent bigint;
    reserve_value bigint; hold_delta bigint; spent_delta bigint;
BEGIN
    reserve_value:=(NEW.record#>>'{binding,supplier_quote,reserve_usd_nano}')::bigint;
    next_hold:=CASE WHEN NEW.record->>'state'='released' OR NEW.record->>'money' IS NOT NULL
        THEN 0 ELSE reserve_value END;
    next_spent:=COALESCE((NEW.record#>>'{money,actual_usd_nano}')::bigint,0);
    IF reserve_value IS NULL OR reserve_value NOT BETWEEN 0 AND 9000000000000000
       OR next_spent NOT BETWEEN 0 AND 9000000000000000
    THEN RAISE EXCEPTION 'Web money amount unavailable.'; END IF;
    IF TG_OP='UPDATE' THEN
        IF NEW.owner_user_id IS DISTINCT FROM OLD.owner_user_id OR NEW.record->'binding' IS DISTINCT FROM OLD.record->'binding'
        THEN RAISE EXCEPTION 'Web money binding changed.'; END IF;
        previous_hold:=CASE WHEN OLD.record->>'state'='released' OR OLD.record->>'money' IS NOT NULL
            THEN 0 ELSE reserve_value END;
        previous_spent:=COALESCE((OLD.record#>>'{money,actual_usd_nano}')::bigint,0);
        -- Observation/projection/credit acknowledgement does not acquire global
        -- money locks. Neither provider-reported usage nor content failure settles USD.
        IF next_hold=previous_hold AND next_spent=previous_spent THEN RETURN NEW; END IF;
        IF next_hold>previous_hold OR next_spent<previous_spent
        THEN RAISE EXCEPTION 'Web money projection cannot reopen or erase liability.'; END IF;
    ELSIF NEW.record->>'state' IS DISTINCT FROM 'reserved' OR NEW.revision<>1 THEN
        RAISE EXCEPTION 'Web money registration state unavailable.';
    END IF;
    PERFORM gmi.lock_official_web_money_internal(NEW.owner_user_id);
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1;
    SELECT * INTO account FROM gmi.research_cost_owners WHERE owner_user_id=NEW.owner_user_id;
    hold_delta:=next_hold-previous_hold; spent_delta:=next_spent-previous_spent;
    IF TG_OP='INSERT' THEN
        SELECT * INTO risk FROM gmi.model_risk_control WHERE singleton=1;
        IF NOT control.enabled OR NOT account.eligible OR risk.singleton IS NULL OR NOT risk.enabled
           OR control.held_units+reserve_value>risk.max_held_units
           OR (control.limit_units IS NOT NULL AND control.spent_units+control.held_units+reserve_value>control.limit_units)
           OR (account.limit_units IS NOT NULL AND account.spent_units+account.held_units+reserve_value>account.limit_units)
           OR EXISTS(SELECT 1 FROM gmi.official_web_collection_records r
               WHERE r.record#>>'{binding,supplier_quote,account_sha256}'=NEW.record#>>'{binding,supplier_quote,account_sha256}'
                 AND (r.record#>>'{money,actual_usd_nano}')::bigint>(r.record#>>'{binding,supplier_quote,reserve_usd_nano}')::bigint)
        THEN RAISE EXCEPTION 'Web shared or owner money budget unavailable.'; END IF;
    END IF;
    -- Late/over-quote spend within the existing ledger's storage constraints is
    -- accepted after revocation. A finite ledger-limit violation rolls back the
    -- whole acknowledgement and keeps the original unknown hold, never a clamp.
    IF control.held_units<previous_hold OR account.held_units<previous_hold
       OR control.held_units+hold_delta NOT BETWEEN 0 AND 9000000000000000
       OR account.held_units+hold_delta NOT BETWEEN 0 AND 9000000000000000
       OR control.spent_units+spent_delta NOT BETWEEN 0 AND 9000000000000000
       OR account.spent_units+spent_delta NOT BETWEEN 0 AND 9000000000000000
    THEN RAISE EXCEPTION 'Web money projection totals differ.'; END IF;
    UPDATE gmi.research_cost_control SET held_units=held_units+hold_delta,spent_units=spent_units+spent_delta WHERE singleton=1;
    UPDATE gmi.research_cost_owners SET held_units=held_units+hold_delta,spent_units=spent_units+spent_delta
        WHERE owner_user_id=NEW.owner_user_id;
    -- Deliberately no active_count, model permit or product-attempt mutation.
    RETURN NEW;
END;
$web_money_project$;
"""

REGISTER = successor(
    journal.REGISTER,
    (
        (
            "    SELECT * INTO item FROM gmi.official_web_collection_records WHERE operation_id=operation;",
            "    PERFORM gmi.lock_official_web_money_internal(p_owner);\n"
            "    SELECT * INTO item FROM gmi.official_web_collection_records WHERE operation_id=operation;",
        ),
    ),
)
COMMAND = successor(
    journal.COMMAND,
    (
        (
            "    SELECT * INTO item FROM gmi.official_web_collection_records\n"
            "      WHERE owner_user_id=p_owner AND operation_id=p_operation AND binding_sha256=p_binding FOR UPDATE;",
            "    IF p_action IN('release','money') THEN\n"
            "        PERFORM gmi.lock_official_web_money_internal(p_owner);\n"
            "    END IF;\n"
            "    SELECT * INTO item FROM gmi.official_web_collection_records\n"
            "      WHERE owner_user_id=p_owner AND operation_id=p_operation AND binding_sha256=p_binding FOR UPDATE;",
        ),
    ),
)

TRIGGER = """
-- Installation is a transaction, before any web admission. Existing journal rows
-- cannot be silently treated as already included in the shared money counters.
LOCK TABLE gmi.official_web_collection_records IN ACCESS EXCLUSIVE MODE;
DO $web_money_install$
BEGIN
    IF EXISTS(SELECT 1 FROM gmi.official_web_collection_records)
    THEN RAISE EXCEPTION 'Web money installation requires an empty journal or a separately reviewed backfill.'; END IF;
END;
$web_money_install$;
CREATE TRIGGER official_web_shared_money
AFTER INSERT OR UPDATE OF record ON gmi.official_web_collection_records
FOR EACH ROW EXECUTE FUNCTION gmi.project_official_web_money_internal();
"""

FUNCTIONS = (LOCK, PROJECT, REGISTER, COMMAND)
FUNCTION_SIGNATURES = (LOCK_SIGNATURE, PROJECT_SIGNATURE)


def security_statements() -> tuple[str, ...]:
    return tuple(
        f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        for signature in FUNCTION_SIGNATURES
    )
