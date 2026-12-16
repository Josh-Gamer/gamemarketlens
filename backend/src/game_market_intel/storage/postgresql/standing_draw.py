"""SC132. One committed claim before a dynamic search or existing product.

Preserve publication and identity validation from the adopted SC131 functions.
Old observations cannot satisfy a standing order, nor the other way round.
"""

from game_market_intel.storage.postgresql import (
    product_observation as product,
)
from game_market_intel.storage.postgresql import (
    search_observation as search,
)
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_gateway import FENCE
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CLAIM = product.CLAIM.replace("product_claim", "draw")
CURRENT = "provider_name_current(uuid,uuid,text,text,text,uuid,uuid,text)"
SEARCH_END = "gmi.source_parent_deadline(p_owner,p_parent,'search')"


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_draws (
    execution_permit text,
    ordinal integer,
    observation text NOT NULL UNIQUE,
    parent uuid NOT NULL UNIQUE,
    request uuid NOT NULL UNIQUE CHECK(parent<>request),
    session_pin text NOT NULL CHECK(session_pin ~ '{PIN}'),
    purpose text NOT NULL CHECK(purpose IN ('name','identity','profile','image')),
    slot integer NOT NULL CHECK(slot=0),
    game integer CHECK(game>0),
    target integer CHECK(target=game),
    rights text NOT NULL CHECK(rights ~ '{PIN}' AND rights<>'{ZERO}'),
    binding text NOT NULL CHECK(binding ~ '{PIN}' AND binding<>'{ZERO}'),
    valid_until timestamptz NOT NULL CHECK(isfinite(valid_until)),
    visual_permit uuid,
    visual_channel text,
    visual_proof text CHECK(visual_proof ~ '{PIN}'),
    CHECK((purpose='image')=(visual_permit IS NOT NULL)),
    CHECK((purpose='image')=(visual_channel IS NOT NULL)),
    CHECK((purpose='image')=(visual_proof IS NOT NULL)),
    CHECK((purpose='name')=(game IS NULL) AND (purpose='name')=(target IS NULL)),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    claimed timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(execution_permit,ordinal),
    FOREIGN KEY(execution_permit,ordinal,observation)
        REFERENCES gmi.provider_observations(execution_permit,ordinal,observation)
);
{_protect("provider_draws")}
"""


def claim() -> str:
    image = product._image("p_owner", "p_trial", "input_row", "false")
    return f"""
CREATE FUNCTION gmi.provider_draw(
    p_owner uuid,p_trial uuid,p_build text,p_fence text,p_scope text,
    p_parent uuid,p_request uuid,p_use text,p_slot integer,p_game integer,
    p_target integer,p_rights text,p_binding text,p_valid timestamptz,
    p_visual uuid,p_channel text,p_proof text)
RETURNS text LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $draw$
DECLARE pending gmi.provider_observations%ROWTYPE;
        input_row record;
