"""Authenticated, digest-only handoff for an independently watched interval.

An Operator binds the reviewed change when opening a later interval. This
does not change the original decision, revive an observation or authorize a
companion. Only the service submits a task. The existing Operator offer and
service draw still own permission and charging. A receipt proves acceptance
by the product, never independent confirmation of the resulting work.
"""

from game_market_intel.storage.postgresql import (
    product_observation,
    standing_draw,
    standing_observation,
    standing_receipt,
)
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_gateway import FENCE
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

ENABLE = "provider_enable_intake(uuid,text,text,text,text)"
START = "provider_submit_task(uuid,uuid,text,text,text,uuid,text,text,timestamptz)"
FINISH = "provider_receive_task(uuid,uuid,text,text,text,uuid,text,text,text)"
READ = "provider_pending_task(uuid,text,text,text,integer)"
_LATEST = "NOT EXISTS(SELECT FROM gmi.provider_tasks u WHERE u.supersedes=t.parent)"
_UNACKED = "NOT EXISTS(SELECT FROM gmi.provider_deliveries d WHERE d.parent=t.parent)"
_COLUMNS = "execution_permit,ordinal,observation,receipt,parent"


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_intake_rules (
    original text PRIMARY KEY REFERENCES gmi.provider_intervals,
    proof text NOT NULL UNIQUE CHECK(proof ~ '{PIN}' AND proof<>'{ZERO}'),
    first_cycle integer NOT NULL CHECK(first_cycle IN (2,3)),
    profiles integer NOT NULL CHECK(profiles=2)
);
{_protect("provider_intake_rules")}
REVOKE INSERT ON gmi.provider_intake_rules FROM gmi_auth_function_owner;
CREATE TABLE gmi.provider_intakes (
    execution_permit text PRIMARY KEY REFERENCES gmi.provider_intervals
        ON DELETE RESTRICT,
    approval text NOT NULL UNIQUE CHECK(approval ~ '{PIN}' AND approval<>'{ZERO}'),
    supplement text NOT NULL REFERENCES gmi.provider_intake_rules(proof),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("provider_intakes")}
CREATE TABLE gmi.provider_tasks (
    execution_permit text REFERENCES gmi.provider_intakes,
    ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 17),
    parent uuid PRIMARY KEY,
    supersedes uuid REFERENCES gmi.provider_tasks(parent),
    session_pin text NOT NULL CHECK(session_pin ~ '{PIN}' AND session_pin<>'{ZERO}'),
    lane text NOT NULL CHECK(lane IN
        ('name','profile','identity','prepared','web','pdf')),
    intent text NOT NULL CHECK(intent ~ '{PIN}' AND intent<>'{ZERO}'),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline)),
    submitted timestamptz NOT NULL DEFAULT clock_timestamp(),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    UNIQUE NULLS NOT DISTINCT(execution_permit,ordinal,supersedes),
    UNIQUE(execution_permit,ordinal,parent),
    CHECK(deadline>submitted AND deadline<=submitted+interval '10 minutes')
);
{_protect("provider_tasks")}
CREATE TABLE gmi.provider_deliveries (
    execution_permit text NOT NULL,
    ordinal integer NOT NULL,
    observation text NOT NULL UNIQUE,
    receipt text NOT NULL UNIQUE CHECK(receipt ~ '{PIN}' AND receipt<>'{ZERO}'),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    PRIMARY KEY(execution_permit,ordinal),
    parent uuid NOT NULL,
    FOREIGN KEY(execution_permit,ordinal,parent)
        REFERENCES gmi.provider_tasks(execution_permit,ordinal,parent),
    FOREIGN KEY(execution_permit,ordinal,observation)
        REFERENCES gmi.provider_observations(execution_permit,ordinal,observation)
);
{_protect("provider_deliveries")}
"""


def enable() -> str:
    """Enrol in the same transaction as the original operator scope only."""
    return f"""
