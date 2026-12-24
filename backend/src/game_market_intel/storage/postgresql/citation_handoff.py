"""SC154. One fresh, unsigned proposal for an expired no-send citation only.

An Operator records the independent reconciliation after an internal fault.
The authenticated Worker must then obtain its own lease and propose the same
digests. Neither record can approve a proposal. The original is immutable.
"""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = f"""
CREATE TABLE gmi.evaluation_citation_checks(
    prior text PRIMARY KEY REFERENCES gmi.evaluation_source_proposals(prior),
    request uuid NOT NULL UNIQUE,
    generation bigint NOT NULL CHECK(generation>0),
    reason text NOT NULL CHECK(reason IN ('connection','handoff','timeout','process')),
    evidence text NOT NULL
        CHECK(evidence ~ '^[0-9a-f]{{64}}$' AND evidence<>repeat('0',64)),
    verified timestamptz NOT NULL CHECK(isfinite(verified)),
    actor text NOT NULL CHECK(actor ~ '^[0-9a-f]{{64}}$'),
    verified_tx xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("evaluation_citation_checks")}
CREATE TABLE gmi.evaluation_citation_successors(
    prior text PRIMARY KEY REFERENCES gmi.evaluation_citation_checks(prior),
    generation bigint NOT NULL CHECK(generation>1),
    checked timestamptz NOT NULL CHECK(isfinite(checked)),
    proposed timestamptz NOT NULL CHECK(isfinite(proposed) AND checked<=proposed),
    issued_tx xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("evaluation_citation_successors")}
"""

# The original proposal cannot be submitted once reconciled. In between
# the two separately committed records only a new proposal is possible.
# No timestamp of a supplier call, evidence item or lease is changed.
EFFECTIVE = """(
    SELECT z0.ticket,z0.kind,z0.prior,z0.rights,coalesce(z2.checked,z0.checked) checked,
           z0.scope,z0.receipt,z0.review,z0.proof,z0.inventory,
           coalesce(z2.proposed,z0.proposed) proposed,
           coalesce(z2.issued_tx,z0.issued_tx) issued_tx
    FROM gmi.evaluation_source_proposals z0
    LEFT JOIN gmi.evaluation_citation_checks z1 USING(prior)
    LEFT JOIN gmi.evaluation_citation_successors z2 USING(prior)
    WHERE z1.prior IS NULL OR z2.prior IS NOT NULL
)"""

_SIGNATURE = "uuid,uuid,text,text,uuid,text,text,timestamptz,bigint,text,text,uuid"
RECONCILE = f"""
CREATE FUNCTION gmi.study_recover_citation(
    p_owner uuid,p_study uuid,p_seal text,p_release text,p_task uuid,
    p_bound text,p_rights text,p_checked timestamptz,p_epoch bigint,
    p_reason text,p_evidence text,p_request uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $citation$
DECLARE
    stamp timestamptz; stop_at timestamptz;
BEGIN
{OPERATOR_GUARD}
    IF current_setting('transaction_isolation')<>'read committed'
       OR pg_current_xact_id_if_assigned() IS NOT NULL
    THEN RAISE EXCEPTION 'Fresh citation check required'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT deadline INTO STRICT stop_at FROM gmi.evaluation_tickets
        WHERE ticket=p_task AND study=p_study AND lane=2 AND binding=p_bound
          AND stopped IS NULL FOR UPDATE;
    stamp:=clock_timestamp();
    IF stamp>=stop_at OR gmi.evaluation_prefix_count(p_owner,p_task) IS DISTINCT FROM 2
       OR gmi.evaluation_policy_active() IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR NOT EXISTS (
        SELECT FROM gmi.evaluation_plans p
        JOIN gmi.evaluation_packets k ON k.study=p.study
            AND encode(sha256(k.packet),'hex')=p.seal
        JOIN gmi.evaluation_rosters r ON r.study=p.study AND r.stopped IS NULL
        JOIN gmi.evaluation_tickets first_case ON first_case.study=p.study
            AND first_case.lane=1
        JOIN gmi.evaluation_drafts d ON d.ticket=first_case.ticket
            AND d.approved=first_case.stopped AND d.citation_retry
            AND d.rights=p_rights AND d.expires>=stop_at
        JOIN gmi.evaluation_source_windows w ON w.study=p.study
            AND w.sample=r.samples[2] AND w.owner_id=p_owner AND w.stopped_at IS NULL
            AND w.activated_at<=p_checked AND w.deadline=stop_at
        CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb doc) packet
        CROSS JOIN LATERAL (
            SELECT doc#>'{{continuation,lookup_retry,observer,citation}}' AS item
        ) cited
        JOIN gmi.evaluation_source_proposals z ON z.ticket=p_task
            AND z.kind='collection' AND z.prior=p_bound AND z.rights=p_rights
            AND z.checked=p_checked AND z.checked+interval '180 seconds'<=stamp
            AND z.proposed<=stamp AND z.proof=item->>'proof'
            AND z.inventory=item->>'inventory' AND z.review=item->>'review'
            AND z.scope=item->>'scope' AND z.receipt=item->>'receipt'
        JOIN gmi.evaluation_leases l ON l.ticket=p_task AND l.fence=p_epoch
            AND l.until_at<=stamp
        JOIN gmi.model_queue q ON q.kind='experiment' AND q.operation_id=p_task
            AND q.state='ready' AND q.owner_user_id=p_owner AND q.deadline=stop_at
        WHERE p.study=p_study AND p.seal=p_seal AND p.owner_id=p_owner
          AND p.withdrawn IS NULL AND p.deadline>=stop_at
          AND doc->>'deployment'=p_release
          AND gmi.private_research_member(p_owner,p.trial_id) IS TRUE
          AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements
              WHERE prior=p_bound OR request=p_request)
          AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan WHERE sample=w.sample)
          AND NOT EXISTS (SELECT FROM gmi.evaluation_projections WHERE ticket=p_task)
          AND NOT EXISTS (SELECT FROM gmi.evaluation_entries WHERE ticket=p_task)
          AND NOT EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=p_task)
          AND NOT EXISTS (SELECT FROM gmi.evaluation_comparison_tasks
              WHERE ticket=p_task)
          AND NOT EXISTS (SELECT FROM gmi.source_turns WHERE operation_id=p_task))
    THEN RAISE EXCEPTION 'Unconfirmed citation predecessor'; END IF;
    INSERT INTO gmi.evaluation_citation_checks(
        prior,request,generation,reason,evidence,verified,actor)
    VALUES(p_bound,p_request,p_epoch,p_reason,p_evidence,stamp,
        encode(sha256(convert_to(session_user::text,'UTF8')),'hex'));
    IF clock_timestamp()>=stop_at THEN RAISE EXCEPTION 'Late recovery'; END IF;
    RETURN true;
END
$citation$;
REVOKE ALL ON FUNCTION gmi.study_recover_citation({_SIGNATURE}) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.study_recover_citation({_SIGNATURE})
    TO gmi_operator_runtime;
"""


