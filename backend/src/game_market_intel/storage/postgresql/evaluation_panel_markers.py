"""Closed references for a separately enrolled two-game R2 panel.

Registration, this operator decision and lane-zero approval require separate
transactions. Neither closed source window can acquire a source permit.
"""

from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    R2_LIMIT,
)
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

MARKERS = (
    "study_panel_markers(uuid,uuid,uuid,uuid,uuid,uuid,text,text,text,text,"
    "timestamptz,text,bigint)"
)
_LINK = (
    "evaluation_panel_link(uuid,uuid,uuid,uuid,uuid,text,text,text,text,text,"
    "timestamptz,text,bigint)"
)
_INTERNAL = "evaluation_panel_markers(uuid,uuid)"

STORAGE = f"""
CREATE TABLE gmi.evaluation_panel_marker_receipts (
    study uuid PRIMARY KEY REFERENCES gmi.evaluation_panel_r2(study),
    request_id uuid NOT NULL UNIQUE,
    actor text NOT NULL CHECK(actor ~ '^[0-9a-f]{{64}}$'),
    first_ticket uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_tickets(ticket),
    second_ticket uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_tickets(ticket),
    installed timestamptz NOT NULL CHECK(isfinite(installed)),
    issued_tx xid8 NOT NULL DEFAULT pg_current_xact_id(),
    CHECK(first_ticket<>second_ticket)
);
{_protect("evaluation_panel_marker_receipts")}

-- The only insert is a parsed, privately callable function. A failed check
-- in the enclosing operator transaction also discards this singleton.
CREATE FUNCTION gmi.evaluation_panel_link(
    u uuid,s uuid,t uuid,os uuid,ot uuid,h text,r text,a text,hp text,pp text,
    cutoff timestamptz,lp text,paid bigint
) RETURNS void LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,pg_temp
BEGIN ATOMIC
    INSERT INTO gmi.evaluation_panel_r2(
        owner_id,study,ticket,old_study,old_task,seal,release,approval,
        protocol_hash,history_pin,projection_pin,deadline,ledger_pin,research_paid)
    VALUES (u,s,t,os,ot,h,r,a,'{PROTOCOL}',hp,pp,cutoff,lp,paid);
END;
REVOKE ALL ON FUNCTION gmi.{_LINK} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{_LINK} TO gmi_auth_function_owner;
"""


def _pin(label: str) -> str:
    """Mirror experiment_panel_markers.markers, including the raw UUID bits."""
    return (
        "encode(sha256(convert_to('sealed-panel-r2:'||g.seal||"
        f"':{label}','UTF8')),'hex')"
    )


