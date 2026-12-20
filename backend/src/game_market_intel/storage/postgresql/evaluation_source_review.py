"""Independent confirmation of one completed native acquisition phase.

The service may propose digests only. A separate Operator compares the
projection inventory, terms and source journal and endorses that exact set.
Neither side can issue requests here. A seal references both committed rows.
"""

from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_gateway import (
    _COMMON,
    _LEASE,
    _Route,
    authenticated,
)
from game_market_intel.storage.postgresql.evaluation_native_routes import groups
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

_WITNESS = (
    "p_kind text,p_rights text,p_checked timestamptz,p_scope text,"
    "p_receipt text,p_review text,p_proof text"
)
_SUBMIT = _Route("propose_sources", f"{_LEASE},{_WITNESS}", "boolean", "")
_READ = _Route("source_review", f"{_LEASE},p_kind text,p_rights text", "jsonb", "")
_ENDORSE = _Route(
    "endorse_sources",
    f"p_task uuid,p_bound text,p_head text,{_WITNESS},p_inventory text,p_request uuid",
    "boolean",
    "",
)
PROPOSE = _SUBMIT.signature
ROUTES = (_SUBMIT, _READ)
READ = _READ.signature
ENDORSE = _ENDORSE.signature


def storage() -> str:
    return f"""
CREATE TABLE gmi.evaluation_source_proposals(
    ticket uuid NOT NULL REFERENCES gmi.evaluation_tickets(ticket),
    kind text NOT NULL CHECK(kind IN ('collection','strategy')),
    prior text NOT NULL UNIQUE CHECK(prior ~ '^[0-9a-f]{{64}}$'),
    rights text NOT NULL CHECK(rights ~ '^[0-9a-f]{{64}}$'),
    checked timestamptz NOT NULL CHECK(isfinite(checked)),
    scope text NOT NULL CHECK(scope ~ '^[0-9a-f]{{64}}$'),
    receipt text NOT NULL CHECK(receipt ~ '^[0-9a-f]{{64}}$'),
    review text NOT NULL CHECK(review ~ '^[0-9a-f]{{64}}$'),
    proof text NOT NULL CHECK(proof ~ '^[0-9a-f]{{64}}$'),
    inventory text NOT NULL CHECK(inventory ~ '^[0-9a-f]{{64}}$'),
    proposed timestamptz NOT NULL CHECK(isfinite(proposed) AND checked<=proposed),
    issued_tx xid8 NOT NULL DEFAULT pg_current_xact_id(),
    PRIMARY KEY(ticket,kind)
);
{_protect("evaluation_source_proposals")}
CREATE TABLE gmi.evaluation_source_endorsements(
    prior text PRIMARY KEY REFERENCES gmi.evaluation_source_proposals(prior),
    request uuid NOT NULL UNIQUE CHECK(request<>'00000000-0000-0000-0000-000000000000'),
    approved timestamptz NOT NULL CHECK(isfinite(approved)),
    actor text NOT NULL CHECK(actor ~ '^[0-9a-f]{{64}}$'),
    accepted_tx xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("evaluation_source_endorsements")}
"""


def checkpoint(sql: str) -> str:
    """Native collection of an existing paid reference keeps its own fence."""
    anchor = "final_head:=gmi.evaluation_put(task,expected,tag,cnt,proof,payload);"
    return replace_once(
        sql,
        anchor,
        f"""
    IF route IS NOT NULL AND tag IN ('collection','strategy')
        AND NOT (t.lane=1 AND tag='collection') AND NOT EXISTS(
          SELECT FROM gmi.evaluation_source_proposals z
          JOIN gmi.evaluation_source_endorsements y USING(prior)
          WHERE z.ticket=task AND z.prior=expected AND z.kind=tag
            AND z.proof=$9 AND y.approved BETWEEN z.proposed AND clock_timestamp()
            AND y.accepted_tx<>pg_current_xact_id()
            AND z.inventory=({inventory("target_id", "expected")}))
    THEN RAISE EXCEPTION 'Missing independent source review'; END IF;
    {anchor}""",
    )


