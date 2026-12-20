"""Transfer use of an immutable paid prefix after a failed initial acquisition.

One closed destination may have one successor, never another claim or a chain.
The predecessor's unendorsed projections prove history only. The new task has
its own mandate, basis, rights, allocation, calls, endorsements and deadlines.
"""

from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS
from game_market_intel.storage.postgresql import evaluation_prefix as prefix
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

TRANSFER = prefix.ENDORSE.replace("study_prefix", "study_transfer")[:-1] + ",uuid,text)"
RESOLVED = "evaluation_resolved()"


def storage() -> str:
    return f"""
CREATE TABLE gmi.evaluation_transfers (
    ticket uuid PRIMARY KEY REFERENCES gmi.evaluation_tickets,
    predecessor uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_prefixes,
    history text NOT NULL UNIQUE CHECK(history ~ '^[0-9a-f]{{64}}$'),
    consent uuid NOT NULL UNIQUE,
    basis text NOT NULL UNIQUE CHECK(basis ~ '^[0-9a-f]{{64}}$'),
    rights text NOT NULL UNIQUE CHECK(rights ~ '^[0-9a-f]{{64}}$'),
    carry text NOT NULL UNIQUE CHECK(carry ~ '^[0-9a-f]{{64}}$'),
    actor text NOT NULL CHECK(actor ~ '^[0-9a-f]{{64}}$'),
    approved timestamptz NOT NULL CHECK(isfinite(approved)),
    expires timestamptz NOT NULL CHECK(isfinite(expires) AND expires>approved),
    approved_tx xid8 NOT NULL DEFAULT pg_current_xact_id(),
    CHECK(predecessor<>ticket)
);
{_protect("evaluation_transfers")}

CREATE FUNCTION gmi.{RESOLVED} RETURNS SETOF gmi.evaluation_prefixes
LANGUAGE sql STABLE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $resolved$
    SELECT * FROM gmi.evaluation_prefixes
    UNION ALL
    SELECT d.ticket,x.original,x.first_op,x.second_op,d.consent,d.basis,d.rights,
        d.carry,d.actor,d.approved,d.expires,d.approved_tx
    FROM gmi.evaluation_transfers d
    JOIN gmi.evaluation_prefixes x ON x.ticket=d.predecessor
$resolved$;
REVOKE ALL ON FUNCTION gmi.{RESOLVED} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{RESOLVED} TO gmi_auth_function_owner;
"""