def claim(sql: str) -> str:
    """Keep the only successor's fence stable while its signature is pending."""
    marker = "    token:=gen_random_uuid();"
    # Both claim and renew run here under the same ticket and lease locks.
    # Raising also rolls back the preliminary release performed by renew.
    # This also keeps the original, expired fence available to reconcile.
    # Only the checked gap between proposals permits an unsigned takeover.
    guard = f"""    IF t.lane=2 AND EXISTS (
        SELECT FROM {EFFECTIVE} z
        WHERE z.ticket=task AND z.kind='collection' AND z.prior=t.binding
          AND EXISTS (
              SELECT FROM gmi.evaluation_tickets a
              JOIN gmi.evaluation_drafts d ON d.ticket=a.ticket
              WHERE a.study=t.study AND a.lane=1 AND d.citation_retry)
          AND NOT EXISTS (
              SELECT FROM gmi.evaluation_source_endorsements y WHERE y.prior=z.prior))
    THEN RAISE EXCEPTION 'Pending citation endorsement'; END IF;
"""
    return replace_once(sql, marker, guard + marker)


def propose(sql: str) -> str:
    """Only a fresh authenticated Worker can act on the reconciliation."""
    anchor = "    INSERT INTO gmi.evaluation_source_proposals("
    end = "        p_proof,material,stamp);"
    return replace_once(
        replace_once(
            sql,
            anchor,
            f"""    IF root AND lane_number=2 AND EXISTS (
        SELECT FROM gmi.evaluation_citation_checks WHERE prior=p_head)
    THEN
        INSERT INTO gmi.evaluation_citation_successors(
            prior,generation,checked,proposed)
        SELECT p_head,p_epoch,p_checked,stamp
        FROM gmi.evaluation_citation_checks v
        JOIN gmi.evaluation_source_proposals z USING(prior)
        WHERE v.prior=p_head AND v.generation<p_epoch AND v.verified<=p_checked
          AND v.verified_tx<>pg_current_xact_id() AND z.ticket=p_task
          AND z.kind=p_kind AND z.checked+interval '180 seconds'<=v.verified
          AND z.rights=p_rights AND z.scope=p_scope AND z.receipt=p_receipt
          AND z.review=p_review AND z.proof=p_proof AND z.inventory=material
          AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements
              WHERE prior=p_head);
        IF NOT FOUND THEN RAISE EXCEPTION 'Changed citation'; END IF;
    ELSE
{anchor}""",
        ),
        end,
        end + "\n    END IF;",
    )


def active(sql: str) -> str:
    """Worker reads and Operator approvals resolve the same sole candidate."""
    return replace_once(
        sql, "FROM gmi.evaluation_source_proposals z", f"FROM {EFFECTIVE} z"
    )


def endorse(sql: str) -> str:
    # Under the endorsement locks a successor must still have its own
    # generation. Later renewals for sealing do not invalidate a signature.
    marker = "    INSERT INTO gmi.evaluation_source_endorsements("
    guard = """    IF EXISTS (SELECT FROM gmi.evaluation_citation_checks
            WHERE request=p_request)
       OR EXISTS (SELECT FROM gmi.evaluation_citation_successors u
            WHERE u.prior=p_head AND NOT EXISTS (
                SELECT FROM gmi.evaluation_leases l
                WHERE l.ticket=p_task AND l.fence=u.generation
                  AND l.until_at>clock_timestamp()))
    THEN RAISE EXCEPTION 'Conflicting citation decision'; END IF;
"""
    return replace_once(active(sql), marker, guard + marker)


def signed(sql: str) -> str:
    """A sealed reference remains readable after lease renewal."""
    return replace_once(
        sql,
        "JOIN gmi.evaluation_source_proposals fresh_z",
        f"JOIN {EFFECTIVE} fresh_z",
    )


def material_reader(sql: str) -> str:
    # Both the target and the additional paid prefix must match the same
    # new endorsement. No historical lookup is changed.
    anchor = "JOIN gmi.evaluation_source_proposals fresh_z"
    if sql.count(anchor) != 2:
        raise ValueError("Unexpected number of citation reads.")
    return sql.replace(anchor, f"JOIN {EFFECTIVE} fresh_z")
