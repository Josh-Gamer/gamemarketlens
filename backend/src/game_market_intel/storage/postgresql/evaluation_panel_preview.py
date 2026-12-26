"""SC166. Time-limited server preview before any new panel enrollment.

A separate, non-executable identity pins the exact research and accounting
projection. The runtime receives neither an old ballot nor its model request.
Only an authenticated service with the private deployment pins can read.
"""

from game_market_intel.storage.postgresql import evaluation_panel_read as reader
from game_market_intel.storage.postgresql.evaluation_panel_replacement import CLOSED
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

READ = "study_panel_preview(uuid,uuid,text,text,uuid,text,text,text,boolean)"

STORAGE = """
CREATE TABLE gmi.evaluation_panel_preview (
    singleton integer PRIMARY KEY DEFAULT 1 CHECK(singleton=1),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    study uuid NOT NULL,
    ticket uuid NOT NULL,
    seal text NOT NULL,
    release text NOT NULL,
    history_pin text NOT NULL,
    projection_pin text NOT NULL,
    ledger_pin text NOT NULL,
    old_seal text NOT NULL REFERENCES gmi.evaluation_plans(seal),
    decision text NOT NULL,
    born timestamptz NOT NULL DEFAULT clock_timestamp(),
    cutoff timestamptz NOT NULL,
    CHECK(study NOT IN (owner_id,ticket,'00000000-0000-0000-0000-000000000000')
        AND ticket NOT IN (owner_id,'00000000-0000-0000-0000-000000000000')),
    CHECK(seal ~ '^[0-9a-f]{64}$' AND release ~ '^[0-9a-f]{40}$'
        AND history_pin ~ '^[0-9a-f]{64}$' AND projection_pin ~ '^[0-9a-f]{64}$'
        AND ledger_pin ~ '^[0-9a-f]{64}$' AND decision ~ '^[0-9a-f]{64}$'
        AND release<>repeat('0',40)
        AND repeat('0',64) NOT IN (seal,history_pin,projection_pin,ledger_pin,decision)
        AND seal NOT IN (old_seal,history_pin,projection_pin,ledger_pin,decision)
        AND history_pin NOT IN (old_seal,projection_pin,ledger_pin,decision)
        AND projection_pin NOT IN (old_seal,ledger_pin,decision)),
    CHECK(isfinite(born) AND isfinite(cutoff) AND born<cutoff
        AND cutoff<=born+interval '3 hours')
);
ALTER TABLE gmi.evaluation_panel_preview ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.evaluation_panel_preview FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.evaluation_panel_preview FROM PUBLIC;
GRANT SELECT ON gmi.evaluation_panel_preview TO gmi_auth_function_owner;
CREATE POLICY evaluation_panel_preview_read ON gmi.evaluation_panel_preview
    FOR SELECT TO gmi_auth_function_owner,gmi_schema_owner USING (true);
CREATE POLICY evaluation_panel_preview_insert ON gmi.evaluation_panel_preview
    FOR INSERT TO gmi_schema_owner WITH CHECK (true);
"""

INSERT = """
INSERT INTO gmi.evaluation_panel_preview(
    owner_id,study,seal,release,ticket,history_pin,projection_pin,ledger_pin,
    cutoff,old_seal,decision)
VALUES (:owner,:study,:seal,:release,:task,:history,:projection,:ledger,
    :cutoff,:old_seal,:decision)
"""

# Common to the independent migration readback and both runtime fences.
_SCOPE = """
    FROM gmi.evaluation_panel_preview pin
    JOIN gmi.evaluation_panel_r2 g ON g.singleton=4 AND g.seal=pin.old_seal
        AND g.owner_id=pin.owner_id AND g.ledger_pin=pin.ledger_pin
        AND g.history_pin<>pin.history_pin AND g.projection_pin<>pin.projection_pin
    JOIN gmi.evaluation_plans base ON base.study=g.old_study
        AND base.owner_id=g.owner_id AND base.withdrawn<=pin.born
    WHERE pin.owner_id=:owner AND pin.study=:study AND pin.seal=:seal
      AND pin.release=:release AND pin.ticket=:task AND pin.history_pin=:history
      AND pin.projection_pin=:projection AND pin.ledger_pin=:ledger
      AND pin.born<=clock_timestamp() AND pin.cutoff>clock_timestamp()
      AND NOT EXISTS (SELECT FROM gmi.evaluation_panel_r2 WHERE singleton=5)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_plans p
          WHERE p.owner_id=pin.owner_id AND p.withdrawn IS NULL)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_mandates m
          WHERE m.study IN (pin.study,pin.ticket) OR m.seal=pin.seal
            OR (m.owner_id=pin.owner_id AND m.deadline>clock_timestamp()
                AND NOT EXISTS (SELECT FROM gmi.evaluation_plans p
                    WHERE p.study=m.study AND p.withdrawn IS NOT NULL)))
      AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets t
          WHERE t.ticket IN (pin.study,pin.ticket))
"""

