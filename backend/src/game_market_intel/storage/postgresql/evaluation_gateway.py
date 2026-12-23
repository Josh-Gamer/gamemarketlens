"""Typed study entry points for the existing authenticated backend and operator.

Install as the function owner after installing all private tables and internal
procedures. No generic command, operator enrollment, ordinary API route, table
grant or execution window. An empty catalog is closed by construction.
"""

from __future__ import annotations

from dataclasses import dataclass

from game_market_intel.storage.postgresql import (
    evaluation_attestation,
    evaluation_publication,
    evaluation_terms,
)
from game_market_intel.storage.postgresql.evaluation_admission import CONTROL


@dataclass(frozen=True)
class _Route:
    name: str
    fields: str
    result: str
    expression: str
    late: bool = False

    @property
    def signature(self) -> str:
        types = ",".join(pair.split()[1] for pair in self.fields.split(","))
        return f"study_{self.name}(uuid,uuid,text,text,{types})"


_TICKET = "p_task uuid,p_bound text"
_LEASE = _TICKET + ",p_agent uuid,p_epoch bigint,p_token uuid,p_head text"
_CONTACT = _LEASE + ",p_op uuid,p_attempt integer,p_contact uuid"
_OUTCOME = _TICKET + ",p_op uuid,p_head text,p_contact uuid"
_COMMON = "p_owner,p_task,p_bound,p_agent,p_epoch,p_token,p_head"
_CHECK = "p_owner,p_task,p_bound,p_op,p_head,p_contact"
# Only a yes/no check against one already known, independently committed contact.
# No returned rows, user material, provider IDs, amounts or new dispatch rights.
_MATCH = """
EXISTS (
    SELECT FROM gmi.evaluation_contacts c
    JOIN gmi.evaluation_holds h USING(operation)
    JOIN gmi.evaluation_positions v USING(operation)
    JOIN gmi.evaluation_tickets t USING(ticket)
    JOIN gmi.evaluation_rosters r USING(study)
    JOIN gmi.evaluation_entries d ON d.ticket=t.ticket AND d.position=v.position
        AND d.kind='dispatch' AND d.head=c.head AND d.evidence=v.pin
    LEFT JOIN gmi.evaluation_results x ON x.operation=v.operation
    LEFT JOIN gmi.evaluation_entries e ON e.ticket=t.ticket AND e.position=v.position
        AND e.kind='response' AND e.prior=d.head
    LEFT JOIN gmi.evaluation_postings s ON s.operation=v.operation AND s.reason='settle'
    WHERE t.study=p_study AND t.ticket=p_task AND t.binding=p_bound
      AND r.owner_id=p_owner AND h.dispatched IS NOT NULL AND h.response_id IS NOT NULL
      AND c.operation=p_op AND c.contact=p_contact AND c.head=p_head
      AND c.checked IS NOT NULL AND c.received IS NOT NULL
      AND c.transition_xid<>pg_current_xact_id()
      AND c.status NOT IN ('queued','in_progress')
      AND NOT EXISTS(SELECT FROM gmi.evaluation_contacts later
                     WHERE later.operation=p_op AND later.ordinal>c.ordinal)
      AND p_proof=jsonb_build_object(
          'sample',v.sample,'slot',v.slot,'position',v.position,'pin',v.pin,
          'request',v.request,'response',encode(sha256(convert_to(h.response_id,'UTF8')),'hex'),
          'status',c.status,'reply',c.fingerprint,
          'settlement',CASE WHEN x.state IS NULL THEN NULL ELSE jsonb_build_object(
              'head',e.head,'state',x.state,'evidence',x.evidence,
              'amount',x.consumed) END)
      AND ((x.operation IS NULL AND e.head IS NULL AND s.operation IS NULL
           AND gmi.evaluation_tip(t.ticket)=p_head)
       OR (x.state IN ('answered','invalid') AND e.checksum=x.evidence
           AND e.evidence=x.evidence AND s.spent_change=x.consumed
           AND s.account_day=h.account_day AND s.held_change<0
           AND e.xmin<>pg_current_xact_id()::xid))
)
"""