BEGIN
{FENCE}
    PERFORM gmi.password_policy_lock();
    SELECT p_game game,p_parent parent,p_visual visual_permit,
           p_channel visual_channel,p_proof visual_proof INTO input_row;
    IF p_owner IS DISTINCT FROM
       nullif(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,p_trial) IS DISTINCT FROM true
       OR '00000000-0000-0000-0000-000000000000'::uuid IN (p_parent,p_request)
       OR EXISTS (SELECT FROM gmi.research_trial_discovery_runs
                  WHERE operation_id=p_request)
       OR EXISTS (SELECT FROM gmi.provider_product_claims c
                  WHERE c.request=p_request OR c.parent=p_parent)
       OR EXISTS (SELECT FROM gmi.provider_search_claims c
                  WHERE c.request=p_request OR c.parent=p_parent)
       OR (p_use IN ('identity','profile') AND NOT {product._IDENTITY})
       OR (p_use='image' AND ({image}) IS DISTINCT FROM true)
       OR (p_use='image' AND p_channel IN ('web','pdf') AND EXISTS(
            SELECT FROM gmi.provider_draws old
            JOIN gmi.provider_intervals i USING(execution_permit)
            JOIN gmi.provider_intervals fresh ON fresh.decision=i.decision
            WHERE fresh.execution_permit=p_scope
              AND old.visual_channel IN ('web','pdf')
              AND (old.visual_permit,old.visual_proof,old.game)
                 IS DISTINCT FROM (p_visual,p_proof,p_game)))
       OR EXISTS(SELECT FROM gmi.research_trials other
             WHERE other.trial_id<>p_trial
               AND gmi.source_provider_unknown(other.trial_id,'igdb',p_request))
       OR EXISTS(SELECT FROM gmi.source_turns WHERE provider='igdb'
                 AND state IN ('waiting','running'))
    THEN RAISE EXCEPTION 'Unavailable draw'; END IF;
    SELECT x.* INTO pending FROM gmi.provider_observations x
      JOIN gmi.provider_scopes a USING(execution_permit)
      JOIN gmi.evaluation_source_calls e ON e.permit=a.origin
      JOIN gmi.evaluation_source_windows w USING(sample)
      WHERE x.execution_permit=p_scope AND x.purpose=p_use
        AND x.lane=CASE WHEN p_use='image' THEN p_channel ELSE p_use END
        AND x.intent=p_rights
        AND a.owner_id=p_owner AND w.owner_id=p_owner AND w.trial_id=p_trial
        AND a.deployment=p_build AND a.isolation=p_fence
        AND x.inserted_xid<>pg_current_xact_id()
        AND x.approved<=clock_timestamp() AND clock_timestamp()<x.expires
        AND x.expires<=p_valid AND x.expires<=a.deadline
        AND NOT EXISTS(SELECT FROM gmi.provider_observations z
                       WHERE z.replaces=x.observation)
        AND NOT EXISTS(SELECT FROM gmi.provider_draws y
                       WHERE y.execution_permit=p_scope AND y.ordinal=x.ordinal)
        AND NOT EXISTS(SELECT FROM gmi.provider_turn_reviews WHERE previous=x.previous)
        AND NOT EXISTS({product._NO_STOP})
        AND NOT EXISTS({product._OPEN_SOURCE})
        AND NOT EXISTS(SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
        AND NOT EXISTS(SELECT FROM gmi.evaluation_plans WHERE withdrawn IS NULL)
        AND gmi.provider_pair(p_scope,x.witness::jsonb#>
            '{{evidence,manifest,clearance,joint,discovery}}'::text[])
        AND (p_use<>'name' OR (p_binding=p_rights AND EXISTS(
            SELECT FROM gmi.research_trial_discovery_runs d
            WHERE d.operation_id=p_parent AND {search._SESSION}
              AND clock_timestamp()<{SEARCH_END}
              AND x.approved<=d.admitted_at AND NOT EXISTS(
                SELECT FROM gmi.research_trial_discovery
                WHERE operation_id=p_parent))));
    IF NOT FOUND THEN RETURN 'no-unclaimed-offer'; END IF;
    INSERT INTO gmi.provider_draws(
        execution_permit,ordinal,observation,parent,request,session_pin,purpose,
        slot,game,target,rights,binding,valid_until,visual_permit,visual_channel,
        visual_proof)
    VALUES(p_scope,pending.ordinal,pending.observation,p_parent,p_request,
           {product._SESSION},p_use,p_slot,p_game,p_target,p_rights,p_binding,
           p_valid,p_visual,p_channel,p_proof);
    RETURN pending.witness;
END
$draw$;
REVOKE ALL ON FUNCTION gmi.{CLAIM} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CLAIM} TO gmi_authenticated_runtime;
"""


def fence(sql: str) -> str:
    """The scope discriminator comes from the database, never the caller."""
    marker = "    INSERT INTO gmi.provider_turn_orders"
    start = sql.index("    IF owner_use IN ('identity','profile','image',")
    end = sql.index(marker, start)
    original = sql[start:end]
    # A report has additional original slot checks. Until its own metering
    # is enabled no report references belong in the zero-cost table.
    updated = replace_once(
        original,
        """          AND (owner_use NOT IN ('ordinary','discovery','reference')
               OR (c.parent=parent_request AND c.report_turn=queue_id
                   AND c.report_grant IS NOT DISTINCT FROM grant_ref
                   AND c.target::text=current_setting('app.provider_target',true))))""",
        "          AND owner_use IN ('identity','profile','image'))",
    )
    updated = replace_once(
        updated, "gmi.provider_product_observations x", "gmi.provider_observations x"
    )
    updated = replace_once(updated, "gmi.provider_product_claims", "gmi.provider_draws")
    updated = replace_once(
        updated,
        "USING(execution_permit,ordinal)",
        "USING(execution_permit,ordinal,observation)",
    )
    return replace_once(
        sql,
        original,
        f"""
    IF EXISTS (SELECT FROM gmi.provider_intervals WHERE execution_permit=p_execution)
    THEN
        IF NOT EXISTS (
            SELECT FROM gmi.provider_observations x
            JOIN gmi.provider_draws c USING(execution_permit,ordinal,observation)
            WHERE x.execution_permit=p_execution AND x.previous=p_previous
              AND x.approved=p_approved AND x.expires=p_until
              AND x.purpose=owner_use AND c.purpose=owner_use
              AND c.request=p_request AND c.inserted_xid<>pg_current_xact_id()
              AND c.session_pin={product._SESSION}
              AND gmi.provider_pair(p_execution,x.witness::jsonb#>
                  '{{evidence,manifest,clearance,joint,discovery}}')
              AND (owner_use<>'name' OR (
                 c.binding=current_setting('app.search_name_pin',true)
                 AND EXISTS(SELECT FROM gmi.research_trial_discovery_runs d
                     WHERE d.operation_id=c.parent
                       AND {search._SESSION.replace("=p_trial", "=trial")}
                       AND clock_timestamp()<
                           gmi.source_parent_deadline(p_owner,c.parent,'search')
                       AND NOT EXISTS(SELECT FROM gmi.research_trial_discovery
                                      WHERE operation_id=c.parent))))
        ) THEN RAISE EXCEPTION 'No independent draw'; END IF;
{updated}
    ELSE
        IF owner_use='name' AND EXISTS(
           SELECT FROM gmi.provider_scopes where execution_permit=p_execution
             AND purpose LIKE 'product:%')
        THEN RAISE EXCEPTION 'Unenrolled dynamic name'; END IF;
{original}
    END IF;
