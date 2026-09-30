"""Forward-only private membership policy; installation grants no access."""

PRIVATE_SECURITY_CONTRACT = "gml-security-v3-private"
PRIVATE_TABLE = "private_research_members"
PRIVATE_FUNCTIONS = frozenset(
    {
        "configure_private_research",
        "private_research_member",
        "private_report_visual",
        "expire_private_report_visuals",
    }
)

DDL = """
ALTER TABLE gmi.research_trials
    ADD COLUMN private_enabled boolean NOT NULL DEFAULT false,
    ADD COLUMN private_use_versions jsonb CHECK (
        private_use_versions IS NULL OR (
            jsonb_typeof(private_use_versions)='array'
            AND jsonb_array_length(private_use_versions) BETWEEN 1 AND 6
            AND octet_length(private_use_versions::text)<=8192)),
    ADD COLUMN private_adopted_at timestamptz CHECK(isfinite(private_adopted_at));
CREATE TABLE gmi.private_research_members (
    trial_id uuid NOT NULL REFERENCES gmi.research_trials(trial_id) ON DELETE RESTRICT,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    enabled boolean NOT NULL DEFAULT false,
    granted_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(granted_at)),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(updated_at)),
    prior_limit bigint CHECK(prior_limit>=0),
    report_retention text NOT NULL DEFAULT 'until_manual_deletion'
        CHECK(report_retention='until_manual_deletion'),
    PRIMARY KEY(trial_id,owner_user_id)
);
ALTER TABLE gmi.research_trial_discovery_runs ADD COLUMN owner_user_id uuid;
-- Forced RLS hides existing runs from the DDL owner. Use the existing
-- function-owner policy for this backfill, then restore the DDL role.
SET LOCAL ROLE gmi_auth_function_owner;
UPDATE gmi.research_trial_discovery_runs d SET owner_user_id=t.owner_user_id
    FROM gmi.research_trials t WHERE d.trial_id=t.trial_id;
SET LOCAL ROLE gmi_schema_owner;
ALTER TABLE gmi.research_trial_discovery_runs
    ALTER COLUMN owner_user_id SET NOT NULL,
    ADD FOREIGN KEY(owner_user_id) REFERENCES gmi.users(user_id) ON DELETE RESTRICT;
ALTER TABLE gmi.research_trial_discovery
    DROP CONSTRAINT research_trial_discovery_maximum_bytes_check,
    ADD CONSTRAINT research_trial_discovery_maximum_bytes_check
        CHECK(maximum_bytes BETWEEN 1 AND 1572864);
"""  # noqa: E501

MEMBER = """
CREATE FUNCTION gmi.private_research_member(p_owner uuid,p_trial uuid)
RETURNS boolean LANGUAGE sql STABLE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $private_member$
    SELECT EXISTS (
        SELECT 1 FROM gmi.private_research_members m
        JOIN gmi.research_trials t USING(trial_id)
        JOIN gmi.users u ON u.user_id=m.owner_user_id
        WHERE m.trial_id=p_trial AND m.owner_user_id=p_owner AND m.enabled
            AND t.private_enabled AND NOT t.closed
            AND u.status='active' AND u.deleted_at IS NULL)
$private_member$;
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_private_research(
    p_action text,p_trial uuid,p_owner uuid
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $private_configure$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
    trial gmi.research_trials%ROWTYPE;
BEGIN
    IF p_action IS NULL OR p_action NOT IN ('grant','revoke','inspect')
       OR p_trial IS NULL OR p_owner IS NULL
    THEN RAISE EXCEPTION 'Private research configuration unavailable.'; END IF;
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Private research policy unavailable.'; END IF;
    SELECT * INTO trial FROM gmi.research_trials WHERE trial_id=p_trial FOR UPDATE;
    IF NOT FOUND OR trial.closed OR trial.starts_at IS NULL THEN
        RAISE EXCEPTION 'Private research predecessor unavailable.'; END IF;
    IF p_action='inspect' THEN
        RETURN jsonb_build_object('outcome','available',
            'authorized',gmi.private_research_member(p_owner,p_trial),
            'report_retention','until_manual_deletion','saved_limit',5);
    END IF;
    IF p_action='revoke' THEN
        UPDATE gmi.private_research_members SET enabled=false,updated_at=clock_timestamp()
            WHERE trial_id=p_trial AND owner_user_id=p_owner;
        IF NOT FOUND THEN RAISE EXCEPTION 'Private research member unavailable.'; END IF;
        UPDATE gmi.research_cost_owners SET eligible=false WHERE owner_user_id=p_owner;
        UPDATE gmi.joint_source_grants SET revoked=true
            WHERE owner_user_id=p_owner AND window_reference IN (
                SELECT manifest_id FROM gmi.research_trial_manifests WHERE trial_id=p_trial);
        RETURN jsonb_build_object('outcome','revoked');
    END IF;
    IF NOT EXISTS(SELECT 1 FROM gmi.users WHERE user_id=p_owner
            AND status='active' AND deleted_at IS NULL)
       OR control.active_count<>0 OR control.held_units<>0
       OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs
            WHERE trial_id=p_trial AND (NOT closed OR failed))
       OR EXISTS(SELECT 1 FROM gmi.joint_source_permits p
            JOIN gmi.joint_source_grants g USING(grant_id)
            WHERE g.window_reference IN (SELECT manifest_id
                FROM gmi.research_trial_manifests WHERE trial_id=p_trial) AND NOT p.completed)
    THEN RAISE EXCEPTION 'Private research preflight unavailable.'; END IF;
    INSERT INTO gmi.research_cost_owners(owner_user_id,eligible,limit_units,max_active)
        VALUES(p_owner,false,0,1) ON CONFLICT(owner_user_id) DO NOTHING;
    SELECT * INTO account FROM gmi.research_cost_owners
        WHERE owner_user_id=p_owner FOR UPDATE;
    IF account.active_count<>0 OR account.held_units<>0 THEN
        RAISE EXCEPTION 'Private research owner busy.'; END IF;
    INSERT INTO gmi.private_research_members(trial_id,owner_user_id,enabled,prior_limit)
        VALUES(p_trial,p_owner,true,account.limit_units)
        ON CONFLICT(trial_id,owner_user_id) DO UPDATE
            SET enabled=true,updated_at=clock_timestamp();
    IF NOT trial.private_enabled THEN
        UPDATE gmi.research_trials SET private_enabled=true,
            private_adopted_at=clock_timestamp(),
            private_use_versions=(SELECT jsonb_agg(jsonb_set(v,'{version}',
                to_jsonb('private-research-v2:' || (v->>'stream'))) ORDER BY ordinal)
                FROM jsonb_array_elements(trial.use_versions) WITH ORDINALITY a(v,ordinal))
            WHERE trial_id=p_trial;
    END IF;
    UPDATE gmi.research_cost_control SET enabled=true,limit_units=NULL WHERE singleton=1;
    UPDATE gmi.research_cost_owners SET eligible=true,limit_units=NULL,max_active=1
        WHERE owner_user_id=p_owner;
    -- Neither historical deadlines nor shared provider/cost consumption is reset.
    -- Existing report bytes and raw/cached objects are deliberately untouched.
    RETURN jsonb_build_object('outcome','authorized',
        'report_retention','until_manual_deletion','saved_limit',5);
END;
$private_configure$;
"""  # noqa: E501