_ROUTES = (
    _Route(
        "register",
        "p_packet bytea",
        "boolean",
        "gmi.evaluation_register(p_owner,p_study,p_packet)",
    ),
    _Route(
        "enter",
        _TICKET + ",p_permission uuid,p_started timestamptz",
        "timestamptz",
        "gmi.evaluation_enter(p_owner,p_study,p_seal,p_permission,p_task,p_bound,p_started)",
    ),
    _Route(
        "authorized",
        _TICKET,
        "boolean",
        "gmi.evaluation_active(p_owner,p_task,p_bound)",
    ),
    _Route(
        "attested",
        _TICKET + ",p_head text",
        "bytea",
        "(SELECT decode(a.pin,'hex')||a.document FROM gmi.evaluation_attestations a "
        "WHERE a.ticket=p_task AND a.prior=p_head)",
    ),
    _Route(
        "delivery",
        _TICKET + ",p_head text,p_subject uuid,p_pair text,p_arm text,"
        "p_language text,p_edition text,p_purpose text",
        "timestamptz",
        "gmi.evaluation_delivery(p_owner,p_study,p_task,p_bound,p_head,"
        "p_subject,p_pair,p_arm,p_language,p_edition,p_purpose)",
    ),
    _Route(
        "claim",
        _TICKET + ",p_agent uuid",
        "jsonb",
        "gmi.evaluation_claim(p_owner,p_task,p_bound,p_agent)",
    ),
    _Route(
        "checkpoint",
        _LEASE + ",p_kind text,p_proof text,p_data bytea",
        "text",
        f"gmi.evaluation_checkpoint({_COMMON},p_kind,p_proof,p_data)",
    ),
    _Route(
        "prepare",
        _LEASE + ",p_op uuid,p_sample uuid,p_pos integer,p_slot integer,"
        "p_proof text,p_hash text,p_data bytea",
        "text",
        f"gmi.evaluation_prepare({_COMMON},p_op,p_sample,p_pos,p_slot,"
        "p_proof,p_hash,p_data)->>'head'",
    ),
    _Route(
        "contact",
        _CONTACT,
        "text",
        f"gmi.evaluation_contact({_COMMON},p_op,p_attempt,p_contact)",
    ),
    _Route(
        "confirm",
        _CONTACT,
        "jsonb",
        f"gmi.evaluation_check_contact({_COMMON},p_op,p_attempt,p_contact)",
    ),
    _Route(
        "seen",
        _OUTCOME + ",p_observation jsonb",
        "boolean",
        f"gmi.evaluation_seen({_CHECK},p_observation)",
        True,
    ),
    _Route(
        "matches",
        _OUTCOME + ",p_proof jsonb",
        "boolean",
        _MATCH,
        True,
    ),
    _Route(
        "complete",
        _OUTCOME + ",p_bill jsonb,p_data bytea",
        "text",
        f"gmi.evaluation_complete({_CHECK},p_bill,p_data)",
        True,
    ),
    _Route(
        "release",
        _TICKET + ",p_op uuid,p_head text",
        "text",
        "gmi.evaluation_observe(p_owner,p_task,p_bound,p_op,p_head,"
        "'release','{}'::jsonb,NULL)",
        True,
    ),
)

READ = "study_snapshot(uuid,uuid,text,text)"
DECIDE = CONTROL.replace("evaluation_control(", "study_decide(")
WORKER = (*(item.signature for item in _ROUTES), READ)