def inventory(sample: str, prior: str) -> str:
    """Same ordered projection digests used by the independent verifier."""
    return f"""SELECT encode(sha256(convert_to(string_agg(
        d.slot::text||'/'||encode(d.checksum,'hex'),',' ORDER BY d.slot),
        'UTF8')),'hex') FROM gmi.evaluation_projections d
        WHERE d.sample={sample} AND d.prior={prior} AND d.checksum=sha256(d.content)"""


def _context() -> str:
    return """
    SELECT w.sample,t.lane,t.deadline INTO STRICT subject,lane_number,stop_at
    FROM gmi.evaluation_tickets t JOIN gmi.evaluation_rosters r USING(study)
    JOIN gmi.evaluation_source_windows w USING(study)
    JOIN gmi.evaluation_tickets base ON base.study=t.study AND base.lane=1
    JOIN gmi.evaluation_prefixes x ON x.ticket=base.ticket
    WHERE t.ticket=p_task AND t.study=p_study AND t.binding=p_bound AND t.lane>0
      AND t.stopped IS NULL AND r.owner_id=p_owner AND r.stopped IS NULL
      AND w.owner_id=p_owner AND w.sample=r.samples[t.lane]
      AND w.trial_id=r.trial_id AND w.approval=r.approval
      AND w.activated_at IS NOT NULL AND w.deadline>=t.deadline
      AND x.rights=p_rights AND x.expires>=t.deadline
      AND (p_kind='strategy' OR (p_kind='collection' AND t.lane>1));
"""


_DECL = """
    subject uuid; lane_number integer; stop_at timestamptz;
    route integer[]; supplied integer[]; started timestamptz; stamp timestamptz;
    material text; root boolean; answer jsonb;
"""


def _matching() -> str:
    """Do not use an acknowledgement time as a new source deadline."""
    return f"""
    root:=p_kind='collection';
    SELECT array_agg(k ORDER BY k) INTO route
        FROM unnest(gmi.evaluation_source_steps(subject)) k
        WHERE (k<{HISTORY})=root;
    SELECT array_agg(c.slot ORDER BY c.slot),min(c.issued) INTO supplied,started
        FROM gmi.evaluation_source_calls c
        JOIN gmi.evaluation_source_results x USING(permit)
        WHERE c.sample=subject AND (c.slot<{HISTORY})=root
          AND x.complete AND x.status=200 AND x.cost_nano=0
          AND x.observed BETWEEN c.issued AND p_checked;
    material:=({inventory("subject", "p_head")});
    stamp:=clock_timestamp();
    IF (route IS NOT NULL AND supplied=route
        AND gmi.evaluation_tip(p_task)=p_head AND started<=p_checked
        AND p_checked<=stamp AND stamp<stop_at
        AND stamp<started+interval '{ACQUISITION_SECONDS} seconds'
        AND material IS NOT NULL
        AND EXISTS (SELECT FROM gmi.evaluation_source_windows
                    WHERE sample=subject AND stopped_at IS NULL)
        AND ((root AND p_head=p_bound)
          OR (NOT root AND EXISTS(SELECT FROM gmi.evaluation_entries
             WHERE ticket=p_task AND head=p_head AND recorded<=started
               AND ((lane_number=1 AND kind='collection' AND position=0)
                 OR (lane_number>1 AND kind='response' AND position=2)))))
        AND ARRAY(SELECT d.slot FROM gmi.evaluation_projections d
            WHERE d.ticket=p_task AND d.sample=subject AND d.prior=p_head
              AND d.checksum=sha256(d.content)
              AND d.recorded BETWEEN started AND p_checked ORDER BY d.slot)
            =ARRAY(SELECT g.lo FROM (VALUES
{groups()}
                ) AS g(lo,hi,supplier,seconds) WHERE g.lo=ANY(route) ORDER BY g.lo)
    ) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Missing or expired native evidence'; END IF;
"""


def _function(route: _Route, body: str, *, operator: bool = False) -> str:
    role = "gmi_operator_runtime" if operator else "gmi_authenticated_runtime"
    return f"""
CREATE FUNCTION gmi.study_{route.name}(p_owner uuid,p_study uuid,
    p_seal text,p_release text,{route.fields})
RETURNS {route.result} LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $source$
DECLARE
{_DECL}
BEGIN
{body}
END
$source$;
REVOKE ALL ON FUNCTION gmi.{route.signature} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{route.signature} TO {role};
"""


