"""Fixed owner-export field lists, shared by SELECT and serialization."""

from typing import Final

FORMAT: Final = "gmi_owner_data_export_v1"
REVISION: Final = "g18m0014"
MAX_RECORDS: Final = 10_000
MAX_BYTES: Final = 33_554_432

USER = ("user_id", "role", "status", "created_at", "updated_at", "deleted_at")
IDENTITY = (
    "external_identity_id",
    "user_id",
    "issuer",
    "subject",
    "normalized_email",
    "email_verified",
    "created_at",
    "last_seen_at",
)
SESSION = (
    "session_id",
    "user_id",
    "created_at",
    "last_seen_at",
    "idle_expires_at",
    "absolute_expires_at",
    "revoked_at",
    "revocation_reason",
    "rotation_counter",
    "safe_client_metadata",
)
CLIENT = ("client_kind", "browser_family", "operating_system_family")
REPORT = (
    "owner_user_id",
    "report_id",
    "operation",
    "report_family",
    "saved_at",
    "generated_at",
    "public_schema_version",
    "report_contract_version",
    "outer_schema_version",
    "research_object_id",
    "research_object_title",
    "research_object_metadata",
    "metadata_version",
    "lineage_version",
    "root_report_id",
    "parent_report_id",
    "generation_number",
    "refinement_kind",
    "refinement_note",
    "scope_sha256",
    "parent_snapshot",
    "regeneration_descriptor",
    "source_summary",
    "section_status_summary",
    "provider_summary",
    "safe_operation_metadata",
    "retention_metadata",
    "lifecycle_state",
    "retired_at",
    "retirement_reason",
)
ARTIFACT = (
    "owner_user_id",
    "report_id",
    "artifact_kind",
    "media_type",
    "content",
    "byte_count",
    "sha256",
    "created_at",
)
COST_OWNER = (
    "owner_user_id",
    "eligible",
    "limit_units",
    "spent_units",
    "held_units",
    "active_count",
    "max_active",
)
POLICY = (
    "version",
    "model",
    "currency",
    "unit",
    "synthetic",
    "bound_method",
    "settlement",
    "input_ceiling",
    "extraction_output",
    "synthesis_output",
    "request_bytes",
    "input_rate",
    "cached_input_rate",
    "output_rate",
    "service_tier",
    "source_policy",
)
COST_OPERATION = (
    "operation_id",
    "owner_user_id",
    "policy",
    "closed",
    "slot_released",
    "extraction_state",
    "synthesis_state",
    "extraction_reserved",
    "synthesis_reserved",
    "extraction_spent",
    "synthesis_spent",
)
ATTEMPT = (
    "authorization_attempt_id",
    "provider_issuer",
    "intent",
    "return_destination",
    "created_at",
    "expires_at",
    "consumed_at",
    "completed_at",
    "failed_at",
    "failure_category",
    "activation_user_id",
    "activation_external_identity_id",
    "activation_session_id",
    "sign_in_user_id",
    "sign_in_external_identity_id",
    "sign_in_session_id",
)
AUDIT = (
    "security_audit_event_id",
    "occurred_at",
    "event_name",
    "outcome",
    "reason_code",
    "authorization_attempt_id",
    "provider_alias",
    "intent",
    "subject_user_id",
    "external_identity_id",
    "application_session_id",
)
TABLE_FIELDS = {
    "users": USER,
    "external_identities": IDENTITY,
    "application_sessions": SESSION,
    "automatic_reports": REPORT,
    "automatic_report_artifacts": ARTIFACT,
    "research_cost_owners": COST_OWNER,
    "research_cost_operations": COST_OPERATION,
    "oidc_authorization_attempts": ATTEMPT,
    "security_audit_events": AUDIT,
}
DISABLEMENT = (
    "operation_id",
    "owner_user_id",
    "actor_sha256",
    "action",
    "reason",
    "outcome",
    "occurred_at",
    "disabled_at",
    "status_changed",
    "revoked_count",
    "eligibility_changed",
)
PRE_PASSWORD_TABLE_FIELDS = TABLE_FIELDS | {
    "account_disablement_operations": DISABLEMENT,
}
PASSWORD_TABLE_FIELDS = {
    "owner_password_security": (
        "owner_user_id",
        "reset_text",
        "cutoff_second",
        "decision_at",
    ),
    "password_change_receipts": (
        "namespace",
        "delivery_id",
        "owner_user_id",
        "reset_text",
        "sent_at",
        "received_at",
        "decision_at",
        "outcome",
    ),
    "password_session_evidence": (
        "session_id",
        "owner_user_id",
        "authorization_attempt_id",
        "auth_time",
        "issued_at",
        "policy_version",
        "deadline",
    ),
    "password_cost_bindings": (
        "operation_id",
        "owner_user_id",
        "session_id",
        "policy_version",
        "deadline",
    ),
}
ALL_TABLE_FIELDS = PRE_PASSWORD_TABLE_FIELDS | PASSWORD_TABLE_FIELDS
JOINT_TABLE_FIELDS = {
    "joint_identity_manifests": (
        "manifest_id",
        "owner_user_id",
        "scope_sha256",
        "scope",
        "verified_at",
        "expires_at",
        "revoked",
    ),
    "joint_source_grants": (
        "grant_id",
        "owner_user_id",
        "provider",
        "account_reference",
        "window_reference",
        "starts_at",
        "ends_at",
        "scope_sha256",
        "permission_snapshot",
        "request_limit",
        "byte_limit",
        "requests_occupied",
        "bytes_occupied",
        "revoked",
    ),
    "joint_runs": (
        "run_id",
        "owner_user_id",
        "manifest_id",
        "scope_sha256",
        "session_id",
        "admitted_at",
        "deadline",
        "closed",
    ),
    "joint_source_permits": (
        "permit_id",
        "run_id",
        "owner_user_id",
        "scope_sha256",
        "grant_id",
        "stream",
        "request_key",
        "occupied_at",
        "maximum_bytes",
        "response_observed",
        "completed",
        "received_bytes",
    ),
}
USABILITY_TABLE_FIELDS = {
    "session_revocation_intents": (
        "intent_id",
        "owner_user_id",
        "session_id",
        "purpose",
        "target_session_id",
        "created_at",
        "expires_at",
        "authorization_attempt_id",
        "state",
    ),
}
REVALIDATION_TABLE_FIELDS = {
    "password_revalidation_requests": (
        "request_id",
        "external_identity_id",
        "owner_user_id",
        "policy_request_id",
        "started_at",
        "deadline",
        "valid_until",
        "token_permitted",
        "user_permitted",
        "received_at",
        "decision_at",
        "confirmed_at",
        "reset_value",
        "outcome",
    ),
}
KNOWN_TABLE_FIELDS = (
    ALL_TABLE_FIELDS
    | JOINT_TABLE_FIELDS
    | USABILITY_TABLE_FIELDS
    | REVALIDATION_TABLE_FIELDS
)
TABLE_PROFILES = {
    "g18m0014": TABLE_FIELDS,
    "r4ad0015": PRE_PASSWORD_TABLE_FIELDS,
    "r4it0016": PRE_PASSWORD_TABLE_FIELDS,
    "r5ps0017": ALL_TABLE_FIELDS,
    "r1lm0018": ALL_TABLE_FIELDS,
    "r4oc0019": ALL_TABLE_FIELDS,
    "r4jg0020": ALL_TABLE_FIELDS | JOINT_TABLE_FIELDS,
    "r5su0021": ALL_TABLE_FIELDS | JOINT_TABLE_FIELDS | USABILITY_TABLE_FIELDS,
    "r5ir0022": KNOWN_TABLE_FIELDS,
    "r5pc0023": KNOWN_TABLE_FIELDS,
    "r5pt0024": KNOWN_TABLE_FIELDS,
    "r5ae0025": KNOWN_TABLE_FIELDS,
    "r5ri0026": KNOWN_TABLE_FIELDS,
}
ABSENCE_TABLE_FIELDS = {
    "password_first_bindings": (
        "owner_user_id",
        "external_identity_id",
        "authorization_attempt_id",
        "bound_at",
    ),
    "password_revalidation_requests": (
        *REVALIDATION_TABLE_FIELDS["password_revalidation_requests"],
        "observation_kind",
    ),
}
# Existing profiles keep their exact prior columns; only the successor adds types.
KNOWN_TABLE_FIELDS = KNOWN_TABLE_FIELDS | ABSENCE_TABLE_FIELDS
TABLE_PROFILES["r5na0027"] = KNOWN_TABLE_FIELDS
# Security identity changes without changing the export's physical field projection.
TABLE_PROFILES["r6sc0028"] = KNOWN_TABLE_FIELDS
EXCLUSIONS = {
    "external_auth0": "External accounts, passwords, supplier logs/configuration.",
    "supplier_copies": "Render/Neon control planes and supplier-retained copies.",
    "global_controls": "Global administration, registration and cost controls.",
    "unattributable_events": (
        "Pre-authentication/failed events without provable ownership; "
        "other-owner counts are not collected."
    ),
    "retired_bodies": "Report bodies no longer retained are not reconstructed.",
    "downloaded_copies": "Previously downloaded or synchronized copies.",
    "legacy_local": "Local legacy Projects/Manual/Custom data.",
    "other_owners": "Other users' data is excluded.",
    "credentials": (
        "Tokens, digests, cookies, handles, PKCE, keys, raw authentication "
        "responses and logs."
    ),
}