def _scope(route: _Route) -> str:
    if route.name == "register":
        # Authenticate the exact bytes before attempting to parse the packet.
        return """
    IF NOT EXISTS (SELECT FROM gmi.evaluation_plans
              WHERE study=p_study AND owner_id=p_owner AND seal=p_seal
                AND withdrawn IS NULL AND deadline>clock_timestamp())
        OR encode(sha256(p_packet),'hex') IS DISTINCT FROM p_seal
    THEN RAISE EXCEPTION 'Unapproved registration'; END IF;
    IF convert_from(p_packet,'UTF8')::jsonb->>'deployment' IS DISTINCT FROM p_release
    THEN RAISE EXCEPTION 'Different release'; END IF;"""
    active = (
        ""
        if route.late
        else """
            AND p.withdrawn IS NULL AND p.deadline>clock_timestamp()
            AND gmi.designated_test_account(p_owner) IS TRUE
            AND gmi.private_research_member(p_owner,p.trial_id) IS TRUE"""
    )
    ticket = (
        ""
        if route.name == "enter"
        else """
            AND EXISTS(SELECT FROM gmi.evaluation_tickets t JOIN gmi.model_queue q
                ON q.operation_id=t.ticket AND q.kind='experiment'
                WHERE t.study=p.study AND t.ticket=p_task AND t.binding=p_bound
                  AND q.owner_user_id=p_owner
                  AND q.session_id=nullif(current_setting(
                      'app.password_session_id',true),'')::uuid
                  AND q.credential_digest=decode(nullif(current_setting(
                      'app.password_credential_digest',true),''),'hex')
                  AND q.session_policy=nullif(current_setting(
                      'app.password_policy_version',true),''))"""
    )
    return f"""
    IF NOT EXISTS(SELECT FROM gmi.evaluation_plans p
        JOIN gmi.evaluation_packets k USING(study)
        WHERE p.study=p_study AND p.owner_id=p_owner AND p.seal=p_seal
            AND encode(sha256(k.packet),'hex')=p_seal
            AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=p_release
            {active}{ticket})
    THEN RAISE EXCEPTION 'Unapproved operation'; END IF;"""


def authenticated(route: _Route, *, lookup: str = "") -> str:
    """Require the same session and deployment for scalar and table readers."""
    return f"""    IF current_setting('transaction_isolation')<>'read committed'
        OR p_owner IS NULL OR p_owner IS DISTINCT FROM
            nullif(current_setting('app.current_user_id',true),'')::uuid
        OR p_study IS NULL OR p_seal IS NULL OR p_release IS NULL
        OR p_seal !~ '^[0-9a-f]{{64}}$' OR p_release !~ '^[0-9a-f]{{40}}$'
        OR nullif(current_setting('app.password_session_id',true),'') IS NULL
        OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'No authenticated worker'; END IF;
{lookup}{_scope(route)}"""


def _route(route: _Route) -> str:
    return f"""
CREATE FUNCTION gmi.study_{route.name}(p_owner uuid,p_study uuid,
    p_seal text,p_release text,{route.fields})
RETURNS {route.result} LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $worker$
BEGIN
{authenticated(route)}
    RETURN {route.expression};
END
$worker$;
REVOKE ALL ON FUNCTION gmi.{route.signature} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{route.signature} TO gmi_authenticated_runtime;
"""


def definitions() -> str:
    return (
        evaluation_attestation.gateway()
        + evaluation_terms.gateway()
        + evaluation_publication.internal()
        + "".join(_route(r) for r in _ROUTES)
        + f"""
CREATE FUNCTION gmi.study_snapshot(
    p_owner uuid,p_study uuid,p_seal text,p_release text
) RETURNS TABLE(section text,lane_no integer,item_no integer,info jsonb,body bytea)
LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $snapshot$
    SELECT * FROM gmi.evaluation_snapshot(p_owner,p_study,p_seal,p_release)
$snapshot$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_authenticated_runtime;

CREATE FUNCTION gmi.study_decide(
    p_request uuid,p_study uuid,p_owner uuid,p_trial uuid,p_seal text,
    p_scope text,p_action text,p_lane integer,p_until timestamptz,p_day text
) RETURNS boolean LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $control$
    SELECT gmi.evaluation_control(p_request,p_study,p_owner,p_trial,p_seal,
        p_scope,p_action,p_lane,p_until,p_day)
$control$;
REVOKE ALL ON FUNCTION gmi.{DECIDE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{DECIDE} TO gmi_operator_runtime;
"""
    )