def _fence() -> str:
    return f"""
    IF gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Expired material lease'; END IF;
"""


def gateway() -> str:
    propose = _function(
        _SUBMIT,
        f"""
{authenticated(_SUBMIT)}
{_fence()}
{_context()}
{_matching()}
    INSERT INTO gmi.evaluation_source_proposals(
        ticket,kind,prior,rights,checked,scope,receipt,review,proof,inventory,proposed)
    VALUES(p_task,p_kind,p_head,p_rights,p_checked,p_scope,p_receipt,p_review,
        p_proof,material,stamp);
{_fence()}
    RETURN true;""",
    )
    endorse = _function(
        _ENDORSE,
        f"""
{OPERATOR_GUARD}
    IF current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Wrong isolation'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.evaluation_tickets WHERE ticket=p_task FOR UPDATE;
{_context()}
{_matching()}
    IF gmi.evaluation_prefix_count(p_owner,p_task)
        IS DISTINCT FROM (CASE WHEN lane_number=1 THEN 2 ELSE 0 END)
    THEN RAISE EXCEPTION 'Changed historical settlement'; END IF;
    IF (p_inventory=material AND gmi.evaluation_policy_active() IS TRUE
        AND gmi.designated_test_account(p_owner) IS TRUE
        AND EXISTS (SELECT FROM gmi.evaluation_plans p
            JOIN gmi.evaluation_packets k USING(study)
            JOIN gmi.model_queue q ON q.operation_id=p_task AND q.kind='experiment'
            JOIN gmi.evaluation_leases l ON l.ticket=p_task
            WHERE p.study=p_study AND p.owner_id=p_owner AND p.seal=p_seal
              AND q.owner_user_id=p_owner AND q.state='ready'
              AND q.deadline=stop_at AND l.until_at>stamp
              AND p.withdrawn IS NULL AND p.deadline>=stop_at
              AND gmi.private_research_member(p_owner,p.trial_id) IS TRUE
              AND encode(sha256(k.packet),'hex')=p_seal
              AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=p_release)
        AND EXISTS (SELECT FROM gmi.evaluation_source_proposals z
            WHERE z.ticket=p_task AND z.kind=p_kind AND z.prior=p_head
              AND z.rights=p_rights AND z.scope=p_scope AND z.receipt=p_receipt
              AND z.checked=p_checked AND z.inventory=material AND z.review=p_review
              AND z.proof=p_proof AND z.proposed<=stamp
              AND z.issued_tx<>pg_current_xact_id()))
        IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Missing independent approval'; END IF;
    INSERT INTO gmi.evaluation_source_endorsements(prior,request,approved,actor)
    VALUES(p_head,p_request,stamp,
        encode(sha256(convert_to(session_user::text,'UTF8')),'hex'));
    stamp:=clock_timestamp();
    IF stamp>=least(stop_at,started+interval '{ACQUISITION_SECONDS} seconds')
        OR NOT EXISTS (SELECT FROM gmi.evaluation_leases l
                       WHERE l.ticket=p_task AND l.until_at>stamp)
    THEN RAISE EXCEPTION 'Source approval expired'; END IF;
    RETURN true;""",
        operator=True,
    )
    read = _function(
        _READ,
        f"""
    IF pg_current_xact_id_if_assigned() IS NOT NULL
    THEN RAISE EXCEPTION 'Fresh transaction required'; END IF;
{authenticated(_READ)}
{_fence()}
{_context()}
    SELECT jsonb_build_object('prior',z.prior,'checked',z.checked,'scope',z.scope,
        'receipt',z.receipt,'review',z.review,'proof',z.proof,'inventory',z.inventory,
        'proposed',z.proposed,'approved',y.approved)
    INTO answer FROM gmi.evaluation_source_proposals z
    LEFT JOIN gmi.evaluation_source_endorsements y USING(prior)
    WHERE z.ticket=p_task AND z.kind=p_kind AND z.rights=p_rights;
{_fence()}
    RETURN answer;""",
    )
    return propose + endorse + read
