"""One finite, owner/session-bound artwork acquisition per prepared identity."""

PREPARATION_VISUAL_TABLE = "prepared_identity_visual_claims"
PREPARATION_VISUAL_FUNCTION = "prepared_identity_visual"
SIGNATURE = "prepared_identity_visual(uuid,uuid,text,integer,uuid,boolean)"

DDL = """
CREATE TABLE gmi.prepared_identity_visual_claims (
    manifest_id uuid PRIMARY KEY
        REFERENCES gmi.joint_identity_manifests(manifest_id) ON DELETE RESTRICT,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    scope_sha256 text COLLATE "C" NOT NULL CHECK(scope_sha256 ~ '^[0-9a-f]{64}$'),
    game_id integer NOT NULL CHECK(game_id>0),
    proof jsonb NOT NULL CHECK(jsonb_typeof(proof)='object'
        AND octet_length(proof::text)<=1024),
    claimed_at timestamptz NOT NULL DEFAULT clock_timestamp()
        CHECK(isfinite(claimed_at))
);
"""

COMMAND = """
CREATE FUNCTION gmi.prepared_identity_visual(
    p_trial uuid,p_manifest uuid,p_digest text,p_game integer,
    p_claim uuid,p_consume boolean
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $prepared_visual$
DECLARE
    owner_id uuid;
    manifest gmi.joint_identity_manifests%ROWTYPE;
    prior gmi.prepared_identity_visual_claims%ROWTYPE;
    binding jsonb;
    proof_value jsonb;
BEGIN
    owner_id:=NULLIF(current_setting('app.current_user_id',true),'')::uuid;
    IF owner_id IS NULL OR p_trial IS NULL OR p_manifest IS NULL
       OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
       OR p_game IS NULL OR p_game<1 OR p_claim IS NULL OR p_consume IS NULL
       OR gmi.password_business_guard(owner_id) IS DISTINCT FROM true
       OR NOT gmi.private_research_member(owner_id,p_trial)
       OR NULLIF(current_setting('app.password_session_id',true),'') IS NULL
       OR NULLIF(current_setting('app.password_credential_digest',true),'') IS NULL
       OR NULLIF(current_setting('app.password_policy_version',true),'') IS NULL
    THEN RETURN false; END IF;
    SELECT m.* INTO manifest FROM gmi.joint_identity_manifests m
        JOIN gmi.research_trial_manifests t USING(manifest_id)
        WHERE m.manifest_id=p_manifest AND m.owner_user_id=owner_id
          AND t.trial_id=p_trial FOR UPDATE OF m;
    IF NOT FOUND OR manifest.revoked
       OR manifest.scope_sha256 IS DISTINCT FROM p_digest
       OR clock_timestamp()<manifest.verified_at
       OR clock_timestamp()>=manifest.expires_at
       OR clock_timestamp()>=manifest.verified_at+interval '15 minutes'
    THEN RETURN false; END IF;
    SELECT value INTO binding FROM jsonb_array_elements(manifest.scope->'bindings')
        WHERE value->>'stream'='igdb';
    IF binding IS NULL OR binding->>'provider_id' IS DISTINCT FROM p_game::text
       OR NOT (
          (manifest.scope->'research_object'->>'canonical_source'='IGDB'
           AND manifest.scope->'research_object'->>'canonical_source_id'=p_game::text
           AND binding->>'method'='canonical_igdb')
          OR (manifest.scope->'research_object'->>'canonical_source' IN ('Wikidata','Steam')
              AND binding->>'method'='official_cross_id'))
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(
           COALESCE(manifest.scope->'binding_exclusions','[]'::jsonb)) e
           WHERE e->>'stream'='igdb')
    THEN RETURN false; END IF;
    proof_value:=jsonb_build_object('claim',p_claim,'session',
        current_setting('app.password_session_id',true),'credential',
        current_setting('app.password_credential_digest',true),'policy',
        current_setting('app.password_policy_version',true));
    SELECT * INTO prior FROM gmi.prepared_identity_visual_claims
        WHERE manifest_id=p_manifest;
    IF p_consume THEN
        IF FOUND THEN RETURN false; END IF;
        INSERT INTO gmi.prepared_identity_visual_claims
            (manifest_id,owner_user_id,scope_sha256,game_id,proof)
            VALUES(p_manifest,owner_id,p_digest,p_game,proof_value);
        RETURN true;
    END IF;
    RETURN FOUND AND prior.owner_user_id=owner_id
        AND prior.scope_sha256=p_digest AND prior.game_id=p_game
        AND prior.proof=proof_value;
END;
$prepared_visual$;
"""  # noqa: E501
