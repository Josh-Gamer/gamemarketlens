"""Add owner-isolated automatic report canonical storage.

Revision ID: g17ai0012
Revises: g16v0011
"""

import hashlib
from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "g17ai0012"
down_revision: str | Sequence[str] | None = "g16v0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PREDECESSOR_HASHES = {
    "g16b0001_create_gmi_schema.py": (
        "980e7dff6a79e0387393003ea2e29bc014fc13d8c00e808ac28a8a86d563c26a"
    ),
    "g16c0002_create_account_identity_invitation_session_foundation.py": (
        "c6bf5a620df0dce866a6d39321ec2fcf8cb070f3448a9e122ed3c78ae21ad804"
    ),
    "g16g0003_add_account_rls_and_preauth_resolvers.py": (
        "27fc90541ac6e1335348b0e83c215ba57fbc0e95d04984d9bceb92941096c1b8"
    ),
    "g16i0004_remove_dormant_invitation_surface.py": (
        "f3c970d66ef81886ba44c6f8a4e512ea531b3db110a4c46bf0d0eec1c755fff7"
    ),
    "g16j0005_add_oidc_attempt_and_security_audit_foundation.py": (
        "f68774fe70ae0c3035af90806a6c3570ff84eb67607475b01cbb7c7b1f2e4c8f"
    ),
    "g16l0006_add_verified_activation_and_first_session.py": (
        "d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564"
    ),
    "g16n0007_add_existing_binding_sign_in_and_repeat_session.py": (
        "92740dd7386e2662ac7f7e17b27a9766bb7d92d350b6d0e17a9da214bd9f00f8"
    ),
    "g16p0008_add_stable_session_eviction.py": (
        "b24f9719d32fd3a79fbc453cbc225256d8baa9b7f2964fc599997562990d896c"
    ),
    "g16r0009_add_current_session_touch_and_revocation.py": (
        "784694d9a59a721ea0d6d708b47d8ec2afc3942b39a17aa44a922dca73aa272d"
    ),
    "g16t0010_add_application_session_rotation.py": (
        "6379f6ee0872766089be3cfa3a871827a2b03deb9bdeec5ff2949063405591f1"
    ),
    "g16v0011_add_own_session_inventory_and_revocation.py": (
        "50827c3fc7781a9e199b011a88f53271d8aba9dc812ccec3bdab38a69187c24e"
    ),
}


def _assert_predecessor_hashes() -> None:
    versions = Path(__file__).resolve().parent
    actual = {
        name: hashlib.sha256((versions / name).read_bytes()).hexdigest()
        for name in _PREDECESSOR_HASHES
    }
    if actual != _PREDECESSOR_HASHES:
        raise RuntimeError("g17ai immutable predecessor verification failed")


_ROLE_GUARD = """
DO $g17ai_role_guard$
BEGIN
    IF current_user <> session_user
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT EXISTS (
           SELECT 1 FROM pg_catalog.pg_roles
            WHERE rolname = current_user AND NOT rolsuper AND NOT rolbypassrls
       )
       OR NOT EXISTS (
           SELECT 1 FROM pg_catalog.pg_namespace
            WHERE nspname = 'gmi'
              AND pg_catalog.pg_get_userbyid(nspowner) = 'gmi_schema_owner'
       )
       OR NOT EXISTS (
           SELECT 1 FROM pg_catalog.pg_roles
            WHERE rolname = 'gmi_schema_owner' AND NOT rolsuper AND NOT rolbypassrls
       )
       OR NOT pg_catalog.has_schema_privilege('gmi_schema_owner', 'gmi', 'CREATE')
       OR NOT pg_catalog.has_schema_privilege(
           'gmi_authenticated_runtime', 'gmi', 'USAGE'
       ) THEN
        RAISE EXCEPTION 'g17ai migration authority rejected';
    END IF;
END;
$g17ai_role_guard$;
"""

_UPGRADE_GUARD = """
DO $g17ai_upgrade_guard$
BEGIN
    IF (SELECT count(*) FROM public.gmi_alembic_version) <> 1
       OR (SELECT version_num FROM public.gmi_alembic_version) <> 'g16v0011'
       OR pg_catalog.to_regclass('gmi.automatic_reports') IS NOT NULL
       OR pg_catalog.to_regclass('gmi.automatic_report_artifacts') IS NOT NULL
       OR (SELECT count(*) FROM pg_catalog.pg_class AS c
           JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
           WHERE n.nspname = 'gmi' AND c.relkind = 'r'
             AND pg_catalog.pg_get_userbyid(c.relowner) = 'gmi_schema_owner') <> 6
       OR EXISTS (
           SELECT 1 FROM pg_catalog.pg_default_acl AS d
           CROSS JOIN LATERAL pg_catalog.aclexplode(d.defaclacl) AS a
           WHERE d.defaclrole = 'gmi_schema_owner'::regrole
             AND d.defaclobjtype = 'r'
             AND d.defaclnamespace IN (0, 'gmi'::regnamespace)
             AND a.grantee <> d.defaclrole
       ) THEN
        RAISE EXCEPTION 'g17ai upgrade precondition rejected';
    END IF;
END;
$g17ai_upgrade_guard$;
"""

