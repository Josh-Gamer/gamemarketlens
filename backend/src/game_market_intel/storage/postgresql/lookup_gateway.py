"""One reviewed lookup within the existing discovery and quota machinery.

The private overloads retain the predecessor's full checks for every other
incident. They have no public or runtime entry point. The security definer
that owns these tables invokes them only for the independently bound order.
"""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_permit_bindings import (
    DISCOVERY_SIGNATURE,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.source_unknown_scope import SIGNATURE


def _private(c: Connection, sig: str, name: str) -> str:
    predecessor, rest = sig.split("(")
    ddl = replace_once(
        body(c, sig),
        f"CREATE OR REPLACE FUNCTION gmi.{predecessor}(",
        f"CREATE FUNCTION gmi.{name}(",
    )
    return (
        replace_once(ddl, "SECURITY DEFINER", "SECURITY INVOKER")
        + f";\nREVOKE ALL ON FUNCTION gmi.{name}({rest} FROM PUBLIC;\n"
    )


def private(c: Connection) -> str:
    unresolved = replace_once(
        _private(c, SIGNATURE, "lookup_other_unknown"),
        "WHERE w.trial_id=p_trial AND g.supplier=p_provider AND (",
        """WHERE w.trial_id=p_trial AND g.supplier=p_provider AND NOT EXISTS (
            SELECT FROM gmi.lookup_orders o
            WHERE p_provider='igdb' AND o.request=p_operation
              AND o.origin=x.permit AND w.owner_id=o.owner_id
              AND w.stopped_at IS NOT NULL AND y.permit IS NULL
              AND x.slot=g.first_pos AND x.slot>=17
              AND o.authorized<=statement_timestamp()
              AND statement_timestamp()<o.deadline
              AND NOT EXISTS (SELECT FROM gmi.lookup_facts f
                  WHERE f.request=o.request AND f.stage='withdrawn')
        ) AND (""",
    )
    # At the last independent read only this order's own in-flight marker
    # may be present. The original dispatch checks still require completion
    # before any new permit for this provider.
    unresolved = replace_once(
        unresolved,
        "d.provider=p_provider AND NOT d.completed",
        """d.provider=p_provider AND NOT d.completed AND NOT EXISTS(
            SELECT FROM gmi.lookup_facts f
            WHERE f.request=p_operation AND f.request=d.operation_id
              AND f.permit=d.permit_id AND f.stage IN
                  ('issuing','validating','querying','revoking')
              AND NOT EXISTS(SELECT FROM gmi.lookup_facts n
                  WHERE n.request=f.request AND n.ordinal>f.ordinal))""",
    )
    dispatch = replace_once(
        _private(c, DISCOVERY_SIGNATURE, "lookup_discovery"),  # Frozen predecessor.
        "gmi.source_provider_unknown(p_trial,provider_name,p_operation)",
        "gmi.lookup_other_unknown(p_trial,provider_name,p_operation)",
    )
    # Ordinary discovery may open the parent for its owner. Once enrolled,
    # changes to this exact operation must use the reviewed journal.
    ordinary = replace_once(
        body(c, DISCOVERY_SIGNATURE),
        "    IF p_action IN ('observe','finish','close') THEN",
        """    IF p_action<>'begin' AND EXISTS(
        SELECT FROM gmi.lookup_orders WHERE request=p_operation)
        AND NOT (p_action='close' AND p_failed IS TRUE
            AND NOT EXISTS(SELECT FROM gmi.source_turns
                           WHERE operation_id=p_operation)
            AND NOT EXISTS(SELECT FROM gmi.research_trial_discovery
                           WHERE operation_id=p_operation)
            AND NOT EXISTS(SELECT FROM gmi.lookup_facts
                           WHERE request=p_operation AND stage<>'withdrawn'))
    THEN RAISE EXCEPTION 'Dedicated operation requires its own journal'; END IF;
    IF p_action IN ('observe','finish','close') THEN""",
    )
    return unresolved + dispatch + ordinary + ";\n"


AUTHORIZE = (
    "lookup_authorize(uuid,uuid,uuid,text,text,text,text,text,text,text,"
    "text,text,integer,timestamptz,timestamptz,integer)"
)
WITHDRAW = "lookup_withdraw(uuid,text,text)"
FENCE = """
    IF current_setting('transaction_isolation')<>'read committed'
       OR pg_try_advisory_xact_lock(18413,15) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Lookup handoff unavailable'; END IF;
"""


def operator() -> str:
    return f"""
CREATE FUNCTION gmi.lookup_authorize(
    p_request uuid,p_origin uuid,p_owner uuid,p_app text,p_assignment text,
    p_clearance text,p_history text,p_operation text,p_mandate text,p_build text,
    p_executor text,p_custodian text,p_subject integer,p_approved timestamptz,
    p_until timestamptz,p_cleanup integer)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $lookup$
DECLARE trial uuid; stamp timestamptz;
BEGIN
{OPERATOR_GUARD}
{FENCE}
    PERFORM gmi.password_policy_lock();
    SELECT w.trial_id INTO STRICT trial FROM gmi.evaluation_source_calls c
        JOIN gmi.evaluation_source_windows w USING(sample)
        JOIN gmi.evaluation_plans p USING(study)
        LEFT JOIN gmi.evaluation_source_results r USING(permit)
        WHERE c.permit=p_origin AND c.slot IN (17,21,25,29,33,37)
          AND r.permit IS NULL AND w.owner_id=p_owner AND p.owner_id=p_owner
          AND p.withdrawn IS NOT NULL AND w.stopped_at IS NOT NULL
          AND w.activated_at<=c.issued AND c.issued<=w.stopped_at
          AND w.stopped_at<=p_approved AND p.withdrawn<=p_approved;
    stamp:=clock_timestamp();
    IF p_approved>stamp OR p_until<=stamp+make_interval(secs=>p_cleanup)
       OR p_request=p_origin OR p_build=repeat('0',40)
       OR (SELECT count(DISTINCT v) FROM unnest(ARRAY[p_app,p_assignment,
          p_clearance,p_history,p_operation,p_mandate,p_executor,p_custodian]) AS a(v)
          WHERE v ~ '{PIN}' AND v<>'{ZERO}')<>8
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,trial) IS DISTINCT FROM true
       OR EXISTS(SELECT FROM gmi.evaluation_plans WHERE withdrawn IS NULL)
       OR EXISTS(SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
       OR EXISTS(SELECT FROM gmi.evaluation_source_windows WHERE stopped_at IS NULL)
       OR EXISTS(SELECT FROM gmi.source_turns WHERE provider='igdb'
                    AND state IN ('waiting','running'))
       OR EXISTS(SELECT FROM gmi.research_trial_discovery_runs
                    WHERE operation_id=p_request)
       OR EXISTS(SELECT FROM gmi.lookup_orders)
    THEN RAISE EXCEPTION 'Lookup enrollment unavailable'; END IF;
    INSERT INTO gmi.lookup_orders(request,origin,owner_id,application,assignment,
        clearance,history,operation,mandate,deployment,executor,custodian,
        subject,actor,authorized,
        deadline,cleanup_seconds)
    VALUES(p_request,p_origin,p_owner,p_app,p_assignment,p_clearance,p_history,
        p_operation,p_mandate,p_build,p_executor,p_custodian,p_subject,
        encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),
        p_approved,p_until,p_cleanup);
    IF gmi.lookup_other_unknown(trial,'igdb',p_request) IS DISTINCT FROM false
    THEN RAISE EXCEPTION 'Separate source uncertainty'; END IF;
    RETURN true;
END
$lookup$;
REVOKE ALL ON FUNCTION gmi.{AUTHORIZE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{AUTHORIZE} TO gmi_operator_runtime;
CREATE FUNCTION gmi.lookup_withdraw(p_request uuid,p_clearance text,p_receipt text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $withdraw$
DECLARE observed_at timestamptz;
BEGIN
{OPERATOR_GUARD}
{FENCE}
    -- The application fence serializes writers. Orders are immutable.
    PERFORM 1 FROM gmi.lookup_orders
      WHERE request=p_request AND clearance=p_clearance;
    IF NOT FOUND THEN RAISE EXCEPTION 'Lookup unavailable'; END IF;
    observed_at:=clock_timestamp();
    INSERT INTO gmi.lookup_facts(request,ordinal,stage,proof,bound,stamp,recorded)
    SELECT p_request,count(*)+1,'withdrawn',p_receipt,p_clearance,
           observed_at,observed_at
    FROM gmi.lookup_facts WHERE request=p_request;
    RETURN true;
END
$withdraw$;
REVOKE ALL ON FUNCTION gmi.{WITHDRAW} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{WITHDRAW} TO gmi_operator_runtime;
"""