""",
    )


def enabled(sql: str) -> str:
    """Enforce the outer search lifetime without gating independent disposal."""
    marker = "          AND gmi.private_research_member(o.owner_id,d.trial_id) IS TRUE"
    return live(
        replace_once(
            sql,
            marker,
            marker
            + """
          AND (link.use_case<>'name' OR NOT EXISTS(
                SELECT FROM gmi.provider_intervals i
                WHERE i.execution_permit=link.execution_permit)
              OR EXISTS(
                SELECT FROM gmi.provider_draws pc
                WHERE pc.execution_permit=link.execution_permit
                  AND pc.request=o.request AND pc.purpose='name'
                  AND clock_timestamp()+make_interval(secs=>o.cleanup_seconds)
                      <gmi.source_parent_deadline(o.owner_id,pc.parent,'search')))""",
        )
    )


def live(sql: str) -> str:
    """Keep original SC131 identity and image checks at the point of use."""
    fields = (
        "execution_permit,request,purpose,parent,game,"
        "visual_permit,visual_channel,visual_proof"
    )
    return replace_once(
        sql,
        "FROM gmi.provider_product_claims pc WHERE pc.request=",
        f"""FROM (SELECT {fields} FROM gmi.provider_product_claims
                  UNION ALL SELECT {fields} FROM gmi.provider_draws) pc
             JOIN gmi.provider_turn_reviews committed USING(request,execution_permit)
             WHERE pc.request=""",
    )