_EXPECTED = f"""
SELECT g.*,r.trial_id,r.opens,r.samples[1] first_sample,r.samples[2] second_sample,
    doc#>>'{{order,selections,0,target}}' first_target,
    doc#>>'{{order,selections,1,target}}' second_target,
    doc#>>'{{order,selections,0,steam}}' first_steam,
    doc#>>'{{order,selections,1,steam}}' second_steam,
    (doc#>>'{{continuation,ticket}}')::uuid first_ticket,
    left({_pin("ticket")},32)::uuid second_ticket,
    {_pin("first")} first_binding,{_pin("second")} second_binding,
    least(r.deadline,r.opens+
        (doc#>>'{{order,rules,max_seconds}}')::integer*interval '1 second') finish
FROM gmi.evaluation_panel_r2 g
JOIN gmi.evaluation_mandates m USING(study)
JOIN gmi.evaluation_plans p USING(study)
JOIN gmi.evaluation_rosters r USING(study)
JOIN gmi.evaluation_packets k USING(study)
JOIN gmi.evaluation_decisions d ON d.study=p.study AND d.lane=-1
CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb doc OFFSET 0) wire
WHERE g.singleton=1 AND g.protocol_hash='{PROTOCOL}'
    AND g.owner_id=p.owner_id AND g.seal=p.seal AND g.approval=r.approval
    AND g.deadline>r.opens AND g.deadline<=p.deadline
    AND m.owner_id=p.owner_id AND m.trial_id=p.trial_id AND m.seal=p.seal
    AND m.scope=p.scope AND m.budget=r.budget AND m.deadline=p.deadline
    AND r.owner_id=p.owner_id AND r.trial_id=p.trial_id AND r.deadline=p.deadline
    AND r.day_receipt IS NOT DISTINCT FROM p.day_receipt
    AND r.review={R2_LIMIT} AND cardinality(r.samples)=2
    AND encode(sha256(k.packet),'hex')=g.seal
    AND doc->>'version'='paired-continuation-v1' AND doc->>'deployment'=g.release
    AND doc->>'trial'=r.trial_id::text AND doc->>'scope'=p.scope
    AND doc->'budget'=r.budget AND doc#>>'{{order,approval}}'=g.approval
    AND doc#>>'{{order,owner}}'=g.owner_id::text
    AND doc#>>'{{order,rules,study}}'=g.study::text
    AND doc#>>'{{order,rules,review_protocol}}'=g.protocol_hash
    AND (doc#>>'{{order,rules,max_seconds}}')::integer BETWEEN 1 AND 10800
    AND (doc#>>'{{order,opens}}')::timestamptz=r.opens
    AND (doc#>>'{{order,closes}}')::timestamptz=r.deadline
    AND jsonb_array_length(doc#>'{{order,selections}}')=2
    AND doc#>>'{{order,selections,0,sample}}'=r.samples[1]::text
    AND doc#>>'{{order,selections,1,sample}}'=r.samples[2]::text
"""

# Lane zero may later use these sample IDs for blind positions. Neither
# pointer may be a worker ticket, an operation or a source of research.
_INACTIVE = "\n".join(
    f"AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_{name} a "
    "WHERE a.ticket IN (x.first_ticket,x.second_ticket))"
    for name in (
        "drafts",
        "prefixes",
        "entries",
        "attestations",
        "positions",
        "leases",
        "risk_checks",
        "transfers",
        "projections",
        "source_proposals",
        "comparison_tasks",
    )
)

_CLOSED = f"""
FROM expected x
JOIN gmi.evaluation_panel_marker_receipts m ON m.study=x.study
WHERE m.first_ticket=x.first_ticket AND m.second_ticket=x.second_ticket
    AND m.installed>=x.opens AND m.installed<x.finish AND m.installed<x.deadline
    AND (SELECT count(*) FROM gmi.evaluation_tickets t
        WHERE t.study=x.study AND t.lane<>0)=2
    AND (SELECT count(*) FROM gmi.evaluation_source_windows w WHERE w.study=x.study)=2
    AND (SELECT count(*) FROM gmi.evaluation_tickets t
        JOIN gmi.evaluation_source_windows w ON w.study=t.study
        WHERE t.study=x.study AND t.opens=x.opens AND t.stopped=x.opens
            AND t.deadline=x.finish AND w.deadline=x.finish
            AND w.opens=x.opens AND w.stopped_at=x.opens AND w.activated_at IS NULL
            AND w.owner_id=x.owner_id AND w.trial_id=x.trial_id
            AND w.approval=x.approval
            AND ((t.lane=1 AND t.ticket=x.first_ticket AND t.binding=x.first_binding
                    AND w.sample=x.first_sample AND w.target=x.first_target)
              OR (t.lane=2 AND t.ticket=x.second_ticket AND t.binding=x.second_binding
                    AND w.sample=x.second_sample AND w.target=x.second_target)))=2
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_decisions d
        WHERE d.study=x.study AND d.lane>0)
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_source_plan v
        WHERE v.sample IN (x.first_sample,x.second_sample))
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_positions v
        WHERE (v.sample IN (x.first_sample,x.second_sample)
            AND (v.ticket<>x.ticket OR v.slot<24))
           OR v.operation IN (x.first_ticket,x.second_ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.model_queue q
        WHERE q.operation_id IN (x.first_ticket,x.second_ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.source_turns q
        WHERE q.operation_id IN (x.first_ticket,x.second_ticket))
    {_INACTIVE}
"""

