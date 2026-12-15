"""SC131. One fresh, operator-observed product draw per confirmed predecessor.

A standing scope never acts as a holder of an original task permission. Claims
are append-only. Losing the acknowledgement cannot release a parent step.
"""

from game_market_intel.storage.postgresql import (
    product_visual,
    provider_report,
    search_observation,
)
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_gateway import FENCE
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

OFFER = "provider_product_offer(uuid,text,integer,uuid,text,text,text)"
CLAIM = (
    "provider_product_claim(uuid,uuid,text,text,text,uuid,uuid,text,integer,"
    "integer,integer,text,text,timestamptz,uuid,text,text)"
)

_SESSION = """
    encode(sha256(convert_to(nullif(
        current_setting('app.password_session_id',true),''),'UTF8')),'hex')
"""


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_product_observations (
    command_id uuid NOT NULL UNIQUE,
    execution_permit text REFERENCES gmi.provider_scopes(execution_permit),
    ordinal integer CHECK(ordinal>0),
    previous uuid NOT NULL,
    previous_proof text NOT NULL CHECK(previous_proof ~ '{PIN}'),
    purpose text NOT NULL CHECK(purpose IN (
        'identity','profile','image','ordinary','discovery','reference')),
    observation text NOT NULL UNIQUE CHECK(observation ~ '{PIN}'),
    approved timestamptz NOT NULL CHECK(isfinite(approved)),
    expires timestamptz NOT NULL CHECK(isfinite(expires) AND expires>approved
        AND expires<=approved+interval '10 minutes'),
    witness text NOT NULL CHECK(octet_length(witness) BETWEEN 1 AND 98304),
    actor text NOT NULL,
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(execution_permit,ordinal),
    UNIQUE(execution_permit,previous)
);
{_protect("provider_product_observations")}
CREATE TABLE gmi.provider_product_claims (
    execution_permit text,
    ordinal integer,
    parent uuid NOT NULL,
    request uuid NOT NULL UNIQUE CHECK(parent<>request),
    session_pin text NOT NULL CHECK(session_pin ~ '{PIN}'),
    purpose text NOT NULL,
    slot integer NOT NULL CHECK(slot>=0),
    game integer NOT NULL CHECK(game>0),
    target integer NOT NULL CHECK(target>0),
    rights text NOT NULL CHECK(rights ~ '{PIN}' AND rights<>'{ZERO}'),
    binding text NOT NULL CHECK(binding ~ '{PIN}' AND binding<>'{ZERO}'),
    valid_until timestamptz NOT NULL CHECK (isfinite(valid_until)),
    report_turn uuid,
    report_grant uuid,
    visual_permit uuid,
    visual_channel text,
    visual_proof text CHECK(visual_proof ~ '{PIN}'),
    CHECK((purpose='image')=(visual_permit IS NOT NULL)),
    CHECK((purpose='image')=(visual_channel IS NOT NULL)),
    CHECK((purpose='image')=(visual_proof IS NOT NULL)),
    CHECK((purpose='ordinary')=(report_grant IS NOT NULL)),
    CHECK((purpose IN ('ordinary','discovery','reference'))=(report_turn IS NOT NULL)),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    claimed timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(execution_permit,ordinal),
    UNIQUE(parent,purpose,slot),
    FOREIGN KEY(execution_permit,ordinal) REFERENCES gmi.provider_product_observations,
    CHECK((purpose='reference')=(game<>target)),
    CHECK(slot=CASE WHEN purpose IN ('discovery','reference') THEN game ELSE 0 END)
);
{_protect("provider_product_claims")}
"""


def _previous() -> str:
    # Use SC130's exact proof, four HTTP receipts and custody closure. Its
    # final condition is specific to the coupled, two-name search only.
    common, marker, _ = search_observation._PREVIOUS.partition(
        "       OR (p_ordinal=2 AND NOT EXISTS ("
    )
    if not marker:
        raise ValueError("Changed predecessor guard.")
    return common + "    THEN RAISE EXCEPTION 'Missing previous product'; END IF;"


def offer() -> str:
    return f"""