_REPORT_DDL = """
CREATE TABLE gmi.automatic_reports (
    owner_user_id UUID NOT NULL,
    report_id TEXT COLLATE "C" NOT NULL,
    operation TEXT NOT NULL,
    report_family TEXT NOT NULL,
    saved_at TIMESTAMP WITH TIME ZONE NOT NULL,
    generated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    public_schema_version TEXT NOT NULL,
    report_contract_version TEXT NOT NULL,
    outer_schema_version TEXT,
    research_object_id TEXT NOT NULL,
    research_object_title TEXT,
    research_object_metadata JSONB,
    metadata_version SMALLINT NOT NULL,
    lineage_version SMALLINT NOT NULL,
    root_report_id TEXT COLLATE "C" NOT NULL,
    parent_report_id TEXT COLLATE "C",
    generation_number INTEGER NOT NULL,
    refinement_kind TEXT NOT NULL,
    refinement_note TEXT,
    scope_sha256 TEXT NOT NULL,
    parent_snapshot JSONB,
    regeneration_descriptor JSONB,
    source_summary JSONB,
    section_status_summary JSONB,
    provider_summary JSONB,
    safe_operation_metadata JSONB,
    retention_metadata JSONB,
    lifecycle_state TEXT NOT NULL,
    retired_at TIMESTAMP WITH TIME ZONE,
    retirement_reason TEXT,
    CONSTRAINT pk_automatic_reports PRIMARY KEY (owner_user_id, report_id),
    CONSTRAINT fk_automatic_reports_owner_user_id_users FOREIGN KEY(owner_user_id)
        REFERENCES gmi.users (user_id),
    CONSTRAINT fk_automatic_reports_owner_root_report FOREIGN KEY(owner_user_id,
        root_report_id) REFERENCES gmi.automatic_reports (owner_user_id, report_id),
    CONSTRAINT fk_automatic_reports_owner_parent_report FOREIGN KEY(owner_user_id,
        parent_report_id) REFERENCES gmi.automatic_reports (owner_user_id, report_id),
    CONSTRAINT ck_automatic_reports_report_id CHECK (char_length(report_id) = 19 AND
        report_id ~ '^report-[0-9a-f]{12}$'),
    CONSTRAINT ck_automatic_reports_operation_family CHECK ((operation =
        'research_report_igdb_game_profile_run' AND report_family =
        'igdb_game_profile') OR (operation =
        'research_report_wikidata_game_profile_run' AND report_family =
        'wikidata_game_profile') OR (operation =
        'research_report_igdb_wikidata_game_profile_run' AND report_family =
        'igdb_wikidata_game_profile') OR (operation =
        'research_report_igdb_steam_store_profile_run' AND report_family =
        'igdb_steam_store_profile') OR (operation =
        'research_report_igdb_steam_store_browser_page_run' AND report_family =
        'igdb_steam_store_browser_profile') OR (operation =
        'research_report_igdb_steam_store_player_feedback_run' AND report_family =
        'igdb_steam_player_feedback') OR (operation =
        'research_report_igdb_steam_store_player_feedback_browser_page_run' AND
        report_family = 'igdb_steam_player_feedback_browser')),
    CONSTRAINT ck_automatic_reports_public_contract CHECK (public_schema_version =
        'automatic_research_report_v1' AND report_contract_version =
        'general_game_report_v1' AND ((operation =
        'research_report_igdb_wikidata_game_profile_run' AND outer_schema_version IS
        NOT NULL AND outer_schema_version =
        'selected_igdb_wikidata_research_report_v1') OR (operation <>
        'research_report_igdb_wikidata_game_profile_run' AND outer_schema_version IS
        NULL))),
    CONSTRAINT ck_automatic_reports_metadata_lineage_versions CHECK ((metadata_version
        = 1 AND lineage_version = 1) OR (metadata_version = 2 AND lineage_version =
        2)),
    CONSTRAINT ck_automatic_reports_research_object_id CHECK
        (char_length(research_object_id) = 17 AND research_object_id ~
        '^game-[0-9a-f]{12}$'),
    CONSTRAINT ck_automatic_reports_research_object_title CHECK (research_object_title
        IS NULL OR char_length(research_object_title) BETWEEN 1 AND 200),
    CONSTRAINT ck_automatic_reports_root_report_id CHECK (char_length(root_report_id) =
        19 AND root_report_id ~ '^report-[0-9a-f]{12}$'),
    CONSTRAINT ck_automatic_reports_parent_report_id CHECK (parent_report_id IS NULL OR
        (char_length(parent_report_id) = 19 AND parent_report_id ~
        '^report-[0-9a-f]{12}$')),
    CONSTRAINT ck_automatic_reports_generation_number CHECK (generation_number BETWEEN
        0 AND 1000000),
    CONSTRAINT ck_automatic_reports_refinement_kind CHECK (refinement_kind IN
        ('initial', 'rerun_same_scope')),
    CONSTRAINT ck_automatic_reports_refinement_note CHECK (refinement_note IS NULL OR
        char_length(refinement_note) BETWEEN 1 AND 500),
    CONSTRAINT ck_automatic_reports_scope_sha256 CHECK (char_length(scope_sha256) = 64
        AND scope_sha256 ~ '^[0-9a-f]{64}$'),
    CONSTRAINT ck_automatic_reports_timestamps CHECK (isfinite(saved_at) AND
        isfinite(generated_at) AND (retired_at IS NULL OR (isfinite(retired_at) AND
        retired_at >= saved_at))),
    CONSTRAINT ck_automatic_reports_lineage_shape CHECK ((refinement_kind = 'initial'
        AND root_report_id = report_id AND parent_report_id IS NULL AND
        generation_number = 0 AND parent_snapshot IS NULL) OR (refinement_kind =
        'rerun_same_scope' AND parent_report_id IS NOT NULL AND parent_report_id <>
        report_id AND root_report_id <> report_id AND generation_number >= 1 AND
        (lifecycle_state <> 'active' OR parent_snapshot IS NOT NULL))),
    CONSTRAINT ck_automatic_reports_lifecycle_shape CHECK ((lifecycle_state = 'active'
        AND retired_at IS NULL AND retirement_reason IS NULL) OR (lifecycle_state IN
        ('user_deleted', 'retention_evicted') AND retired_at IS NOT NULL AND
        retirement_reason IS NOT NULL AND retirement_reason = lifecycle_state)),
    CONSTRAINT ck_automatic_reports_active_projection CHECK (lifecycle_state <>
        'active' OR (research_object_title IS NOT NULL AND research_object_metadata IS
        NOT NULL AND source_summary IS NOT NULL AND section_status_summary IS NOT NULL
        AND provider_summary IS NOT NULL AND safe_operation_metadata IS NOT NULL AND
        retention_metadata IS NOT NULL AND ((metadata_version = 1 AND
        regeneration_descriptor IS NULL) OR (metadata_version = 2 AND
        regeneration_descriptor IS NOT NULL)))),
    CONSTRAINT ck_automatic_reports_retired_projection CHECK (lifecycle_state =
        'active' OR (research_object_title IS NULL AND refinement_note IS NULL AND
        research_object_metadata IS NULL AND parent_snapshot IS NULL AND
        regeneration_descriptor IS NULL AND source_summary IS NULL AND
        section_status_summary IS NULL AND provider_summary IS NULL AND
        safe_operation_metadata IS NULL AND retention_metadata IS NULL)),
    CONSTRAINT ck_automatic_reports_projection_bytes CHECK
        (COALESCE(octet_length(research_object_metadata::text), 0) +
        COALESCE(octet_length(parent_snapshot::text), 0) +
        COALESCE(octet_length(regeneration_descriptor::text), 0) +
        COALESCE(octet_length(source_summary::text), 0) +
        COALESCE(octet_length(section_status_summary::text), 0) +
        COALESCE(octet_length(provider_summary::text), 0) +
        COALESCE(octet_length(safe_operation_metadata::text), 0) +
        COALESCE(octet_length(retention_metadata::text), 0) <= 262144),
    CONSTRAINT ck_automatic_reports_research_object_metadata_shape CHECK
        (research_object_metadata IS NULL OR ((jsonb_typeof(research_object_metadata) =
        'object') AND octet_length(research_object_metadata::text) <= 262144) IS TRUE),
    CONSTRAINT ck_automatic_reports_parent_snapshot_shape CHECK (parent_snapshot IS
        NULL OR ((jsonb_typeof(parent_snapshot) = 'object') AND
        octet_length(parent_snapshot::text) <= 262144) IS TRUE),
    CONSTRAINT ck_automatic_reports_regeneration_descriptor_shape CHECK
        (regeneration_descriptor IS NULL OR ((jsonb_typeof(regeneration_descriptor) =
        'object') AND octet_length(regeneration_descriptor::text) <= 262144) IS TRUE),
    CONSTRAINT ck_automatic_reports_source_summary_shape CHECK (source_summary IS NULL
        OR ((CASE WHEN jsonb_typeof(source_summary) = 'array' THEN
        jsonb_array_length(source_summary) BETWEEN 1 AND 12 ELSE false END) AND
        octet_length(source_summary::text) <= 262144) IS TRUE),
    CONSTRAINT ck_automatic_reports_section_status_summary_shape CHECK
        (section_status_summary IS NULL OR ((jsonb_typeof(section_status_summary) =
        'object') AND octet_length(section_status_summary::text) <= 262144) IS TRUE),
    CONSTRAINT ck_automatic_reports_provider_summary_shape CHECK (provider_summary IS
        NULL OR ((jsonb_typeof(provider_summary) = 'object') AND
        octet_length(provider_summary::text) <= 262144) IS TRUE),
    CONSTRAINT ck_automatic_reports_safe_operation_metadata_shape CHECK
        (safe_operation_metadata IS NULL OR ((jsonb_typeof(safe_operation_metadata) =
        'object') AND octet_length(safe_operation_metadata::text) <= 262144) IS TRUE),
    CONSTRAINT ck_automatic_reports_retention_metadata_shape CHECK (retention_metadata
        IS NULL OR ((jsonb_typeof(retention_metadata) = 'object') AND
        octet_length(retention_metadata::text) <= 262144) IS TRUE)
);
"""