CREATE FUNCTION gmi.provider_enable_intake(
    p_request uuid,p_scope text,p_decision text,p_approval text,p_supplement text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $enable$
BEGIN
{OPERATOR_GUARD}
{FENCE}
    INSERT INTO gmi.provider_intakes(execution_permit,approval,supplement)
    SELECT i.execution_permit,p_approval,p_supplement
      FROM gmi.provider_intervals i JOIN gmi.provider_scopes s USING(execution_permit)
      WHERE s.request=p_request AND i.execution_permit=p_scope
        AND i.decision=p_decision AND s.inserted_xid=pg_current_xact_id()
        AND clock_timestamp()<s.deadline
        AND EXISTS(SELECT FROM gmi.provider_intake_rules t
            JOIN gmi.provider_intervals v ON v.execution_permit=t.original
            JOIN gmi.provider_scopes x ON x.execution_permit=t.original
            WHERE v.decision=p_decision AND v.cycle=1 AND t.proof=p_supplement
              AND x.owner_id=s.owner_id AND x.application=s.application
              AND i.cycle>=t.first_cycle AND v.ends=i.ends AND v.actor=i.actor)
        AND i.actor=encode(sha256(convert_to(session_user::text,'UTF8')),'hex')
        AND p_approval<>p_supplement AND p_decision NOT IN (p_approval,p_supplement)
        AND NOT EXISTS(SELECT FROM gmi.provider_decision_stops
                       WHERE decision=i.decision)
        AND NOT EXISTS(SELECT FROM gmi.provider_scope_stops
                       WHERE execution_permit=p_scope)
        AND NOT EXISTS(
            SELECT FROM gmi.provider_intakes k
            JOIN gmi.provider_intervals v USING(execution_permit)
            WHERE (v.decision=p_decision)<>(k.supplement=p_supplement));
    IF NOT FOUND THEN RAISE EXCEPTION 'No reviewed interval'; END IF;
    RETURN true;
END
$enable$;
REVOKE ALL ON FUNCTION gmi.{ENABLE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ENABLE} TO gmi_operator_runtime;
"""


_SERVICE = f"""
{FENCE}
    PERFORM gmi.password_policy_lock();
    IF p_owner IS DISTINCT FROM
       nullif(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,p_trial) IS DISTINCT FROM true
       OR p_parent IS NULL OR p_parent='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Invalid task session'; END IF;
    SELECT s.* INTO STRICT a FROM gmi.provider_scopes s
        JOIN gmi.provider_intervals i USING(execution_permit)
        JOIN gmi.provider_intakes k USING(execution_permit)
        JOIN gmi.evaluation_source_calls e ON e.permit=s.origin
        JOIN gmi.evaluation_source_windows w USING(sample)
        WHERE s.execution_permit=p_scope AND i.decision=p_decision
          AND s.owner_id=p_owner AND w.owner_id=p_owner AND w.trial_id=p_trial
          AND s.deployment=p_build AND s.starts<=clock_timestamp()
          AND clock_timestamp()<least(s.deadline,i.ends)
          AND k.inserted_xid<>pg_current_xact_id()
          AND NOT EXISTS(SELECT FROM gmi.provider_scope_stops
                         WHERE execution_permit=p_scope)
          AND NOT EXISTS(SELECT FROM gmi.provider_decision_stops
                         WHERE decision=p_decision);
"""


def service() -> str:
    """Stage an intent only. Never write an authorization."""
    units = ",\n".join(str(row) for row in standing_observation.UNITS)
    return f"""
CREATE FUNCTION gmi.provider_submit_task(
    p_owner uuid,p_trial uuid,p_build text,p_scope text,p_decision text,
    p_parent uuid,p_lane text,p_intent text,p_deadline timestamptz)
RETURNS integer LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $submit$
DECLARE a gmi.provider_scopes%ROWTYPE; next_slot integer; prior_parent uuid;
BEGIN
{_SERVICE}
    SELECT count(*)+1 INTO next_slot FROM gmi.provider_deliveries
        WHERE execution_permit=p_scope;
    -- Only supersede a timed-out intent before any Operator offer. Keep
    -- every parent. Expired offers follow the existing observation protocol.
    SELECT t.parent INTO prior_parent FROM gmi.provider_tasks t
        WHERE t.execution_permit=p_scope AND t.ordinal=next_slot
          AND t.deadline<=clock_timestamp()
          AND {_LATEST}
          AND NOT EXISTS(SELECT FROM gmi.provider_observations o
              WHERE o.execution_permit=p_scope AND o.ordinal=next_slot);
    IF (p_deadline<=a.deadline AND next_slot<=a.turns
        AND (SELECT count(*) FROM gmi.provider_draws c
                JOIN gmi.provider_intervals i USING(execution_permit)
                JOIN gmi.provider_observations o
                    USING(execution_permit,ordinal,observation)
                WHERE i.decision=p_decision AND o.lane=p_lane)
            < (SELECT normal+CASE WHEN lane='profile' THEN 2 ELSE 0 END
                FROM (VALUES {units}) cap(lane,purpose,normal,repair,http,amount)
                WHERE lane=p_lane)
        AND (CASE WHEN p_lane IN ('web','pdf','prepared') THEN 'image' ELSE p_lane END)
            =ANY(string_to_array(substr(a.purpose,9),','))
        AND NOT EXISTS(SELECT FROM gmi.provider_tasks t
          JOIN gmi.provider_intervals i USING(execution_permit)
          WHERE i.decision=p_decision
            AND t.parent IS DISTINCT FROM prior_parent
            AND {_LATEST}
            AND (t.execution_permit=p_scope OR (t.lane=p_lane AND t.intent=p_intent
                AND t.deadline>clock_timestamp()))
            AND {_UNACKED})
        AND NOT EXISTS(SELECT FROM gmi.provider_draws d
            JOIN gmi.provider_intakes k USING(execution_permit)
            JOIN gmi.provider_intervals i USING(execution_permit)
            WHERE i.decision=p_decision AND NOT EXISTS(
              SELECT FROM gmi.provider_deliveries v WHERE v.observation=d.observation))
        AND NOT EXISTS(SELECT FROM gmi.provider_draws d
          JOIN gmi.provider_intervals i USING(execution_permit)
          JOIN gmi.provider_observations o USING(execution_permit,ordinal,observation)
          WHERE i.decision=p_decision AND o.lane=p_lane AND o.intent=p_intent))
       IS NOT TRUE THEN RAISE EXCEPTION 'Task out of order'; END IF;
    INSERT INTO gmi.provider_tasks(execution_permit,ordinal,parent,session_pin,
                                   lane,intent,deadline,supersedes)
    VALUES(p_scope,next_slot,p_parent,{product_observation._SESSION},
           p_lane,p_intent,p_deadline,prior_parent);
    RETURN next_slot;
END
$submit$;
REVOKE ALL ON FUNCTION gmi.{START} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{START} TO gmi_authenticated_runtime;

CREATE FUNCTION gmi.provider_receive_task(
    p_owner uuid,p_trial uuid,p_build text,p_scope text,p_decision text,
    p_parent uuid,p_intent text,p_observation text,p_receipt text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $receive$
DECLARE a gmi.provider_scopes%ROWTYPE;
BEGIN
{_SERVICE}
    INSERT INTO gmi.provider_deliveries({_COLUMNS})
    SELECT t.execution_permit,t.ordinal,d.observation,p_receipt,t.parent
      FROM gmi.provider_tasks t
      JOIN gmi.provider_draws d USING(execution_permit,ordinal)
      JOIN gmi.provider_observations o USING(execution_permit,ordinal,observation)
      JOIN gmi.provider_turn_facts f ON f.request=d.request
          AND f.stage='closed'
      JOIN gmi.provider_turn_facts result ON result.request=d.request
          AND result.stage='observed' AND result.proof=p_receipt
      JOIN gmi.provider_turn_cells cell ON cell.request=d.request
      JOIN gmi.research_trial_discovery_runs r ON r.operation_id=d.request
      WHERE t.execution_permit=p_scope AND t.parent=p_parent AND t.parent=d.parent
        AND t.session_pin={product_observation._SESSION} AND d.session_pin=t.session_pin
        AND d.observation=p_observation AND t.intent=p_intent AND t.intent=o.intent
        AND o.lane=t.lane
        AND clock_timestamp()<least(t.deadline,o.expires,d.valid_until)
        AND d.inserted_xid<>pg_current_xact_id() AND cell.envelope IS NULL
        AND r.trial_id=p_trial AND r.owner_user_id=p_owner
        AND r.session_id=nullif(current_setting(
            'app.password_session_id',true),'')::uuid
        AND r.credential_digest=decode(nullif(current_setting(
             'app.password_credential_digest',true),''),'hex')
        AND r.closed AND NOT r.failed
        AND NOT EXISTS(SELECT FROM gmi.provider_turn_facts z
            WHERE z.request=d.request AND z.stage IN
            ('withdrawn','unknown','uncertain','rejected','cancelled','unavailable'));
    IF NOT FOUND THEN RAISE EXCEPTION 'No closed task'; END IF;
    RETURN true;
END
$receive$;
REVOKE ALL ON FUNCTION gmi.{FINISH} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{FINISH} TO gmi_authenticated_runtime;
"""


def pending() -> str:
    """Keep readback available after withdrawal. It never authorizes work."""
    return f"""
CREATE FUNCTION gmi.provider_pending_task(
    p_request uuid,p_scope text,p_decision text,p_approval text,p_ordinal integer)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $pending$
DECLARE result jsonb;
BEGIN
{OPERATOR_GUARD}
    SELECT jsonb_build_object(
        'parent',t.parent,'login',t.session_pin,'lane',t.lane,'intent',t.intent,
        'ordinal',t.ordinal,'deadline',t.deadline,'submitted',t.submitted,
        'scope',t.execution_permit,'approval',k.approval,'supplement',k.supplement,
        'observation',d.observation,'received',d.recorded,'receipt',d.receipt)
      INTO result FROM gmi.provider_tasks t
      JOIN gmi.provider_intakes k USING(execution_permit)
      JOIN gmi.provider_intervals i USING(execution_permit)
      JOIN gmi.provider_scopes s USING(execution_permit)
      LEFT JOIN gmi.provider_deliveries d ON d.parent=t.parent
      WHERE {_LATEST}
        AND t.execution_permit=p_scope AND i.decision=p_decision
        AND s.request=p_request AND k.approval=p_approval AND t.ordinal=p_ordinal
        AND i.actor=encode(sha256(convert_to(session_user::text,'UTF8')),'hex');
    RETURN result;
END
$pending$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_operator_runtime;
"""


def observe() -> str:
    """Retain every SC132 debit. No recovery unit becomes a standard draw."""
    sql = replace_once(
        standing_observation.offer(),
        "    IF p_replaces IS NOT NULL",
        f"""    IF EXISTS(SELECT FROM gmi.provider_draws d
            JOIN gmi.provider_intakes k USING(execution_permit)
            JOIN gmi.provider_intervals i USING(execution_permit)
            WHERE i.decision=grant_row.decision AND NOT EXISTS(
              SELECT FROM gmi.provider_deliveries v WHERE v.observation=d.observation))
    THEN RAISE EXCEPTION 'Unconfirmed earlier product acceptance'; END IF;
    IF EXISTS(SELECT FROM gmi.provider_intakes k
               WHERE k.execution_permit=p_scope)
    THEN
        IF NOT EXISTS(SELECT FROM gmi.provider_tasks t
            WHERE t.execution_permit=p_scope AND t.ordinal=p_ordinal
              AND t.inserted_xid<>pg_current_xact_id() AND t.lane=p_lane
              AND t.intent=p_intent AND t.submitted<=approved
              AND {_LATEST}
              AND t.deadline>=expires)
        THEN RAISE EXCEPTION 'Missing matching authenticated task'; END IF;
        IF p_lane='profile' THEN unit.normal:=unit.normal+2; END IF;
    END IF;
    IF p_replaces IS NOT NULL""",
    )
    return replace_once(
        sql,
        "CREATE FUNCTION gmi.provider_observe(",
        "CREATE OR REPLACE FUNCTION gmi.provider_observe(",
    )


def claim() -> str:
    """Retain the original task checks including pre-admission for names."""
    sql = replace_once(
        standing_draw.claim(),
        "        AND x.intent=p_rights",
        f"""        AND x.intent=p_rights
        AND (NOT EXISTS(SELECT FROM gmi.provider_intakes WHERE execution_permit=p_scope)
          OR EXISTS(SELECT FROM gmi.provider_tasks t
             WHERE t.execution_permit=p_scope AND t.ordinal=x.ordinal
               AND t.lane=x.lane AND t.parent=p_parent AND t.intent=x.intent
               AND t.session_pin={product_observation._SESSION}
               AND t.submitted<=x.approved AND x.expires<=t.deadline
               AND NOT EXISTS(SELECT FROM gmi.provider_tasks u
                              WHERE u.supersedes=t.parent)))""",
    )
    return replace_once(
        sql,
        "CREATE FUNCTION gmi.provider_draw(",
        "CREATE OR REPLACE FUNCTION gmi.provider_draw(",
    )


def receipt() -> str:
    sql = replace_once(
        standing_receipt.receipt(),
        "               'claimed',c.request IS NOT NULL,",
        """               'delivered',CASE WHEN EXISTS(
                    SELECT FROM gmi.provider_intakes k
                    WHERE k.execution_permit=o.execution_permit) THEN EXISTS(
                    SELECT FROM gmi.provider_deliveries a
                    WHERE a.observation=o.observation) END,
               'claimed',(c.request IS NOT NULL),""",
    )
    sql = replace_once(
        sql,
        "    RETURN d;",
        """    IF EXISTS(SELECT FROM gmi.provider_intakes
               WHERE execution_permit=p_scope)
    THEN
        SELECT d||jsonb_build_object('approval',k.approval,'supplement',k.supplement)
          INTO STRICT d FROM gmi.provider_intakes k WHERE k.execution_permit=p_scope;
    END IF;
    RETURN d;""",
    )
    return replace_once(
        sql,
        "CREATE FUNCTION gmi.provider_interval_receipt(",
        "CREATE OR REPLACE FUNCTION gmi.provider_interval_receipt(",
    )