CREATE FUNCTION gmi.provider_product_offer(
    p_request uuid,p_scope text,p_ordinal integer,p_previous uuid,p_result text,
    p_observation text,p_witness text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $offer$
DECLARE a gmi.provider_scopes%ROWTYPE; doc jsonb; release jsonb; lease interval;
        cut timestamptz; approved timestamptz; expires timestamptz;
BEGIN
{OPERATOR_GUARD}
{FENCE}
    SELECT * INTO STRICT a FROM gmi.provider_scopes s
      WHERE s.execution_permit=p_scope AND s.purpose LIKE 'product:%'
        AND NOT ('name'=ANY(string_to_array(substr(s.purpose,9),',')))
        AND NOT EXISTS (SELECT FROM gmi.provider_scope_stops x
                        WHERE x.execution_permit=p_scope);
    IF octet_length(p_witness)>98304 OR p_observation='{ZERO}' OR p_result='{ZERO}'
       OR p_observation IS DISTINCT FROM
          encode(sha256(convert_to(p_witness,'UTF8')),'hex')
    THEN RAISE EXCEPTION 'Invalid product observation'; END IF;
    doc:=p_witness::jsonb;
    release:=doc#>'{{evidence,manifest,clearance}}';
    cut:=(release#>>'{{observation,starts}}')::timestamptz;
    approved:=(release#>>'{{decision,approved}}')::timestamptz;
    expires:=(release#>>'{{decision,until}}')::timestamptz;
    lease:=make_interval(secs=>a.period_seconds);
    IF (p_ordinal BETWEEN 1 AND a.turns AND (doc->>'ordinal')::integer=p_ordinal
        AND p_ordinal=1+(SELECT count(*) FROM gmi.provider_turn_reviews
                         WHERE execution_permit=p_scope)
        AND doc->>'previous'=p_previous::text AND doc->>'result'=p_result
        AND doc->>'purpose'=ANY(string_to_array(substr(a.purpose,9),','))
        AND doc-ARRAY['window','purpose','ordinal','previous','result',
                      'evidence']='{{}}'::jsonb
        AND (doc->'evidence')-ARRAY['manifest','review']='{{}}'::jsonb
        AND release#>>'{{decision,acceptance}}'=a.risk_decision
        AND release#>>'{{decision,permission}}'=p_scope
        AND release#>>'{{decision,purpose}}'='exact-windows-base-lookup-v1'
        AND release#>>'{{decision,generation}}'=a.isolation
        AND release#>>'{{case,security}}'=a.security_review
        AND release#>>'{{case,compatibility}}'=a.compatibility_review
        AND doc#>>'{{evidence,manifest,order,deployment}}'=a.deployment
        AND doc#>>'{{evidence,manifest,order,owner_id}}'=a.owner_id::text
        AND doc#>>'{{evidence,manifest,order,origin}}'=a.origin::text
        AND doc#>>'{{evidence,manifest,order,application}}'=a.application
        AND (doc#>>'{{evidence,manifest,order,deadline}}')::timestamptz=expires
        AND isfinite(cut) AND cut<=approved AND approved>=a.starts
        AND approved<=clock_timestamp() AND expires>clock_timestamp()
        AND expires<=a.deadline AND expires<=date_bin(lease,approved,a.starts)+lease
        AND (p_ordinal=1 OR EXISTS(SELECT FROM gmi.provider_turn_reviews
             WHERE execution_permit=p_scope AND request=p_previous))) IS NOT TRUE
    THEN RAISE EXCEPTION 'Invalid product observation'; END IF;
{_previous()}
    INSERT INTO gmi.provider_product_observations(
        execution_permit,ordinal,previous,previous_proof,purpose,observation,
        approved,expires,witness,actor,command_id)
    VALUES(p_scope,p_ordinal,p_previous,p_result,doc->>'purpose',p_observation,
        approved,expires,p_witness,
        encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),p_request);
    RETURN true;
END
$offer$;
REVOKE ALL ON FUNCTION gmi.{OFFER} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{OFFER} TO gmi_operator_runtime;
"""


# Use the same checks during handoff as in the later order transaction.
_NO_STOP = "SELECT FROM gmi.provider_scope_stops WHERE execution_permit=p_scope"
_OPEN_SOURCE = "SELECT FROM gmi.evaluation_source_windows WHERE stopped_at IS NULL"

# Keep the login proof in its original protected table. Do not copy it.
_IDENTITY = f"""
        EXISTS (SELECT FROM gmi.research_trial_discovery_runs d
                WHERE d.operation_id=p_parent AND
                      {search_observation._SESSION}
                AND clock_timestamp()<
                    gmi.source_parent_deadline(p_owner,p_parent,'prepare')
                AND NOT EXISTS (SELECT FROM gmi.research_trial_discovery v
                    WHERE v.operation_id=p_parent AND v.provider='igdb'))
"""


def claim() -> str:
    report_target = "current_setting('app.provider_target',true)"
    original_digest = "collection.binding_sha256"
    image = product_visual.guard(
        "p_owner",
        "p_trial",
        "p_game",
        "p_parent",
        "p_visual",
        "p_channel",
        "p_proof",
        "false",
    )
    return f"""
CREATE FUNCTION gmi.provider_product_claim(
    p_owner uuid,p_trial uuid,p_build text,p_fence text,p_scope text,
    p_parent uuid,p_request uuid,p_use text,p_slot integer,p_game integer,
    p_target integer,p_rights text,p_binding text,p_valid timestamptz,
    p_visual uuid,p_channel text,p_proof text)
RETURNS text LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $claim$
DECLARE
    pending gmi.provider_product_observations%ROWTYPE;
    trial uuid:=p_trial;
    p_subject integer:=p_game;
    p_cleanup integer;
{provider_report.DECLARE}
BEGIN
{FENCE}
    PERFORM gmi.password_policy_lock();
    IF p_owner IS DISTINCT FROM
       nullif(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,p_trial) IS DISTINCT FROM true
       OR '00000000-0000-0000-0000-000000000000'::uuid IN (p_parent,p_request)
       OR EXISTS(SELECT FROM gmi.research_trial_discovery_runs
                 WHERE operation_id=p_request)
       OR EXISTS(SELECT FROM gmi.provider_product_claims c
                 WHERE c.request=p_request OR (c.parent=p_parent
                      AND c.purpose=p_use AND c.slot=p_slot))
       OR (p_use IN ('identity','profile') AND NOT {_IDENTITY})
       OR (p_use='image' AND ({image}) IS DISTINCT FROM true)
       OR EXISTS(SELECT FROM gmi.research_trials other
             WHERE other.trial_id<>p_trial
               AND gmi.source_provider_unknown(other.trial_id,'igdb',p_request))
    THEN RAISE EXCEPTION 'Unavailable product'; END IF;
    SELECT x.* INTO pending FROM gmi.provider_product_observations x
      JOIN gmi.provider_scopes a USING(execution_permit)
      JOIN gmi.evaluation_source_calls e ON e.permit=a.origin
      JOIN gmi.evaluation_source_windows w USING(sample)
      WHERE x.execution_permit=p_scope AND x.purpose=p_use
        AND a.owner_id=p_owner AND w.owner_id=p_owner AND w.trial_id=p_trial
        AND a.deployment=p_build AND a.isolation=p_fence
        AND a.purpose LIKE 'product:%'
        AND p_use=ANY(string_to_array(substr(a.purpose,9),','))
        AND x.inserted_xid<>pg_current_xact_id()
        AND x.approved<=clock_timestamp() AND clock_timestamp()<x.expires
        AND x.expires<=p_valid AND x.expires<=a.deadline
        AND NOT EXISTS(SELECT FROM gmi.provider_turn_reviews WHERE previous=x.previous)
        AND NOT EXISTS({_NO_STOP})
        AND NOT EXISTS(SELECT FROM gmi.evaluation_source_results WHERE permit=a.origin)
        AND NOT EXISTS({_OPEN_SOURCE})
        AND NOT EXISTS(SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
        AND NOT EXISTS(SELECT FROM gmi.evaluation_plans WHERE withdrawn IS NULL);
    IF NOT FOUND THEN RETURN 'no-unclaimed-offer'; END IF;
    IF p_use IN ('ordinary','discovery','reference') THEN
        p_cleanup:=(pending.witness::jsonb#>>
            '{{evidence,manifest,order,cleanup_seconds}}')::int;
        IF owner_use IS DISTINCT FROM p_use OR parent_request IS DISTINCT FROM p_parent
           OR p_target::text IS DISTINCT FROM {report_target}
           OR p_cleanup IS NULL OR p_cleanup<1
        THEN RAISE EXCEPTION 'Missing original report step'; END IF;
        -- Same slot, remaining budget, trial and grant checks as registration.
{provider_report.ADMIT}
        IF (p_use='ordinary' AND p_rights IS DISTINCT FROM encode(sha256(convert_to(
               '["'||original_run.manifest_id||'","'||grant_ref||'","'||
               original_run.scope_sha256||'"]','UTF8')),'hex'))
           OR (p_use<>'ordinary' AND p_rights IS DISTINCT FROM {original_digest})
        THEN RAISE EXCEPTION 'Mismatched original report rights'; END IF;
    END IF;
    INSERT INTO gmi.provider_product_claims(
        execution_permit,ordinal,parent,request,session_pin,purpose,slot,game,
        target,rights,binding,valid_until,report_turn,report_grant,visual_permit,
        visual_channel,visual_proof)
    VALUES(p_scope,pending.ordinal,p_parent,p_request,{_SESSION},p_use,p_slot,p_game,
           p_target,p_rights,p_binding,p_valid,queue_id,grant_ref,p_visual,
           p_channel,p_proof);
    RETURN pending.witness;
END
$claim$;
REVOKE ALL ON FUNCTION gmi.{CLAIM} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CLAIM} TO gmi_authenticated_runtime;
"""


def fence(sql: str) -> str:
    """No alternative draw through the earlier authenticated entry point.

    The existing report guard still checks the original scheduler step,
    live grant, exact subject, rights and reservations in this transaction.
    """
    identity = _IDENTITY.replace("p_parent", "c.parent").replace("p_trial", "trial")
    image = _image("p_owner", "trial", "c", "false")
    marker = "    INSERT INTO gmi.provider_turn_orders"
    guard = f"""
    IF owner_use IN ('identity','profile','image','ordinary','discovery','reference')
       AND NOT EXISTS(
        SELECT FROM gmi.provider_product_observations x
        JOIN gmi.provider_product_claims c USING(execution_permit,ordinal)
        WHERE x.execution_permit=p_execution AND x.previous=p_previous
          AND x.approved=p_approved AND x.expires=p_until
          AND x.purpose=owner_use AND c.purpose=owner_use
          AND c.request=p_request AND c.game=p_subject
          AND c.inserted_xid<>pg_current_xact_id() AND c.session_pin={_SESSION}
          AND c.parent=nullif(current_setting('app.product_parent',true),'')::uuid
          AND c.rights=current_setting('app.product_rights',true)
          AND c.binding=current_setting('app.product_binding',true)
          AND c.target::text=current_setting('app.product_target',true)
          AND c.slot::text=current_setting('app.product_slot',true)
          AND c.valid_until>=p_until
          AND (owner_use NOT IN ('identity','profile') OR {identity})
          AND (owner_use<>'image' OR ({image}))
          AND (owner_use NOT IN ('ordinary','discovery','reference')
               OR (c.parent=parent_request AND c.report_turn=queue_id
                   AND c.report_grant IS NOT DISTINCT FROM grant_ref
                   AND c.target::text=current_setting('app.provider_target',true))))
    THEN RAISE EXCEPTION 'Missing committed product claim'; END IF;
"""
    return replace_once(sql, marker, f"{guard}{marker}")


def _image(owner: str, trial: str, row: str, consumed: str) -> str:
    return product_visual.guard(
        owner,
        trial,
        f"{row}.game",
        f"{row}.parent",
        f"{row}.visual_permit",
        f"{row}.visual_channel",
        f"{row}.visual_proof",
        consumed,
    )


def enabled(sql: str) -> str:
    """Check the original discovery even after enrollment. Never gate cleanup."""
    identity = (
        _IDENTITY.replace("p_parent", "pc.parent")
        .replace("p_trial", "w.trial_id")
        .replace("p_owner", "o.owner_id")
    )
    marker = "          AND gmi.private_research_member(o.owner_id,d.trial_id) IS TRUE"
    return replace_once(
        sql,
        marker,
        marker
        + f"""
          AND (link.use_case NOT IN ('identity','profile') OR EXISTS(
             SELECT FROM gmi.provider_product_claims pc WHERE pc.request=o.request
               AND pc.purpose=link.use_case AND {identity}))""",
    )


def dispatch(sql: str) -> str:
    """Image reservation precedes consumption. Every actual send follows it."""
    marker = "        IF gmi.provider_turn_enabled(p_request) IS DISTINCT FROM true"
    image = _image("a.owner_id", "trial", "pc", "(p_stage<>'reserved')")
    return replace_once(
        sql,
        marker,
        marker
        + f"""
           OR (current_setting('app.provider_use',true)='image' AND NOT EXISTS(
               SELECT FROM gmi.provider_product_claims pc WHERE pc.request=p_request
                 AND pc.purpose='image' AND ({image})))""",
    )