_ARTIFACT_DDL = """
CREATE TABLE gmi.automatic_report_artifacts (
    owner_user_id UUID NOT NULL,
    report_id TEXT COLLATE "C" NOT NULL,
    artifact_kind TEXT NOT NULL,
    media_type TEXT NOT NULL,
    content BYTEA NOT NULL,
    byte_count INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_automatic_report_artifacts PRIMARY KEY (owner_user_id, report_id,
        artifact_kind),
    CONSTRAINT fk_automatic_report_artifacts_owner_report FOREIGN KEY(owner_user_id,
        report_id) REFERENCES gmi.automatic_reports (owner_user_id, report_id),
    CONSTRAINT ck_automatic_report_artifacts_report_id CHECK (char_length(report_id) =
        19 AND report_id ~ '^report-[0-9a-f]{12}$'),
    CONSTRAINT ck_automatic_report_artifacts_kind CHECK (artifact_kind IN ('markdown',
        'json')),
    CONSTRAINT ck_automatic_report_artifacts_media_type CHECK ((artifact_kind =
        'markdown' AND media_type = 'text/markdown; charset=utf-8') OR (artifact_kind =
        'json' AND media_type = 'application/json')),
    CONSTRAINT ck_automatic_report_artifacts_content_bounds CHECK
        (octet_length(content) BETWEEN 1 AND 1048576),
    CONSTRAINT ck_automatic_report_artifacts_byte_count CHECK (byte_count BETWEEN 1 AND
        1048576 AND byte_count = octet_length(content)),
    CONSTRAINT ck_automatic_report_artifacts_sha256 CHECK (char_length(sha256) = 64 AND
        sha256 ~ '^[0-9a-f]{64}$'),
    CONSTRAINT ck_automatic_report_artifacts_created_at CHECK (isfinite(created_at))
);
"""