_WRITE = """
    INSERT INTO gmi.evaluation_tickets(ticket,study,lane,binding,opens,deadline,stopped)
    VALUES (chosen.first_ticket,p_study,1,chosen.first_binding,
            chosen.opens,chosen.finish,chosen.opens),
           (chosen.second_ticket,p_study,2,chosen.second_binding,
            chosen.opens,chosen.finish,chosen.opens);
    INSERT INTO gmi.evaluation_source_windows(sample,study,owner_id,trial_id,approval,
        target,opens,deadline,activated_at,stopped_at)
    VALUES (chosen.first_sample,p_study,p_owner,chosen.trial_id,chosen.approval,
            chosen.first_target,chosen.opens,chosen.finish,NULL,chosen.opens),
           (chosen.second_sample,p_study,p_owner,chosen.trial_id,chosen.approval,
            chosen.second_target,chosen.opens,chosen.finish,NULL,chosen.opens);
    INSERT INTO gmi.evaluation_panel_marker_receipts(study,request_id,actor,
        first_ticket,second_ticket,installed)
    VALUES (p_study,p_request,
            encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),
            chosen.first_ticket,chosen.second_ticket,stamp);
"""


def gateway() -> str:
    """The internal proof is structural. Callers separately verify live authority."""
    return f"""
CREATE FUNCTION gmi.evaluation_panel_markers(who uuid,study_id uuid)
RETURNS boolean LANGUAGE sql VOLATILE STRICT PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC'
SET join_collapse_limit=4 SET from_collapse_limit=4 SET jit=off AS $proof$
    WITH expected AS MATERIALIZED ({_EXPECTED})
    SELECT EXISTS (SELECT 1 {_CLOSED}
        AND x.owner_id=who AND x.study=study_id
        AND m.issued_tx IS DISTINCT FROM pg_current_xact_id_if_assigned())
$proof$;
REVOKE ALL ON FUNCTION gmi.{_INTERNAL} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{_INTERNAL} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.study_panel_markers(
    p_request uuid,p_owner uuid,p_study uuid,p_task uuid,
    p_old_study uuid,p_old_task uuid,p_seal text,p_release text,
    p_history text,p_projection text,p_deadline timestamptz,
    p_ledger text,p_paid bigint
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC'
SET join_collapse_limit=4 SET from_collapse_limit=4 SET jit=off AS $markers$
DECLARE
    chosen record; stamp timestamptz; reserved_ids uuid[];
BEGIN
{OPERATOR_GUARD}
    IF current_setting('transaction_isolation')<>'read committed'
       OR pg_current_xact_id_if_assigned() IS NOT NULL
    THEN RAISE EXCEPTION 'Separate panel decision required'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.evaluation_plans p JOIN gmi.evaluation_rosters r USING(study)
        WHERE p.study=p_study AND p.owner_id=p_owner
            AND p.withdrawn IS NULL AND r.stopped IS NULL FOR UPDATE OF p,r;
    IF NOT FOUND THEN RAISE EXCEPTION 'Inactive panel'; END IF;

    PERFORM gmi.evaluation_panel_link(p_owner,p_study,p_task,p_old_study,
        p_old_task,p_seal,p_release,r.approval,p_history,p_projection,
        p_deadline,p_ledger,p_paid)
    FROM gmi.evaluation_rosters r
    JOIN gmi.evaluation_panel_isolations i ON i.owner_id=r.owner_id
        AND i.study=p_old_study AND i.ticket=p_old_task
    WHERE r.study=p_study AND r.owner_id=p_owner AND r.deadline=p_deadline
        AND r.opens>=i.isolated_at AND r.deadline<=r.opens+interval '3 hours';
    IF NOT FOUND THEN RAISE EXCEPTION 'Incorrect panel enrollment'; END IF;

    SELECT x.* INTO STRICT chosen FROM ({_EXPECTED}) x
        WHERE x.study=p_study AND x.owner_id=p_owner AND x.ticket=p_task
            AND x.old_study=p_old_study AND x.old_task=p_old_task
            AND x.seal=p_seal AND x.release=p_release AND x.deadline=p_deadline
            AND x.history_pin=p_history AND x.projection_pin=p_projection
            AND EXISTS (
                SELECT 1 FROM gmi.evaluation_plans prior
                JOIN gmi.evaluation_packets old_packet ON old_packet.study=prior.study
                CROSS JOIN LATERAL (SELECT
                    convert_from(old_packet.packet,'UTF8')::jsonb AS original
                    OFFSET 0) pages
                WHERE prior.study=x.old_study AND prior.owner_id=x.owner_id
                    AND prior.trial_id=x.trial_id AND prior.withdrawn<=x.opens
                    AND original#>>'{{order,selections,0,steam}}'=x.first_steam
                    AND original#>>'{{order,selections,1,steam}}'=x.second_steam);
    reserved_ids:=ARRAY[p_request,p_task,chosen.first_ticket,chosen.second_ticket];
    IF (SELECT count(DISTINCT id) FROM unnest(reserved_ids ||
           ARRAY[p_owner,p_study,p_old_study,p_old_task,chosen.trial_id,
                 chosen.first_sample,chosen.second_sample]) id
           WHERE id<>'00000000-0000-0000-0000-000000000000'::uuid)<>11
       OR EXISTS (SELECT FROM gmi.evaluation_decisions d
            WHERE (d.study=p_study AND d.lane<>-1) OR d.request_id=ANY(reserved_ids))
       OR EXISTS (SELECT FROM gmi.evaluation_panel_marker_receipts r
            WHERE r.study=p_study OR r.request_id=ANY(reserved_ids))
       OR EXISTS (SELECT FROM gmi.evaluation_tickets t
            WHERE t.study=p_study OR t.ticket=ANY(reserved_ids))
       OR EXISTS (SELECT FROM gmi.evaluation_source_windows w
            WHERE w.study=p_study OR w.sample=ANY(reserved_ids))
       OR EXISTS (SELECT FROM gmi.evaluation_positions v
            WHERE v.operation=ANY(reserved_ids))
       OR EXISTS (SELECT FROM gmi.model_queue q WHERE q.operation_id=ANY(reserved_ids))
       OR EXISTS (SELECT FROM gmi.source_turns s WHERE s.operation_id=ANY(reserved_ids))
    THEN RAISE EXCEPTION 'Occupied panel references'; END IF;
    IF gmi.evaluation_policy_active() IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,chosen.trial_id) IS DISTINCT FROM true
       -- The historical ledger proof also rechecks the isolated old liability.
       OR gmi.evaluation_panel_history(p_owner,p_study) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Unavailable panel authority'; END IF;
    stamp:=clock_timestamp();
    IF stamp<chosen.opens OR stamp>=least(p_deadline,chosen.finish)
    THEN RAISE EXCEPTION 'Outside panel decision window'; END IF;
{_WRITE}
    IF NOT EXISTS (WITH expected AS MATERIALIZED ({_EXPECTED})
            SELECT 1 {_CLOSED} AND x.study=p_study AND m.request_id=p_request
            AND m.issued_tx=pg_current_xact_id())
       OR clock_timestamp()>=least(p_deadline,chosen.finish)
    THEN RAISE EXCEPTION 'Unverified panel references'; END IF;
    RETURN true;
END
$markers$;
REVOKE ALL ON FUNCTION gmi.{MARKERS} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{MARKERS} TO gmi_operator_runtime;
"""


def install(c: Connection) -> None:
    """Isolated candidate only. This does not install the current catalog."""
    c.exec_driver_sql(
        f"""SET LOCAL ROLE gmi_schema_owner;
{STORAGE}
GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner;
SET LOCAL ROLE gmi_auth_function_owner;
{gateway()}
SET LOCAL ROLE gmi_schema_owner;
REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner;
RESET ROLE""",
        execution_options={"no_parameters": True},
    )