# The same projection is independently reproducible using only metadata in a
# UTC read-only transaction. No fresh authority follows from the digest itself.
HISTORY = f"""
SELECT encode(sha256(convert_to(jsonb_build_array(
    'interrupted-acquisition-v1',a.owner_id,a.trial_id,a.seal,a.withdrawn,
    d.request_id,d.actor,x.ticket,x.consent,x.basis,x.rights,x.carry,
    x.first_op,x.second_op,t.binding,z.prior,z.proof,z.inventory,z.proposed,
    w.sample,w.approval,calls.trace,b.seal,n.ticket,n.binding
)::text,'UTF8')),'hex')
FROM gmi.evaluation_prefixes x
JOIN gmi.evaluation_tickets t ON t.ticket=x.ticket
JOIN gmi.evaluation_plans a ON a.study=t.study
JOIN gmi.evaluation_rosters r ON r.study=a.study
JOIN gmi.evaluation_packets k ON k.study=a.study
JOIN gmi.evaluation_decisions d ON d.study=t.study AND d.lane=-2
JOIN gmi.evaluation_source_windows w ON w.sample=r.samples[1] AND w.study=a.study
JOIN gmi.evaluation_entries e ON e.ticket=t.ticket AND e.seq=1
JOIN gmi.evaluation_source_proposals z ON z.ticket=t.ticket AND z.prior=e.head
JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
JOIN gmi.evaluation_tickets n ON n.ticket=p_task
JOIN gmi.evaluation_plans b ON b.study=n.study
JOIN gmi.evaluation_rosters s ON s.study=b.study
JOIN gmi.evaluation_packets m ON m.study=b.study
CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb AS prev,
    convert_from(m.packet,'UTF8')::jsonb AS curr) pk
CROSS JOIN LATERAL (
    SELECT min(c.issued) started,array_agg(c.slot ORDER BY c.slot) slots,
      bool_and(y.complete AND y.status=200 AND y.cost_nano=0
        AND y.observed BETWEEN c.issued AND z.checked AND y.permit IS NOT NULL) ok,
      jsonb_agg(jsonb_build_array(c.slot,c.permit,c.binding,c.issued,
        y.observed,y.status,y.received,y.complete,y.cost_nano) ORDER BY c.slot) trace
    FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results y USING(permit)
    WHERE c.sample=w.sample
) calls
WHERE x.ticket=p_previous AND x.original=p_origin
    AND x.first_op=p_first AND x.second_op=p_second
    AND a.owner_id=p_owner AND a.trial_id=b.trial_id AND b.owner_id=p_owner
    AND r.owner_id=a.owner_id AND r.trial_id=a.trial_id
    AND s.owner_id=b.owner_id AND s.trial_id=b.trial_id
    AND t.lane=1 AND t.stopped=a.withdrawn AND r.stopped=a.withdrawn
    AND a.withdrawn=d.decided AND a.withdrawn<=s.opens AND s.opens<=clock_timestamp()
    AND q.owner_user_id=p_owner AND q.state='cancelled' AND q.finished_at=a.withdrawn
    AND b.study<>a.study AND n.lane=1 AND b.seal<>a.seal
    AND r.approval<>s.approval AND NOT (r.samples && s.samples)
    AND a.seal=encode(sha256(k.packet),'hex') AND b.seal=encode(sha256(m.packet),'hex')
    AND prev#>'{{continuation,paths}}'=curr#>'{{continuation,paths}}'
    AND prev#>'{{continuation,allocation}}'<>curr#>'{{continuation,allocation}}'
    AND r.budget-ARRAY['daily','study','scope','samples','approval'] =
        s.budget-ARRAY['daily','study','scope','samples','approval']
    AND r.budget#>'{{daily,nano}}' IS NOT DISTINCT FROM s.budget#>'{{daily,nano}}'
    AND a.day_receipt IS DISTINCT FROM b.day_receipt
    AND e.kind='collection' AND e.position=0 AND e.prior=t.binding
    AND z.kind='strategy' AND z.rights=x.rights AND z.proposed<=a.withdrawn
    AND w.stopped_at<=a.withdrawn AND w.owner_id=p_owner
    AND w.trial_id=a.trial_id AND w.approval=r.approval
    AND calls.started>=e.recorded AND calls.ok
    AND to_jsonb(calls.slots)=prev#>'{{continuation,paths,0}}'
    AND z.proposed<calls.started+interval '{ACQUISITION_SECONDS} seconds'
    AND calls.started+interval '{ACQUISITION_SECONDS} seconds'<=a.withdrawn
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements
        WHERE prior=z.prior)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets
        WHERE study=a.study AND ticket<>t.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries
        WHERE ticket=t.ticket AND seq<>1)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=t.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases
        WHERE ticket=t.ticket AND until_at>clock_timestamp())
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows v
        WHERE v.study=a.study AND v.sample<>w.sample AND (v.activated_at IS NOT NULL
          OR EXISTS (SELECT FROM gmi.evaluation_source_calls WHERE sample=v.sample)))
"""


def resolve(sql: str) -> str:
    return replace_once(
        sql,
        "FROM gmi.evaluation_prefixes WHERE",
        "FROM gmi.evaluation_resolved() WHERE",
    )


def join(sql: str) -> str:
    return replace_once(sql, "gmi.evaluation_prefixes x", "gmi.evaluation_resolved() x")


def gateway() -> str:
    """Keep all original admission, expiry and budget checks on the new ticket."""
    source = prefix.endorse()
    signature = "p_carry text,p_expires timestamptz"
    source = replace_once(
        source, signature, signature + ",p_previous uuid,p_history text"
    )
    start = source.index("    INSERT INTO gmi.evaluation_prefixes")
    end = source.index("    -- Include linked spend", start)
    source = replace_once(
        source,
        source[start:end],
        f"""
    PERFORM 1 FROM gmi.evaluation_tickets WHERE ticket=p_previous FOR UPDATE;
    IF p_previous IS NULL OR p_history IS NULL OR p_history IS DISTINCT FROM (
{HISTORY}
    ) OR EXISTS (SELECT FROM gmi.evaluation_prefixes WHERE ticket=p_task
        OR consent=p_request OR basis=p_basis OR carry=p_carry OR rights=p_rights)
    THEN RAISE EXCEPTION 'Unconfirmed closed predecessor'; END IF;
    INSERT INTO gmi.evaluation_transfers
        (ticket,predecessor,history,consent,basis,rights,carry,actor,approved,expires)
        VALUES(p_task,p_previous,p_history,p_request,p_basis,p_rights,p_carry,
            encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),stamp,p_expires);
""",
    )
    if source.count(prefix.ENDORSE) != 2:
        raise ValueError("Unexpected prefix gateway grants.")
    return replace_once(
        source.replace(prefix.ENDORSE, TRANSFER),
        "CREATE FUNCTION gmi.study_prefix(",
        "CREATE FUNCTION gmi.study_transfer(",
    )