_INDEX_DDL = """
    CREATE INDEX ix_automatic_reports_owner_active_order ON gmi.automatic_reports
        (owner_user_id, saved_at DESC, report_id ASC) WHERE lifecycle_state = 'active';
    CREATE INDEX ix_automatic_reports_owner_parent ON gmi.automatic_reports
        (owner_user_id, parent_report_id) WHERE parent_report_id IS NOT NULL;
    CREATE INDEX ix_automatic_reports_owner_root ON gmi.automatic_reports
        (owner_user_id, root_report_id);
"""

_SECURITY_DDL = """
ALTER TABLE gmi.automatic_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.automatic_reports FORCE ROW LEVEL SECURITY;
    GRANT SELECT, INSERT, DELETE ON TABLE gmi.automatic_reports TO
        gmi_authenticated_runtime;
CREATE POLICY automatic_reports_authenticated_select
ON gmi.automatic_reports AS PERMISSIVE FOR SELECT
TO gmi_authenticated_runtime
USING (owner_user_id =
    NULLIF(pg_catalog.current_setting('app.current_user_id', true), '')::uuid);
CREATE POLICY automatic_reports_authenticated_insert
ON gmi.automatic_reports AS PERMISSIVE FOR INSERT
TO gmi_authenticated_runtime
WITH CHECK (owner_user_id =
    NULLIF(pg_catalog.current_setting('app.current_user_id', true), '')::uuid);
CREATE POLICY automatic_reports_authenticated_delete
ON gmi.automatic_reports AS PERMISSIVE FOR DELETE
TO gmi_authenticated_runtime
USING (owner_user_id =
    NULLIF(pg_catalog.current_setting('app.current_user_id', true), '')::uuid);
ALTER TABLE gmi.automatic_report_artifacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.automatic_report_artifacts FORCE ROW LEVEL SECURITY;
    GRANT SELECT, INSERT, DELETE ON TABLE gmi.automatic_report_artifacts TO
        gmi_authenticated_runtime;
CREATE POLICY automatic_report_artifacts_authenticated_select
ON gmi.automatic_report_artifacts AS PERMISSIVE FOR SELECT
TO gmi_authenticated_runtime
USING (owner_user_id =
    NULLIF(pg_catalog.current_setting('app.current_user_id', true), '')::uuid);
CREATE POLICY automatic_report_artifacts_authenticated_insert
ON gmi.automatic_report_artifacts AS PERMISSIVE FOR INSERT
TO gmi_authenticated_runtime
WITH CHECK (owner_user_id =
    NULLIF(pg_catalog.current_setting('app.current_user_id', true), '')::uuid);
CREATE POLICY automatic_report_artifacts_authenticated_delete
ON gmi.automatic_report_artifacts AS PERMISSIVE FOR DELETE
TO gmi_authenticated_runtime
USING (owner_user_id =
    NULLIF(pg_catalog.current_setting('app.current_user_id', true), '')::uuid);
"""