ADMITTED = f"""EXISTS (SELECT 1
{_SCOPE}
      AND pin.cutoff=:cutoff AND pin.old_seal=:old_seal AND pin.decision=:decision)"""


def _authority() -> str:
    # Reuse the original address joins, without the live decision or queue.
    joins, sep, _ = reader._AUTHORITY.partition(
        "    JOIN gmi.evaluation_decisions d ON"
    )
    if not sep:
        raise ValueError("Unexpected research binding.")
    joins = replace_once(
        joins,
        "g.deadline,g.research_paid,",
        "pin.cutoff,g.research_paid,iso.operation,",
    )
    return replace_once(joins, "cutoff,amount,page,", "cutoff,amount,held,page,")


def gateway() -> str:
    # study_terms requires business login, designated account, current trial
    # membership, policy, retention and allowances. No preview is a mandate.
    pins = _SCOPE.replace(":", "p_")
    scope = (
        pins
        + """
      AND EXISTS (SELECT FROM gmi.research_cost_owners
          WHERE owner_user_id=p_owner AND eligible)
      AND gmi.study_terms(p_owner,base.trial_id) IS NOT NULL"""
    )
    closed = replace_once(CLOSED, ":seal", "pin.old_seal")
    closed = replace_once(closed, ":decision", "pin.decision")
    return f"""
CREATE FUNCTION gmi.study_panel_preview(p_owner uuid,p_study uuid,p_seal text,
    p_release text,p_task uuid,p_history text,p_projection text,p_ledger text,
    p_bodies boolean)
RETURNS TABLE(section_name text,lane_no integer,item_no integer,info_out jsonb,
    body_out bytea)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' SET datestyle='ISO, MDY'
SET jit=off SET join_collapse_limit=4 SET from_collapse_limit=4 AS $preview$
BEGIN
    IF pg_current_xact_id_if_assigned() IS NOT NULL OR p_bodies IS NULL
    THEN RAISE EXCEPTION 'Independent preview required'; END IF;
    IF NOT EXISTS (SELECT 1 {scope})
    THEN RAISE EXCEPTION 'No preview authority'; END IF;
    -- Exclude a racing study_stage until the independent read ends.
    IF NOT pg_try_advisory_xact_lock_shared(18413,14)
    THEN RAISE EXCEPTION 'Enrollment in progress'; END IF;
    IF NOT EXISTS (SELECT 1 {pins} AND {closed})
    THEN RAISE EXCEPTION 'Unverified prior panel'; END IF;

    DECLARE
        prior_study uuid; prior_task uuid; first_study uuid; original_study uuid;
        held uuid; page jsonb; heads jsonb; prior_binding text; approved text;
        signature text; first_pin text; n integer; lim integer; origin text;
        cutoff timestamptz; amount bigint; second_end timestamptz;
        first_end timestamptz; opened timestamptz;
    BEGIN
{_authority()}
    JOIN gmi.evaluation_panel_isolations iso ON iso.owner_id=g.owner_id
        AND iso.study=g.old_study AND iso.ticket=g.old_task
    JOIN gmi.evaluation_panel_preview pin ON pin.old_seal=g.seal
        AND pin.ledger_pin=g.ledger_pin AND pin.owner_id=g.owner_id
    WHERE g.singleton=4 AND g.owner_id=p_owner AND pin.seal=p_seal;
    RETURN QUERY SELECT 'binding'::text,0,0,jsonb_build_object(
        'seal',encode(sha256(k.packet),'hex'),'binding',prior_binding,
        'paid',amount,'signatures',jsonb_build_array(first_pin,signature),
        'closed',jsonb_build_array(first_end,second_end),'opened',opened,
        'withdrawn',p.withdrawn,'heads',heads,
        'excluded',gmi.evaluation_panel_excluded(p_owner,prior_study,prior_task),
        'prior_combined',gmi.evaluation_combined_excluded(
            p_owner,prior_study,prior_task),
        'prior_ordered',gmi.evaluation_ordered_history(p_owner,prior_study,prior_task)
    ),NULL::bytea FROM gmi.evaluation_packets k JOIN gmi.evaluation_plans p USING(study)
        WHERE p.study=prior_study;
    FOR lim IN 1..2 LOOP
        original_study:=CASE WHEN lim=1 THEN first_study ELSE prior_study END;
        origin:=CASE WHEN lim=1 THEN 'first_' ELSE 'second_' END;
        SELECT r.approval INTO STRICT approved FROM gmi.evaluation_rosters r
            WHERE r.study=original_study AND r.owner_id=p_owner;
        {reader._snapshot()}
    END LOOP;
{reader._accounting()}
    IF NOT EXISTS (SELECT 1 {scope}) OR clock_timestamp()>=cutoff
    THEN RAISE EXCEPTION 'Expired or changed preview'; END IF;
    END;
END
$preview$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_authenticated_runtime;
"""
