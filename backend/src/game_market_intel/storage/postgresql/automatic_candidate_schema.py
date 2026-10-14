"""Immutable candidate phase metadata and separately expiring source bytes."""

# Reviewed PostgreSQL literals.
# ruff: noqa: E501

TABLES = ("automatic_collection_candidates", "automatic_collection_discovery")
DDL = """
CREATE TABLE gmi.automatic_collection_candidates (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    parent_sha256 text NOT NULL CHECK(parent_sha256 ~ '^[0-9a-f]{64}$'),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 32768),
    sha256 text NOT NULL CHECK(sha256=encode(sha256(content),'hex')),
    binding jsonb NOT NULL CHECK(binding=convert_from(content,'UTF8')::jsonb
        AND binding->>'phase' IS NOT DISTINCT FROM 'candidates'),
    prior_receipts jsonb NOT NULL CHECK(jsonb_typeof(prior_receipts)='array'
        AND octet_length(prior_receipts::text)<=32768),
    receipts jsonb NOT NULL CHECK(jsonb_typeof(receipts)='array'
        AND octet_length(receipts::text)<=32768),
    discovery_sha256 text CHECK(discovery_sha256 ~ '^[0-9a-f]{64}$'),
    discovery_bytes_sha256 text CHECK(discovery_bytes_sha256 ~ '^[0-9a-f]{64}$'),
    request_hashes text[] NOT NULL,
    CHECK((discovery_sha256 IS NULL)=(discovery_bytes_sha256 IS NULL)),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    PRIMARY KEY(owner_user_id,run_id),
    FOREIGN KEY(owner_user_id,run_id)
        REFERENCES gmi.automatic_collection_targets(owner_user_id,run_id),
    CHECK(binding->>'parent_sha256' IS NOT DISTINCT FROM parent_sha256),
    CHECK(binding->>'discovery_sha256' IS NOT DISTINCT FROM discovery_sha256)
);
CREATE TABLE gmi.automatic_collection_discovery (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 98304),
    sha256 text NOT NULL CHECK(sha256=encode(sha256(content),'hex')),
    retention_until timestamptz NOT NULL CHECK(isfinite(retention_until)),
    PRIMARY KEY(owner_user_id,run_id),
    FOREIGN KEY(owner_user_id,run_id)
        REFERENCES gmi.automatic_collection_candidates(owner_user_id,run_id)
);
ALTER TABLE gmi.competition_collection_events
    DROP CONSTRAINT competition_collection_events_action_check;
ALTER TABLE gmi.competition_collection_events ADD CONSTRAINT competition_collection_events_action_check
    CHECK(action IN ('register','source_dispatch','source_return','source_settle',
        'source_release','release_unused','complete','fail','expire','recover','append_candidates'));
"""

READ_SIGNATURE = "read_automatic_collection_phase(uuid,uuid,text)"
READ = """
CREATE FUNCTION gmi.read_automatic_collection_phase(p_owner uuid,p_run uuid,p_target text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_phase_read$
DECLARE target gmi.automatic_collection_targets%ROWTYPE; current_binding jsonb;
BEGIN
    IF p_owner IS NULL OR p_run IS NULL OR p_target IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Automatic phase identity unavailable.'; END IF;
    SELECT * INTO target FROM gmi.automatic_collection_targets
        WHERE owner_user_id=p_owner AND run_id=p_run AND sha256=p_target;
    IF target.run_id IS NULL THEN RAISE EXCEPTION 'Automatic target unavailable.'; END IF;
    SELECT binding INTO current_binding FROM gmi.automatic_collection_candidates
        WHERE owner_user_id=p_owner AND run_id=p_run;
    current_binding:=COALESCE(current_binding,target.binding);
    RETURN jsonb_build_object('binding',current_binding,'receipt',
        gmi.competition_collection_command(p_owner,current_binding->>'original_report_id',
            p_run,'inspect',NULL,COALESCE((SELECT sha256 FROM gmi.automatic_collection_candidates
                WHERE owner_user_id=p_owner AND run_id=p_run),target.sha256),
            current_binding->'plan',NULL));
END;
$automatic_phase_read$;
"""


def security_statements() -> tuple[str, ...]:
    statements: list[str] = []
    for name in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{name} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{name} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{name} FROM PUBLIC",
                f"GRANT SELECT,INSERT ON gmi.{name} TO gmi_auth_function_owner",
                f"CREATE POLICY automatic_phase_internal ON gmi.{name} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        )
    statements.append(
        "GRANT DELETE ON gmi.automatic_collection_discovery TO gmi_auth_function_owner"
    )
    return tuple(statements)