_DOWNGRADE_GUARD = """
DO $g17ai_downgrade_ownership$
BEGIN
    IF (SELECT count(*) FROM public.gmi_alembic_version) <> 1
       OR (SELECT version_num FROM public.gmi_alembic_version) <> 'g17ai0012'
       OR (SELECT count(*) FROM pg_catalog.pg_class AS c
           JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
           WHERE n.nspname = 'gmi'
             AND c.relname IN ('automatic_reports', 'automatic_report_artifacts')
             AND c.relkind = 'r' AND c.relrowsecurity AND c.relforcerowsecurity
             AND pg_catalog.pg_get_userbyid(c.relowner) = 'gmi_schema_owner') <> 2
    THEN
        RAISE EXCEPTION 'g17ai downgrade authority rejected';
    END IF;
END;
$g17ai_downgrade_ownership$;
LOCK TABLE gmi.automatic_reports IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.automatic_report_artifacts IN ACCESS EXCLUSIVE MODE;
ALTER TABLE gmi.automatic_reports NO FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.automatic_report_artifacts NO FORCE ROW LEVEL SECURITY;
DO $g17ai_empty_guard$
DECLARE
    populated boolean;
BEGIN
    SELECT EXISTS (SELECT 1 FROM gmi.automatic_reports)
        OR EXISTS (SELECT 1 FROM gmi.automatic_report_artifacts) INTO populated;
    ALTER TABLE gmi.automatic_reports FORCE ROW LEVEL SECURITY;
    ALTER TABLE gmi.automatic_report_artifacts FORCE ROW LEVEL SECURITY;
    IF populated THEN
        RAISE EXCEPTION 'g17ai nonempty downgrade rejected';
    END IF;
END;
$g17ai_empty_guard$;
"""


def upgrade() -> None:
    """Add two persistent tables under the existing controlled migration owner."""
    _assert_predecessor_hashes()
    op.execute(_ROLE_GUARD)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(_UPGRADE_GUARD)
    op.execute(_REPORT_DDL)
    op.execute(_ARTIFACT_DDL)
    op.execute(_INDEX_DDL)
    op.execute(_SECURITY_DDL)
    op.execute("SET LOCAL ROLE NONE")


def downgrade() -> None:
    """Refuse all populated storage, including rows hidden by owner context."""
    _assert_predecessor_hashes()
    op.execute(_ROLE_GUARD)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(_DOWNGRADE_GUARD)
    op.execute("DROP TABLE gmi.automatic_report_artifacts RESTRICT")
    op.execute("DROP TABLE gmi.automatic_reports RESTRICT")
    op.execute("SET LOCAL ROLE NONE")
