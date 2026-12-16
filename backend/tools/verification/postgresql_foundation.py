"""Verify the G16B-to-G17AJ foundation on task-owned PostgreSQL 18.6."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import secrets
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from dataclasses import dataclass, fields, replace
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from typing import Any, Final, Literal, cast
from unittest.mock import patch
from uuid import UUID, uuid4

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from pydantic import SecretStr, TypeAdapter, ValidationError
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    SmallInteger,
    String,
    Table,
    delete,
    func,
    insert,
    inspect,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import BYTEA, JSONB
from sqlalchemy.dialects.postgresql import UUID as POSTGRESQL_UUID
from sqlalchemy.engine import URL, Connection, CursorResult, Engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from game_market_intel.config import AppSettings
from game_market_intel.research_reports.published_results import (
    OPERATION_REPORT_FAMILY,
    AutomaticReportHistorySaveRequest,
    AutomaticReportRunMetadata,
    AutomaticReportSafeOperationMetadata,
    EligibleAutomaticReportOperation,
    PersistedAutomaticReportCandidate,
    PublishedAutomaticReportJson,
    canonical_public_json_bytes,
    normalize_legacy_published_automatic_report,
    normalize_published_automatic_report,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
    validate_prepared_publication,
)
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    G11cSelectionBinding,
    G11cSourceCoverage,
    SelectedIgdbWikidataResearchReportJsonExport,
    render_selected_igdb_wikidata_outer_markdown,
)
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.services.research_reports import run_research_report_example
from game_market_intel.storage.account_records import (
    ApplicationSessionRecord,
    AuthenticatedApplicationSessionSummary,
    ExternalIdentityRecord,
    UserRecord,
)
from game_market_intel.storage.auth import (
    AllApplicationSessionsRevocationRequest,
    ApplicationSessionRotationRequest,
    CurrentApplicationSessionRevocationRequest,
    CurrentApplicationSessionTouchRequest,
    ExistingBindingSignInSessionRequest,
    OtherApplicationSessionRevocationRequest,
    VerifiedSelfRegistrationActivationRequest,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
    PersistenceNotFoundError,
    PersistenceOperationError,
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql import (
    CAPABILITY_ROLE_MEMBERSHIPS,
    CAPABILITY_ROLE_SPECIFICATIONS,
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
    FUNCTION_OWNER_SCHEMA_PRIVILEGES,
    POSTGRESQL_METADATA,
    SCHEMA_OWNER_DATABASE_PRIVILEGE,
    ApplicationSessionRow,
    AuthenticatedPostgresqlSessionFactory,
    AuthPostgresqlSessionFactory,
    AutomaticReportArtifactRow,
    AutomaticReportRow,
    ExternalIdentityRow,
    OidcAuthorizationAttemptRow,
    OperatorPostgresqlSessionFactory,
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceGateway,
    PostgresqlAuthPersistenceUnitOfWork,
    PostgresqlAutomaticReportRepository,
    PostgresqlConfigurationError,
    PostgresqlPersistenceUnitOfWork,
    PostgresqlPreAuthPersistenceUnitOfWork,
    PostgresqlPreAuthResolver,
    PostgresqlSecuritySessionFactories,
    PreAuthPostgresqlSessionFactory,
    SecurityAuditEventRow,
    UserRow,
    create_postgresql_engine,
    create_postgresql_security_session_factories,
    create_postgresql_session_factory,
    parse_postgresql_url,
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.report_history_models import (
    REPORT_JSON_PROJECTIONS,
)
from game_market_intel.storage.postgresql.security_roles import (
    CapabilityRoleName,
    EnvironmentLoginClass,
)
from game_market_intel.storage.pre_auth import (
    PreAuthApplicationSessionProjection,
    PreAuthExternalIdentityProjection,
    PreAuthPersistenceUnitOfWork,
    PreAuthResolver,
)
from game_market_intel.storage.report_history_models import (
    AutomaticReportHistoryLineageV1,
    AutomaticReportHistoryLineageV2,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCommitUncertainError,
    AutomaticReportIntegrityError,
    AutomaticReportOwnerUnavailableError,
    AutomaticReportPostCommitCloseError,
    AutomaticReportRegenerationUnavailableError,
    PreparedAutomaticReportPublication,
)
from tools.database_diagnostics import Failure, Stage, capture, collect_diagnostics

EXPECTED_ALEMBIC_ROOT: Final = "g16b0001"
# This historical verifier remains explicitly scoped to the original seven.
LEGACY_REPORT_OPERATIONS: Final[tuple[EligibleAutomaticReportOperation, ...]] = (
    "research_report_igdb_game_profile_run",
    "research_report_wikidata_game_profile_run",
    "research_report_igdb_wikidata_game_profile_run",
    "research_report_igdb_steam_store_profile_run",
    "research_report_igdb_steam_store_browser_page_run",
    "research_report_igdb_steam_store_player_feedback_run",
    "research_report_igdb_steam_store_player_feedback_browser_page_run",
)
EXPECTED_ALEMBIC_HEAD: Final = "g17aj0013"
# Historical acceptance range, independent of the current migration head.
EXPECTED_REVISION_COUNT: Final = 13
EXPECTED_DOMAIN_TABLE_NAMES: Final = (
    "application_sessions",
    "authentication_control_state",
    "automatic_report_artifacts",
    "automatic_reports",
    "external_identities",
    "oidc_authorization_attempts",
    "security_audit_events",
    "users",
)
HISTORICAL_DOMAIN_TABLE_NAMES: Final = (
    "application_sessions",
    "external_identities",
    "invitations",
    "users",
)
EXPECTED_DOMAIN_TABLE_COUNT: Final = len(EXPECTED_DOMAIN_TABLE_NAMES)
MINIMUM_SERVER_VERSION_NUM: Final = 180006
MAXIMUM_SERVER_VERSION_NUM: Final = 190000
TASK_DATABASE_NAME_PATTERN: Final = re.compile(
    r"^gmi_g16w_(?P<suffix>[0-9a-f]{12,32})$"
)
TASK_ADMIN_NAME_PATTERN: Final = re.compile(
    r"^gmi_g16w_admin_(?P<suffix>[0-9a-f]{12,32})$"
)
_TASK_ROLE_NAME_PATTERN: Final = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
BACKEND_ROOT: Final = Path(__file__).resolve().parents[2]
ALEMBIC_INI: Final = BACKEND_ROOT / "alembic.ini"

FailureCategory = Literal[
    "bff_direct_research_http_failed",
    "bff_report_history_http_failed",
    "bff_authentication_http_failed",
    "bff_session_http_failed",
    "arguments_rejected",
    "configuration_missing",
    "configuration_rejected",
    "database_ownership_rejected",
    "connection_failed",
    "server_version_rejected",
    "database_not_empty",
    "cluster_ownership_rejected",
    "capability_role_manifest_failed",
    "capability_role_provisioning_failed",
    "task_login_credential_binding_failed",
    "task_login_role_creation_failed",
    "task_login_credential_clearing_failed",
    "role_membership_provisioning_failed",
    "role_attributes_failed",
    "role_membership_failed",
    "capability_role_membership_chain_failed",
    "schema_owner_database_create_failed",
    "function_owner_schema_privileges_failed",
    "preauth_function_owner_creation_failed",
    "operator_function_owner_creation_failed",
    "public_execute_revocation_failed",
    "request_role_escalation_failed",
    "scratch_object_cleanup_failed",
    "session_family_failed",
    "owner_context_failed",
    "context_clearing_failed",
    "pool_reuse_failed",
    "authenticated_uow_failed",
    "pre_auth_interface_failed",
    "security_revision_failed",
    "object_ownership_alignment_failed",
    "alembic_version_table_privilege_failed",
    "schema_grant_matrix_failed",
    "table_column_grant_matrix_failed",
    "rls_enable_force_failed",
    "rls_policy_matrix_failed",
    "preauth_function_contracts_failed",
    "preauth_execute_boundary_failed",
    "missing_context_default_deny_failed",
    "malformed_context_fail_closed_failed",
    "cross_user_isolation_failed",
    "column_command_restrictions_failed",
    "application_predicate_rls_agreement_failed",
    "table_owner_force_rls_failed",
    "preauth_projection_round_trip_failed",
    "search_path_poisoning_resistance_failed",
    "referential_conflict_privacy_failed",
    "security_pool_context_isolation_failed",
    "concurrent_session_mutation_failed",
    "concurrent_identity_mutation_failed",
    "security_downgrade_reupgrade_failed",
    "verified_activation_failed",
    "existing_binding_sign_in_failed",
    "current_session_lifecycle_failed",
    "application_session_rotation_failed",
    "own_session_management_failed",
    "invitation_head_absence_failed",
    "invitation_nonempty_rejection_failed",
    "invitation_dependency_rejection_failed",
    "invitation_downgrade_recreation_failed",
    "invitation_reupgrade_removal_failed",
    "invitation_cleanup_failed",
    "unexpected_owner_rejection_failed",
    "revision_graph_rejected",
    "migration_failed",
    "schema_state_rejected",
    "mapping_state_rejected",
    "row_round_trip_failed",
    "constraint_matrix_failed",
    "transaction_rollback_failed",
    "repository_round_trip_failed",
    "repository_transition_failed",
    "unit_of_work_failed",
    "error_translation_failed",
    "metadata_drift_detected",
    "cleanup_failed",
    "unexpected_failure",
]

SAFE_FAILURE_CATEGORIES: Final[tuple[FailureCategory, ...]] = (
    "bff_direct_research_http_failed",
    "bff_report_history_http_failed",
    "bff_authentication_http_failed",
    "bff_session_http_failed",
    "arguments_rejected",
    "configuration_missing",
    "configuration_rejected",
    "database_ownership_rejected",
    "connection_failed",
    "server_version_rejected",
    "database_not_empty",
    "cluster_ownership_rejected",
    "capability_role_manifest_failed",
    "capability_role_provisioning_failed",
    "task_login_credential_binding_failed",
    "task_login_role_creation_failed",
    "task_login_credential_clearing_failed",
    "role_membership_provisioning_failed",
    "role_attributes_failed",
    "role_membership_failed",
    "capability_role_membership_chain_failed",
    "schema_owner_database_create_failed",
    "function_owner_schema_privileges_failed",
    "preauth_function_owner_creation_failed",
    "operator_function_owner_creation_failed",
    "public_execute_revocation_failed",
    "request_role_escalation_failed",
    "scratch_object_cleanup_failed",
    "session_family_failed",
    "owner_context_failed",
    "context_clearing_failed",
    "pool_reuse_failed",
    "authenticated_uow_failed",
    "pre_auth_interface_failed",
    "security_revision_failed",
    "object_ownership_alignment_failed",
    "alembic_version_table_privilege_failed",
    "schema_grant_matrix_failed",
    "table_column_grant_matrix_failed",
    "rls_enable_force_failed",
    "rls_policy_matrix_failed",
    "preauth_function_contracts_failed",
    "preauth_execute_boundary_failed",
    "missing_context_default_deny_failed",
    "malformed_context_fail_closed_failed",
    "cross_user_isolation_failed",
    "column_command_restrictions_failed",
    "application_predicate_rls_agreement_failed",
    "table_owner_force_rls_failed",
    "preauth_projection_round_trip_failed",
    "search_path_poisoning_resistance_failed",
    "referential_conflict_privacy_failed",
    "security_pool_context_isolation_failed",
    "concurrent_session_mutation_failed",
    "concurrent_identity_mutation_failed",
    "security_downgrade_reupgrade_failed",
    "verified_activation_failed",
    "existing_binding_sign_in_failed",
    "current_session_lifecycle_failed",
    "application_session_rotation_failed",
    "own_session_management_failed",
    "invitation_head_absence_failed",
    "invitation_nonempty_rejection_failed",
    "invitation_dependency_rejection_failed",
    "invitation_downgrade_recreation_failed",
    "invitation_reupgrade_removal_failed",
    "invitation_cleanup_failed",
    "unexpected_owner_rejection_failed",
    "revision_graph_rejected",
    "migration_failed",
    "schema_state_rejected",
    "mapping_state_rejected",
    "row_round_trip_failed",
    "constraint_matrix_failed",
    "transaction_rollback_failed",
    "repository_round_trip_failed",
    "repository_transition_failed",
    "unit_of_work_failed",
    "error_translation_failed",
    "metadata_drift_detected",
    "cleanup_failed",
    "unexpected_failure",
)


class FoundationVerificationError(RuntimeError):
    """Preserve the public category and an optional bounded diagnostic."""

    def __init__(
        self, category: FailureCategory, *, diagnostic: Failure | None = None
    ) -> None:
        self.category = category
        self.diagnostic = diagnostic
        super().__init__(category)


@dataclass(frozen=True)
class SafeVerificationSummary:
    """Bounded verification fields that are safe to emit."""

    postgresql_version: str
    server_version_num: int
    alembic_root: str
    alembic_head: str
    revision_count: int
    domain_table_count: int
    history_foundation: Literal["passed"]
    history_negative_cases: int
    owned_publication: Literal["passed"]
    publication_negative_cases: int
    bff_session_http: Literal["passed"]
    bff_http_fault_cases: int
    bff_authentication_http: Literal["passed"]
    bff_authentication_cases: int
    bff_owned_history_http: Literal["passed"]
    bff_owned_history_cases: int
    bff_direct_research_http: Literal["passed"]
    bff_direct_research_cases: int
    bff_direct_source_calls: int
    bff_direct_model_calls: int
    bff_continuation_http: Literal["passed"]
    bff_continuation_cases: int
    bff_continuation_source_calls: int
    bff_continuation_model_calls: int
    bff_configured_application: Literal["passed"]
    bff_configured_cases: int
    bff_configured_source_calls: int
    bff_configured_model_calls: int
    bff_web_application: Literal["passed", "not_run"] = "not_run"
    bff_web_cases: int = 0
    bff_web_source_calls: int = 0
    bff_web_model_calls: int = 0
    column_count: Literal[107] = 107
    index_count: Literal[36] = 36
    policy_count: Literal[32] = 32
    function_count: Literal[14] = 14
    auth_function_owner_acl_group_count: Literal[27] = 27
    auth_runtime_execute_signature_count: Literal[11] = 11
    capability_role_count: Literal[8] = 8
    environment_login_count: Literal[5] = 5
    capability_membership_count: Literal[3] = 3
    environment_login_membership_count: Literal[5] = 5
    engine_family_count: Literal[4] = 4
    mapping_parity: Literal["passed"] = "passed"
    schema_constraint_matrix: Literal["passed"] = "passed"
    repository_create_read: Literal["passed"] = "passed"
    repository_mutation_transitions: Literal["passed"] = "passed"
    unit_of_work_commit: Literal["passed"] = "passed"
    unit_of_work_rollback: Literal["passed"] = "passed"
    unit_of_work_exception_rollback: Literal["passed"] = "passed"
    safe_error_translation: Literal["passed"] = "passed"
    capability_role_manifest: Literal["passed"] = "passed"
    task_role_provisioning: Literal["passed"] = "passed"
    role_attributes: Literal["passed"] = "passed"
    role_membership_isolation: Literal["passed"] = "passed"
    capability_role_membership_chain: Literal["passed"] = "passed"
    schema_owner_database_create: Literal["passed"] = "passed"
    function_owner_schema_privileges: Literal["passed"] = "passed"
    preauth_function_owner_creation: Literal["passed"] = "passed"
    operator_function_owner_creation: Literal["passed"] = "passed"
    public_execute_removal: Literal["passed"] = "passed"
    request_role_escalation_denied: Literal["passed"] = "passed"
    scratch_object_cleanup: Literal["passed"] = "passed"
    session_family_separation: Literal["passed"] = "passed"
    transaction_local_owner_context: Literal["passed"] = "passed"
    commit_context_clearing: Literal["passed"] = "passed"
    rollback_context_clearing: Literal["passed"] = "passed"
    exception_context_clearing: Literal["passed"] = "passed"
    savepoint_context_clearing: Literal["passed"] = "passed"
    failed_transaction_context_clearing: Literal["passed"] = "passed"
    physical_pool_reuse_isolation: Literal["passed"] = "passed"
    authenticated_uow_context_initialization: Literal["passed"] = "passed"
    pre_auth_function_only_interface: Literal["passed"] = "passed"
    security_revision: Literal["passed"] = "passed"
    object_ownership_alignment: Literal["passed"] = "passed"
    alembic_version_table_privilege: Literal["passed"] = "passed"
    schema_grant_matrix: Literal["passed"] = "passed"
    table_column_grant_matrix: Literal["passed"] = "passed"
    rls_enable_force: Literal["passed"] = "passed"
    rls_policy_matrix: Literal["passed"] = "passed"
    preauth_function_contracts: Literal["passed"] = "passed"
    preauth_execute_boundary: Literal["passed"] = "passed"
    missing_context_default_deny: Literal["passed"] = "passed"
    malformed_context_fail_closed: Literal["passed"] = "passed"
    cross_user_read_isolation: Literal["passed"] = "passed"
    cross_user_update_isolation: Literal["passed"] = "passed"
    column_command_restrictions: Literal["passed"] = "passed"
    application_predicate_rls_agreement: Literal["passed"] = "passed"
    table_owner_force_rls: Literal["passed"] = "passed"
    preauth_projection_round_trip: Literal["passed"] = "passed"
    search_path_poisoning_resistance: Literal["passed"] = "passed"
    referential_conflict_privacy: Literal["passed"] = "passed"
    pool_context_isolation: Literal["passed"] = "passed"
    concurrent_session_mutation: Literal["passed"] = "passed"
    concurrent_identity_mutation: Literal["passed"] = "passed"
    auth_function_only_interface: Literal["passed"] = "passed"
    auth_create_replay_concurrency: Literal["passed"] = "passed"
    auth_failure_cleanup: Literal["passed"] = "passed"
    auth_downgrade_reupgrade: Literal["passed"] = "passed"
    verified_activation_matrix: Literal["passed"] = "passed"
    stable_session_eviction_matrix: Literal["passed"] = "passed"
    current_session_lifecycle_matrix: Literal["passed"] = "passed"
    application_session_rotation_matrix: Literal["passed"] = "passed"
    own_session_management_matrix: Literal["passed"] = "passed"
    security_downgrade_reupgrade: Literal["passed"] = "passed"
    invitation_head_absence: Literal["passed"] = "passed"
    invitation_runtime_surface_absence: Literal["passed"] = "passed"
    empty_invitation_upgrade: Literal["passed"] = "passed"
    nonempty_invitation_rejection: Literal["passed"] = "passed"
    external_dependency_rejection: Literal["passed"] = "passed"
    historical_invitation_downgrade_recreation: Literal["passed"] = "passed"
    historical_invitation_function_round_trip: Literal["passed"] = "passed"
    invitation_reupgrade_removal: Literal["passed"] = "passed"
    eight_table_mapping_parity: Literal["passed"] = "passed"
    thirty_two_policy_matrix: Literal["passed"] = "passed"
    fourteen_function_matrix: Literal["passed"] = "passed"
    full_thirteen_revision_lifecycle: Literal["passed"] = "passed"
    invitation_cleanup: Literal["passed"] = "passed"
    unexpected_owner_rejection: Literal["passed"] = "passed"
    security_cleanup: Literal["passed"] = "passed"
    mandatory_skips: Literal[0] = 0
    role_cleanup: Literal["passed"] = "passed"
    migration_lifecycle: Literal["passed"] = "passed"
    cleanup: Literal["passed"] = "passed"

    def to_safe_dict(self) -> dict[str, str | int]:
        """Project the exact non-secret result surface."""

        return {
            "postgresql_version": self.postgresql_version,
            "server_version_num": self.server_version_num,
            "alembic_root": self.alembic_root,
            "alembic_head": self.alembic_head,
            "revision_count": self.revision_count,
            "domain_table_count": self.domain_table_count,
            "history_foundation": self.history_foundation,
            "history_negative_cases": self.history_negative_cases,
            "owned_publication": self.owned_publication,
            "publication_negative_cases": self.publication_negative_cases,
            "bff_session_http": self.bff_session_http,
            "bff_http_fault_cases": self.bff_http_fault_cases,
            "bff_authentication_http": self.bff_authentication_http,
            "bff_authentication_cases": self.bff_authentication_cases,
            "bff_owned_history_http": self.bff_owned_history_http,
            "bff_owned_history_cases": self.bff_owned_history_cases,
            "bff_direct_research_http": self.bff_direct_research_http,
            "bff_direct_research_cases": self.bff_direct_research_cases,
            "bff_direct_source_calls": self.bff_direct_source_calls,
            "bff_direct_model_calls": self.bff_direct_model_calls,
            "bff_continuation_http": self.bff_continuation_http,
            "bff_continuation_cases": self.bff_continuation_cases,
            "bff_continuation_source_calls": self.bff_continuation_source_calls,
            "bff_continuation_model_calls": self.bff_continuation_model_calls,
            "bff_configured_application": self.bff_configured_application,
            "bff_configured_cases": self.bff_configured_cases,
            "bff_configured_source_calls": self.bff_configured_source_calls,
            "bff_configured_model_calls": self.bff_configured_model_calls,
            "bff_web_application": self.bff_web_application,
            "bff_web_cases": self.bff_web_cases,
            "bff_web_source_calls": self.bff_web_source_calls,
            "bff_web_model_calls": self.bff_web_model_calls,
            "column_count": self.column_count,
            "index_count": self.index_count,
            "policy_count": self.policy_count,
            "function_count": self.function_count,
            "auth_function_owner_acl_group_count": (
                self.auth_function_owner_acl_group_count
            ),
            "auth_runtime_execute_signature_count": (
                self.auth_runtime_execute_signature_count
            ),
            "capability_role_count": self.capability_role_count,
            "environment_login_count": self.environment_login_count,
            "capability_membership_count": self.capability_membership_count,
            "environment_login_membership_count": (
                self.environment_login_membership_count
            ),
            "engine_family_count": self.engine_family_count,
            "mapping_parity": self.mapping_parity,
            "schema_constraint_matrix": self.schema_constraint_matrix,
            "repository_create_read": self.repository_create_read,
            "repository_mutation_transitions": self.repository_mutation_transitions,
            "unit_of_work_commit": self.unit_of_work_commit,
            "unit_of_work_rollback": self.unit_of_work_rollback,
            "unit_of_work_exception_rollback": self.unit_of_work_exception_rollback,
            "safe_error_translation": self.safe_error_translation,
            "capability_role_manifest": self.capability_role_manifest,
            "task_role_provisioning": self.task_role_provisioning,
            "role_attributes": self.role_attributes,
            "role_membership_isolation": self.role_membership_isolation,
            "capability_role_membership_chain": (self.capability_role_membership_chain),
            "schema_owner_database_create": self.schema_owner_database_create,
            "function_owner_schema_privileges": (self.function_owner_schema_privileges),
            "preauth_function_owner_creation": (self.preauth_function_owner_creation),
            "operator_function_owner_creation": (self.operator_function_owner_creation),
            "public_execute_removal": self.public_execute_removal,
            "request_role_escalation_denied": (self.request_role_escalation_denied),
            "scratch_object_cleanup": self.scratch_object_cleanup,
            "session_family_separation": self.session_family_separation,
            "transaction_local_owner_context": self.transaction_local_owner_context,
            "commit_context_clearing": self.commit_context_clearing,
            "rollback_context_clearing": self.rollback_context_clearing,
            "exception_context_clearing": self.exception_context_clearing,
            "savepoint_context_clearing": self.savepoint_context_clearing,
            "failed_transaction_context_clearing": (
                self.failed_transaction_context_clearing
            ),
            "physical_pool_reuse_isolation": self.physical_pool_reuse_isolation,
            "authenticated_uow_context_initialization": (
                self.authenticated_uow_context_initialization
            ),
            "pre_auth_function_only_interface": (self.pre_auth_function_only_interface),
            "security_revision": self.security_revision,
            "object_ownership_alignment": self.object_ownership_alignment,
            "alembic_version_table_privilege": (self.alembic_version_table_privilege),
            "schema_grant_matrix": self.schema_grant_matrix,
            "table_column_grant_matrix": self.table_column_grant_matrix,
            "rls_enable_force": self.rls_enable_force,
            "rls_policy_matrix": self.rls_policy_matrix,
            "preauth_function_contracts": self.preauth_function_contracts,
            "preauth_execute_boundary": self.preauth_execute_boundary,
            "missing_context_default_deny": self.missing_context_default_deny,
            "malformed_context_fail_closed": self.malformed_context_fail_closed,
            "cross_user_read_isolation": self.cross_user_read_isolation,
            "cross_user_update_isolation": self.cross_user_update_isolation,
            "column_command_restrictions": self.column_command_restrictions,
            "application_predicate_rls_agreement": (
                self.application_predicate_rls_agreement
            ),
            "table_owner_force_rls": self.table_owner_force_rls,
            "preauth_projection_round_trip": self.preauth_projection_round_trip,
            "search_path_poisoning_resistance": (self.search_path_poisoning_resistance),
            "referential_conflict_privacy": self.referential_conflict_privacy,
            "pool_context_isolation": self.pool_context_isolation,
            "concurrent_session_mutation": self.concurrent_session_mutation,
            "concurrent_identity_mutation": self.concurrent_identity_mutation,
            "auth_function_only_interface": self.auth_function_only_interface,
            "auth_create_replay_concurrency": self.auth_create_replay_concurrency,
            "auth_failure_cleanup": self.auth_failure_cleanup,
            "auth_downgrade_reupgrade": self.auth_downgrade_reupgrade,
            "verified_activation_matrix": self.verified_activation_matrix,
            "stable_session_eviction_matrix": self.stable_session_eviction_matrix,
            "current_session_lifecycle_matrix": self.current_session_lifecycle_matrix,
            "application_session_rotation_matrix": (
                self.application_session_rotation_matrix
            ),
            "own_session_management_matrix": self.own_session_management_matrix,
            "security_downgrade_reupgrade": self.security_downgrade_reupgrade,
            "invitation_head_absence": self.invitation_head_absence,
            "invitation_runtime_surface_absence": (
                self.invitation_runtime_surface_absence
            ),
            "empty_invitation_upgrade": self.empty_invitation_upgrade,
            "nonempty_invitation_rejection": self.nonempty_invitation_rejection,
            "external_dependency_rejection": self.external_dependency_rejection,
            "historical_invitation_downgrade_recreation": (
                self.historical_invitation_downgrade_recreation
            ),
            "historical_invitation_function_round_trip": (
                self.historical_invitation_function_round_trip
            ),
            "invitation_reupgrade_removal": self.invitation_reupgrade_removal,
            "eight_table_mapping_parity": self.eight_table_mapping_parity,
            "thirty_two_policy_matrix": self.thirty_two_policy_matrix,
            "fourteen_function_matrix": self.fourteen_function_matrix,
            "full_thirteen_revision_lifecycle": self.full_thirteen_revision_lifecycle,
            "invitation_cleanup": self.invitation_cleanup,
            "unexpected_owner_rejection": self.unexpected_owner_rejection,
            "security_cleanup": self.security_cleanup,
            "mandatory_skips": self.mandatory_skips,
            "role_cleanup": self.role_cleanup,
            "upgrade/downgrade/re-upgrade": self.migration_lifecycle,
            "cleanup": self.cleanup,
        }


@dataclass(frozen=True)
class _RoundTripState:
    """Private synthetic identifiers retained only for this verification."""

    user_id: UUID
    issuer: str
    subject: str
    session_token_hash: bytes
    created_at: datetime


@dataclass(frozen=True)
class _RepositoryState:
    """Private synthetic repository state retained only during verification."""

    user_id: UUID
    identity_id: UUID
    session_id: UUID
    issuer: str
    subject: str
    session_token_hash: bytes
    created_at: datetime


@dataclass(frozen=True, repr=False)
class _SecurityState:
    user_a: UUID
    user_b: UUID
    concurrent_user: UUID
    disabled_user: UUID
    deleted_user: UUID
    identity_a: UUID
    identity_b: UUID
    session_a: UUID
    session_b: UUID
    session_rotation: UUID
    session_mixed: UUID
    identity_concurrent: UUID
    issuer_a: str
    subject_a: str
    session_hash_a: bytes
    session_hash_b: bytes
    disabled_session_hash: bytes
    deleted_session_hash: bytes
    created_at: datetime


@dataclass(slots=True, repr=False)
class _TaskLoginPrincipal:
    login_class: EnvironmentLoginClass
    name: str
    credential: str
    target: CapabilityRoleName
    inherit: bool
    set_role: bool


@dataclass(slots=True, repr=False)
class _TaskRoleState:
    suffix: str
    principals: tuple[_TaskLoginPrincipal, ...]

    def clear_credentials(self) -> None:
        for principal in self.principals:
            principal.credential = ""


@dataclass(slots=True, repr=False)
class _RoleSpecificRuntime:
    authenticated_engine: Engine
    pre_auth_engine: Engine
    auth_engine: Engine
    operator_engine: Engine
    factories: PostgresqlSecuritySessionFactories

    def dispose(self) -> None:
        self.authenticated_engine.dispose()
        self.pre_auth_engine.dispose()
        self.auth_engine.dispose()
        self.operator_engine.dispose()


def is_task_database_name(database_name: str) -> bool:
    """Return whether a database name is exclusively owned by this verifier."""

    return TASK_DATABASE_NAME_PATTERN.fullmatch(database_name) is not None


def is_task_admin_name(admin_name: str) -> bool:
    """Return whether an administrator name is verifier-task scoped."""

    return TASK_ADMIN_NAME_PATTERN.fullmatch(admin_name) is not None


def is_supported_server_version(server_version_num: int) -> bool:
    """Accept PostgreSQL 18.6 or newer within major 18 only."""

    return MINIMUM_SERVER_VERSION_NUM <= server_version_num < MAXIMUM_SERVER_VERSION_NUM


def safe_failure_message(category: FailureCategory) -> str:
    """Return a bounded failure message with no underlying exception detail."""

    return f"PostgreSQL foundation verification failed safely: {category}."


def _postgresql_version(server_version_num: int) -> str:
    major = server_version_num // 10000
    minor = server_version_num % 10000
    return f"{major}.{minor}"


def _task_suffix(url: URL) -> str:
    database_match = (
        None
        if url.database is None
        else TASK_DATABASE_NAME_PATTERN.fullmatch(url.database)
    )
    admin_match = (
        None
        if url.username is None
        else TASK_ADMIN_NAME_PATTERN.fullmatch(url.username)
    )
    if (
        database_match is None
        or admin_match is None
        or database_match.group("suffix") != admin_match.group("suffix")
    ):
        raise FoundationVerificationError("database_ownership_rejected")
    return database_match.group("suffix")


def _quoted_role_name(role_name: str) -> str:
    if _TASK_ROLE_NAME_PATTERN.fullmatch(role_name) is None:
        raise FoundationVerificationError("capability_role_provisioning_failed")
    return f'"{role_name}"'


def _assert_capability_role_manifest() -> None:
    expected_roles = (
        "gmi_schema_owner",
        "gmi_authenticated_runtime",
        "gmi_preauth_runtime",
        "gmi_preauth_function_owner",
        "gmi_operator_runtime",
        "gmi_operator_function_owner",
        "gmi_auth_runtime",
        "gmi_auth_function_owner",
    )
    expected_memberships = (
        ("authenticated", "gmi_authenticated_runtime", True, False, False),
        ("pre_auth", "gmi_preauth_runtime", True, False, False),
        ("operator", "gmi_operator_runtime", True, False, False),
        ("auth", "gmi_auth_runtime", True, False, False),
        ("migration", "gmi_schema_owner", False, True, False),
    )
    expected_capability_memberships = (
        (
            "gmi_preauth_function_owner",
            "gmi_schema_owner",
            False,
            True,
            False,
        ),
        (
            "gmi_operator_function_owner",
            "gmi_schema_owner",
            False,
            True,
            False,
        ),
        (
            "gmi_auth_function_owner",
            "gmi_schema_owner",
            False,
            True,
            False,
        ),
    )
    expected_schema_privileges = (
        ("gmi_preauth_function_owner", "gmi", True, True, False),
        ("gmi_operator_function_owner", "gmi", True, True, False),
        ("gmi_auth_function_owner", "gmi", True, True, False),
    )
    if tuple(
        specification.name for specification in CAPABILITY_ROLE_SPECIFICATIONS
    ) != (expected_roles):
        raise FoundationVerificationError("capability_role_manifest_failed")
    if any(
        (
            specification.login,
            specification.superuser,
            specification.createdb,
            specification.createrole,
            specification.replication,
            specification.bypassrls,
        )
        != (False, False, False, False, False, False)
        for specification in CAPABILITY_ROLE_SPECIFICATIONS
    ):
        raise FoundationVerificationError("capability_role_manifest_failed")
    memberships = tuple(
        (
            membership.login_class,
            membership.target,
            membership.inherit,
            membership.set_role,
            membership.admin,
        )
        for membership in ENVIRONMENT_LOGIN_MEMBERSHIPS
    )
    if memberships != expected_memberships:
        raise FoundationVerificationError("capability_role_manifest_failed")
    capability_memberships = tuple(
        (
            membership.granted_role,
            membership.member_role,
            membership.inherit,
            membership.set_role,
            membership.admin,
        )
        for membership in CAPABILITY_ROLE_MEMBERSHIPS
    )
    if capability_memberships != expected_capability_memberships:
        raise FoundationVerificationError("capability_role_manifest_failed")
    if (
        SCHEMA_OWNER_DATABASE_PRIVILEGE.role,
        SCHEMA_OWNER_DATABASE_PRIVILEGE.create,
        SCHEMA_OWNER_DATABASE_PRIVILEGE.grant_option,
    ) != ("gmi_schema_owner", True, False):
        raise FoundationVerificationError("capability_role_manifest_failed")
    schema_privileges = tuple(
        (
            requirement.role,
            requirement.schema,
            requirement.usage,
            requirement.create,
            requirement.grant_option,
        )
        for requirement in FUNCTION_OWNER_SCHEMA_PRIVILEGES
    )
    if schema_privileges != expected_schema_privileges:
        raise FoundationVerificationError("capability_role_manifest_failed")

    set_edges: dict[str, set[str]] = {}
    for membership in CAPABILITY_ROLE_MEMBERSHIPS:
        if membership.set_role:
            set_edges.setdefault(membership.member_role, set()).add(
                membership.granted_role
            )
    request_roles = {
        membership.target
        for membership in ENVIRONMENT_LOGIN_MEMBERSHIPS
        if membership.login_class != "migration"
    }
    owner_roles = {
        "gmi_schema_owner",
        "gmi_preauth_function_owner",
        "gmi_operator_function_owner",
        "gmi_auth_function_owner",
    }
    for request_role in request_roles:
        frontier: list[str] = [request_role]
        reached: set[str] = set()
        while frontier:
            member = frontier.pop()
            for granted in set_edges.get(member, set()):
                if granted not in reached:
                    reached.add(granted)
                    frontier.append(granted)
        if reached & owner_roles:
            raise FoundationVerificationError("capability_role_manifest_failed")


def _assert_pre_auth_function_only_interface() -> None:
    resolver_members = {
        name for name in vars(PreAuthResolver) if not name.startswith("_")
    }
    uow_members = {
        name
        for name in vars(PreAuthPersistenceUnitOfWork)
        if name in {"resolver", "__enter__", "__exit__"}
    }
    projection_fields = tuple(
        tuple(field.name for field in fields(record_type))
        for record_type in (
            PreAuthExternalIdentityProjection,
            PreAuthApplicationSessionProjection,
        )
    )
    if resolver_members != {
        "resolve_external_identity",
        "resolve_application_session",
    } or uow_members != {"resolver", "__enter__", "__exit__"}:
        raise FoundationVerificationError("pre_auth_interface_failed")
    forbidden = {
        "application_sessions",
        "commit",
        "engine",
        "execute",
        "external_identities",
        "invitations",
        "rollback",
        "session",
        "users",
    }
    if forbidden & set(vars(PreAuthPersistenceUnitOfWork)):
        raise FoundationVerificationError("pre_auth_interface_failed")
    secret_fields = {
        "issuer",
        "subject",
        "normalized_email",
        "token_hash",
        "session_token_hash",
        "safe_client_metadata",
        "revocation_reason",
        "credential",
    }
    if any(secret_fields & set(field_names) for field_names in projection_fields):
        raise FoundationVerificationError("pre_auth_interface_failed")


def _new_task_role_state(suffix: str) -> _TaskRoleState:
    membership_by_class = {
        membership.login_class: membership
        for membership in ENVIRONMENT_LOGIN_MEMBERSHIPS
    }
    prefixes: tuple[tuple[EnvironmentLoginClass, str], ...] = (
        ("authenticated", "gmi_g16k_authenticated"),
        ("pre_auth", "gmi_g16k_preauth"),
        ("operator", "gmi_g16k_operator"),
        ("auth", "gmi_g16k_auth"),
        ("migration", "gmi_g16k_migration"),
    )
    principals = tuple(
        _TaskLoginPrincipal(
            login_class=login_class,
            name=f"{prefix}_{suffix}",
            credential=secrets.token_urlsafe(32),
            target=membership_by_class[login_class].target,
            inherit=membership_by_class[login_class].inherit,
            set_role=membership_by_class[login_class].set_role,
        )
        for login_class, prefix in prefixes
    )
    return _TaskRoleState(suffix=suffix, principals=principals)


def _principal(
    role_state: _TaskRoleState,
    login_class: EnvironmentLoginClass,
) -> _TaskLoginPrincipal:
    for principal in role_state.principals:
        if principal.login_class == login_class:
            return principal
    raise FoundationVerificationError("task_login_role_creation_failed")


def _assert_task_cluster_ownership(
    connection: Connection,
    url: URL,
    suffix: str,
) -> None:
    expected_admin = f"gmi_g16w_admin_{suffix}"
    expected_database = f"gmi_g16w_{suffix}"
    current_user = str(connection.exec_driver_sql("SELECT current_user").scalar_one())
    current_database = str(
        connection.exec_driver_sql("SELECT current_database()").scalar_one()
    )
    if (
        url.username != expected_admin
        or url.database != expected_database
        or current_user != expected_admin
        or current_database != expected_database
    ):
        raise FoundationVerificationError("cluster_ownership_rejected")

    admin_attributes = connection.execute(
        text(
            "SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole "
            "FROM pg_catalog.pg_roles WHERE rolname = :admin_name"
        ),
        {"admin_name": expected_admin},
    ).one_or_none()
    if admin_attributes != (True, True, True, True):
        raise FoundationVerificationError("cluster_ownership_rejected")

    unexpected_roles = tuple(
        connection.execute(
            text(
                "SELECT rolname FROM pg_catalog.pg_roles "
                "WHERE rolname !~ '^pg_' "
                "AND rolname <> :admin_name"
            ),
            {"admin_name": expected_admin},
        ).scalars()
    )
    if unexpected_roles:
        raise FoundationVerificationError("cluster_ownership_rejected")

    unexpected_databases = tuple(
        connection.execute(
            text(
                "SELECT datname FROM pg_catalog.pg_database "
                "WHERE NOT datistemplate "
                "AND datname NOT IN (:task_database, 'postgres')"
            ),
            {"task_database": expected_database},
        ).scalars()
    )
    if unexpected_databases:
        raise FoundationVerificationError("cluster_ownership_rejected")

    stable_role_names = tuple(
        specification.name for specification in CAPABILITY_ROLE_SPECIFICATIONS
    )
    existing_stable_roles = int(
        connection.execute(
            text(
                "SELECT count(*) FROM pg_catalog.pg_roles "
                "WHERE rolname = ANY(CAST(:role_names AS text[]))"
            ),
            {"role_names": list(stable_role_names)},
        ).scalar_one()
    )
    if existing_stable_roles:
        raise FoundationVerificationError("cluster_ownership_rejected")


def _provision_task_roles(engine: Engine, role_state: _TaskRoleState) -> None:
    try:
        with engine.begin() as connection:
            try:
                for specification in CAPABILITY_ROLE_SPECIFICATIONS:
                    connection.exec_driver_sql(
                        f"CREATE ROLE {_quoted_role_name(specification.name)} "
                        "NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                        "NOREPLICATION NOBYPASSRLS"
                    )
            except FoundationVerificationError:
                raise
            except Exception:
                raise FoundationVerificationError(
                    "capability_role_provisioning_failed"
                ) from None
            for principal in role_state.principals:
                try:
                    connection.execute(
                        text(
                            "SELECT pg_catalog.set_config("
                            "'gmi.g16i_verifier_login_credential', "
                            ":credential, true)"
                        ),
                        {"credential": principal.credential},
                    )
                except Exception:
                    raise FoundationVerificationError(
                        "task_login_credential_binding_failed"
                    ) from None
                try:
                    connection.exec_driver_sql(
                        "DO $gmi_g16i$ "
                        "DECLARE verifier_credential text := "
                        "pg_catalog.current_setting("
                        "'gmi.g16i_verifier_login_credential', false); "
                        "BEGIN EXECUTE pg_catalog.format("
                        "'CREATE ROLE %%I LOGIN NOSUPERUSER NOCREATEDB "
                        "NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %%L', "
                        f"'{principal.name}', verifier_credential); "
                        "END; $gmi_g16i$;"
                    )
                except Exception:
                    raise FoundationVerificationError(
                        "task_login_role_creation_failed"
                    ) from None
                try:
                    connection.exec_driver_sql(
                        "SELECT pg_catalog.set_config("
                        "'gmi.g16i_verifier_login_credential', '', true)"
                    )
                except Exception:
                    raise FoundationVerificationError(
                        "task_login_credential_clearing_failed"
                    ) from None
                try:
                    inherit = "TRUE" if principal.inherit else "FALSE"
                    set_role = "TRUE" if principal.set_role else "FALSE"
                    connection.exec_driver_sql(
                        f"GRANT {_quoted_role_name(principal.target)} "
                        f"TO {_quoted_role_name(principal.name)} "
                        f"WITH INHERIT {inherit}, SET {set_role}, ADMIN FALSE"
                    )
                except FoundationVerificationError:
                    raise
                except Exception:
                    raise FoundationVerificationError(
                        "role_membership_provisioning_failed"
                    ) from None
            for membership in CAPABILITY_ROLE_MEMBERSHIPS:
                try:
                    inherit = "TRUE" if membership.inherit else "FALSE"
                    set_role = "TRUE" if membership.set_role else "FALSE"
                    admin = "TRUE" if membership.admin else "FALSE"
                    connection.exec_driver_sql(
                        f"GRANT {_quoted_role_name(membership.granted_role)} "
                        f"TO {_quoted_role_name(membership.member_role)} "
                        f"WITH INHERIT {inherit}, SET {set_role}, ADMIN {admin}"
                    )
                except FoundationVerificationError:
                    raise
                except Exception:
                    raise FoundationVerificationError(
                        "role_membership_provisioning_failed"
                    ) from None
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("task_login_role_creation_failed") from None


def _assert_role_attributes_and_memberships(
    engine: Engine,
    role_state: _TaskRoleState,
) -> None:
    stable_names = tuple(
        specification.name for specification in CAPABILITY_ROLE_SPECIFICATIONS
    )
    login_names = tuple(principal.name for principal in role_state.principals)
    try:
        with engine.connect() as connection:
            stable_rows = tuple(
                connection.execute(
                    text(
                        "SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, "
                        "rolcreaterole, rolreplication, rolbypassrls "
                        "FROM pg_catalog.pg_roles "
                        "WHERE rolname = ANY(CAST(:role_names AS text[])) "
                        "ORDER BY rolname"
                    ),
                    {"role_names": list(stable_names)},
                )
            )
            if len(stable_rows) != len(stable_names) or any(
                tuple(row[1:]) != (False, False, False, False, False, False)
                for row in stable_rows
            ):
                raise FoundationVerificationError("role_attributes_failed")

            login_rows = tuple(
                connection.execute(
                    text(
                        "SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, "
                        "rolcreaterole, rolreplication, rolbypassrls "
                        "FROM pg_catalog.pg_roles "
                        "WHERE rolname = ANY(CAST(:role_names AS text[]))"
                    ),
                    {"role_names": list(login_names)},
                )
            )
            if len(login_rows) != len(login_names) or any(
                tuple(row[1:]) != (True, False, False, False, False, False)
                for row in login_rows
            ):
                raise FoundationVerificationError("role_attributes_failed")

            owned_names = stable_names + login_names
            membership_rows = tuple(
                connection.execute(
                    text(
                        "SELECT granted.rolname, member.rolname, "
                        "membership.admin_option, "
                        "membership.inherit_option, membership.set_option "
                        "FROM pg_catalog.pg_auth_members AS membership "
                        "JOIN pg_catalog.pg_roles AS granted "
                        "ON granted.oid = membership.roleid "
                        "JOIN pg_catalog.pg_roles AS member "
                        "ON member.oid = membership.member "
                        "WHERE member.rolname = ANY(CAST(:role_names AS text[])) "
                        "OR granted.rolname = ANY(CAST(:role_names AS text[]))"
                    ),
                    {"role_names": list(owned_names)},
                )
            )
            expected_login_memberships = {
                (
                    principal.target,
                    principal.name,
                    False,
                    principal.inherit,
                    principal.set_role,
                )
                for principal in role_state.principals
            }
            expected_capability_memberships = {
                (
                    membership.granted_role,
                    membership.member_role,
                    membership.admin,
                    membership.inherit,
                    membership.set_role,
                )
                for membership in CAPABILITY_ROLE_MEMBERSHIPS
            }
            if {tuple(row) for row in membership_rows} != (
                expected_login_memberships | expected_capability_memberships
            ):
                raise FoundationVerificationError("role_membership_failed")

            request_login_names = tuple(
                principal.name
                for principal in role_state.principals
                if principal.login_class != "migration"
            )
            owner_role_names = (
                "gmi_schema_owner",
                "gmi_preauth_function_owner",
                "gmi_operator_function_owner",
                "gmi_auth_function_owner",
            )
            escalation_count = int(
                connection.execute(
                    text(
                        "WITH RECURSIVE set_chain(origin_oid, reached_oid) AS ("
                        "SELECT member, roleid FROM pg_catalog.pg_auth_members "
                        "WHERE set_option "
                        "UNION "
                        "SELECT chain.origin_oid, membership.roleid "
                        "FROM set_chain AS chain "
                        "JOIN pg_catalog.pg_auth_members AS membership "
                        "ON membership.member = chain.reached_oid "
                        "WHERE membership.set_option"
                        ") "
                        "SELECT count(*) FROM set_chain AS chain "
                        "JOIN pg_catalog.pg_roles AS origin "
                        "ON origin.oid = chain.origin_oid "
                        "JOIN pg_catalog.pg_roles AS reached "
                        "ON reached.oid = chain.reached_oid "
                        "WHERE origin.rolname = ANY(CAST(:request_names AS text[])) "
                        "AND reached.rolname = ANY(CAST(:owner_names AS text[]))"
                    ),
                    {
                        "request_names": list(request_login_names),
                        "owner_names": list(owner_role_names),
                    },
                ).scalar_one()
            )
            if escalation_count:
                raise FoundationVerificationError(
                    "capability_role_membership_chain_failed"
                )
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("role_attributes_failed") from None


def _role_specific_url(url: URL, principal: _TaskLoginPrincipal) -> URL:
    return url.set(username=principal.name, password=principal.credential)


def _build_role_specific_runtime(
    url: URL,
    role_state: _TaskRoleState,
) -> _RoleSpecificRuntime:
    authenticated_engine: Engine | None = None
    pre_auth_engine: Engine | None = None
    auth_engine: Engine | None = None
    operator_engine: Engine | None = None
    try:
        authenticated_engine = create_postgresql_engine(
            _role_specific_url(url, _principal(role_state, "authenticated"))
        )
        pre_auth_engine = create_postgresql_engine(
            _role_specific_url(url, _principal(role_state, "pre_auth"))
        )
        auth_engine = create_postgresql_engine(
            _role_specific_url(url, _principal(role_state, "auth"))
        )
        operator_engine = create_postgresql_engine(
            _role_specific_url(url, _principal(role_state, "operator"))
        )
        factories = create_postgresql_security_session_factories(
            authenticated_engine,
            pre_auth_engine,
            auth_engine,
            operator_engine,
        )
        return _RoleSpecificRuntime(
            authenticated_engine=authenticated_engine,
            pre_auth_engine=pre_auth_engine,
            auth_engine=auth_engine,
            operator_engine=operator_engine,
            factories=factories,
        )
    except Exception:
        for engine in (
            authenticated_engine,
            pre_auth_engine,
            auth_engine,
            operator_engine,
        ):
            if engine is not None:
                engine.dispose()
        raise FoundationVerificationError("session_family_failed") from None


def _session_context_value(session: Session) -> str | None:
    value = session.scalar(
        text(
            "SELECT NULLIF(pg_catalog.current_setting('app.current_user_id', true), '')"
        )
    )
    return None if value is None else str(value)


def _session_backend_pid(session: Session) -> int:
    value = session.scalar(text("SELECT pg_catalog.pg_backend_pid()"))
    return int(value)


def _expect_set_role_rejected(
    session_factory: AuthenticatedPostgresqlSessionFactory
    | PreAuthPostgresqlSessionFactory
    | AuthPostgresqlSessionFactory
    | OperatorPostgresqlSessionFactory,
    target_role: str,
) -> None:
    with session_factory() as session:
        try:
            session.execute(text(f"SET ROLE {_quoted_role_name(target_role)}"))
        except SQLAlchemyError:
            session.rollback()
            return
        session.rollback()
    raise FoundationVerificationError("role_membership_failed")


def _assert_no_premature_table_access(
    runtime: _RoleSpecificRuntime,
) -> None:
    for session_factory in (
        runtime.factories.pre_auth,
        runtime.factories.auth,
        runtime.factories.operator,
    ):
        for table_name in EXPECTED_DOMAIN_TABLE_NAMES:
            with session_factory() as session:
                try:
                    session.execute(text(f'SELECT count(*) FROM gmi."{table_name}"'))
                except SQLAlchemyError:
                    session.rollback()
                    continue
                session.rollback()
                raise FoundationVerificationError("session_family_failed")

    with runtime.factories.authenticated() as session:
        for table_name in (
            "users",
            "external_identities",
            "application_sessions",
        ):
            count = int(
                session.scalar(text(f'SELECT count(*) FROM gmi."{table_name}"')) or 0
            )
            if count:
                raise FoundationVerificationError("session_family_failed")
        try:
            session.execute(text("SELECT count(*) FROM gmi.invitations"))
        except SQLAlchemyError:
            session.rollback()
        else:
            session.rollback()
            raise FoundationVerificationError("session_family_failed")


def _assert_role_session_separation(
    url: URL,
    role_state: _TaskRoleState,
    runtime: _RoleSpecificRuntime,
) -> None:
    session_factories: tuple[
        tuple[
            EnvironmentLoginClass,
            AuthenticatedPostgresqlSessionFactory
            | PreAuthPostgresqlSessionFactory
            | AuthPostgresqlSessionFactory
            | OperatorPostgresqlSessionFactory,
        ],
        ...,
    ] = (
        ("authenticated", runtime.factories.authenticated),
        ("pre_auth", runtime.factories.pre_auth),
        ("auth", runtime.factories.auth),
        ("operator", runtime.factories.operator),
    )
    try:
        if (
            len(
                {
                    id(runtime.authenticated_engine),
                    id(runtime.pre_auth_engine),
                    id(runtime.auth_engine),
                    id(runtime.operator_engine),
                }
            )
            != 4
            or len(
                {
                    id(runtime.authenticated_engine.pool),
                    id(runtime.pre_auth_engine.pool),
                    id(runtime.auth_engine.pool),
                    id(runtime.operator_engine.pool),
                }
            )
            != 4
        ):
            raise FoundationVerificationError("session_family_failed")

        for login_class, session_factory in session_factories:
            expected_login = _principal(role_state, login_class).name
            with session_factory() as session:
                current_user = str(session.scalar(text("SELECT current_user")))
                if (
                    current_user != expected_login
                    or _session_context_value(session) is not None
                ):
                    raise FoundationVerificationError("session_family_failed")

        request_targets = tuple(
            specification.name for specification in CAPABILITY_ROLE_SPECIFICATIONS
        ) + (_principal(role_state, "migration").name,)
        for _login_class, session_factory in session_factories:
            for target in request_targets:
                _expect_set_role_rejected(session_factory, target)

        migration_principal = _principal(role_state, "migration")
        migration_engine = create_postgresql_engine(
            _role_specific_url(url, migration_principal)
        )
        try:
            migration_factory = create_postgresql_session_factory(migration_engine)
            with migration_factory() as session:
                session.execute(text('SET ROLE "gmi_schema_owner"'))
                if (
                    str(session.scalar(text("SELECT current_user")))
                    != "gmi_schema_owner"
                ):
                    raise FoundationVerificationError("role_membership_failed")
                session.execute(text("RESET ROLE"))
                session.rollback()
        finally:
            migration_engine.dispose()

        _assert_no_premature_table_access(runtime)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("session_family_failed") from None


def _scratch_schema_name(role_state: _TaskRoleState) -> str:
    return f"gmi_g16k_scratch_{role_state.suffix}"


def _synthetic_function_names(role_state: _TaskRoleState) -> tuple[str, str, str]:
    return (
        f"gmi_g16k_preauth_owner_{role_state.suffix}",
        f"gmi_g16k_operator_owner_{role_state.suffix}",
        f"gmi_g16k_auth_owner_{role_state.suffix}",
    )


def _request_scratch_schema_names(role_state: _TaskRoleState) -> tuple[str, ...]:
    prefixes = {
        "authenticated": "gmi_g16k_req_a",
        "pre_auth": "gmi_g16k_req_p",
        "operator": "gmi_g16k_req_o",
        "auth": "gmi_g16k_req_h",
    }
    return tuple(
        f"{prefixes[principal.login_class]}_{role_state.suffix}"
        for principal in role_state.principals
        if principal.login_class != "migration"
    )


def _database_privilege_rows(
    connection: Connection,
    role_name: str,
) -> tuple[tuple[str, bool], ...]:
    return tuple(
        (str(row[0]), bool(row[1]))
        for row in connection.execute(
            text(
                "SELECT acl.privilege_type, acl.is_grantable "
                "FROM pg_catalog.pg_database AS database "
                "CROSS JOIN LATERAL pg_catalog.aclexplode("
                "COALESCE(database.datacl, "
                "pg_catalog.acldefault('d', database.datdba))) AS acl "
                "JOIN pg_catalog.pg_roles AS grantee ON grantee.oid = acl.grantee "
                "WHERE database.datname = pg_catalog.current_database() "
                "AND grantee.rolname = :role_name "
                "ORDER BY acl.privilege_type"
            ),
            {"role_name": role_name},
        )
    )


def _schema_privilege_rows(
    connection: Connection,
    schema_name: str,
) -> tuple[tuple[str, str, bool], ...]:
    return tuple(
        (str(row[0]), str(row[1]), bool(row[2]))
        for row in connection.execute(
            text(
                "SELECT grantee.rolname, acl.privilege_type, acl.is_grantable "
                "FROM pg_catalog.pg_namespace AS namespace "
                "CROSS JOIN LATERAL pg_catalog.aclexplode("
                "COALESCE(namespace.nspacl, "
                "pg_catalog.acldefault('n', namespace.nspowner))) AS acl "
                "JOIN pg_catalog.pg_roles AS grantee ON grantee.oid = acl.grantee "
                "WHERE namespace.nspname = :schema_name "
                "AND grantee.rolname = ANY(CAST(:role_names AS text[])) "
                "ORDER BY grantee.rolname, acl.privilege_type"
            ),
            {
                "schema_name": schema_name,
                "role_names": [
                    requirement.role for requirement in FUNCTION_OWNER_SCHEMA_PRIVILEGES
                ],
            },
        )
    )


def _assert_synthetic_function(
    session: Session,
    *,
    schema_name: str,
    function_name: str,
    expected_owner: str,
    failure_category: FailureCategory,
) -> None:
    row = session.execute(
        text(
            "SELECT owner.rolname, "
            "EXISTS ("
            "SELECT 1 FROM pg_catalog.aclexplode("
            "COALESCE(proc.proacl, "
            "pg_catalog.acldefault('f', proc.proowner))) AS acl "
            "WHERE acl.grantee = 0 AND acl.privilege_type = 'EXECUTE'"
            ") "
            "FROM pg_catalog.pg_proc AS proc "
            "JOIN pg_catalog.pg_namespace AS namespace "
            "ON namespace.oid = proc.pronamespace "
            "JOIN pg_catalog.pg_roles AS owner ON owner.oid = proc.proowner "
            "WHERE namespace.nspname = :schema_name "
            "AND proc.proname = :function_name "
            "AND proc.pronargs = 0"
        ),
        {"schema_name": schema_name, "function_name": function_name},
    ).one_or_none()
    if row is None or str(row[0]) != expected_owner:
        raise FoundationVerificationError(failure_category)
    if bool(row[1]):
        raise FoundationVerificationError("public_execute_revocation_failed")


def _verify_synthetic_function_owner(
    migration_factory: sessionmaker[Session],
    *,
    schema_name: str,
    function_name: str,
    owner_role: str,
    failure_category: FailureCategory,
) -> None:
    try:
        with migration_factory() as session:
            transaction = session.begin()
            try:
                session.execute(text(f"SET LOCAL ROLE {_quoted_role_name(owner_role)}"))
                session.execute(
                    text(
                        f"CREATE FUNCTION {_quoted_role_name(schema_name)}."
                        f"{_quoted_role_name(function_name)}() RETURNS integer "
                        "LANGUAGE sql IMMUTABLE AS 'SELECT 1'"
                    )
                )
                session.execute(
                    text(
                        f"REVOKE EXECUTE ON FUNCTION "
                        f"{_quoted_role_name(schema_name)}."
                        f"{_quoted_role_name(function_name)}() FROM PUBLIC"
                    )
                )
                _assert_synthetic_function(
                    session,
                    schema_name=schema_name,
                    function_name=function_name,
                    expected_owner=owner_role,
                    failure_category=failure_category,
                )
                session.execute(text('SET LOCAL ROLE "gmi_schema_owner"'))
                if (
                    str(session.scalar(text("SELECT current_user")))
                    != "gmi_schema_owner"
                ):
                    raise FoundationVerificationError(
                        "capability_role_membership_chain_failed"
                    )
            finally:
                transaction.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(failure_category) from None


def _assert_request_role_escalation_denied(
    runtime: _RoleSpecificRuntime,
    role_state: _TaskRoleState,
    *,
    schema_name: str,
) -> None:
    session_factories: tuple[
        tuple[
            EnvironmentLoginClass,
            AuthenticatedPostgresqlSessionFactory
            | PreAuthPostgresqlSessionFactory
            | AuthPostgresqlSessionFactory
            | OperatorPostgresqlSessionFactory,
        ],
        ...,
    ] = (
        ("authenticated", runtime.factories.authenticated),
        ("pre_auth", runtime.factories.pre_auth),
        ("operator", runtime.factories.operator),
        ("auth", runtime.factories.auth),
    )
    owner_roles = (
        "gmi_schema_owner",
        "gmi_preauth_function_owner",
        "gmi_operator_function_owner",
        "gmi_auth_function_owner",
    )
    request_schema_names = dict(
        zip(
            ("authenticated", "pre_auth", "operator", "auth"),
            _request_scratch_schema_names(role_state),
            strict=True,
        )
    )
    request_function_name = f"gmi_g16k_req_fn_{role_state.suffix}"
    for login_class, session_factory in session_factories:
        for owner_role in owner_roles:
            _expect_set_role_rejected(session_factory, owner_role)

        with session_factory() as session:
            try:
                session.execute(
                    text(
                        f"CREATE SCHEMA "
                        f"{_quoted_role_name(request_schema_names[login_class])}"
                    )
                )
            except SQLAlchemyError:
                session.rollback()
            else:
                session.rollback()
                raise FoundationVerificationError("request_role_escalation_failed")

        with session_factory() as session:
            try:
                session.execute(
                    text(
                        f"CREATE FUNCTION {_quoted_role_name(schema_name)}."
                        f"{_quoted_role_name(request_function_name)}() "
                        "RETURNS integer LANGUAGE sql IMMUTABLE AS 'SELECT 1'"
                    )
                )
            except SQLAlchemyError:
                session.rollback()
            else:
                session.execute(
                    text(
                        f"REVOKE EXECUTE ON FUNCTION "
                        f"{_quoted_role_name(schema_name)}."
                        f"{_quoted_role_name(request_function_name)}() FROM PUBLIC"
                    )
                )
                session.rollback()
                raise FoundationVerificationError("request_role_escalation_failed")


def _verify_owner_role_transition_feasibility(
    engine: Engine,
    url: URL,
    role_state: _TaskRoleState,
    runtime: _RoleSpecificRuntime,
) -> None:
    schema_name = _scratch_schema_name(role_state)
    (
        preauth_function_name,
        operator_function_name,
        auth_function_name,
    ) = _synthetic_function_names(role_state)
    migration_engine = create_postgresql_engine(
        _role_specific_url(url, _principal(role_state, "migration"))
    )
    try:
        migration_factory = create_postgresql_session_factory(migration_engine)
        with engine.begin() as connection:
            database_name = str(
                connection.exec_driver_sql("SELECT current_database()").scalar_one()
            )
            connection.exec_driver_sql(
                f"GRANT CREATE ON DATABASE {_quoted_role_name(database_name)} "
                f"TO {_quoted_role_name(SCHEMA_OWNER_DATABASE_PRIVILEGE.role)}"
            )
            if _database_privilege_rows(
                connection,
                SCHEMA_OWNER_DATABASE_PRIVILEGE.role,
            ) != (("CREATE", False),):
                raise FoundationVerificationError("schema_owner_database_create_failed")

        try:
            with migration_factory() as session, session.begin():
                session.execute(text('SET LOCAL ROLE "gmi_schema_owner"'))
                session.execute(text(f"CREATE SCHEMA {_quoted_role_name(schema_name)}"))
        except Exception:
            raise FoundationVerificationError(
                "schema_owner_database_create_failed"
            ) from None

        with engine.connect() as connection:
            schema_owner = connection.execute(
                text(
                    "SELECT owner.rolname "
                    "FROM pg_catalog.pg_namespace AS namespace "
                    "JOIN pg_catalog.pg_roles AS owner "
                    "ON owner.oid = namespace.nspowner "
                    "WHERE namespace.nspname = :schema_name"
                ),
                {"schema_name": schema_name},
            ).scalar_one_or_none()
            if schema_owner != SCHEMA_OWNER_DATABASE_PRIVILEGE.role:
                raise FoundationVerificationError("schema_owner_database_create_failed")

        try:
            with migration_factory() as session, session.begin():
                session.execute(text('SET LOCAL ROLE "gmi_schema_owner"'))
                for requirement in FUNCTION_OWNER_SCHEMA_PRIVILEGES:
                    privileges = tuple(
                        privilege
                        for privilege, enabled in (
                            ("USAGE", requirement.usage),
                            ("CREATE", requirement.create),
                        )
                        if enabled
                    )
                    session.execute(
                        text(
                            f"GRANT {', '.join(privileges)} ON SCHEMA "
                            f"{_quoted_role_name(schema_name)} "
                            f"TO {_quoted_role_name(requirement.role)}"
                        )
                    )
        except Exception:
            raise FoundationVerificationError(
                "function_owner_schema_privileges_failed"
            ) from None

        with engine.connect() as connection:
            expected_schema_privileges = tuple(
                sorted(
                    (
                        requirement.role,
                        privilege,
                        False,
                    )
                    for requirement in FUNCTION_OWNER_SCHEMA_PRIVILEGES
                    for privilege, enabled in (
                        ("USAGE", requirement.usage),
                        ("CREATE", requirement.create),
                    )
                    if enabled
                )
            )
            if _schema_privilege_rows(connection, schema_name) != (
                expected_schema_privileges
            ):
                raise FoundationVerificationError(
                    "function_owner_schema_privileges_failed"
                )

        _verify_synthetic_function_owner(
            migration_factory,
            schema_name=schema_name,
            function_name=preauth_function_name,
            owner_role="gmi_preauth_function_owner",
            failure_category="preauth_function_owner_creation_failed",
        )
        _verify_synthetic_function_owner(
            migration_factory,
            schema_name=schema_name,
            function_name=operator_function_name,
            owner_role="gmi_operator_function_owner",
            failure_category="operator_function_owner_creation_failed",
        )
        _verify_synthetic_function_owner(
            migration_factory,
            schema_name=schema_name,
            function_name=auth_function_name,
            owner_role="gmi_auth_function_owner",
            failure_category="function_owner_schema_privileges_failed",
        )
        with engine.connect() as connection:
            remaining_functions = int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM pg_catalog.pg_proc AS proc "
                        "JOIN pg_catalog.pg_namespace AS namespace "
                        "ON namespace.oid = proc.pronamespace "
                        "WHERE namespace.nspname = :schema_name "
                        "AND proc.proname = ANY(CAST(:function_names AS text[]))"
                    ),
                    {
                        "schema_name": schema_name,
                        "function_names": [
                            preauth_function_name,
                            operator_function_name,
                            auth_function_name,
                        ],
                    },
                ).scalar_one()
            )
            if remaining_functions:
                raise FoundationVerificationError("scratch_object_cleanup_failed")

        _assert_request_role_escalation_denied(
            runtime,
            role_state,
            schema_name=schema_name,
        )
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "capability_role_membership_chain_failed"
        ) from None
    finally:
        migration_engine.dispose()


def _cleanup_scratch_objects(engine: Engine, role_state: _TaskRoleState) -> None:
    schema_name = _scratch_schema_name(role_state)
    function_names = _synthetic_function_names(role_state) + (
        f"gmi_g16i_req_fn_{role_state.suffix}",
    )
    request_schema_names = _request_scratch_schema_names(role_state)
    try:
        with engine.begin() as connection:
            for function_name in function_names:
                connection.exec_driver_sql(
                    f"DROP FUNCTION IF EXISTS {_quoted_role_name(schema_name)}."
                    f"{_quoted_role_name(function_name)}()"
                )
            connection.exec_driver_sql(
                f"DROP SCHEMA IF EXISTS {_quoted_role_name(schema_name)}"
            )
            for request_schema_name in request_schema_names:
                connection.exec_driver_sql(
                    f"DROP SCHEMA IF EXISTS {_quoted_role_name(request_schema_name)}"
                )
            schema_owner_exists = bool(
                connection.execute(
                    text(
                        "SELECT EXISTS ("
                        "SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = :role_name"
                        ")"
                    ),
                    {"role_name": SCHEMA_OWNER_DATABASE_PRIVILEGE.role},
                ).scalar_one()
            )
            if schema_owner_exists:
                database_name = str(
                    connection.exec_driver_sql("SELECT current_database()").scalar_one()
                )
                connection.exec_driver_sql(
                    f"REVOKE CREATE ON DATABASE {_quoted_role_name(database_name)} "
                    f"FROM {_quoted_role_name(SCHEMA_OWNER_DATABASE_PRIVILEGE.role)}"
                )

        with engine.connect() as connection:
            remaining_schemas = int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM pg_catalog.pg_namespace "
                        "WHERE nspname = ANY(CAST(:schema_names AS text[]))"
                    ),
                    {"schema_names": [schema_name, *request_schema_names]},
                ).scalar_one()
            )
            direct_database_privileges = (
                _database_privilege_rows(
                    connection,
                    SCHEMA_OWNER_DATABASE_PRIVILEGE.role,
                )
                if schema_owner_exists
                else ()
            )
            if remaining_schemas or direct_database_privileges:
                raise FoundationVerificationError("scratch_object_cleanup_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("scratch_object_cleanup_failed") from None


def _cleanup_auth_verification_rows(engine: Engine) -> None:
    try:
        with engine.begin() as connection:
            present_tables = set(
                str(value)
                for value in connection.execute(
                    text(
                        "SELECT relation.relname "
                        "FROM pg_catalog.pg_class AS relation "
                        "JOIN pg_catalog.pg_namespace AS namespace "
                        "ON namespace.oid = relation.relnamespace "
                        "WHERE namespace.nspname = 'gmi' "
                        "AND relation.relkind IN ('r', 'p') "
                        "AND relation.relname = ANY(CAST(:table_names AS text[]))"
                    ),
                    {
                        "table_names": [
                            "application_sessions",
                            "external_identities",
                            "oidc_authorization_attempts",
                            "security_audit_events",
                            "users",
                        ]
                    },
                ).scalars()
            )
            if "security_audit_events" in present_tables:
                connection.execute(delete(SecurityAuditEventRow))
            if "application_sessions" in present_tables:
                connection.execute(delete(ApplicationSessionRow))
            if "external_identities" in present_tables:
                connection.execute(delete(ExternalIdentityRow))
            if "users" in present_tables:
                connection.execute(delete(UserRow))
            if "oidc_authorization_attempts" in present_tables:
                connection.execute(delete(OidcAuthorizationAttemptRow))
        with engine.connect() as connection:
            for table_name in sorted(present_tables):
                remaining = int(
                    connection.exec_driver_sql(
                        f'SELECT count(*) FROM gmi."{table_name}"'
                    ).scalar_one()
                )
                if remaining:
                    raise FoundationVerificationError("cleanup_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("cleanup_failed") from None


class _SyntheticContextBodyError(RuntimeError):
    pass


def _require_context(session: Session, owner_user_id: UUID) -> None:
    if _session_context_value(session) != str(owner_user_id):
        raise FoundationVerificationError("owner_context_failed")


def _verify_transaction_context(runtime: _RoleSpecificRuntime) -> None:
    session_factory = runtime.factories.authenticated

    try:
        owner = uuid4()
        with session_factory() as session:
            session.begin()
            set_transaction_local_owner_context(session, owner)
            _require_context(session, owner)
            session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("owner_context_failed") from None

    try:
        owner = uuid4()
        with session_factory() as session:
            session.begin()
            before_pid = _session_backend_pid(session)
            set_transaction_local_owner_context(session, owner)
            _require_context(session, owner)
            session.commit()
            if (
                _session_backend_pid(session) != before_pid
                or _session_context_value(session) is not None
            ):
                raise FoundationVerificationError("context_clearing_failed")
            session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("context_clearing_failed") from None

    try:
        owner = uuid4()
        with session_factory() as session:
            session.begin()
            before_pid = _session_backend_pid(session)
            set_transaction_local_owner_context(session, owner)
            _require_context(session, owner)
            session.rollback()
            if (
                _session_backend_pid(session) != before_pid
                or _session_context_value(session) is not None
            ):
                raise FoundationVerificationError("context_clearing_failed")
            session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("context_clearing_failed") from None

    try:
        owner = uuid4()
        exception_pid = 0
        try:
            with PostgresqlAuthenticatedPersistenceUnitOfWork(
                session_factory,
                owner_user_id=owner,
            ) as unit_of_work:
                assert unit_of_work._session is not None
                exception_pid = _session_backend_pid(unit_of_work._session)
                _require_context(unit_of_work._session, owner)
                raise _SyntheticContextBodyError()
        except _SyntheticContextBodyError:
            pass
        else:
            raise FoundationVerificationError("authenticated_uow_failed")
        with session_factory() as session:
            if (
                _session_backend_pid(session) != exception_pid
                or _session_context_value(session) is not None
            ):
                raise FoundationVerificationError("context_clearing_failed")
            session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("authenticated_uow_failed") from None

    try:
        owner = uuid4()
        with session_factory() as session:
            session.begin()
            if _session_context_value(session) is not None:
                raise FoundationVerificationError("context_clearing_failed")
            savepoint = session.begin_nested()
            set_transaction_local_owner_context(session, owner)
            _require_context(session, owner)
            savepoint.rollback()
            if _session_context_value(session) is not None:
                raise FoundationVerificationError("context_clearing_failed")
            session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("context_clearing_failed") from None

    try:
        owner = uuid4()
        failed_pid = 0
        session = session_factory()
        try:
            session.begin()
            failed_pid = _session_backend_pid(session)
            set_transaction_local_owner_context(session, owner)
            _require_context(session, owner)
            try:
                session.execute(text("SELECT 1 / 0"))
            except SQLAlchemyError:
                pass
            else:
                raise FoundationVerificationError("context_clearing_failed")
            session.rollback()
        finally:
            session.close()
        with session_factory() as reused_session:
            if (
                _session_backend_pid(reused_session) != failed_pid
                or _session_context_value(reused_session) is not None
            ):
                raise FoundationVerificationError("context_clearing_failed")
            reused_session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("context_clearing_failed") from None

    try:
        owner_a = uuid4()
        owner_b = uuid4()
        with session_factory() as session_a:
            session_a.begin()
            shared_pid = _session_backend_pid(session_a)
            if _session_context_value(session_a) is not None:
                raise FoundationVerificationError("pool_reuse_failed")
            set_transaction_local_owner_context(session_a, owner_a)
            _require_context(session_a, owner_a)
            session_a.commit()
        with session_factory() as session_b:
            session_b.begin()
            if (
                _session_backend_pid(session_b) != shared_pid
                or _session_context_value(session_b) is not None
            ):
                raise FoundationVerificationError("pool_reuse_failed")
            set_transaction_local_owner_context(session_b, owner_b)
            _require_context(session_b, owner_b)
            if _session_context_value(session_b) == str(owner_a):
                raise FoundationVerificationError("pool_reuse_failed")
            session_b.commit()
        with session_factory() as no_context_session:
            if (
                _session_backend_pid(no_context_session) != shared_pid
                or _session_context_value(no_context_session) is not None
            ):
                raise FoundationVerificationError("pool_reuse_failed")
            no_context_session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("pool_reuse_failed") from None

    try:
        owner = uuid4()
        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            session_factory,
            owner_user_id=owner,
        ) as unit_of_work:
            if unit_of_work.owner_user_id != owner or hasattr(
                type(unit_of_work), "invitations"
            ):
                raise FoundationVerificationError("authenticated_uow_failed")
            assert unit_of_work._session is not None
            _require_context(unit_of_work._session, owner)
            _ = unit_of_work.users
            _ = unit_of_work.external_identities
            _ = unit_of_work.application_sessions
            unit_of_work.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("authenticated_uow_failed") from None


def _cleanup_task_roles(engine: Engine, role_state: _TaskRoleState) -> None:
    expected_names = tuple(
        specification.name for specification in CAPABILITY_ROLE_SPECIFICATIONS
    ) + tuple(principal.name for principal in role_state.principals)
    try:
        with engine.begin() as connection:
            database_name = str(
                connection.exec_driver_sql("SELECT current_database()").scalar_one()
            )
            existing_names = set(
                connection.execute(
                    text(
                        "SELECT rolname FROM pg_catalog.pg_roles "
                        "WHERE rolname = ANY(CAST(:role_names AS text[]))"
                    ),
                    {"role_names": list(expected_names)},
                ).scalars()
            )
            for principal in role_state.principals:
                if (
                    principal.name in existing_names
                    and principal.target in existing_names
                ):
                    connection.exec_driver_sql(
                        f"REVOKE {_quoted_role_name(principal.target)} "
                        f"FROM {_quoted_role_name(principal.name)}"
                    )
                if principal.name in existing_names:
                    connection.exec_driver_sql(
                        f"REVOKE TEMPORARY ON DATABASE "
                        f"{_quoted_role_name(database_name)} FROM "
                        f"{_quoted_role_name(principal.name)}"
                    )
            for membership in reversed(CAPABILITY_ROLE_MEMBERSHIPS):
                if (
                    membership.granted_role in existing_names
                    and membership.member_role in existing_names
                ):
                    connection.exec_driver_sql(
                        f"REVOKE {_quoted_role_name(membership.granted_role)} "
                        f"FROM {_quoted_role_name(membership.member_role)}"
                    )
            for principal in role_state.principals:
                if principal.name in existing_names:
                    connection.exec_driver_sql(
                        f"DROP ROLE {_quoted_role_name(principal.name)}"
                    )
            for specification in reversed(CAPABILITY_ROLE_SPECIFICATIONS):
                if specification.name in existing_names:
                    connection.exec_driver_sql(
                        f"DROP ROLE {_quoted_role_name(specification.name)}"
                    )
        with engine.connect() as connection:
            remaining = int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM pg_catalog.pg_roles "
                        "WHERE rolname = ANY(CAST(:role_names AS text[]))"
                    ),
                    {"role_names": list(expected_names)},
                ).scalar_one()
            )
            if remaining:
                raise FoundationVerificationError("cleanup_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("cleanup_failed") from None
    finally:
        role_state.clear_credentials()


def _alembic_config(connection: Connection | None = None) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.set_section_option("logger_alembic", "level", "WARNING")
    if connection is not None:
        config.attributes["connection"] = connection
    return config


def _assert_revision_graph() -> None:
    scripts = ScriptDirectory.from_config(_alembic_config())
    heads = scripts.get_heads()
    revisions = list(scripts.walk_revisions())
    by_revision = {revision.revision: revision for revision in revisions}
    if (
        heads != [EXPECTED_ALEMBIC_HEAD]
        or len(revisions) != EXPECTED_REVISION_COUNT
        or set(by_revision)
        != {
            EXPECTED_ALEMBIC_ROOT,
            "g16c0002",
            "g16g0003",
            "g16i0004",
            "g16j0005",
            "g16l0006",
            "g16n0007",
            "g16p0008",
            "g16r0009",
            "g16t0010",
            "g16v0011",
            "g17ai0012",
            EXPECTED_ALEMBIC_HEAD,
        }
    ):
        raise FoundationVerificationError("revision_graph_rejected")
    root = by_revision[EXPECTED_ALEMBIC_ROOT]
    account_foundation = by_revision["g16c0002"]
    security_foundation = by_revision["g16g0003"]
    invitation_removal = by_revision["g16i0004"]
    auth_foundation = by_revision["g16j0005"]
    activation_foundation = by_revision["g16l0006"]
    sign_in_foundation = by_revision["g16n0007"]
    eviction_foundation = by_revision["g16p0008"]
    current_session_foundation = by_revision["g16r0009"]
    rotation_foundation = by_revision["g16t0010"]
    own_session_foundation = by_revision["g16v0011"]
    history_foundation = by_revision["g17ai0012"]
    head = by_revision[EXPECTED_ALEMBIC_HEAD]
    if (
        root.down_revision is not None
        or account_foundation.down_revision != EXPECTED_ALEMBIC_ROOT
        or security_foundation.down_revision != "g16c0002"
        or invitation_removal.down_revision != "g16g0003"
        or auth_foundation.down_revision != "g16i0004"
        or activation_foundation.down_revision != "g16j0005"
        or sign_in_foundation.down_revision != "g16l0006"
        or eviction_foundation.down_revision != "g16n0007"
        or current_session_foundation.down_revision != "g16p0008"
        or rotation_foundation.down_revision != "g16r0009"
        or own_session_foundation.down_revision != "g16t0010"
        or history_foundation.down_revision != "g16v0011"
        or head.down_revision != "g17ai0012"
        or any(revision.is_branch_point for revision in revisions)
        or any(revision.is_merge_point for revision in revisions)
    ):
        raise FoundationVerificationError("revision_graph_rejected")


def _schema_exists(connection: Connection, schema_name: str) -> bool:
    return inspect(connection).has_schema(schema_name)


def _version_table_exists(connection: Connection) -> bool:
    return bool(
        connection.exec_driver_sql(
            "SELECT to_regclass('public.gmi_alembic_version') IS NOT NULL"
        ).scalar_one()
    )


def _non_system_schema_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_namespace "
            "WHERE nspname <> 'public' "
            "AND nspname <> 'information_schema' "
            "AND nspname NOT LIKE 'pg_%'"
        )
    )
    return int(value or 0)


def _non_system_relation_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_class AS c "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') "
            "AND n.nspname NOT LIKE 'pg_%' "
            "AND c.relkind IN ('r', 'p', 'v', 'm', 'S', 'f')"
        )
    )
    return int(value or 0)


def _non_system_function_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_proc AS p "
            "JOIN pg_namespace AS n ON n.oid = p.pronamespace "
            "WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') "
            "AND n.nspname NOT LIKE 'pg_%'"
        )
    )
    return int(value or 0)


def _non_system_trigger_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_trigger AS t "
            "JOIN pg_class AS c ON c.oid = t.tgrelid "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE NOT t.tgisinternal "
            "AND n.nspname NOT IN ('pg_catalog', 'information_schema') "
            "AND n.nspname NOT LIKE 'pg_%'"
        )
    )
    return int(value or 0)


def _non_system_policy_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_policy AS p "
            "JOIN pg_class AS c ON c.oid = p.polrelid "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') "
            "AND n.nspname NOT LIKE 'pg_%'"
        )
    )
    return int(value or 0)


def _schema_relation_count(connection: Connection, relkinds: str) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_class AS c "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'gmi' "
            "AND c.relkind = ANY(CAST(:kinds AS char[]))"
        ),
        {"kinds": list(relkinds)},
    )
    return int(value or 0)


def _schema_function_count(connection: Connection) -> int:
    value = connection.exec_driver_sql(
        "SELECT count(*) FROM pg_proc AS p "
        "JOIN pg_namespace AS n ON n.oid = p.pronamespace "
        "WHERE n.nspname = 'gmi'"
    ).scalar_one()
    return int(value)


def _schema_trigger_count(connection: Connection) -> int:
    value = connection.exec_driver_sql(
        "SELECT count(*) FROM pg_trigger AS t "
        "JOIN pg_class AS c ON c.oid = t.tgrelid "
        "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'gmi' AND NOT t.tgisinternal"
    ).scalar_one()
    return int(value)


def _schema_policy_count(connection: Connection) -> int:
    value = connection.exec_driver_sql(
        "SELECT count(*) FROM pg_policy AS p "
        "JOIN pg_class AS c ON c.oid = p.polrelid "
        "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'gmi'"
    ).scalar_one()
    return int(value)


def _schema_column_count(connection: Connection) -> int:
    value = connection.exec_driver_sql(
        "SELECT count(*) FROM pg_attribute AS a "
        "JOIN pg_class AS c ON c.oid = a.attrelid "
        "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'gmi' AND c.relkind IN ('r', 'p') "
        "AND a.attnum > 0 AND NOT a.attisdropped"
    ).scalar_one()
    return int(value)


def _schema_index_count(connection: Connection) -> int:
    value = connection.exec_driver_sql(
        "SELECT count(*) FROM pg_index AS i "
        "JOIN pg_class AS c ON c.oid = i.indrelid "
        "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'gmi'"
    ).scalar_one()
    return int(value)


def _assert_initial_database_empty(connection: Connection) -> None:
    if _schema_exists(connection, "gmi") or _version_table_exists(connection):
        raise FoundationVerificationError("database_not_empty")
    counts = (
        _non_system_schema_count(connection),
        _non_system_relation_count(connection),
        _non_system_function_count(connection),
        _non_system_trigger_count(connection),
        _non_system_policy_count(connection),
    )
    if any(counts):
        raise FoundationVerificationError("database_not_empty")


def _read_server_version(connection: Connection) -> int:
    value = connection.exec_driver_sql("SHOW server_version_num").scalar_one()
    try:
        server_version_num = int(value)
    except (TypeError, ValueError):
        raise FoundationVerificationError("server_version_rejected") from None
    if not is_supported_server_version(server_version_num):
        raise FoundationVerificationError("server_version_rejected")
    return server_version_num


def _run_alembic(connection: Connection, direction: str, revision: str) -> None:
    stage = {"upgrade": Stage.UPGRADE, "downgrade": Stage.ROLLBACK}.get(
        direction, Stage.SETUP
    )
    with collect_diagnostics() as failures:
        try:
            # Alembic recreates its stderr handler on every invocation. Capture
            # the safe driver diagnosis before translating the exception.
            with capture(stage), redirect_stderr(io.StringIO()):
                if direction == "upgrade":
                    command.upgrade(_alembic_config(connection), revision)
                elif direction == "downgrade":
                    command.downgrade(_alembic_config(connection), revision)
                else:
                    raise ValueError("Unknown migration direction.")
        except FoundationVerificationError:
            raise
        except Exception:
            raise FoundationVerificationError(
                "migration_failed", diagnostic=failures[-1] if failures else None
            ) from None


def _configure_schema_owner_database_create(
    engine: Engine,
    role_state: _TaskRoleState,
) -> None:
    try:
        with engine.begin() as connection:
            database_name = str(
                connection.exec_driver_sql("SELECT current_database()").scalar_one()
            )
            connection.exec_driver_sql(
                f"REVOKE TEMPORARY ON DATABASE {_quoted_role_name(database_name)} "
                "FROM PUBLIC"
            )
            for principal in role_state.principals:
                if principal.login_class != "auth":
                    connection.exec_driver_sql(
                        f"GRANT TEMPORARY ON DATABASE "
                        f"{_quoted_role_name(database_name)} TO "
                        f"{_quoted_role_name(principal.name)}"
                    )
            connection.exec_driver_sql(
                f"GRANT CREATE ON DATABASE {_quoted_role_name(database_name)} "
                "TO gmi_schema_owner"
            )
            if _database_privilege_rows(connection, "gmi_schema_owner") != (
                ("CREATE", False),
            ):
                raise FoundationVerificationError("schema_owner_database_create_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "schema_owner_database_create_failed"
        ) from None


def _configure_migration_bootstrap_privileges(
    engine: Engine,
    role_state: _TaskRoleState,
    *,
    enabled: bool,
) -> None:
    migration_name = _principal(role_state, "migration").name
    action = "GRANT" if enabled else "REVOKE"
    connector = "TO" if enabled else "FROM"
    try:
        with engine.begin() as connection:
            database_name = str(
                connection.exec_driver_sql("SELECT current_database()").scalar_one()
            )
            connection.exec_driver_sql(
                f"{action} CREATE ON DATABASE {_quoted_role_name(database_name)} "
                f"{connector} {_quoted_role_name(migration_name)}"
            )
            connection.exec_driver_sql(
                f"{action} CREATE ON SCHEMA public "
                f"{connector} {_quoted_role_name(migration_name)}"
            )
    except Exception:
        raise FoundationVerificationError("migration_failed") from None


def _direct_schema_privileges(
    connection: Connection,
) -> tuple[tuple[str, str, bool], ...]:
    rows = connection.execute(
        text(
            "SELECT COALESCE(grantee.rolname, 'PUBLIC'), privilege_type, "
            "is_grantable FROM pg_catalog.pg_namespace AS namespace "
            "CROSS JOIN LATERAL pg_catalog.aclexplode(COALESCE("
            "namespace.nspacl, pg_catalog.acldefault('n', namespace.nspowner)"
            ")) AS privilege "
            "LEFT JOIN pg_catalog.pg_roles AS grantee "
            "ON grantee.oid = privilege.grantee "
            "WHERE namespace.nspname = 'gmi' "
            "AND (privilege.grantee = 0 OR grantee.rolname = ANY("
            "CAST(:role_names AS text[])))"
        ),
        {
            "role_names": [
                "gmi_authenticated_runtime",
                "gmi_preauth_runtime",
                "gmi_preauth_function_owner",
                "gmi_operator_runtime",
                "gmi_operator_function_owner",
                "gmi_auth_runtime",
                "gmi_auth_function_owner",
            ]
        },
    )
    return tuple(sorted((str(row[0]), str(row[1]), bool(row[2])) for row in rows))


def _direct_table_privileges(
    connection: Connection,
) -> tuple[tuple[str, str, str, bool], ...]:
    rows = connection.execute(
        text(
            "SELECT relation.relname, COALESCE(grantee.rolname, 'PUBLIC'), "
            "privilege_type, is_grantable "
            "FROM pg_catalog.pg_class AS relation "
            "JOIN pg_catalog.pg_namespace AS namespace "
            "ON namespace.oid = relation.relnamespace "
            "CROSS JOIN LATERAL pg_catalog.aclexplode(relation.relacl) "
            "AS privilege "
            "LEFT JOIN pg_catalog.pg_roles AS grantee "
            "ON grantee.oid = privilege.grantee "
            "WHERE namespace.nspname = 'gmi' "
            "AND relation.relname = ANY(CAST(:table_names AS text[])) "
            "AND privilege.grantee <> relation.relowner "
            "AND (privilege.grantee = 0 OR grantee.rolname = ANY("
            "CAST(:role_names AS text[])))"
        ),
        {
            "table_names": list(EXPECTED_DOMAIN_TABLE_NAMES),
            "role_names": [
                "gmi_authenticated_runtime",
                "gmi_preauth_runtime",
                "gmi_preauth_function_owner",
                "gmi_operator_runtime",
                "gmi_operator_function_owner",
                "gmi_auth_runtime",
                "gmi_auth_function_owner",
            ],
        },
    )
    return tuple(
        sorted((str(row[0]), str(row[1]), str(row[2]), bool(row[3])) for row in rows)
    )


def _direct_column_privileges(
    connection: Connection,
) -> tuple[tuple[str, str, str, str, bool], ...]:
    rows = connection.execute(
        text(
            "SELECT relation.relname, attribute.attname, "
            "COALESCE(grantee.rolname, 'PUBLIC'), privilege_type, is_grantable "
            "FROM pg_catalog.pg_attribute AS attribute "
            "JOIN pg_catalog.pg_class AS relation "
            "ON relation.oid = attribute.attrelid "
            "JOIN pg_catalog.pg_namespace AS namespace "
            "ON namespace.oid = relation.relnamespace "
            "CROSS JOIN LATERAL pg_catalog.aclexplode(attribute.attacl) "
            "AS privilege "
            "LEFT JOIN pg_catalog.pg_roles AS grantee "
            "ON grantee.oid = privilege.grantee "
            "WHERE namespace.nspname = 'gmi' "
            "AND relation.relname = ANY(CAST(:table_names AS text[])) "
            "AND attribute.attnum > 0 AND NOT attribute.attisdropped "
            "AND (privilege.grantee = 0 OR grantee.rolname = ANY("
            "CAST(:role_names AS text[])))"
        ),
        {
            "table_names": list(EXPECTED_DOMAIN_TABLE_NAMES),
            "role_names": [
                "gmi_authenticated_runtime",
                "gmi_preauth_runtime",
                "gmi_preauth_function_owner",
                "gmi_operator_runtime",
                "gmi_operator_function_owner",
                "gmi_auth_runtime",
                "gmi_auth_function_owner",
            ],
        },
    )
    return tuple(
        sorted(
            (
                str(row[0]),
                str(row[1]),
                str(row[2]),
                str(row[3]),
                bool(row[4]),
            )
            for row in rows
        )
    )


def _assert_security_ownership_and_grants(
    engine: Engine,
    role_state: _TaskRoleState,
) -> None:
    try:
        with engine.connect() as connection:
            schema_owner = connection.execute(
                text(
                    "SELECT pg_catalog.pg_get_userbyid(nspowner) "
                    "FROM pg_catalog.pg_namespace WHERE nspname = 'gmi'"
                )
            ).scalar_one_or_none()
            table_owners = tuple(
                connection.execute(
                    text(
                        "SELECT relation.relname, "
                        "pg_catalog.pg_get_userbyid(relation.relowner) "
                        "FROM pg_catalog.pg_class AS relation "
                        "JOIN pg_catalog.pg_namespace AS namespace "
                        "ON namespace.oid = relation.relnamespace "
                        "WHERE namespace.nspname = 'gmi' "
                        "AND relation.relname = ANY(CAST(:table_names AS text[])) "
                        "ORDER BY relation.relname"
                    ),
                    {"table_names": list(EXPECTED_DOMAIN_TABLE_NAMES)},
                )
            )
            version_owner = connection.execute(
                text(
                    "SELECT pg_catalog.pg_get_userbyid(relation.relowner) "
                    "FROM pg_catalog.pg_class AS relation "
                    "JOIN pg_catalog.pg_namespace AS namespace "
                    "ON namespace.oid = relation.relnamespace "
                    "WHERE namespace.nspname = 'public' "
                    "AND relation.relname = 'gmi_alembic_version'"
                )
            ).scalar_one_or_none()
            if (
                schema_owner != "gmi_schema_owner"
                or len(table_owners) != EXPECTED_DOMAIN_TABLE_COUNT
                or any(owner != "gmi_schema_owner" for _table, owner in table_owners)
                or version_owner != _principal(role_state, "migration").name
            ):
                raise FoundationVerificationError("object_ownership_alignment_failed")

            version_privileges = tuple(
                sorted(
                    (
                        str(row[0]),
                        bool(row[1]),
                    )
                    for row in connection.execute(
                        text(
                            "SELECT privilege_type, is_grantable "
                            "FROM pg_catalog.pg_class AS relation "
                            "JOIN pg_catalog.pg_namespace AS namespace "
                            "ON namespace.oid = relation.relnamespace "
                            "CROSS JOIN LATERAL pg_catalog.aclexplode("
                            "relation.relacl) AS privilege "
                            "JOIN pg_catalog.pg_roles AS grantee "
                            "ON grantee.oid = privilege.grantee "
                            "WHERE namespace.nspname = 'public' "
                            "AND relation.relname = 'gmi_alembic_version' "
                            "AND grantee.rolname = 'gmi_schema_owner'"
                        )
                    )
                )
            )
            if version_privileges != (
                ("DELETE", False),
                ("INSERT", False),
                ("SELECT", False),
                ("UPDATE", False),
            ):
                raise FoundationVerificationError(
                    "alembic_version_table_privilege_failed"
                )

            expected_schema = tuple(
                sorted(
                    (
                        ("gmi_authenticated_runtime", "USAGE", False),
                        ("gmi_preauth_runtime", "USAGE", False),
                        ("gmi_operator_runtime", "USAGE", False),
                        ("gmi_auth_runtime", "USAGE", False),
                        ("gmi_preauth_function_owner", "CREATE", False),
                        ("gmi_preauth_function_owner", "USAGE", False),
                        ("gmi_operator_function_owner", "CREATE", False),
                        ("gmi_operator_function_owner", "USAGE", False),
                        ("gmi_auth_function_owner", "CREATE", False),
                        ("gmi_auth_function_owner", "USAGE", False),
                    )
                )
            )
            if _direct_schema_privileges(connection) != expected_schema:
                raise FoundationVerificationError("schema_grant_matrix_failed")

            expected_tables = tuple(
                sorted(
                    (
                        *(
                            (table, "gmi_authenticated_runtime", privilege, False)
                            for table in _REPORT_TABLES
                            for privilege in ("SELECT", "INSERT", "DELETE")
                        ),
                        ("users", "gmi_authenticated_runtime", "SELECT", False),
                        (
                            "external_identities",
                            "gmi_authenticated_runtime",
                            "SELECT",
                            False,
                        ),
                        (
                            "oidc_authorization_attempts",
                            "gmi_auth_function_owner",
                            "DELETE",
                            False,
                        ),
                    )
                )
            )
            if _direct_table_privileges(connection) != expected_tables:
                raise FoundationVerificationError("table_column_grant_matrix_failed")

            expected_columns: list[tuple[str, str, str, str, bool]] = []
            expected_columns.extend(
                (
                    "external_identities",
                    column,
                    "gmi_authenticated_runtime",
                    "UPDATE",
                    False,
                )
                for column in ("normalized_email", "email_verified", "last_seen_at")
            )
            expected_columns.extend(
                (
                    "application_sessions",
                    column,
                    "gmi_authenticated_runtime",
                    "SELECT",
                    False,
                )
                for column in (
                    "session_id",
                    "user_id",
                    "created_at",
                    "last_seen_at",
                    "idle_expires_at",
                    "absolute_expires_at",
                    "revoked_at",
                    "safe_client_metadata",
                )
            )
            for table_name, columns in {
                "users": ("user_id", "role", "status", "updated_at", "deleted_at"),
                "external_identities": (
                    "external_identity_id",
                    "user_id",
                    "issuer",
                    "subject",
                ),
                "application_sessions": (
                    "session_id",
                    "user_id",
                    "session_token_hash",
                    "created_at",
                    "last_seen_at",
                    "idle_expires_at",
                    "absolute_expires_at",
                    "revoked_at",
                ),
            }.items():
                expected_columns.extend(
                    (table_name, column, "gmi_preauth_function_owner", "SELECT", False)
                    for column in columns
                )
            expected_columns.extend(
                (
                    "oidc_authorization_attempts",
                    column,
                    "gmi_auth_function_owner",
                    privilege,
                    False,
                )
                for privilege, columns in {
                    "SELECT": (
                        "authorization_attempt_id",
                        "handle_digest",
                        "provider_issuer",
                        "client_identity",
                        "intent",
                        "state_digest",
                        "nonce_digest",
                        "sealed_pkce_verifier",
                        "sealing_key_id",
                        "return_destination",
                        "created_at",
                        "expires_at",
                        "consumed_at",
                        "completed_at",
                        "failed_at",
                        "failure_category",
                        "correlation_id",
                        "activation_user_id",
                        "activation_external_identity_id",
                        "activation_session_id",
                        "activation_replay_digest",
                        "sign_in_user_id",
                        "sign_in_external_identity_id",
                        "sign_in_session_id",
                        "sign_in_replay_digest",
                    ),
                    "INSERT": (
                        "authorization_attempt_id",
                        "handle_digest",
                        "provider_issuer",
                        "client_identity",
                        "intent",
                        "state_digest",
                        "nonce_digest",
                        "sealed_pkce_verifier",
                        "sealing_key_id",
                        "return_destination",
                        "created_at",
                        "expires_at",
                        "correlation_id",
                    ),
                    "UPDATE": (
                        "consumed_at",
                        "completed_at",
                        "failed_at",
                        "failure_category",
                        "activation_user_id",
                        "activation_external_identity_id",
                        "activation_session_id",
                        "activation_replay_digest",
                        "sign_in_user_id",
                        "sign_in_external_identity_id",
                        "sign_in_session_id",
                        "sign_in_replay_digest",
                    ),
                }.items()
                for column in columns
            )
            expected_columns.extend(
                (
                    "security_audit_events",
                    column,
                    "gmi_auth_function_owner",
                    privilege,
                    False,
                )
                for privilege, columns in {
                    "SELECT": (
                        "security_audit_event_id",
                        "occurred_at",
                        "event_name",
                        "outcome",
                        "reason_code",
                        "authorization_attempt_id",
                        "provider_alias",
                        "intent",
                        "correlation_id",
                        "subject_user_id",
                        "external_identity_id",
                        "application_session_id",
                    ),
                    "INSERT": (
                        "security_audit_event_id",
                        "occurred_at",
                        "event_name",
                        "outcome",
                        "reason_code",
                        "authorization_attempt_id",
                        "provider_alias",
                        "intent",
                        "correlation_id",
                        "subject_user_id",
                        "external_identity_id",
                        "application_session_id",
                    ),
                }.items()
                for column in columns
            )
            for table_name, privileges in {
                "users": {
                    "SELECT": (
                        "user_id",
                        "role",
                        "status",
                        "created_at",
                        "updated_at",
                        "deleted_at",
                    ),
                    "INSERT": (
                        "user_id",
                        "role",
                        "status",
                        "created_at",
                        "updated_at",
                        "deleted_at",
                    ),
                    "UPDATE": ("updated_at",),
                },
                "external_identities": {
                    "SELECT": (
                        "external_identity_id",
                        "user_id",
                        "issuer",
                        "subject",
                        "normalized_email",
                        "email_verified",
                        "created_at",
                        "last_seen_at",
                    ),
                    "INSERT": (
                        "external_identity_id",
                        "user_id",
                        "issuer",
                        "subject",
                        "normalized_email",
                        "email_verified",
                        "created_at",
                        "last_seen_at",
                    ),
                    "UPDATE": (
                        "normalized_email",
                        "email_verified",
                        "last_seen_at",
                    ),
                },
                "application_sessions": {
                    "SELECT": (
                        "session_id",
                        "user_id",
                        "session_token_hash",
                        "created_at",
                        "last_seen_at",
                        "idle_expires_at",
                        "absolute_expires_at",
                        "revoked_at",
                        "revocation_reason",
                        "rotation_counter",
                        "safe_client_metadata",
                    ),
                    "INSERT": (
                        "session_id",
                        "user_id",
                        "session_token_hash",
                        "created_at",
                        "last_seen_at",
                        "idle_expires_at",
                        "absolute_expires_at",
                        "revoked_at",
                        "revocation_reason",
                        "rotation_counter",
                        "safe_client_metadata",
                    ),
                    "UPDATE": (
                        "session_token_hash",
                        "last_seen_at",
                        "idle_expires_at",
                        "revoked_at",
                        "revocation_reason",
                        "rotation_counter",
                        "safe_client_metadata",
                    ),
                },
                "authentication_control_state": {
                    "SELECT": (
                        "singleton_id",
                        "registration_enabled",
                        "version",
                        "created_at",
                        "changed_at",
                        "changed_by",
                        "change_reason",
                    ),
                    "UPDATE": ("version",),
                },
            }.items():
                expected_columns.extend(
                    (
                        table_name,
                        column,
                        "gmi_auth_function_owner",
                        privilege,
                        False,
                    )
                    for privilege, columns in privileges.items()
                    for column in columns
                )
            expected_columns.extend(
                (
                    "automatic_reports",
                    column,
                    "gmi_authenticated_runtime",
                    "UPDATE",
                    False,
                )
                for column in _PUBLICATION_RETIREMENT_COLUMNS
            )
            if _direct_column_privileges(connection) != tuple(sorted(expected_columns)):
                raise FoundationVerificationError("table_column_grant_matrix_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("table_column_grant_matrix_failed") from None


_EXPECTED_POLICIES: Final = {
    "rls_users_authenticated_select_own": (
        "users",
        "SELECT",
        "gmi_authenticated_runtime",
    ),
    "rls_users_preauth_function_select": (
        "users",
        "SELECT",
        "gmi_preauth_function_owner",
    ),
    "rls_external_identities_authenticated_select_own": (
        "external_identities",
        "SELECT",
        "gmi_authenticated_runtime",
    ),
    "rls_external_identities_authenticated_update_own": (
        "external_identities",
        "UPDATE",
        "gmi_authenticated_runtime",
    ),
    "rls_external_identities_preauth_function_select": (
        "external_identities",
        "SELECT",
        "gmi_preauth_function_owner",
    ),
    "rls_application_sessions_authenticated_select_own": (
        "application_sessions",
        "SELECT",
        "gmi_authenticated_runtime",
    ),
    "rls_application_sessions_authenticated_update_own": (
        "application_sessions",
        "UPDATE",
        "gmi_authenticated_runtime",
    ),
    "rls_application_sessions_preauth_function_select": (
        "application_sessions",
        "SELECT",
        "gmi_preauth_function_owner",
    ),
    "rls_oidc_authorization_attempts_auth_function_select": (
        "oidc_authorization_attempts",
        "SELECT",
        "gmi_auth_function_owner",
    ),
    "rls_oidc_authorization_attempts_auth_function_insert": (
        "oidc_authorization_attempts",
        "INSERT",
        "gmi_auth_function_owner",
    ),
    "rls_oidc_authorization_attempts_auth_function_update": (
        "oidc_authorization_attempts",
        "UPDATE",
        "gmi_auth_function_owner",
    ),
    "rls_oidc_authorization_attempts_auth_function_delete": (
        "oidc_authorization_attempts",
        "DELETE",
        "gmi_auth_function_owner",
    ),
    "rls_security_audit_events_auth_function_select": (
        "security_audit_events",
        "SELECT",
        "gmi_auth_function_owner",
    ),
    "rls_security_audit_events_auth_function_insert": (
        "security_audit_events",
        "INSERT",
        "gmi_auth_function_owner",
    ),
    "rls_users_auth_function_select": (
        "users",
        "SELECT",
        "gmi_auth_function_owner",
    ),
    "rls_users_auth_function_insert": (
        "users",
        "INSERT",
        "gmi_auth_function_owner",
    ),
    "rls_users_auth_function_update": (
        "users",
        "UPDATE",
        "gmi_auth_function_owner",
    ),
    "rls_external_identities_auth_function_select": (
        "external_identities",
        "SELECT",
        "gmi_auth_function_owner",
    ),
    "rls_external_identities_auth_function_insert": (
        "external_identities",
        "INSERT",
        "gmi_auth_function_owner",
    ),
    "rls_external_identities_auth_function_update": (
        "external_identities",
        "UPDATE",
        "gmi_auth_function_owner",
    ),
    "rls_application_sessions_auth_function_select": (
        "application_sessions",
        "SELECT",
        "gmi_auth_function_owner",
    ),
    "rls_application_sessions_auth_function_insert": (
        "application_sessions",
        "INSERT",
        "gmi_auth_function_owner",
    ),
    "rls_application_sessions_auth_function_update": (
        "application_sessions",
        "UPDATE",
        "gmi_auth_function_owner",
    ),
    "rls_authentication_control_state_auth_function_select": (
        "authentication_control_state",
        "SELECT",
        "gmi_auth_function_owner",
    ),
    "rls_authentication_control_state_auth_function_update": (
        "authentication_control_state",
        "UPDATE",
        "gmi_auth_function_owner",
    ),
}


def _is_owner_expression(expression: str | None) -> bool:
    if expression is None:
        return False
    compact = "".join(expression.split()).replace("pg_catalog.", "")
    return all(
        fragment in compact
        for fragment in (
            "user_id",
            "NULLIF(",
            "current_setting('app.current_user_id'",
            "true",
            "::uuid",
        )
    )


def _assert_rls_and_function_catalog(engine: Engine) -> None:
    try:
        with engine.connect() as connection:
            flags = tuple(
                connection.execute(
                    text(
                        "SELECT relation.relname, relation.relrowsecurity, "
                        "relation.relforcerowsecurity "
                        "FROM pg_catalog.pg_class AS relation "
                        "JOIN pg_catalog.pg_namespace AS namespace "
                        "ON namespace.oid = relation.relnamespace "
                        "WHERE namespace.nspname = 'gmi' "
                        "AND relation.relname = ANY(CAST(:table_names AS text[])) "
                        "ORDER BY relation.relname"
                    ),
                    {"table_names": list(EXPECTED_DOMAIN_TABLE_NAMES)},
                )
            )
            if len(flags) != 8 or any(tuple(row[1:]) != (True, True) for row in flags):
                raise FoundationVerificationError("rls_enable_force_failed")

            policies = tuple(
                connection.execute(
                    text(
                        "SELECT tablename, policyname, permissive, roles, cmd, "
                        "qual, with_check FROM pg_catalog.pg_policies "
                        "WHERE schemaname = 'gmi' ORDER BY policyname"
                    )
                )
            )
            if len(policies) != 32:
                raise FoundationVerificationError("rls_policy_matrix_failed")
            _assert_report_security(connection)
            for table, name, permissive, roles, command_name, using, check in policies:
                if table in _REPORT_TABLES:
                    # Independently checked above, including INSERT-only WITH CHECK.
                    continue
                expected = _EXPECTED_POLICIES.get(str(name))
                if (
                    expected is None
                    or expected != (str(table), str(command_name), str(roles[0]))
                    or str(permissive) != "PERMISSIVE"
                    or len(roles) != 1
                ):
                    raise FoundationVerificationError("rls_policy_matrix_failed")
                preauth_policy = str(name).endswith("preauth_function_select")
                auth_policy = str(roles[0]) == "gmi_auth_function_owner"
                if preauth_policy:
                    if str(using).strip("() ") != "true" or check is not None:
                        raise FoundationVerificationError("rls_policy_matrix_failed")
                elif auth_policy:
                    if str(command_name) in {"SELECT", "DELETE"}:
                        if str(using).strip("() ") != "true" or check is not None:
                            raise FoundationVerificationError(
                                "rls_policy_matrix_failed"
                            )
                    elif str(command_name) == "INSERT":
                        if using is not None or str(check).strip("() ") != "true":
                            raise FoundationVerificationError(
                                "rls_policy_matrix_failed"
                            )
                    elif (
                        str(command_name) != "UPDATE"
                        or str(using).strip("() ") != "true"
                        or str(check).strip("() ") != "true"
                    ):
                        raise FoundationVerificationError("rls_policy_matrix_failed")
                elif not _is_owner_expression(cast(str | None, using)):
                    raise FoundationVerificationError("rls_policy_matrix_failed")
                elif str(command_name) == "UPDATE":
                    if not _is_owner_expression(cast(str | None, check)):
                        raise FoundationVerificationError("rls_policy_matrix_failed")
                elif check is not None:
                    raise FoundationVerificationError("rls_policy_matrix_failed")

            functions = tuple(
                connection.execute(
                    text(
                        "SELECT proc.proname, "
                        "pg_catalog.oidvectortypes(proc.proargtypes), "
                        "pg_catalog.pg_get_function_result(proc.oid), owner.rolname, "
                        "language.lanname, proc.provolatile, proc.proparallel, "
                        "proc.proisstrict, "
                        "proc.prosecdef, proc.proleakproof, proc.proconfig "
                        "FROM pg_catalog.pg_proc AS proc "
                        "JOIN pg_catalog.pg_namespace AS namespace "
                        "ON namespace.oid = proc.pronamespace "
                        "JOIN pg_catalog.pg_roles AS owner "
                        "ON owner.oid = proc.proowner "
                        "JOIN pg_catalog.pg_language AS language "
                        "ON language.oid = proc.prolang "
                        "WHERE namespace.nspname = 'gmi' ORDER BY proc.proname"
                    )
                )
            )
            expected_arguments = {
                "lock_automatic_report_owner": "uuid",
                "preauth_resolve_external_identity": "text, text",
                "preauth_resolve_application_session": "bytea",
                "create_oidc_authorization_attempt": (
                    "uuid, bytea, text, text, text, bytea, bytea, bytea, text, "
                    "text, timestamp with time zone, timestamp with time zone, uuid, "
                    "uuid, uuid"
                ),
                "consume_oidc_authorization_attempt": (
                    "bytea, bytea, timestamp with time zone, uuid, uuid"
                ),
                "record_oidc_authorization_attempt_failure": (
                    "uuid, text, timestamp with time zone, uuid, uuid"
                ),
                "cleanup_oidc_authorization_attempts": (
                    "timestamp with time zone, integer"
                ),
                "activate_verified_self_registered_account": (
                    "uuid, text, text, bigint, bigint, bigint, uuid, uuid, uuid, "
                    "bytea, bytea, jsonb, timestamp with time zone, uuid, uuid, "
                    "uuid, uuid, uuid"
                ),
                "sign_in_existing_binding_and_issue_application_session": (
                    "uuid, text, text, bigint, bigint, bigint, bigint, uuid, "
                    "uuid, uuid, bytea, bytea, jsonb, timestamp with time zone, "
                    "uuid, uuid, uuid, uuid"
                ),
                "touch_current_application_session": (
                    "uuid, uuid, bytea, bigint, timestamp with time zone, uuid, uuid"
                ),
                "revoke_current_application_session": (
                    "uuid, uuid, bytea, bigint, timestamp with time zone, uuid, uuid"
                ),
                "rotate_application_session": (
                    "uuid, uuid, bytea, bytea, bigint, bigint, jsonb, "
                    "timestamp with time zone, uuid, uuid"
                ),
                "revoke_one_other_own_application_session": (
                    "uuid, uuid, bytea, uuid, bigint, timestamp with time zone, "
                    "uuid, uuid"
                ),
                "revoke_all_application_sessions": (
                    "uuid, uuid, bytea, bigint, timestamp with time zone, uuid, uuid"
                ),
            }
            expected_result_fragments = {
                "lock_automatic_report_owner": ("boolean",),
                "preauth_resolve_external_identity": (
                    "external_identity_id uuid",
                    "user_deleted_at timestamp with time zone",
                ),
                "preauth_resolve_application_session": (
                    "session_id uuid",
                    "user_deleted_at timestamp with time zone",
                ),
                "create_oidc_authorization_attempt": (
                    "authorization_attempt_id uuid",
                    "replayed boolean",
                ),
                "consume_oidc_authorization_attempt": (
                    "outcome text",
                    "sealed_pkce_verifier bytea",
                    "consumed_at timestamp with time zone",
                ),
                "record_oidc_authorization_attempt_failure": (
                    "outcome text",
                    "failed_at timestamp with time zone",
                    "replayed boolean",
                ),
                "cleanup_oidc_authorization_attempts": ("deleted_count integer",),
                "activate_verified_self_registered_account": (
                    "outcome text",
                    "authorization_attempt_id uuid",
                    "user_id uuid",
                    "external_identity_id uuid",
                    "session_id uuid",
                    "activated_at timestamp with time zone",
                    "session_created_at timestamp with time zone",
                    "idle_expires_at timestamp with time zone",
                    "absolute_expires_at timestamp with time zone",
                    "replayed boolean",
                ),
                "sign_in_existing_binding_and_issue_application_session": (
                    "outcome text",
                    "authorization_attempt_id uuid",
                    "user_id uuid",
                    "external_identity_id uuid",
                    "session_id uuid",
                    "signed_in_at timestamp with time zone",
                    "session_created_at timestamp with time zone",
                    "idle_expires_at timestamp with time zone",
                    "absolute_expires_at timestamp with time zone",
                    "replayed boolean",
                ),
                "touch_current_application_session": (
                    "outcome text",
                    "user_id uuid",
                    "session_id uuid",
                    "last_seen_at timestamp with time zone",
                    "idle_expires_at timestamp with time zone",
                    "timestamps_updated boolean",
                ),
                "revoke_current_application_session": (
                    "outcome text",
                    "user_id uuid",
                    "session_id uuid",
                    "revoked_at timestamp with time zone",
                    "revocation_reason text",
                ),
                "rotate_application_session": (
                    "outcome text",
                    "user_id uuid",
                    "session_id uuid",
                    "last_seen_at timestamp with time zone",
                    "idle_expires_at timestamp with time zone",
                    "absolute_expires_at timestamp with time zone",
                    "rotation_counter integer",
                ),
                "revoke_one_other_own_application_session": (
                    "outcome text",
                    "user_id uuid",
                    "session_id uuid",
                    "revoked_at timestamp with time zone",
                    "revocation_reason text",
                ),
                "revoke_all_application_sessions": (
                    "outcome text",
                    "user_id uuid",
                    "revoked_at timestamp with time zone",
                    "revoked_count integer",
                ),
            }
            if len(functions) != 14:
                raise FoundationVerificationError("preauth_function_contracts_failed")
            for row in functions:
                name = str(row[0])
                is_preauth = name.startswith("preauth_")
                expected_owner = (
                    "gmi_preauth_function_owner"
                    if is_preauth
                    else "gmi_auth_function_owner"
                )
                expected_language = "sql" if is_preauth else "plpgsql"
                expected_volatility = "s" if is_preauth else "v"
                expected_strict = name not in (
                    "create_oidc_authorization_attempt",
                    "lock_automatic_report_owner",
                )
                if (
                    expected_arguments.get(name) != str(row[1])
                    or not all(
                        fragment in str(row[2])
                        for fragment in expected_result_fragments.get(name, ())
                    )
                    or row[3] != expected_owner
                    or tuple(row[4:10])
                    != (
                        expected_language,
                        expected_volatility,
                        "u",
                        expected_strict,
                        True,
                        False,
                    )
                    or row[10] != ["search_path=pg_catalog, gmi, pg_temp"]
                ):
                    raise FoundationVerificationError(
                        "preauth_function_contracts_failed"
                    )

            execute_rows = tuple(
                sorted(
                    (str(row[0]), str(row[1]), bool(row[2]))
                    for row in connection.execute(
                        text(
                            "SELECT proc.proname, COALESCE(grantee.rolname, 'PUBLIC'), "
                            "privilege.is_grantable "
                            "FROM pg_catalog.pg_proc AS proc "
                            "JOIN pg_catalog.pg_namespace AS namespace "
                            "ON namespace.oid = proc.pronamespace "
                            "CROSS JOIN LATERAL pg_catalog.aclexplode(COALESCE("
                            "proc.proacl, pg_catalog.acldefault('f', proc.proowner)"
                            ")) AS privilege "
                            "LEFT JOIN pg_catalog.pg_roles AS grantee "
                            "ON grantee.oid = privilege.grantee "
                            "WHERE namespace.nspname = 'gmi' "
                            "AND (privilege.grantee = 0 OR grantee.rolname = ANY("
                            "CAST(:role_names AS text[])))"
                        ),
                        {
                            "role_names": [
                                "gmi_authenticated_runtime",
                                "gmi_preauth_runtime",
                                "gmi_operator_runtime",
                                "gmi_auth_runtime",
                            ]
                        },
                    )
                )
            )
            expected_execute = tuple(
                sorted(
                    (
                        name,
                        (
                            "gmi_authenticated_runtime"
                            if name == "lock_automatic_report_owner"
                            else (
                                "gmi_preauth_runtime"
                                if name.startswith("preauth_")
                                else "gmi_auth_runtime"
                            )
                        ),
                        False,
                    )
                    for name in expected_arguments
                )
            )
            if execute_rows != expected_execute:
                raise FoundationVerificationError("preauth_execute_boundary_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("preauth_function_contracts_failed") from None


def _auth_attempt_parameters(
    seed: int, created_at: datetime, intent: str
) -> dict[str, Any]:
    return {
        "authorization_attempt_id": uuid4(),
        "handle_digest": bytes([seed]) * 32,
        "provider_issuer": "https://synthetic-issuer.example.invalid/",
        "client_identity": "synthetic-client",
        "intent": intent,
        "state_digest": bytes([seed + 20]) * 32,
        "nonce_digest": bytes([seed + 40]) * 32,
        "sealed_pkce_verifier": bytes([1]) + bytes([seed + 60]) * 60,
        "sealing_key_id": f"key_{seed}",
        "return_destination": "home",
        "created_at": created_at,
        "expires_at": created_at + timedelta(minutes=8),
        "correlation_id": uuid4(),
        "authorization_started_event_id": uuid4(),
        "self_registration_started_event_id": (
            uuid4() if intent == "sign_up" else None
        ),
    }


def _create_auth_attempt(
    runtime: _RoleSpecificRuntime,
    parameters: dict[str, Any],
) -> bool:
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        result = unit.gateway.create_oidc_authorization_attempt(**parameters)
        unit.commit()
    return bool(result.replayed)


def _expect_auth_create_conflict(
    runtime: _RoleSpecificRuntime,
    parameters: dict[str, Any],
) -> None:
    try:
        _create_auth_attempt(runtime, parameters)
    except PersistenceConflictError:
        return
    raise FoundationVerificationError("repository_transition_failed")


def _expect_auth_downgrade_rejected(
    engine: Engine,
    migration_engine: Engine,
) -> None:
    try:
        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16i0004")
    except FoundationVerificationError:
        with engine.connect() as connection:
            if (
                _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,)
                or tuple(sorted(inspect(connection).get_table_names(schema="gmi")))
                != EXPECTED_DOMAIN_TABLE_NAMES
                or _schema_function_count(connection) != 14
                or _schema_policy_count(connection) != 32
            ):
                raise FoundationVerificationError("migration_failed") from None
        return
    raise FoundationVerificationError("migration_failed")


def _verify_authdb1_persistence(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
    role_state: _TaskRoleState,
) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        for table_name in EXPECTED_DOMAIN_TABLE_NAMES:
            with runtime.factories.auth() as session:
                try:
                    session.execute(text(f'SELECT count(*) FROM gmi."{table_name}"'))
                except SQLAlchemyError:
                    session.rollback()
                else:
                    session.rollback()
                    raise FoundationVerificationError("session_family_failed")

        signup = _auth_attempt_parameters(1, now, "sign_up")
        if _create_auth_attempt(runtime, signup):
            raise FoundationVerificationError("repository_round_trip_failed")
        if not _create_auth_attempt(runtime, signup):
            raise FoundationVerificationError("repository_round_trip_failed")
        divergent = dict(signup)
        divergent["client_identity"] = "divergent-client"
        _expect_auth_create_conflict(runtime, divergent)

        collision_fields = (
            "authorization_attempt_id",
            "handle_digest",
            "state_digest",
            "nonce_digest",
            "authorization_started_event_id",
        )
        for offset, field_name in enumerate(collision_fields, start=10):
            collision = _auth_attempt_parameters(offset, now, "sign_in")
            collision[field_name] = signup[field_name]
            _expect_auth_create_conflict(runtime, collision)
        envelope_collision = _auth_attempt_parameters(16, now, "sign_in")
        envelope_collision["sealing_key_id"] = signup["sealing_key_id"]
        envelope_collision["sealed_pkce_verifier"] = (
            signup["sealed_pkce_verifier"][:13]
            + envelope_collision["sealed_pkce_verifier"][13:]
        )
        _expect_auth_create_conflict(runtime, envelope_collision)

        with runtime.factories.auth() as session:
            session.begin()
            session.execute(text("SET LOCAL search_path = pg_temp"))
            gateway = PostgresqlAuthPersistenceGateway(session, lambda: None)
            poisoned_path_result = gateway.consume_oidc_authorization_attempt(
                handle_digest=b"x" * 32,
                state_digest=b"w" * 32,
                observed_at=now,
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            session.rollback()
        if poisoned_path_result.outcome != "unavailable":
            raise FoundationVerificationError("search_path_poisoning_resistance_failed")

        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            missing = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=b"z" * 32,
                state_digest=b"y" * 32,
                observed_at=now,
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            unit.commit()
        if missing.outcome != "unavailable":
            raise FoundationVerificationError("repository_transition_failed")

        state_mismatch = _auth_attempt_parameters(17, now, "sign_in")
        _create_auth_attempt(runtime, state_mismatch)
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            mismatch_result = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=state_mismatch["handle_digest"],
                state_digest=b"v" * 32,
                observed_at=now + timedelta(minutes=1),
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            unit.commit()
        if mismatch_result.outcome != "unavailable":
            raise FoundationVerificationError("repository_transition_failed")

        future_attempt = _auth_attempt_parameters(
            18,
            now + timedelta(hours=1),
            "sign_in",
        )
        _create_auth_attempt(runtime, future_attempt)
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            premature_result = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=future_attempt["handle_digest"],
                state_digest=future_attempt["state_digest"],
                observed_at=now,
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            unit.commit()
        if premature_result.outcome != "unavailable":
            raise FoundationVerificationError("repository_transition_failed")
        with engine.connect() as connection:
            future_state = connection.execute(
                select(
                    OidcAuthorizationAttemptRow.failed_at,
                    OidcAuthorizationAttemptRow.failure_category,
                ).where(
                    OidcAuthorizationAttemptRow.authorization_attempt_id
                    == future_attempt["authorization_attempt_id"]
                )
            ).one()
        if future_state != (None, None):
            raise FoundationVerificationError("repository_transition_failed")

        concurrent = _auth_attempt_parameters(2, now, "sign_in")
        _create_auth_attempt(runtime, concurrent)
        start = Event()

        def consume_worker() -> str:
            start.wait()
            with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
                result = unit.gateway.consume_oidc_authorization_attempt(
                    handle_digest=concurrent["handle_digest"],
                    state_digest=concurrent["state_digest"],
                    observed_at=now + timedelta(minutes=1),
                    audit_event_id=uuid4(),
                    correlation_id=uuid4(),
                )
                unit.commit()
            return str(result.outcome)

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = tuple(executor.submit(consume_worker) for _ in range(2))
            start.set()
            outcomes = sorted(future.result() for future in futures)
        if outcomes != ["consumed", "unavailable"]:
            raise FoundationVerificationError("concurrent_session_mutation_failed")

        replay_attempt = _auth_attempt_parameters(19, now, "sign_up")
        _create_auth_attempt(runtime, replay_attempt)
        replay_event_id = uuid4()
        replay_correlation_id = uuid4()
        consume_arguments = {
            "handle_digest": replay_attempt["handle_digest"],
            "state_digest": replay_attempt["state_digest"],
            "observed_at": now + timedelta(minutes=1),
            "audit_event_id": replay_event_id,
            "correlation_id": replay_correlation_id,
        }
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            first_consume = unit.gateway.consume_oidc_authorization_attempt(
                **consume_arguments
            )
            unit.commit()
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            replayed_consume = unit.gateway.consume_oidc_authorization_attempt(
                **consume_arguments
            )
            unit.commit()
        if (
            first_consume.outcome != "consumed"
            or replayed_consume.outcome != "unavailable"
            or replayed_consume.authorization_attempt_id is not None
        ):
            raise FoundationVerificationError("repository_transition_failed")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.oidc_authorization_attempts "
                    "SET completed_at = :completed_at, "
                    "activation_user_id = :activation_user_id, "
                    "activation_external_identity_id = :activation_identity_id, "
                    "activation_session_id = :activation_session_id, "
                    "activation_replay_digest = :activation_replay_digest "
                    "WHERE authorization_attempt_id = :attempt_id"
                ),
                {
                    "completed_at": now + timedelta(minutes=2),
                    "activation_user_id": uuid4(),
                    "activation_identity_id": uuid4(),
                    "activation_session_id": uuid4(),
                    "activation_replay_digest": b"r" * 32,
                    "attempt_id": replay_attempt["authorization_attempt_id"],
                },
            )
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            completed_result = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=replay_attempt["handle_digest"],
                state_digest=replay_attempt["state_digest"],
                observed_at=now + timedelta(minutes=3),
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            unit.commit()
        if completed_result.outcome != "unavailable":
            raise FoundationVerificationError("repository_transition_failed")

        failure = _auth_attempt_parameters(3, now, "operator_step_up")
        _create_auth_attempt(runtime, failure)
        consumed_event_id = uuid4()
        consumed_correlation = uuid4()
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            consumed = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=failure["handle_digest"],
                state_digest=failure["state_digest"],
                observed_at=now + timedelta(minutes=1),
                audit_event_id=consumed_event_id,
                correlation_id=consumed_correlation,
            )
            unit.commit()
        if consumed.outcome != "consumed":
            raise FoundationVerificationError("repository_transition_failed")
        failure_event_id = uuid4()
        failure_correlation = uuid4()
        failure_observed = now + timedelta(minutes=2)
        failure_arguments = {
            "authorization_attempt_id": failure["authorization_attempt_id"],
            "failure_category": "provider_rejected",
            "observed_at": failure_observed,
            "audit_event_id": failure_event_id,
            "correlation_id": failure_correlation,
        }
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            recorded = unit.gateway.record_oidc_authorization_attempt_failure(
                **failure_arguments
            )
            unit.commit()
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            replay = unit.gateway.record_oidc_authorization_attempt_failure(
                **failure_arguments
            )
            unit.commit()
        if (
            recorded.outcome != "failed"
            or recorded.replayed
            or replay.outcome != "failed"
            or not replay.replayed
        ):
            raise FoundationVerificationError("repository_transition_failed")
        divergent_failure = dict(failure_arguments)
        divergent_failure["correlation_id"] = uuid4()
        try:
            with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
                unit.gateway.record_oidc_authorization_attempt_failure(
                    **divergent_failure
                )
        except PersistenceConflictError:
            pass
        else:
            raise FoundationVerificationError("repository_transition_failed")

        expired = _auth_attempt_parameters(4, now - timedelta(days=3), "sign_in")
        _create_auth_attempt(runtime, expired)
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            unavailable = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=expired["handle_digest"],
                state_digest=expired["state_digest"],
                observed_at=now,
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            unit.commit()
        if unavailable.outcome != "unavailable":
            raise FoundationVerificationError("repository_transition_failed")
        with engine.connect() as connection:
            terminal_categories = tuple(
                connection.execute(
                    select(
                        OidcAuthorizationAttemptRow.authorization_attempt_id,
                        OidcAuthorizationAttemptRow.failure_category,
                    ).where(
                        OidcAuthorizationAttemptRow.authorization_attempt_id.in_(
                            (
                                state_mismatch["authorization_attempt_id"],
                                expired["authorization_attempt_id"],
                            )
                        )
                    )
                )
            )
        terminal_category_by_id = {
            cast(UUID, row[0]): cast(str, row[1]) for row in terminal_categories
        }
        if terminal_category_by_id != {
            state_mismatch["authorization_attempt_id"]: "state_mismatch",
            expired["authorization_attempt_id"]: "expired",
        }:
            raise FoundationVerificationError("repository_transition_failed")

        try:
            with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
                unit.gateway.cleanup_oidc_authorization_attempts(
                    observed_at=now,
                    max_rows=501,
                )
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError("repository_transition_failed")

        cleanup_completed = _auth_attempt_parameters(
            40,
            now - timedelta(days=4),
            "sign_up",
        )
        cleanup_failed = _auth_attempt_parameters(
            41,
            now - timedelta(days=4),
            "operator_step_up",
        )
        cleanup_pending = _auth_attempt_parameters(
            42,
            now - timedelta(days=4),
            "sign_in",
        )
        cleanup_expired = _auth_attempt_parameters(
            43,
            now - timedelta(days=3),
            "sign_in",
        )
        cleanup_unexpired = _auth_attempt_parameters(44, now, "sign_in")
        cleanup_attempts = (
            cleanup_completed,
            cleanup_failed,
            cleanup_pending,
            cleanup_expired,
            cleanup_unexpired,
        )
        for cleanup_attempt in cleanup_attempts:
            _create_auth_attempt(runtime, cleanup_attempt)

        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            completed_consume = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=cleanup_completed["handle_digest"],
                state_digest=cleanup_completed["state_digest"],
                observed_at=cleanup_completed["created_at"] + timedelta(minutes=1),
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            unit.commit()
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            failed_consume = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=cleanup_failed["handle_digest"],
                state_digest=cleanup_failed["state_digest"],
                observed_at=cleanup_failed["created_at"] + timedelta(minutes=1),
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            unit.commit()
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            pending_consume = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=cleanup_pending["handle_digest"],
                state_digest=cleanup_pending["state_digest"],
                observed_at=cleanup_pending["created_at"] + timedelta(minutes=1),
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            unit.commit()
        if (
            completed_consume.outcome != "consumed"
            or failed_consume.outcome != "consumed"
            or pending_consume.outcome != "consumed"
        ):
            raise FoundationVerificationError("repository_transition_failed")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.oidc_authorization_attempts "
                    "SET completed_at = :completed_at, "
                    "activation_user_id = :activation_user_id, "
                    "activation_external_identity_id = :activation_identity_id, "
                    "activation_session_id = :activation_session_id, "
                    "activation_replay_digest = :activation_replay_digest "
                    "WHERE authorization_attempt_id = :attempt_id"
                ),
                {
                    "completed_at": now - timedelta(hours=2),
                    "activation_user_id": uuid4(),
                    "activation_identity_id": uuid4(),
                    "activation_session_id": uuid4(),
                    "activation_replay_digest": b"c" * 32,
                    "attempt_id": cleanup_completed["authorization_attempt_id"],
                },
            )
        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            cleanup_failure_result = (
                unit.gateway.record_oidc_authorization_attempt_failure(
                    authorization_attempt_id=cleanup_failed["authorization_attempt_id"],
                    failure_category="provider_unavailable",
                    observed_at=now - timedelta(days=2),
                    audit_event_id=uuid4(),
                    correlation_id=uuid4(),
                )
            )
            unit.commit()
        if cleanup_failure_result.outcome != "failed":
            raise FoundationVerificationError("repository_transition_failed")

        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            cleanup = unit.gateway.cleanup_oidc_authorization_attempts(
                observed_at=now,
                max_rows=1,
            )
            unit.commit()
        if cleanup.deleted_count != 1:
            raise FoundationVerificationError("repository_transition_failed")

        eligible_attempt_ids = {
            cleanup_completed["authorization_attempt_id"],
            cleanup_failed["authorization_attempt_id"],
            cleanup_pending["authorization_attempt_id"],
            cleanup_expired["authorization_attempt_id"],
        }
        with engine.connect() as connection:
            remaining_eligible_ids = tuple(
                connection.execute(
                    select(OidcAuthorizationAttemptRow.authorization_attempt_id).where(
                        OidcAuthorizationAttemptRow.authorization_attempt_id.in_(
                            eligible_attempt_ids
                        )
                    )
                ).scalars()
            )
        if len(remaining_eligible_ids) != 3:
            raise FoundationVerificationError("repository_transition_failed")

        lock_connection = engine.connect()
        lock_transaction = lock_connection.begin()
        try:
            locked_attempt_id = remaining_eligible_ids[0]
            lock_connection.execute(
                select(OidcAuthorizationAttemptRow.authorization_attempt_id)
                .where(
                    OidcAuthorizationAttemptRow.authorization_attempt_id
                    == locked_attempt_id
                )
                .with_for_update()
            ).one()
            with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
                unlocked_cleanup = unit.gateway.cleanup_oidc_authorization_attempts(
                    observed_at=now,
                    max_rows=500,
                )
                unit.commit()
            if unlocked_cleanup.deleted_count != 2:
                raise FoundationVerificationError("concurrent_session_mutation_failed")
            with engine.connect() as observer:
                if (
                    observer.execute(
                        select(func.count())
                        .select_from(OidcAuthorizationAttemptRow)
                        .where(
                            OidcAuthorizationAttemptRow.authorization_attempt_id
                            == locked_attempt_id
                        )
                    ).scalar_one()
                    != 1
                ):
                    raise FoundationVerificationError(
                        "concurrent_session_mutation_failed"
                    )
        finally:
            lock_transaction.rollback()
            lock_connection.close()

        with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
            locked_cleanup = unit.gateway.cleanup_oidc_authorization_attempts(
                observed_at=now,
                max_rows=500,
            )
            unit.commit()
        if locked_cleanup.deleted_count != 1:
            raise FoundationVerificationError("concurrent_session_mutation_failed")

        with engine.connect() as connection:
            remaining_eligible_count = connection.execute(
                select(func.count())
                .select_from(OidcAuthorizationAttemptRow)
                .where(
                    OidcAuthorizationAttemptRow.authorization_attempt_id.in_(
                        eligible_attempt_ids
                    )
                )
            ).scalar_one()
            unexpired_count = connection.execute(
                select(func.count())
                .select_from(OidcAuthorizationAttemptRow)
                .where(
                    OidcAuthorizationAttemptRow.authorization_attempt_id
                    == cleanup_unexpired["authorization_attempt_id"]
                )
            ).scalar_one()
            surviving_start_events = connection.execute(
                select(func.count())
                .select_from(SecurityAuditEventRow)
                .where(
                    SecurityAuditEventRow.security_audit_event_id.in_(
                        tuple(
                            attempt["authorization_started_event_id"]
                            for attempt in cleanup_attempts
                        )
                    )
                )
            ).scalar_one()
        if (
            remaining_eligible_count != 0
            or unexpired_count != 1
            or surviving_start_events != len(cleanup_attempts)
        ):
            raise FoundationVerificationError("repository_transition_failed")

        coordinated_cleanup_attempts = tuple(
            _auth_attempt_parameters(seed, now - timedelta(days=3), "sign_in")
            for seed in (50, 51)
        )
        for coordinated_attempt in coordinated_cleanup_attempts:
            _create_auth_attempt(runtime, coordinated_attempt)
        cleanup_start = Event()

        def cleanup_worker() -> int:
            cleanup_start.wait()
            with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
                worker_result = unit.gateway.cleanup_oidc_authorization_attempts(
                    observed_at=now,
                    max_rows=1,
                )
                unit.commit()
            return int(worker_result.deleted_count)

        with ThreadPoolExecutor(max_workers=2) as executor:
            cleanup_futures = tuple(executor.submit(cleanup_worker) for _ in range(2))
            cleanup_start.set()
            cleanup_counts = sorted(future.result() for future in cleanup_futures)
        if cleanup_counts != [1, 1]:
            raise FoundationVerificationError("concurrent_session_mutation_failed")
        with engine.connect() as connection:
            if (
                connection.execute(
                    select(func.count())
                    .select_from(OidcAuthorizationAttemptRow)
                    .where(
                        OidcAuthorizationAttemptRow.authorization_attempt_id.in_(
                            tuple(
                                attempt["authorization_attempt_id"]
                                for attempt in coordinated_cleanup_attempts
                            )
                        )
                    )
                ).scalar_one()
                != 0
            ):
                raise FoundationVerificationError("concurrent_session_mutation_failed")

        with engine.connect() as connection:
            event_counts: dict[str, int] = {
                str(row[0]): int(row[1])
                for row in connection.execute(
                    text(
                        "SELECT event_name, count(*) FROM gmi.security_audit_events "
                        "GROUP BY event_name"
                    )
                )
            }
            if (
                int(event_counts.get("oidc_authorization_started", 0)) < 4
                or int(event_counts.get("self_registration_started", 0)) != 3
                or int(event_counts.get("oidc_authorization_consumed", 0)) < 2
                or int(event_counts.get("oidc_callback_failed", 0)) < 2
            ):
                raise FoundationVerificationError("repository_round_trip_failed")

        _expect_auth_downgrade_rejected(engine, migration_engine)
        with engine.begin() as connection:
            connection.execute(delete(SecurityAuditEventRow))
        attempt_only = _auth_attempt_parameters(6, now, "sign_in")
        _create_auth_attempt(runtime, attempt_only)
        with engine.begin() as connection:
            connection.execute(delete(SecurityAuditEventRow))
        _expect_auth_downgrade_rejected(engine, migration_engine)
        with engine.begin() as connection:
            connection.execute(delete(OidcAuthorizationAttemptRow))
            connection.execute(
                text(
                    "INSERT INTO gmi.security_audit_events ("
                    "security_audit_event_id, occurred_at, event_name, outcome, "
                    "reason_code, authorization_attempt_id, provider_alias, intent, "
                    "correlation_id) VALUES ("
                    ":event_id, :observed_at, 'oidc_callback_failed', 'rejected', "
                    "'callback_rejected', NULL, 'auth0', NULL, :correlation_id)"
                ),
                {
                    "event_id": uuid4(),
                    "observed_at": now,
                    "correlation_id": uuid4(),
                },
            )
        _expect_auth_downgrade_rejected(engine, migration_engine)
        with engine.begin() as connection:
            connection.execute(delete(SecurityAuditEventRow))
            connection.exec_driver_sql(
                "CREATE VIEW gmi.g16k_dependency_probe AS "
                "SELECT authorization_attempt_id FROM gmi.oidc_authorization_attempts"
            )
        _expect_auth_downgrade_rejected(engine, migration_engine)
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP VIEW gmi.g16k_dependency_probe")

        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16i0004")
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("repository_transition_failed") from None


def _consumed_activation_attempt(
    runtime: _RoleSpecificRuntime,
    *,
    seed: int,
    now: datetime,
    intent: str = "sign_up",
) -> dict[str, Any]:
    parameters = _auth_attempt_parameters(seed, now, intent)
    if _create_auth_attempt(runtime, parameters):
        raise FoundationVerificationError("verified_activation_failed")
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        consumed = unit.gateway.consume_oidc_authorization_attempt(
            handle_digest=parameters["handle_digest"],
            state_digest=parameters["state_digest"],
            observed_at=now + timedelta(minutes=1),
            audit_event_id=uuid4(),
            correlation_id=uuid4(),
        )
        unit.commit()
    if consumed.outcome != "consumed":
        raise FoundationVerificationError("verified_activation_failed")
    return parameters


def _activation_request(
    attempt: dict[str, Any],
    *,
    seed: int,
    observed_at: datetime,
    provider_subject: str | None = None,
    normalized_email: str | None = None,
    identity_lock_key: int | None = None,
    email_lock_key: int | None = None,
    session_lock_key: int | None = None,
) -> VerifiedSelfRegistrationActivationRequest:
    return VerifiedSelfRegistrationActivationRequest(
        authorization_attempt_id=cast(UUID, attempt["authorization_attempt_id"]),
        provider_subject=provider_subject or f"synthetic-subject-{seed}",
        normalized_email=normalized_email or f"synthetic-{seed}@example.invalid",
        identity_lock_key=identity_lock_key or 100_000 + seed * 3,
        email_lock_key=email_lock_key or 100_001 + seed * 3,
        session_lock_key=session_lock_key or 100_002 + seed * 3,
        user_id=uuid4(),
        external_identity_id=uuid4(),
        session_id=uuid4(),
        session_token_hash=seed.to_bytes(4, "big") * 8,
        activation_replay_digest=(seed + 1_000).to_bytes(4, "big") * 8,
        safe_client_metadata={
            "client_kind": "browser",
            "browser_family": "other",
            "operating_system_family": "other",
        },
        observed_at=observed_at,
        self_registration_completed_event_id=uuid4(),
        account_activated_event_id=uuid4(),
        session_issued_event_id=uuid4(),
        self_registration_failed_event_id=uuid4(),
        correlation_id=uuid4(),
    )


def _activate(
    runtime: _RoleSpecificRuntime,
    request: VerifiedSelfRegistrationActivationRequest,
) -> tuple[str, bool]:
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        result = unit.gateway.activate_verified_self_registered_account(request)
        unit.commit()
    return (str(result.outcome), bool(result.replayed))


def _activation_category(engine: Engine, attempt_id: UUID) -> str | None:
    with engine.connect() as connection:
        value = connection.scalar(
            select(OidcAuthorizationAttemptRow.failure_category).where(
                OidcAuthorizationAttemptRow.authorization_attempt_id == attempt_id
            )
        )
    return None if value is None else str(value)


def _reset_registration_control(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.authentication_control_state "
                "SET registration_enabled = true, version = 1, "
                "changed_at = created_at, changed_by = NULL, change_reason = NULL "
                "WHERE singleton_id = 1"
            )
        )


def _cleanup_activation_state(engine: Engine) -> None:
    try:
        with engine.begin() as connection:
            connection.execute(delete(SecurityAuditEventRow))
            connection.execute(delete(ApplicationSessionRow))
            connection.execute(delete(ExternalIdentityRow))
            connection.execute(delete(UserRow))
            connection.execute(delete(OidcAuthorizationAttemptRow))
        with engine.connect() as connection:
            counts = tuple(
                int(connection.scalar(select(func.count()).select_from(row_type)) or 0)
                for row_type in (
                    SecurityAuditEventRow,
                    ApplicationSessionRow,
                    ExternalIdentityRow,
                    UserRow,
                    OidcAuthorizationAttemptRow,
                )
            )
        if any(counts):
            raise FoundationVerificationError("verified_activation_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("verified_activation_failed") from None


def _expect_activation_conflict(
    runtime: _RoleSpecificRuntime,
    request: VerifiedSelfRegistrationActivationRequest,
) -> None:
    try:
        _activate(runtime, request)
    except PersistenceConflictError:
        return
    raise FoundationVerificationError("verified_activation_failed")


def _expect_g16m_downgrade_rejected(
    engine: Engine,
    migration_engine: Engine,
) -> None:
    try:
        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16j0005")
    except FoundationVerificationError:
        with engine.connect() as connection:
            if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,):
                raise FoundationVerificationError(
                    "verified_activation_failed"
                ) from None
        return
    raise FoundationVerificationError("verified_activation_failed")


def _concurrent_activation_results(
    runtime: _RoleSpecificRuntime,
    requests: tuple[
        VerifiedSelfRegistrationActivationRequest,
        VerifiedSelfRegistrationActivationRequest,
    ],
) -> tuple[tuple[str, bool], tuple[str, bool]]:
    start = Event()

    def worker(request: VerifiedSelfRegistrationActivationRequest) -> tuple[str, bool]:
        if not start.wait(timeout=10):
            raise FoundationVerificationError("verified_activation_failed")
        return _activate(runtime, request)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = tuple(executor.submit(worker, request) for request in requests)
        start.set()
        results = tuple(future.result(timeout=20) for future in futures)
    return cast(tuple[tuple[str, bool], tuple[str, bool]], tuple(sorted(results)))


def _verify_authdb2a_activation(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
    role_state: _TaskRoleState,
) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        _cleanup_activation_state(engine)
        _reset_registration_control(engine)

        success_attempt = _consumed_activation_attempt(runtime, seed=100, now=now)
        success_request = _activation_request(
            success_attempt,
            seed=100,
            observed_at=now + timedelta(minutes=2),
        )
        if _activate(runtime, success_request) != ("activated", False):
            raise FoundationVerificationError("verified_activation_failed")
        with Session(engine) as session:
            user_row = session.execute(
                select(UserRow).where(UserRow.user_id == success_request.user_id)
            ).scalar_one()
            identity_row = session.execute(
                select(ExternalIdentityRow).where(
                    ExternalIdentityRow.external_identity_id
                    == success_request.external_identity_id
                )
            ).scalar_one()
            session_row = session.execute(
                select(ApplicationSessionRow).where(
                    ApplicationSessionRow.session_id == success_request.session_id
                )
            ).scalar_one()
            attempt_row = session.execute(
                select(OidcAuthorizationAttemptRow).where(
                    OidcAuthorizationAttemptRow.authorization_attempt_id
                    == success_request.authorization_attempt_id
                )
            ).scalar_one()
            success_audits = tuple(
                session.execute(
                    select(SecurityAuditEventRow.event_name).where(
                        SecurityAuditEventRow.authorization_attempt_id
                        == success_request.authorization_attempt_id,
                        SecurityAuditEventRow.event_name.in_(
                            (
                                "self_registration_completed",
                                "account_activated",
                                "session_issued",
                            )
                        ),
                    )
                ).scalars()
            )
        if (
            user_row.role != "user"
            or user_row.status != "active"
            or user_row.created_at != success_request.observed_at
            or user_row.updated_at != success_request.observed_at
            or user_row.deleted_at is not None
            or identity_row.user_id != success_request.user_id
            or identity_row.issuer != success_attempt["provider_issuer"]
            or identity_row.subject != success_request.provider_subject
            or identity_row.normalized_email != success_request.normalized_email
            or not identity_row.email_verified
            or session_row.user_id != success_request.user_id
            or session_row.session_token_hash != success_request.session_token_hash
            or session_row.idle_expires_at
            != success_request.observed_at + timedelta(hours=12)
            or session_row.absolute_expires_at
            != success_request.observed_at + timedelta(days=30)
            or session_row.rotation_counter != 0
            or attempt_row.completed_at != success_request.observed_at
            or attempt_row.activation_replay_digest
            != success_request.activation_replay_digest
            or set(success_audits)
            != {"self_registration_completed", "account_activated", "session_issued"}
        ):
            raise FoundationVerificationError("verified_activation_failed")
        if _activate(runtime, success_request) != ("activated", True):
            raise FoundationVerificationError("verified_activation_failed")
        _expect_activation_conflict(
            runtime,
            replace(success_request, activation_replay_digest=b"d" * 32),
        )

        with runtime.factories.auth() as session:
            session.begin()
            session.execute(text("SET LOCAL search_path = pg_temp"))
            poisoned = PostgresqlAuthPersistenceGateway(
                session, lambda: None
            ).activate_verified_self_registered_account(success_request)
            session.rollback()
        if poisoned.outcome != "activated" or not poisoned.replayed:
            raise FoundationVerificationError("verified_activation_failed")

        for seed, intent in ((101, "sign_in"), (102, "operator_step_up")):
            attempt = _consumed_activation_attempt(
                runtime, seed=seed, now=now, intent=intent
            )
            request = _activation_request(
                attempt, seed=seed, observed_at=now + timedelta(minutes=2)
            )
            if _activate(runtime, request) != ("unavailable", False):
                raise FoundationVerificationError("verified_activation_failed")
            if _activation_category(engine, request.authorization_attempt_id) != (
                "activation_intent_rejected"
            ):
                raise FoundationVerificationError("verified_activation_failed")

        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.authentication_control_state "
                    "SET registration_enabled = false, version = 2, "
                    "changed_at = :changed_at, changed_by = :changed_by, "
                    "change_reason = 'verification pause' WHERE singleton_id = 1"
                ),
                {"changed_at": now + timedelta(minutes=1), "changed_by": uuid4()},
            )
        paused_attempt = _consumed_activation_attempt(runtime, seed=103, now=now)
        paused_request = _activation_request(
            paused_attempt, seed=103, observed_at=now + timedelta(minutes=2)
        )
        if _activate(runtime, paused_request) != ("unavailable", False):
            raise FoundationVerificationError("verified_activation_failed")
        if _activation_category(engine, paused_request.authorization_attempt_id) != (
            "registration_paused"
        ):
            raise FoundationVerificationError("verified_activation_failed")
        if _activate(runtime, paused_request) != ("unavailable", True):
            raise FoundationVerificationError("verified_activation_failed")
        _expect_activation_conflict(
            runtime,
            replace(paused_request, activation_replay_digest=b"p" * 32),
        )
        _reset_registration_control(engine)

        identity_attempt = _consumed_activation_attempt(runtime, seed=104, now=now)
        identity_request = _activation_request(
            identity_attempt,
            seed=104,
            observed_at=now + timedelta(minutes=2),
            provider_subject=success_request.provider_subject,
        )
        if _activate(runtime, identity_request) != ("unavailable", False):
            raise FoundationVerificationError("verified_activation_failed")
        if _activation_category(engine, identity_request.authorization_attempt_id) != (
            "identity_conflict"
        ):
            raise FoundationVerificationError("verified_activation_failed")

        email_attempt = _consumed_activation_attempt(runtime, seed=105, now=now)
        email_request = _activation_request(
            email_attempt,
            seed=105,
            observed_at=now + timedelta(minutes=2),
            normalized_email=success_request.normalized_email,
        )
        if _activate(runtime, email_request) != ("unavailable", False):
            raise FoundationVerificationError("verified_activation_failed")
        if _activation_category(engine, email_request.authorization_attempt_id) != (
            "normalized_email_conflict"
        ):
            raise FoundationVerificationError("verified_activation_failed")

        for seed, status in (
            (106, "disabled"),
            (107, "deletion_pending"),
            (108, "deleted"),
        ):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE gmi.users SET status = CAST(:status AS text), "
                        "deleted_at = CASE WHEN CAST(:status AS text) = 'deleted' "
                        "THEN :changed_at ELSE NULL END "
                        "WHERE user_id = :user_id"
                    ),
                    {
                        "status": status,
                        "changed_at": now + timedelta(minutes=2),
                        "user_id": success_request.user_id,
                    },
                )
            attempt = _consumed_activation_attempt(runtime, seed=seed, now=now)
            request = _activation_request(
                attempt,
                seed=seed,
                observed_at=now + timedelta(minutes=2),
                provider_subject=success_request.provider_subject,
            )
            if _activate(runtime, request) != ("unavailable", False):
                raise FoundationVerificationError("verified_activation_failed")
            if _activation_category(engine, request.authorization_attempt_id) != (
                "account_unavailable"
            ):
                raise FoundationVerificationError("verified_activation_failed")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.users SET status = 'active', deleted_at = NULL "
                    "WHERE user_id = :user_id"
                ),
                {"user_id": success_request.user_id},
            )

        for seed, mutation in (
            (109, {"session_id": success_request.session_id}),
            (110, {"session_token_hash": success_request.session_token_hash}),
        ):
            attempt = _consumed_activation_attempt(runtime, seed=seed, now=now)
            request = replace(
                _activation_request(
                    attempt, seed=seed, observed_at=now + timedelta(minutes=2)
                ),
                **mutation,
            )
            if _activate(runtime, request) != ("unavailable", False):
                raise FoundationVerificationError("verified_activation_failed")
            if _activation_category(engine, request.authorization_attempt_id) != (
                "session_issuance_conflict"
            ):
                raise FoundationVerificationError("verified_activation_failed")

        collision_attempt = _consumed_activation_attempt(runtime, seed=111, now=now)
        collision_request = replace(
            _activation_request(
                collision_attempt,
                seed=111,
                observed_at=now + timedelta(minutes=2),
            ),
            user_id=success_request.user_id,
        )
        _expect_activation_conflict(runtime, collision_request)
        with engine.connect() as connection:
            if (
                connection.scalar(
                    select(func.count()).select_from(ApplicationSessionRow)
                )
                != 1
            ):
                raise FoundationVerificationError("verified_activation_failed")

        late_attempt = _consumed_activation_attempt(runtime, seed=112, now=now)
        late_request = _activation_request(
            late_attempt,
            seed=112,
            observed_at=now + timedelta(minutes=20),
        )
        try:
            _activate(runtime, late_request)
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError("verified_activation_failed")
        if (
            _activation_category(engine, late_request.authorization_attempt_id)
            is not None
        ):
            raise FoundationVerificationError("verified_activation_failed")

        _expect_g16m_downgrade_rejected(engine, migration_engine)
        _cleanup_activation_state(engine)
        _reset_registration_control(engine)

        same_attempt = _consumed_activation_attempt(runtime, seed=113, now=now)
        same_attempt_request = _activation_request(
            same_attempt,
            seed=113,
            observed_at=now + timedelta(minutes=2),
        )
        if _concurrent_activation_results(
            runtime, (same_attempt_request, same_attempt_request)
        ) != (("activated", False), ("activated", True)):
            raise FoundationVerificationError("verified_activation_failed")
        _cleanup_activation_state(engine)

        same_email_attempts = (
            _consumed_activation_attempt(runtime, seed=114, now=now),
            _consumed_activation_attempt(runtime, seed=115, now=now),
        )
        same_email_requests = tuple(
            _activation_request(
                attempt,
                seed=seed,
                observed_at=now + timedelta(minutes=2),
                normalized_email="shared-email@example.invalid",
                email_lock_key=200_001,
            )
            for seed, attempt in zip((114, 115), same_email_attempts, strict=True)
        )
        if _concurrent_activation_results(
            runtime,
            cast(
                tuple[
                    VerifiedSelfRegistrationActivationRequest,
                    VerifiedSelfRegistrationActivationRequest,
                ],
                same_email_requests,
            ),
        ) != (("activated", False), ("unavailable", False)):
            raise FoundationVerificationError("verified_activation_failed")
        if sorted(
            filter(
                None,
                (
                    _activation_category(engine, request.authorization_attempt_id)
                    for request in same_email_requests
                ),
            )
        ) != ["normalized_email_conflict"]:
            raise FoundationVerificationError("verified_activation_failed")
        _cleanup_activation_state(engine)

        same_subject_attempts = (
            _consumed_activation_attempt(runtime, seed=116, now=now),
            _consumed_activation_attempt(runtime, seed=117, now=now),
        )
        same_subject_requests = tuple(
            _activation_request(
                attempt,
                seed=seed,
                observed_at=now + timedelta(minutes=2),
                provider_subject="shared-subject",
                identity_lock_key=200_002,
            )
            for seed, attempt in zip((116, 117), same_subject_attempts, strict=True)
        )
        if _concurrent_activation_results(
            runtime,
            cast(
                tuple[
                    VerifiedSelfRegistrationActivationRequest,
                    VerifiedSelfRegistrationActivationRequest,
                ],
                same_subject_requests,
            ),
        ) != (("activated", False), ("unavailable", False)):
            raise FoundationVerificationError("verified_activation_failed")
        if sorted(
            filter(
                None,
                (
                    _activation_category(engine, request.authorization_attempt_id)
                    for request in same_subject_requests
                ),
            )
        ) != ["identity_conflict"]:
            raise FoundationVerificationError("verified_activation_failed")
        _cleanup_activation_state(engine)

        same_digest_attempts = (
            _consumed_activation_attempt(runtime, seed=118, now=now),
            _consumed_activation_attempt(runtime, seed=119, now=now),
        )
        same_digest_requests = tuple(
            replace(
                _activation_request(
                    attempt,
                    seed=seed,
                    observed_at=now + timedelta(minutes=2),
                    session_lock_key=200_003,
                ),
                session_token_hash=b"s" * 32,
            )
            for seed, attempt in zip((118, 119), same_digest_attempts, strict=True)
        )
        if _concurrent_activation_results(
            runtime,
            cast(
                tuple[
                    VerifiedSelfRegistrationActivationRequest,
                    VerifiedSelfRegistrationActivationRequest,
                ],
                same_digest_requests,
            ),
        ) != (("activated", False), ("unavailable", False)):
            raise FoundationVerificationError("verified_activation_failed")
        if sorted(
            filter(
                None,
                (
                    _activation_category(engine, request.authorization_attempt_id)
                    for request in same_digest_requests
                ),
            )
        ) != ["session_issuance_conflict"]:
            raise FoundationVerificationError("verified_activation_failed")
        _cleanup_activation_state(engine)

        advisory_attempts = (
            _consumed_activation_attempt(runtime, seed=120, now=now),
            _consumed_activation_attempt(runtime, seed=121, now=now),
        )
        advisory_requests = tuple(
            _activation_request(
                attempt,
                seed=seed,
                observed_at=now + timedelta(minutes=2),
                identity_lock_key=200_004,
                email_lock_key=200_005,
                session_lock_key=200_006,
            )
            for seed, attempt in zip((120, 121), advisory_attempts, strict=True)
        )
        if _concurrent_activation_results(
            runtime,
            cast(
                tuple[
                    VerifiedSelfRegistrationActivationRequest,
                    VerifiedSelfRegistrationActivationRequest,
                ],
                advisory_requests,
            ),
        ) != (("activated", False), ("activated", False)):
            raise FoundationVerificationError("verified_activation_failed")

        identity_collision_attempt = _consumed_activation_attempt(
            runtime, seed=122, now=now
        )
        identity_collision_request = replace(
            _activation_request(
                identity_collision_attempt,
                seed=122,
                observed_at=now + timedelta(minutes=2),
            ),
            external_identity_id=advisory_requests[0].external_identity_id,
        )
        _expect_activation_conflict(runtime, identity_collision_request)
        event_collision_attempt = _consumed_activation_attempt(
            runtime, seed=123, now=now
        )
        event_collision_request = replace(
            _activation_request(
                event_collision_attempt,
                seed=123,
                observed_at=now + timedelta(minutes=2),
            ),
            self_registration_completed_event_id=(
                advisory_requests[0].self_registration_completed_event_id
            ),
        )
        _expect_activation_conflict(runtime, event_collision_request)
        with engine.connect() as connection:
            collision_rows = tuple(
                int(
                    connection.scalar(
                        select(func.count())
                        .select_from(row_type)
                        .where(
                            row_type.user_id.in_(
                                (
                                    identity_collision_request.user_id,
                                    event_collision_request.user_id,
                                )
                            )
                        )
                    )
                    or 0
                )
                for row_type in (UserRow, ExternalIdentityRow, ApplicationSessionRow)
            )
        if any(collision_rows):
            raise FoundationVerificationError("verified_activation_failed")
        _cleanup_activation_state(engine)

        paused_race_attempt = _consumed_activation_attempt(runtime, seed=124, now=now)
        paused_race_request = _activation_request(
            paused_race_attempt,
            seed=124,
            observed_at=now + timedelta(minutes=2),
        )
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "SELECT pg_catalog.pg_advisory_xact_lock(1196247297, 1)"
            )
            connection.execute(
                text(
                    "UPDATE gmi.authentication_control_state "
                    "SET registration_enabled = false, version = 2, "
                    "changed_at = :changed_at, changed_by = :changed_by, "
                    "change_reason = 'verification race' WHERE singleton_id = 1"
                ),
                {"changed_at": now + timedelta(minutes=1), "changed_by": uuid4()},
            )
        if _activate(runtime, paused_race_request) != ("unavailable", False):
            raise FoundationVerificationError("verified_activation_failed")
        if (
            _activation_category(engine, paused_race_request.authorization_attempt_id)
            != "registration_paused"
        ):
            raise FoundationVerificationError("verified_activation_failed")
        _expect_g16m_downgrade_rejected(engine, migration_engine)
        _cleanup_activation_state(engine)
        _reset_registration_control(engine)

        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.authentication_control_state "
                    "SET registration_enabled = false, version = 2, "
                    "changed_at = :changed_at, changed_by = :changed_by, "
                    "change_reason = 'verification control' WHERE singleton_id = 1"
                ),
                {"changed_at": now + timedelta(minutes=1), "changed_by": uuid4()},
            )
        _expect_g16m_downgrade_rejected(engine, migration_engine)
        _reset_registration_control(engine)

        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16j0005")
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)

        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE VIEW gmi.g16m_dependency_probe AS "
                "SELECT singleton_id FROM gmi.authentication_control_state"
            )
        _expect_g16m_downgrade_rejected(engine, migration_engine)
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP VIEW gmi.g16m_dependency_probe")
        _cleanup_activation_state(engine)
        _reset_registration_control(engine)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("verified_activation_failed") from None


def _seed_sign_in_identity(
    engine: Engine,
    *,
    seed: int,
    now: datetime,
    role: str = "user",
    status: str = "active",
    normalized_email: str | None = None,
    last_seen_at: datetime | None = None,
) -> tuple[UUID, UUID]:
    user_id = uuid4()
    identity_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            cast(Table, UserRow.__table__).insert(),
            {
                "user_id": user_id,
                "role": role,
                "status": status,
                "created_at": now,
                "updated_at": now,
                "deleted_at": now if status == "deleted" else None,
            },
        )
        connection.execute(
            cast(Table, ExternalIdentityRow.__table__).insert(),
            {
                "external_identity_id": identity_id,
                "user_id": user_id,
                "issuer": "https://synthetic-issuer.example.invalid/",
                "subject": f"synthetic-existing-subject-{seed}",
                "normalized_email": (
                    normalized_email or f"existing-{seed}@example.invalid"
                ),
                "email_verified": True,
                "created_at": now,
                "last_seen_at": last_seen_at or now,
            },
        )
    return user_id, identity_id


def _sign_in_request(
    attempt: dict[str, Any],
    *,
    seed: int,
    observed_at: datetime,
    user_id: UUID,
    identity_id: UUID,
    provider_subject: str | None = None,
    normalized_email: str | None = None,
    session_id: UUID | None = None,
    session_token_hash: bytes | None = None,
) -> ExistingBindingSignInSessionRequest:
    return ExistingBindingSignInSessionRequest(
        authorization_attempt_id=cast(UUID, attempt["authorization_attempt_id"]),
        provider_subject=(provider_subject or f"synthetic-existing-subject-{seed}"),
        normalized_email=(normalized_email or f"existing-{seed}@example.invalid"),
        identity_lock_key=300_000 + seed * 4,
        email_lock_key=300_001 + seed * 4,
        user_session_set_lock_key=300_002 + seed * 4,
        session_digest_lock_key=300_003 + seed * 4,
        expected_external_identity_id=identity_id,
        expected_user_id=user_id,
        session_id=session_id or uuid4(),
        session_token_hash=(
            session_token_hash or (seed + 2_000).to_bytes(4, "big") * 8
        ),
        sign_in_replay_digest=(seed + 4_000).to_bytes(4, "big") * 8,
        safe_client_metadata={
            "client_kind": "browser",
            "browser_family": "other",
            "operating_system_family": "other",
        },
        observed_at=observed_at,
        login_succeeded_event_id=uuid4(),
        session_issued_event_id=uuid4(),
        terminal_event_id=uuid4(),
        correlation_id=uuid4(),
    )


def _sign_in(
    runtime: _RoleSpecificRuntime,
    request: ExistingBindingSignInSessionRequest,
) -> tuple[str, bool]:
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        result = unit.gateway.sign_in_existing_binding_and_issue_application_session(
            request
        )
        unit.commit()
    return (str(result.outcome), bool(result.replayed))


def _sign_in_category(engine: Engine, attempt_id: UUID) -> str | None:
    with engine.connect() as connection:
        value = connection.scalar(
            select(OidcAuthorizationAttemptRow.failure_category).where(
                OidcAuthorizationAttemptRow.authorization_attempt_id == attempt_id
            )
        )
    return None if value is None else str(value)


def _expect_sign_in_conflict(
    runtime: _RoleSpecificRuntime,
    request: ExistingBindingSignInSessionRequest,
) -> None:
    try:
        _sign_in(runtime, request)
    except PersistenceConflictError:
        return
    raise FoundationVerificationError("existing_binding_sign_in_failed")


def _seed_sign_in_session(
    engine: Engine,
    *,
    user_id: UUID,
    now: datetime,
    token_seed: int,
    revoked: bool = False,
    idle_delta: timedelta = timedelta(hours=12),
    future_state: bool = False,
) -> tuple[UUID, bytes]:
    session_id = uuid4()
    token_hash = (token_seed + 8_000).to_bytes(4, "big") * 8
    created_at = now + timedelta(minutes=1) if future_state else now
    with engine.begin() as connection:
        connection.execute(
            cast(Table, ApplicationSessionRow.__table__).insert(),
            {
                "session_id": session_id,
                "user_id": user_id,
                "session_token_hash": token_hash,
                "created_at": created_at,
                "last_seen_at": created_at,
                "idle_expires_at": created_at + idle_delta,
                "absolute_expires_at": created_at + timedelta(days=30),
                "revoked_at": created_at if revoked else None,
                "revocation_reason": "synthetic-revocation" if revoked else None,
                "rotation_counter": 0,
                "safe_client_metadata": {"client_kind": "browser"},
            },
        )
    return session_id, token_hash


def _touch_current_session(
    runtime: _RoleSpecificRuntime,
    request: CurrentApplicationSessionTouchRequest,
) -> tuple[str, datetime | None, datetime | None, bool]:
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        result = unit.gateway.touch_current_application_session(request)
        unit.commit()
    return (
        str(result.outcome),
        result.last_seen_at,
        result.idle_expires_at,
        bool(result.timestamps_updated),
    )


def _revoke_current_session(
    runtime: _RoleSpecificRuntime,
    request: CurrentApplicationSessionRevocationRequest,
) -> tuple[str, datetime | None, str | None]:
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        result = unit.gateway.revoke_current_application_session(request)
        unit.commit()
    return (str(result.outcome), result.revoked_at, result.revocation_reason)


def _rotation_request(
    *,
    user_id: UUID,
    session_id: UUID,
    old_digest: bytes,
    new_digest: bytes,
    observed_at: datetime,
    user_lock_key: int,
    digest_lock_key: int,
    event_id: UUID | None = None,
) -> ApplicationSessionRotationRequest:
    return ApplicationSessionRotationRequest(
        expected_user_id=user_id,
        current_session_id=session_id,
        current_session_token_hash=old_digest,
        new_session_token_hash=new_digest,
        user_session_set_lock_key=user_lock_key,
        new_session_digest_lock_key=digest_lock_key,
        safe_client_metadata={
            "client_kind": "browser",
            "browser_family": "other",
            "operating_system_family": "other",
        },
        observed_at=observed_at,
        session_rotated_event_id=event_id or uuid4(),
        correlation_id=uuid4(),
    )


def _rotate_application_session(
    runtime: _RoleSpecificRuntime,
    request: ApplicationSessionRotationRequest,
) -> tuple[
    str,
    UUID | None,
    UUID | None,
    datetime | None,
    datetime | None,
    datetime | None,
    int | None,
]:
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        result = unit.gateway.rotate_application_session(request)
        unit.commit()
    return (
        str(result.outcome),
        result.user_id,
        result.session_id,
        result.last_seen_at,
        result.idle_expires_at,
        result.absolute_expires_at,
        result.rotation_counter,
    )


def _resolve_session(
    runtime: _RoleSpecificRuntime,
    digest: bytes,
) -> PreAuthApplicationSessionProjection | None:
    with PostgresqlPreAuthPersistenceUnitOfWork(
        runtime.factories.pre_auth
    ) as unit_of_work:
        return unit_of_work.resolver.resolve_application_session(digest)


def _expect_rotation_conflict(
    runtime: _RoleSpecificRuntime,
    request: ApplicationSessionRotationRequest,
) -> None:
    try:
        _rotate_application_session(runtime, request)
    except PersistenceConflictError:
        return
    raise FoundationVerificationError("application_session_rotation_failed")


def _current_session_touch_request(
    *,
    user_id: UUID,
    session_id: UUID,
    token_hash: bytes,
    lock_key: int,
    observed_at: datetime,
    event_id: UUID | None = None,
) -> CurrentApplicationSessionTouchRequest:
    return CurrentApplicationSessionTouchRequest(
        expected_user_id=user_id,
        current_session_id=session_id,
        current_session_token_hash=token_hash,
        user_session_set_lock_key=lock_key,
        observed_at=observed_at,
        session_touched_event_id=event_id or uuid4(),
        correlation_id=uuid4(),
    )


def _current_session_revocation_request(
    *,
    user_id: UUID,
    session_id: UUID,
    token_hash: bytes,
    lock_key: int,
    observed_at: datetime,
    event_id: UUID | None = None,
) -> CurrentApplicationSessionRevocationRequest:
    return CurrentApplicationSessionRevocationRequest(
        expected_user_id=user_id,
        current_session_id=session_id,
        current_session_token_hash=token_hash,
        user_session_set_lock_key=lock_key,
        observed_at=observed_at,
        session_revoked_event_id=event_id or uuid4(),
        correlation_id=uuid4(),
    )


def _expect_g16s_downgrade_rejected(
    engine: Engine,
    migration_engine: Engine,
) -> None:
    category: FailureCategory = "current_session_lifecycle_failed"
    try:
        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16p0008")
    except FoundationVerificationError:
        with engine.connect() as connection:
            if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,):
                raise FoundationVerificationError(category) from None
        return
    raise FoundationVerificationError(category)


def _verify_current_session_migration_guards(
    engine: Engine,
    migration_engine: Engine,
    role_state: _TaskRoleState,
) -> None:
    category: FailureCategory = "current_session_lifecycle_failed"
    touch_signature = (
        "gmi.touch_current_application_session("
        "uuid,uuid,bytea,bigint,timestamptz,uuid,uuid)"
    )
    try:
        _cleanup_activation_state(engine)

        # Runtime EXECUTE drift is rejected before any destructive downgrade.
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql(
                f"REVOKE EXECUTE ON FUNCTION {touch_signature} FROM gmi_auth_runtime"
            )
        _expect_g16s_downgrade_rejected(engine, migration_engine)
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql(
                f"GRANT EXECUTE ON FUNCTION {touch_signature} TO gmi_auth_runtime"
            )

        # An unexpected overload is catalog drift, not a compatibility alias.
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql(
                "CREATE FUNCTION gmi.touch_current_application_session(uuid) "
                "RETURNS text LANGUAGE sql IMMUTABLE STRICT "
                "SET search_path = pg_catalog, gmi, pg_temp "
                "AS 'SELECT ''unexpected'''"
            )
            connection.exec_driver_sql(
                "REVOKE EXECUTE ON FUNCTION "
                "gmi.touch_current_application_session(uuid) FROM PUBLIC"
            )
        _expect_g16s_downgrade_rejected(engine, migration_engine)
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql(
                "DROP FUNCTION gmi.touch_current_application_session(uuid) RESTRICT"
            )

        # A dependent object is rejected even though no lifecycle row exists.
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql(
                "CREATE VIEW gmi.g16s_dependency_probe AS SELECT outcome FROM "
                "gmi.touch_current_application_session("
                "NULL::uuid, NULL::uuid, NULL::bytea, NULL::bigint, "
                "NULL::timestamptz, NULL::uuid, NULL::uuid)"
            )
        _expect_g16s_downgrade_rejected(engine, migration_engine)
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql("DROP VIEW gmi.g16s_dependency_probe RESTRICT")

        # Provider-constraint drift is independently rejected and restored exactly.
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql(
                "ALTER TABLE gmi.security_audit_events DROP CONSTRAINT "
                "ck_security_audit_events_provider RESTRICT"
            )
        _expect_g16s_downgrade_rejected(engine, migration_engine)
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql(
                "ALTER TABLE gmi.security_audit_events ADD CONSTRAINT "
                "ck_security_audit_events_provider "
                "CHECK (provider_alias = 'auth0')"
            )

        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None


def _verify_current_session_state_matrix(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "current_session_lifecycle_failed"
    with engine.connect() as connection:
        now = cast(datetime, connection.scalar(text("SELECT transaction_timestamp()")))
    now = now.replace(microsecond=0)
    try:
        _cleanup_activation_state(engine)

        # Both current account roles use the same provider-neutral session contract.
        for seed, role in ((201, "user"), (202, "operator_admin")):
            created_at = now - timedelta(minutes=5)
            user_id, _identity_id = _seed_sign_in_identity(
                engine, seed=seed, now=created_at, role=role
            )
            session_id, token_hash = _seed_sign_in_session(
                engine, user_id=user_id, now=created_at, token_seed=seed
            )
            request = _current_session_touch_request(
                user_id=user_id,
                session_id=session_id,
                token_hash=token_hash,
                lock_key=930_000 + seed,
                observed_at=now,
            )
            if _touch_current_session(runtime, request) != (
                "available",
                now,
                now + timedelta(hours=12),
                True,
            ):
                raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        # The exact five-minute coalescing boundary is inclusive for persistence.
        boundary_user, _identity_id = _seed_sign_in_identity(
            engine, seed=203, now=now - timedelta(minutes=6)
        )
        boundary_session, boundary_hash = _seed_sign_in_session(
            engine,
            user_id=boundary_user,
            now=now - timedelta(minutes=6),
            token_seed=203,
        )
        below = _current_session_touch_request(
            user_id=boundary_user,
            session_id=boundary_session,
            token_hash=boundary_hash,
            lock_key=930_203,
            observed_at=now - timedelta(minutes=2),
        )
        if _touch_current_session(runtime, below) != (
            "available",
            now - timedelta(minutes=6),
            now + timedelta(hours=11, minutes=54),
            False,
        ):
            raise FoundationVerificationError(category)
        at_boundary = replace(
            below,
            observed_at=now - timedelta(minutes=1),
            session_touched_event_id=uuid4(),
        )
        if _touch_current_session(runtime, at_boundary) != (
            "available",
            now - timedelta(minutes=1),
            now + timedelta(hours=11, minutes=59),
            True,
        ):
            raise FoundationVerificationError(category)
        above_boundary = replace(
            below,
            observed_at=now,
            session_touched_event_id=uuid4(),
        )
        if _touch_current_session(runtime, above_boundary) != (
            "available",
            now - timedelta(minutes=1),
            now + timedelta(hours=11, minutes=59),
            False,
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            boundary_audits = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(
                        SecurityAuditEventRow.application_session_id
                        == boundary_session,
                        SecurityAuditEventRow.event_name == "session_touched",
                    )
                )
                or 0
            )
        if boundary_audits != 1:
            raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        # A persisted touch is capped by absolute expiry and mutates no other state.
        ceiling_created_at = now - timedelta(minutes=5)
        ceiling_user, ceiling_identity = _seed_sign_in_identity(
            engine, seed=204, now=ceiling_created_at
        )
        ceiling_session, ceiling_hash = _seed_sign_in_session(
            engine,
            user_id=ceiling_user,
            now=ceiling_created_at,
            token_seed=204,
        )
        other_session, _other_hash = _seed_sign_in_session(
            engine,
            user_id=ceiling_user,
            now=ceiling_created_at + timedelta(seconds=1),
            token_seed=205,
        )
        absolute_expiry = now + timedelta(hours=1)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions "
                    "SET idle_expires_at = :idle_expires_at, "
                    "absolute_expires_at = :absolute_expires_at, "
                    "rotation_counter = 7, "
                    'safe_client_metadata = \'{"client_kind":"browser",'
                    '"marker":"preserve"}\'::jsonb '
                    "WHERE session_id = :session_id"
                ),
                {
                    "idle_expires_at": now + timedelta(minutes=30),
                    "absolute_expires_at": absolute_expiry,
                    "session_id": ceiling_session,
                },
            )
        with engine.connect() as connection:
            before = connection.execute(
                text(
                    "SELECT session_token_hash, created_at, absolute_expires_at, "
                    "revoked_at, revocation_reason, rotation_counter, "
                    "safe_client_metadata FROM gmi.application_sessions "
                    "WHERE session_id = :session_id"
                ),
                {"session_id": ceiling_session},
            ).one()
            before_user = connection.execute(
                select(UserRow.updated_at).where(UserRow.user_id == ceiling_user)
            ).scalar_one()
            before_identity = connection.execute(
                select(ExternalIdentityRow.last_seen_at).where(
                    ExternalIdentityRow.external_identity_id == ceiling_identity
                )
            ).scalar_one()
            before_other = connection.execute(
                select(
                    ApplicationSessionRow.last_seen_at,
                    ApplicationSessionRow.idle_expires_at,
                ).where(ApplicationSessionRow.session_id == other_session)
            ).one()
        ceiling_request = _current_session_touch_request(
            user_id=ceiling_user,
            session_id=ceiling_session,
            token_hash=ceiling_hash,
            lock_key=930_204,
            observed_at=now,
        )
        if _touch_current_session(runtime, ceiling_request) != (
            "available",
            now,
            absolute_expiry,
            True,
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            after = connection.execute(
                text(
                    "SELECT session_token_hash, created_at, absolute_expires_at, "
                    "revoked_at, revocation_reason, rotation_counter, "
                    "safe_client_metadata FROM gmi.application_sessions "
                    "WHERE session_id = :session_id"
                ),
                {"session_id": ceiling_session},
            ).one()
            after_user = connection.execute(
                select(UserRow.updated_at).where(UserRow.user_id == ceiling_user)
            ).scalar_one()
            after_identity = connection.execute(
                select(ExternalIdentityRow.last_seen_at).where(
                    ExternalIdentityRow.external_identity_id == ceiling_identity
                )
            ).scalar_one()
            after_other = connection.execute(
                select(
                    ApplicationSessionRow.last_seen_at,
                    ApplicationSessionRow.idle_expires_at,
                ).where(ApplicationSessionRow.session_id == other_session)
            ).one()
        if (
            tuple(before) != tuple(after)
            or before_user != after_user
            or before_identity != after_identity
            or tuple(before_other) != tuple(after_other)
        ):
            raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        # All lifecycle, ownership, digest, and backward-time misses are identical.
        unavailable_cases: list[CurrentApplicationSessionTouchRequest] = []
        active_user, _identity_id = _seed_sign_in_identity(
            engine, seed=206, now=now - timedelta(hours=2)
        )
        active_session, active_hash = _seed_sign_in_session(
            engine,
            user_id=active_user,
            now=now - timedelta(hours=1),
            token_seed=206,
        )
        base_request = _current_session_touch_request(
            user_id=active_user,
            session_id=active_session,
            token_hash=active_hash,
            lock_key=930_206,
            observed_at=now,
        )
        unavailable_cases.extend(
            (
                replace(base_request, expected_user_id=uuid4()),
                replace(base_request, current_session_id=uuid4()),
                replace(base_request, current_session_token_hash=b"z" * 32),
                replace(
                    base_request,
                    observed_at=now - timedelta(hours=2),
                    session_touched_event_id=uuid4(),
                ),
            )
        )
        revoked_session, revoked_hash = _seed_sign_in_session(
            engine,
            user_id=active_user,
            now=now - timedelta(hours=1),
            token_seed=207,
            revoked=True,
        )
        unavailable_cases.append(
            _current_session_touch_request(
                user_id=active_user,
                session_id=revoked_session,
                token_hash=revoked_hash,
                lock_key=930_207,
                observed_at=now,
            )
        )
        idle_session, idle_hash = _seed_sign_in_session(
            engine,
            user_id=active_user,
            now=now - timedelta(hours=1),
            token_seed=208,
            idle_delta=timedelta(hours=1),
        )
        unavailable_cases.append(
            _current_session_touch_request(
                user_id=active_user,
                session_id=idle_session,
                token_hash=idle_hash,
                lock_key=930_208,
                observed_at=now,
            )
        )
        absolute_session, absolute_hash = _seed_sign_in_session(
            engine,
            user_id=active_user,
            now=now - timedelta(days=1),
            token_seed=209,
        )
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET idle_expires_at = :now, "
                    "absolute_expires_at = :now WHERE session_id = :session_id"
                ),
                {"now": now, "session_id": absolute_session},
            )
        unavailable_cases.append(
            _current_session_touch_request(
                user_id=active_user,
                session_id=absolute_session,
                token_hash=absolute_hash,
                lock_key=930_209,
                observed_at=now,
            )
        )
        for offset, status in enumerate(
            ("disabled", "deletion_pending", "deleted"), start=210
        ):
            inactive_user, _inactive_identity = _seed_sign_in_identity(
                engine,
                seed=offset,
                now=now - timedelta(hours=1),
                status=status,
            )
            inactive_session, inactive_hash = _seed_sign_in_session(
                engine,
                user_id=inactive_user,
                now=now - timedelta(hours=1),
                token_seed=offset,
            )
            unavailable_cases.append(
                _current_session_touch_request(
                    user_id=inactive_user,
                    session_id=inactive_session,
                    token_hash=inactive_hash,
                    lock_key=930_000 + offset,
                    observed_at=now,
                )
            )
        for request in unavailable_cases:
            if _touch_current_session(runtime, request) != (
                "unavailable",
                None,
                None,
                False,
            ):
                raise FoundationVerificationError(category)
        with engine.connect() as connection:
            unavailable_audits = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(SecurityAuditEventRow.event_name == "session_touched")
                )
                or 0
            )
        if unavailable_audits:
            raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        # The transaction-time skew ceiling accepts equality and rejects
        # excess/infinity.
        skew_user, _identity_id = _seed_sign_in_identity(engine, seed=213, now=now)
        skew_session, skew_hash = _seed_sign_in_session(
            engine, user_id=skew_user, now=now, token_seed=213
        )
        with engine.connect() as connection:
            database_now = cast(
                datetime, connection.scalar(text("SELECT transaction_timestamp()"))
            )
        ceiling_request = _current_session_touch_request(
            user_id=skew_user,
            session_id=skew_session,
            token_hash=skew_hash,
            lock_key=930_213,
            observed_at=database_now + timedelta(minutes=5),
        )
        if _touch_current_session(runtime, ceiling_request)[0] != "available":
            raise FoundationVerificationError(category)
        try:
            _touch_current_session(
                runtime,
                replace(
                    ceiling_request,
                    observed_at=database_now + timedelta(minutes=5, seconds=5),
                    session_touched_event_id=uuid4(),
                ),
            )
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError(category)
        try:
            with runtime.factories.auth() as session:
                session.execute(
                    text(
                        "SELECT * FROM gmi.touch_current_application_session("
                        ":user_id, :session_id, :token_hash, :lock_key, "
                        "'infinity'::timestamptz, :event_id, :correlation_id)"
                    ),
                    {
                        "user_id": skew_user,
                        "session_id": skew_session,
                        "token_hash": skew_hash,
                        "lock_key": 930_213,
                        "event_id": uuid4(),
                        "correlation_id": uuid4(),
                    },
                ).all()
        except SQLAlchemyError:
            pass
        else:
            raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        # Revoke preserves every non-terminal field, every other session, and its row.
        revoke_created_at = now - timedelta(hours=1)
        revoke_user, _identity_id = _seed_sign_in_identity(
            engine, seed=214, now=revoke_created_at
        )
        revoke_session, revoke_hash = _seed_sign_in_session(
            engine,
            user_id=revoke_user,
            now=revoke_created_at,
            token_seed=214,
        )
        revoke_other, _other_hash = _seed_sign_in_session(
            engine,
            user_id=revoke_user,
            now=revoke_created_at + timedelta(seconds=1),
            token_seed=215,
        )
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET rotation_counter = 9, "
                    'safe_client_metadata = \'{"client_kind":"browser",'
                    '"marker":"revoke-preserve"}\'::jsonb '
                    "WHERE session_id = :session_id"
                ),
                {"session_id": revoke_session},
            )
        with engine.connect() as connection:
            revoke_before = connection.execute(
                text(
                    "SELECT session_token_hash, created_at, last_seen_at, "
                    "idle_expires_at, absolute_expires_at, rotation_counter, "
                    "safe_client_metadata FROM gmi.application_sessions "
                    "WHERE session_id = :session_id"
                ),
                {"session_id": revoke_session},
            ).one()
            other_before = connection.execute(
                select(
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.revocation_reason,
                ).where(ApplicationSessionRow.session_id == revoke_other)
            ).one()
        revoke_request = _current_session_revocation_request(
            user_id=revoke_user,
            session_id=revoke_session,
            token_hash=revoke_hash,
            lock_key=930_214,
            observed_at=now,
        )
        if _revoke_current_session(runtime, revoke_request) != (
            "revoked",
            now,
            "user_logout",
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            revoke_after = connection.execute(
                text(
                    "SELECT session_token_hash, created_at, last_seen_at, "
                    "idle_expires_at, absolute_expires_at, rotation_counter, "
                    "safe_client_metadata FROM gmi.application_sessions "
                    "WHERE session_id = :session_id"
                ),
                {"session_id": revoke_session},
            ).one()
            other_after = connection.execute(
                select(
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.revocation_reason,
                ).where(ApplicationSessionRow.session_id == revoke_other)
            ).one()
            logout_events = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(SecurityAuditEventRow.event_name == "logout")
                )
                or 0
            )
            revoke_rows = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(ApplicationSessionRow.session_id == revoke_session)
                )
                or 0
            )
        if (
            tuple(revoke_before) != tuple(revoke_after)
            or tuple(other_before) != tuple(other_after)
            or logout_events
            or revoke_rows != 1
        ):
            raise FoundationVerificationError(category)
        _expect_g16s_downgrade_rejected(engine, migration_engine)
        with engine.begin() as connection:
            connection.execute(
                delete(SecurityAuditEventRow).where(
                    SecurityAuditEventRow.event_name == "session_revoked"
                )
            )
        _expect_g16s_downgrade_rejected(engine, migration_engine)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions "
                    "SET revoked_at = NULL, revocation_reason = NULL "
                    "WHERE session_id = :session_id"
                ),
                {"session_id": revoke_session},
            )
            connection.execute(
                text(
                    "INSERT INTO gmi.security_audit_events ("
                    "security_audit_event_id, occurred_at, event_name, outcome, "
                    "reason_code, authorization_attempt_id, provider_alias, intent, "
                    "correlation_id, subject_user_id, external_identity_id, "
                    "application_session_id) VALUES ("
                    ":event_id, :observed_at, 'session_revoked', 'succeeded', "
                    "'user_logout', NULL, 'auth0', NULL, :correlation_id, "
                    ":user_id, NULL, :session_id)"
                ),
                {
                    "event_id": uuid4(),
                    "observed_at": now,
                    "correlation_id": uuid4(),
                    "user_id": revoke_user,
                    "session_id": revoke_session,
                },
            )
        _expect_g16s_downgrade_rejected(engine, migration_engine)
        with engine.begin() as connection:
            connection.execute(
                delete(SecurityAuditEventRow).where(
                    SecurityAuditEventRow.event_name == "session_revoked"
                )
            )
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions "
                    "SET revoked_at = :observed_at, "
                    "revocation_reason = 'user_logout' "
                    "WHERE session_id = :session_id"
                ),
                {"observed_at": now, "session_id": revoke_session},
            )
        repeat_and_misses = (
            replace(revoke_request, session_revoked_event_id=uuid4()),
            replace(
                revoke_request,
                current_session_id=uuid4(),
                session_revoked_event_id=uuid4(),
            ),
            replace(
                revoke_request,
                current_session_token_hash=b"q" * 32,
                session_revoked_event_id=uuid4(),
            ),
            replace(
                revoke_request,
                expected_user_id=uuid4(),
                session_revoked_event_id=uuid4(),
            ),
        )
        for revoke_case in repeat_and_misses:
            if _revoke_current_session(runtime, revoke_case) != (
                "unavailable",
                None,
                None,
            ):
                raise FoundationVerificationError(category)
        with engine.connect() as connection:
            if (
                int(
                    connection.scalar(
                        select(func.count())
                        .select_from(SecurityAuditEventRow)
                        .where(SecurityAuditEventRow.event_name == "session_revoked")
                    )
                    or 0
                )
                != 0
            ):
                raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_current_session_concurrency_matrix(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "current_session_lifecycle_failed"
    with engine.connect() as connection:
        now = cast(datetime, connection.scalar(text("SELECT transaction_timestamp()")))
    now = now.replace(microsecond=0)

    def run_pair(
        first: Callable[[], Any], second: Callable[[], Any]
    ) -> tuple[Any, Any]:
        start = Event()

        def worker(operation: Callable[[], Any]) -> Any:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return operation()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = (executor.submit(worker, first), executor.submit(worker, second))
            start.set()
            return cast(
                tuple[Any, Any],
                tuple(future.result(timeout=20) for future in futures),
            )

    try:
        _cleanup_activation_state(engine)
        user_id, _identity_id = _seed_sign_in_identity(
            engine, seed=221, now=now - timedelta(hours=1)
        )
        session_id, token_hash = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(hours=1),
            token_seed=221,
        )
        revokes = tuple(
            _current_session_revocation_request(
                user_id=user_id,
                session_id=session_id,
                token_hash=token_hash,
                lock_key=940_221,
                observed_at=now,
            )
            for _ in range(2)
        )
        revoke_results = run_pair(
            lambda: _revoke_current_session(runtime, revokes[0]),
            lambda: _revoke_current_session(runtime, revokes[1]),
        )
        if sorted(result[0] for result in revoke_results) != ["revoked", "unavailable"]:
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            if (
                int(
                    connection.scalar(
                        select(func.count())
                        .select_from(SecurityAuditEventRow)
                        .where(SecurityAuditEventRow.event_name == "session_revoked")
                    )
                    or 0
                )
                != 1
            ):
                raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        user_id, _identity_id = _seed_sign_in_identity(
            engine, seed=222, now=now - timedelta(minutes=5)
        )
        session_id, token_hash = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=5),
            token_seed=222,
        )
        touch = _current_session_touch_request(
            user_id=user_id,
            session_id=session_id,
            token_hash=token_hash,
            lock_key=940_222,
            observed_at=now,
        )
        revoke = _current_session_revocation_request(
            user_id=user_id,
            session_id=session_id,
            token_hash=token_hash,
            lock_key=940_222,
            observed_at=now,
        )
        touch_result, revoke_result = run_pair(
            lambda: _touch_current_session(runtime, touch),
            lambda: _revoke_current_session(runtime, revoke),
        )
        if (
            touch_result[0] not in ("available", "unavailable")
            or revoke_result[0] != "revoked"
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            terminal = connection.execute(
                select(
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.revocation_reason,
                ).where(ApplicationSessionRow.session_id == session_id)
            ).one()
            audit_counts: dict[str, int] = {
                str(event_name): int(count)
                for event_name, count in connection.execute(
                    select(SecurityAuditEventRow.event_name, func.count())
                    .where(
                        SecurityAuditEventRow.application_session_id == session_id,
                        SecurityAuditEventRow.event_name.in_(
                            ("session_touched", "session_revoked")
                        ),
                    )
                    .group_by(SecurityAuditEventRow.event_name)
                ).all()
            }
        if (
            tuple(terminal) != (now, "user_logout")
            or audit_counts.get("session_revoked") != 1
            or audit_counts.get("session_touched", 0) not in (0, 1)
        ):
            raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        # A deliberate cross-user advisory-key collision may serialize without
        # crossing owners.
        collision_operations: list[Callable[[], Any]] = []
        collision_sessions: list[tuple[UUID, UUID]] = []
        for seed in (223, 224):
            collision_user, _identity_id = _seed_sign_in_identity(
                engine, seed=seed, now=now - timedelta(minutes=5)
            )
            collision_session, collision_hash = _seed_sign_in_session(
                engine,
                user_id=collision_user,
                now=now - timedelta(minutes=5),
                token_seed=seed,
            )
            collision_request = _current_session_touch_request(
                user_id=collision_user,
                session_id=collision_session,
                token_hash=collision_hash,
                lock_key=940_999,
                observed_at=now,
            )
            collision_sessions.append((collision_user, collision_session))
            collision_operations.append(
                partial(_touch_current_session, runtime, collision_request)
            )
        collision_results = run_pair(collision_operations[0], collision_operations[1])
        if any(
            result[0] != "available" or not result[3] for result in collision_results
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            owner_pairs = set(
                connection.execute(
                    select(
                        ApplicationSessionRow.user_id,
                        ApplicationSessionRow.session_id,
                    ).where(
                        ApplicationSessionRow.session_id.in_(
                            tuple(session for _user, session in collision_sessions)
                        )
                    )
                ).all()
            )
        if owner_pairs != set(collision_sessions):
            raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        # G16Q and G16S share the same session-set lock: commit order selects
        # touch-preserved versus eviction-terminal state without an eleventh session.
        seed = 185
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=seed, now=now - timedelta(minutes=20)
        )
        sessions = tuple(
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now - timedelta(minutes=20) + timedelta(seconds=offset),
                token_seed=seed * 10 + offset,
            )
            for offset in range(10)
        )
        target_session, target_hash = sessions[0]
        attempt = _consumed_activation_attempt(
            runtime, seed=seed, now=now - timedelta(minutes=2), intent="sign_in"
        )
        sign_in_request = replace(
            _sign_in_request(
                attempt,
                seed=seed,
                observed_at=now,
                user_id=user_id,
                identity_id=identity_id,
            ),
            user_session_set_lock_key=941_185,
        )
        target_touch = _current_session_touch_request(
            user_id=user_id,
            session_id=target_session,
            token_hash=target_hash,
            lock_key=941_185,
            observed_at=now,
        )
        touch_result, sign_in_result = run_pair(
            lambda: _touch_current_session(runtime, target_touch),
            lambda: _sign_in(runtime, sign_in_request),
        )
        with engine.connect() as connection:
            active_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revoked_at.is_(None),
                        ApplicationSessionRow.idle_expires_at > now,
                        ApplicationSessionRow.absolute_expires_at > now,
                    )
                )
                or 0
            )
            target_reason = connection.scalar(
                select(ApplicationSessionRow.revocation_reason).where(
                    ApplicationSessionRow.session_id == target_session
                )
            )
            eviction_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(SecurityAuditEventRow.event_name == "session_evicted")
                )
                or 0
            )
        if (
            sign_in_result != ("issued", False)
            or touch_result[0] not in ("available", "unavailable")
            or active_count != 10
            or eviction_count != 1
            or target_reason not in (None, "session_capacity_eviction")
            or (touch_result[0] == "unavailable")
            != (target_reason == "session_capacity_eviction")
        ):
            raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        # Revoke and count-ten issuance likewise re-evaluate after the shared lock.
        seed = 186
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=seed, now=now - timedelta(minutes=20)
        )
        sessions = tuple(
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now - timedelta(minutes=20) + timedelta(seconds=offset),
                token_seed=seed * 10 + offset,
            )
            for offset in range(10)
        )
        target_session, target_hash = sessions[0]
        attempt = _consumed_activation_attempt(
            runtime, seed=seed, now=now - timedelta(minutes=2), intent="sign_in"
        )
        sign_in_request = replace(
            _sign_in_request(
                attempt,
                seed=seed,
                observed_at=now,
                user_id=user_id,
                identity_id=identity_id,
            ),
            user_session_set_lock_key=941_186,
        )
        target_revoke = _current_session_revocation_request(
            user_id=user_id,
            session_id=target_session,
            token_hash=target_hash,
            lock_key=941_186,
            observed_at=now,
        )
        revoke_result, sign_in_result = run_pair(
            lambda: _revoke_current_session(runtime, target_revoke),
            lambda: _sign_in(runtime, sign_in_request),
        )
        with engine.connect() as connection:
            active_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revoked_at.is_(None),
                        ApplicationSessionRow.idle_expires_at > now,
                        ApplicationSessionRow.absolute_expires_at > now,
                    )
                )
                or 0
            )
            target_reason = connection.scalar(
                select(ApplicationSessionRow.revocation_reason).where(
                    ApplicationSessionRow.session_id == target_session
                )
            )
            target_terminal_audits = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(
                        SecurityAuditEventRow.application_session_id == target_session,
                        SecurityAuditEventRow.event_name.in_(
                            ("session_evicted", "session_revoked")
                        ),
                    )
                )
                or 0
            )
        if (
            sign_in_result != ("issued", False)
            or revoke_result[0] not in ("revoked", "unavailable")
            or active_count != 10
            or target_reason not in ("user_logout", "session_capacity_eviction")
            or target_terminal_audits != 1
            or (revoke_result[0] == "revoked") != (target_reason == "user_logout")
        ):
            raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_current_session_lifecycle(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
    role_state: _TaskRoleState,
) -> None:
    category: FailureCategory = "current_session_lifecycle_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        _cleanup_activation_state(engine)
        _verify_current_session_migration_guards(engine, migration_engine, role_state)
        user_id, _identity_id = _seed_sign_in_identity(engine, seed=191, now=now)
        session_id, token_hash = _seed_sign_in_session(
            engine, user_id=user_id, now=now, token_seed=191
        )
        lock_key = 920_191
        no_op_request = CurrentApplicationSessionTouchRequest(
            expected_user_id=user_id,
            current_session_id=session_id,
            current_session_token_hash=token_hash,
            user_session_set_lock_key=lock_key,
            observed_at=now + timedelta(minutes=4),
            session_touched_event_id=uuid4(),
            correlation_id=uuid4(),
        )
        if _touch_current_session(runtime, no_op_request) != (
            "available",
            now,
            now + timedelta(hours=12),
            False,
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            if connection.scalar(
                select(func.count())
                .select_from(SecurityAuditEventRow)
                .where(SecurityAuditEventRow.event_name == "session_touched")
            ):
                raise FoundationVerificationError(category)

        touch_request = replace(
            no_op_request,
            observed_at=now + timedelta(minutes=5),
            session_touched_event_id=uuid4(),
        )
        if _touch_current_session(runtime, touch_request) != (
            "available",
            touch_request.observed_at,
            touch_request.observed_at + timedelta(hours=12),
            True,
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            touched_audit = connection.execute(
                select(
                    SecurityAuditEventRow.event_name,
                    SecurityAuditEventRow.outcome,
                    SecurityAuditEventRow.reason_code,
                    SecurityAuditEventRow.authorization_attempt_id,
                    SecurityAuditEventRow.provider_alias,
                    SecurityAuditEventRow.intent,
                    SecurityAuditEventRow.subject_user_id,
                    SecurityAuditEventRow.application_session_id,
                ).where(
                    SecurityAuditEventRow.security_audit_event_id
                    == touch_request.session_touched_event_id
                )
            ).one()
        if tuple(touched_audit) != (
            "session_touched",
            "succeeded",
            None,
            None,
            "auth0",
            None,
            user_id,
            session_id,
        ):
            raise FoundationVerificationError(category)

        unavailable_requests = (
            replace(no_op_request, current_session_token_hash=b"x" * 32),
            replace(no_op_request, current_session_id=uuid4()),
            replace(no_op_request, expected_user_id=uuid4()),
        )
        for request in unavailable_requests:
            if _touch_current_session(runtime, request) != (
                "unavailable",
                None,
                None,
                False,
            ):
                raise FoundationVerificationError(category)

        collision_session_id, collision_token = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=5),
            token_seed=193,
        )
        event_collision_request = CurrentApplicationSessionTouchRequest(
            expected_user_id=user_id,
            current_session_id=collision_session_id,
            current_session_token_hash=collision_token,
            user_session_set_lock_key=920_193,
            observed_at=now,
            session_touched_event_id=touch_request.session_touched_event_id,
            correlation_id=uuid4(),
        )
        try:
            _touch_current_session(runtime, event_collision_request)
        except PersistenceConflictError:
            pass
        else:
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            collision_session = connection.execute(
                select(
                    ApplicationSessionRow.last_seen_at,
                    ApplicationSessionRow.idle_expires_at,
                ).where(ApplicationSessionRow.session_id == collision_session_id)
            ).one()
            collision_audit_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(
                        SecurityAuditEventRow.security_audit_event_id
                        == touch_request.session_touched_event_id
                    )
                )
                or 0
            )
        if (
            tuple(collision_session)
            != (
                now - timedelta(minutes=5),
                now + timedelta(hours=11, minutes=55),
            )
            or collision_audit_count != 1
        ):
            raise FoundationVerificationError(category)

        with runtime.factories.auth() as session:
            session.begin()
            session.execute(text("SET LOCAL search_path = pg_temp"))
            poisoned = PostgresqlAuthPersistenceGateway(
                session, lambda: None
            ).touch_current_application_session(
                replace(
                    no_op_request,
                    observed_at=touch_request.observed_at,
                    session_touched_event_id=uuid4(),
                )
            )
            session.rollback()
        if poisoned.outcome != "available" or poisoned.timestamps_updated:
            raise FoundationVerificationError(category)

        try:
            with migration_engine.connect() as connection:
                _run_alembic(connection, "downgrade", "g16p0008")
        except FoundationVerificationError:
            with engine.connect() as connection:
                if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,):
                    raise FoundationVerificationError(category) from None
        else:
            raise FoundationVerificationError(category)

        with engine.begin() as connection:
            connection.execute(
                delete(SecurityAuditEventRow).where(
                    SecurityAuditEventRow.event_name.in_(
                        ("session_touched", "session_revoked")
                    )
                )
            )
        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16p0008")
        with engine.connect() as connection:
            preserved = connection.execute(
                select(
                    ApplicationSessionRow.last_seen_at,
                    ApplicationSessionRow.idle_expires_at,
                ).where(ApplicationSessionRow.session_id == session_id)
            ).one()
            if (
                _current_revision(connection) != ("g16p0008",)
                or _schema_function_count(connection) != 8
                or tuple(preserved)
                != (
                    touch_request.observed_at,
                    touch_request.observed_at + timedelta(hours=12),
                )
            ):
                raise FoundationVerificationError(category)
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)

        concurrent_session_id, concurrent_token = _seed_sign_in_session(
            engine, user_id=user_id, now=now, token_seed=192
        )
        concurrent_requests = tuple(
            CurrentApplicationSessionTouchRequest(
                expected_user_id=user_id,
                current_session_id=concurrent_session_id,
                current_session_token_hash=concurrent_token,
                user_session_set_lock_key=920_192,
                observed_at=now + timedelta(minutes=5),
                session_touched_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            for _ in range(2)
        )
        start = Event()

        def touch_worker(
            request: CurrentApplicationSessionTouchRequest,
        ) -> tuple[str, datetime | None, datetime | None, bool]:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _touch_current_session(runtime, request)

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = tuple(
                executor.submit(touch_worker, request)
                for request in concurrent_requests
            )
            start.set()
            concurrent_results = tuple(future.result(timeout=20) for future in futures)
        if sorted(result[3] for result in concurrent_results) != [False, True]:
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            if (
                int(
                    connection.scalar(
                        select(func.count())
                        .select_from(SecurityAuditEventRow)
                        .where(
                            SecurityAuditEventRow.event_name == "session_touched",
                            SecurityAuditEventRow.application_session_id
                            == concurrent_session_id,
                        )
                    )
                    or 0
                )
                != 1
            ):
                raise FoundationVerificationError(category)

        revoke_request = CurrentApplicationSessionRevocationRequest(
            expected_user_id=user_id,
            current_session_id=session_id,
            current_session_token_hash=token_hash,
            user_session_set_lock_key=lock_key,
            observed_at=touch_request.observed_at,
            session_revoked_event_id=uuid4(),
            correlation_id=uuid4(),
        )
        if _revoke_current_session(runtime, revoke_request) != (
            "revoked",
            revoke_request.observed_at,
            "user_logout",
        ):
            raise FoundationVerificationError(category)
        if _revoke_current_session(
            runtime, replace(revoke_request, session_revoked_event_id=uuid4())
        ) != ("unavailable", None, None):
            raise FoundationVerificationError(category)
        if _touch_current_session(
            runtime,
            replace(
                no_op_request,
                observed_at=touch_request.observed_at,
                session_touched_event_id=uuid4(),
            ),
        ) != ("unavailable", None, None, False):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            revoke_audit = connection.execute(
                select(
                    SecurityAuditEventRow.event_name,
                    SecurityAuditEventRow.outcome,
                    SecurityAuditEventRow.reason_code,
                    SecurityAuditEventRow.authorization_attempt_id,
                    SecurityAuditEventRow.provider_alias,
                    SecurityAuditEventRow.intent,
                    SecurityAuditEventRow.subject_user_id,
                    SecurityAuditEventRow.application_session_id,
                ).where(
                    SecurityAuditEventRow.security_audit_event_id
                    == revoke_request.session_revoked_event_id
                )
            ).one()
        if tuple(revoke_audit) != (
            "session_revoked",
            "succeeded",
            "user_logout",
            None,
            "auth0",
            None,
            user_id,
            session_id,
        ):
            raise FoundationVerificationError(category)
        _verify_current_session_state_matrix(engine, migration_engine, runtime)
        _verify_current_session_concurrency_matrix(engine, runtime)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_rotation_success_and_replay(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "application_session_rotation_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        for seed, role in ((211, "user"), (212, "operator_admin")):
            _cleanup_activation_state(engine)
            user_id, _identity_id = _seed_sign_in_identity(
                engine, seed=seed, now=now, role=role
            )
            session_id, old_digest = _seed_sign_in_session(
                engine, user_id=user_id, now=now, token_seed=seed
            )
            other_session, other_digest = _seed_sign_in_session(
                engine, user_id=user_id, now=now, token_seed=seed + 10_000
            )
            new_digest = (seed + 20_000).to_bytes(4, "big") * 8
            request = _rotation_request(
                user_id=user_id,
                session_id=session_id,
                old_digest=old_digest,
                new_digest=new_digest,
                observed_at=now + timedelta(minutes=1),
                user_lock_key=940_000 + seed,
                digest_lock_key=950_000 + seed,
            )
            expected = (
                "rotated",
                user_id,
                session_id,
                request.observed_at,
                request.observed_at + timedelta(hours=12),
                now + timedelta(days=30),
                1,
            )
            if _rotate_application_session(runtime, request) != expected:
                raise FoundationVerificationError(category)

            with engine.connect() as connection:
                row = connection.execute(
                    select(
                        ApplicationSessionRow.user_id,
                        ApplicationSessionRow.session_token_hash,
                        ApplicationSessionRow.created_at,
                        ApplicationSessionRow.last_seen_at,
                        ApplicationSessionRow.idle_expires_at,
                        ApplicationSessionRow.absolute_expires_at,
                        ApplicationSessionRow.revoked_at,
                        ApplicationSessionRow.revocation_reason,
                        ApplicationSessionRow.rotation_counter,
                        ApplicationSessionRow.safe_client_metadata,
                    ).where(ApplicationSessionRow.session_id == session_id)
                ).one()
                other = connection.execute(
                    select(
                        ApplicationSessionRow.session_token_hash,
                        ApplicationSessionRow.rotation_counter,
                    ).where(ApplicationSessionRow.session_id == other_session)
                ).one()
                audit = connection.execute(
                    select(
                        SecurityAuditEventRow.occurred_at,
                        SecurityAuditEventRow.event_name,
                        SecurityAuditEventRow.outcome,
                        SecurityAuditEventRow.reason_code,
                        SecurityAuditEventRow.authorization_attempt_id,
                        SecurityAuditEventRow.provider_alias,
                        SecurityAuditEventRow.intent,
                        SecurityAuditEventRow.correlation_id,
                        SecurityAuditEventRow.subject_user_id,
                        SecurityAuditEventRow.external_identity_id,
                        SecurityAuditEventRow.application_session_id,
                    ).where(
                        SecurityAuditEventRow.security_audit_event_id
                        == request.session_rotated_event_id
                    )
                ).one()
                active_count = int(
                    connection.scalar(
                        select(func.count())
                        .select_from(ApplicationSessionRow)
                        .where(
                            ApplicationSessionRow.user_id == user_id,
                            ApplicationSessionRow.revoked_at.is_(None),
                        )
                    )
                    or 0
                )
            if (
                tuple(row)
                != (
                    user_id,
                    new_digest,
                    now,
                    request.observed_at,
                    request.observed_at + timedelta(hours=12),
                    now + timedelta(days=30),
                    None,
                    None,
                    1,
                    dict(request.safe_client_metadata),
                )
                or tuple(other) != (other_digest, 0)
                or tuple(audit)
                != (
                    request.observed_at,
                    "session_rotated",
                    "succeeded",
                    None,
                    None,
                    "auth0",
                    None,
                    request.correlation_id,
                    user_id,
                    None,
                    session_id,
                )
                or active_count != 2
                or _resolve_session(runtime, old_digest) is not None
            ):
                raise FoundationVerificationError(category)
            new_projection = _resolve_session(runtime, new_digest)
            if new_projection is None or new_projection.session_id != session_id:
                raise FoundationVerificationError(category)

            next_digest = (seed + 30_000).to_bytes(4, "big") * 8
            second = _rotation_request(
                user_id=user_id,
                session_id=session_id,
                old_digest=new_digest,
                new_digest=next_digest,
                observed_at=now + timedelta(minutes=2),
                user_lock_key=request.user_session_set_lock_key,
                digest_lock_key=960_000 + seed,
            )
            if _rotate_application_session(runtime, second)[-1] != 2:
                raise FoundationVerificationError(category)
            replay = _rotate_application_session(
                runtime,
                replace(request, session_rotated_event_id=uuid4()),
            )
            with engine.connect() as connection:
                counter, audit_count, row_count = connection.execute(
                    select(
                        ApplicationSessionRow.rotation_counter,
                        select(func.count())
                        .select_from(SecurityAuditEventRow)
                        .where(
                            SecurityAuditEventRow.application_session_id == session_id,
                            SecurityAuditEventRow.event_name == "session_rotated",
                        )
                        .scalar_subquery(),
                        select(func.count())
                        .select_from(ApplicationSessionRow)
                        .where(ApplicationSessionRow.session_id == session_id)
                        .scalar_subquery(),
                    ).where(ApplicationSessionRow.session_id == session_id)
                ).one()
            if (
                replay != ("unavailable", None, None, None, None, None, None)
                or tuple((counter, audit_count, row_count)) != (2, 2, 1)
                or _resolve_session(runtime, new_digest) is not None
                or _resolve_session(runtime, next_digest) is None
            ):
                raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_rotation_unavailable_and_conflicts(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "application_session_rotation_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        unavailable = ("unavailable", None, None, None, None, None, None)
        for seed, status in (
            (221, "disabled"),
            (222, "deletion_pending"),
            (223, "deleted"),
        ):
            _cleanup_activation_state(engine)
            user_id, _identity_id = _seed_sign_in_identity(
                engine, seed=seed, now=now, status=status
            )
            session_id, digest = _seed_sign_in_session(
                engine, user_id=user_id, now=now, token_seed=seed
            )
            request = _rotation_request(
                user_id=user_id,
                session_id=session_id,
                old_digest=digest,
                new_digest=(seed + 20_000).to_bytes(4, "big") * 8,
                observed_at=now,
                user_lock_key=970_000 + seed,
                digest_lock_key=980_000 + seed,
            )
            if _rotate_application_session(runtime, request) != unavailable:
                raise FoundationVerificationError(category)

        _cleanup_activation_state(engine)
        user_id, _identity_id = _seed_sign_in_identity(engine, seed=224, now=now)
        session_id, digest = _seed_sign_in_session(
            engine, user_id=user_id, now=now, token_seed=224
        )
        base = _rotation_request(
            user_id=user_id,
            session_id=session_id,
            old_digest=digest,
            new_digest=(20_224).to_bytes(4, "big") * 8,
            observed_at=now,
            user_lock_key=970_224,
            digest_lock_key=980_224,
        )
        missing_cases = (
            replace(base, expected_user_id=uuid4()),
            replace(base, current_session_id=uuid4()),
            replace(base, current_session_token_hash=b"w" * 32),
        )
        for request in missing_cases:
            if _rotate_application_session(runtime, request) != unavailable:
                raise FoundationVerificationError(category)

        foreign_user, _foreign_identity = _seed_sign_in_identity(
            engine, seed=225, now=now
        )
        if (
            _rotate_application_session(
                runtime, replace(base, expected_user_id=foreign_user)
            )
            != unavailable
        ):
            raise FoundationVerificationError(category)

        state_cases: list[ApplicationSessionRotationRequest] = []
        for offset, (revoked, session_now, idle_delta) in enumerate(
            (
                (True, now, timedelta(hours=12)),
                (False, now - timedelta(hours=1), timedelta(hours=1)),
            ),
            start=1,
        ):
            state_session, state_digest = _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=session_now,
                token_seed=224 + offset,
                revoked=revoked,
                idle_delta=idle_delta,
            )
            state_cases.append(
                replace(
                    base,
                    current_session_id=state_session,
                    current_session_token_hash=state_digest,
                    new_session_token_hash=(30_224 + offset).to_bytes(4, "big") * 8,
                    session_rotated_event_id=uuid4(),
                )
            )
        absolute_session, absolute_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(days=1),
            token_seed=228,
        )
        backward_session, backward_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now,
            token_seed=229,
            future_state=True,
        )
        with engine.begin() as connection:
            connection.execute(
                cast(Table, ApplicationSessionRow.__table__)
                .update()
                .where(ApplicationSessionRow.session_id == absolute_session)
                .values(absolute_expires_at=now, idle_expires_at=now)
            )
        state_cases.extend(
            (
                replace(
                    base,
                    current_session_id=absolute_session,
                    current_session_token_hash=absolute_digest,
                    new_session_token_hash=(30_228).to_bytes(4, "big") * 8,
                    session_rotated_event_id=uuid4(),
                ),
                replace(
                    base,
                    current_session_id=backward_session,
                    current_session_token_hash=backward_digest,
                    new_session_token_hash=(30_229).to_bytes(4, "big") * 8,
                    session_rotated_event_id=uuid4(),
                ),
            )
        )
        for request in state_cases:
            if _rotate_application_session(runtime, request) != unavailable:
                raise FoundationVerificationError(category)

        collision_digests: list[bytes] = []
        for offset, (revoked, session_now, idle_delta) in enumerate(
            (
                (False, now, timedelta(hours=12)),
                (True, now, timedelta(hours=12)),
                (False, now - timedelta(hours=1), timedelta(hours=1)),
            ),
            start=1,
        ):
            _session, collision_digest = _seed_sign_in_session(
                engine,
                user_id=foreign_user,
                now=session_now,
                token_seed=300 + offset,
                revoked=revoked,
                idle_delta=idle_delta,
            )
            collision_digests.append(collision_digest)
        for offset, collision_digest in enumerate(collision_digests, start=1):
            request = replace(
                base,
                new_session_token_hash=collision_digest,
                new_session_digest_lock_key=990_000 + offset,
                session_rotated_event_id=uuid4(),
            )
            _expect_rotation_conflict(runtime, request)

        event_owner = replace(
            base,
            new_session_token_hash=(40_224).to_bytes(4, "big") * 8,
            session_rotated_event_id=uuid4(),
        )
        if _rotate_application_session(runtime, event_owner)[0] != "rotated":
            raise FoundationVerificationError(category)
        collision_session, collision_old = _seed_sign_in_session(
            engine, user_id=user_id, now=now, token_seed=330
        )
        event_collision = _rotation_request(
            user_id=user_id,
            session_id=collision_session,
            old_digest=collision_old,
            new_digest=(40_330).to_bytes(4, "big") * 8,
            observed_at=now + timedelta(minutes=1),
            user_lock_key=970_224,
            digest_lock_key=990_330,
            event_id=event_owner.session_rotated_event_id,
        )
        _expect_rotation_conflict(runtime, event_collision)

        ceiling_session, ceiling_old = _seed_sign_in_session(
            engine, user_id=user_id, now=now, token_seed=331
        )
        with engine.begin() as connection:
            connection.execute(
                cast(Table, ApplicationSessionRow.__table__)
                .update()
                .where(ApplicationSessionRow.session_id == ceiling_session)
                .values(rotation_counter=2_147_483_646)
            )
        ceiling_first = _rotation_request(
            user_id=user_id,
            session_id=ceiling_session,
            old_digest=ceiling_old,
            new_digest=(40_331).to_bytes(4, "big") * 8,
            observed_at=now + timedelta(minutes=1),
            user_lock_key=970_331,
            digest_lock_key=990_331,
        )
        if _rotate_application_session(runtime, ceiling_first)[-1] != 2_147_483_647:
            raise FoundationVerificationError(category)
        try:
            _rotate_application_session(
                runtime,
                replace(
                    ceiling_first,
                    current_session_token_hash=ceiling_first.new_session_token_hash,
                    new_session_token_hash=(50_331).to_bytes(4, "big") * 8,
                    observed_at=now + timedelta(minutes=2),
                    session_rotated_event_id=uuid4(),
                ),
            )
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_rotation_concurrency(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "application_session_rotation_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        user_id, _identity_id = _seed_sign_in_identity(engine, seed=241, now=now)
        session_id, old_digest = _seed_sign_in_session(
            engine, user_id=user_id, now=now, token_seed=241
        )
        requests = tuple(
            _rotation_request(
                user_id=user_id,
                session_id=session_id,
                old_digest=old_digest,
                new_digest=(60_241 + offset).to_bytes(4, "big") * 8,
                observed_at=now + timedelta(minutes=1),
                user_lock_key=1_000_241,
                digest_lock_key=1_010_241 + offset,
            )
            for offset in range(2)
        )
        start = Event()

        def rotate_worker(request: ApplicationSessionRotationRequest) -> str:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _rotate_application_session(runtime, request)[0]

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = tuple(
                executor.submit(rotate_worker, request) for request in requests
            )
            start.set()
            outcomes = sorted(future.result(timeout=20) for future in futures)
        with engine.connect() as connection:
            counter, audit_count = connection.execute(
                select(
                    ApplicationSessionRow.rotation_counter,
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(SecurityAuditEventRow.event_name == "session_rotated")
                    .scalar_subquery(),
                ).where(ApplicationSessionRow.session_id == session_id)
            ).one()
        if outcomes != ["rotated", "unavailable"] or (counter, audit_count) != (1, 1):
            raise FoundationVerificationError(category)

        _cleanup_activation_state(engine)
        user_a, _identity_a = _seed_sign_in_identity(engine, seed=242, now=now)
        user_b, _identity_b = _seed_sign_in_identity(engine, seed=243, now=now)
        session_a, digest_a = _seed_sign_in_session(
            engine, user_id=user_a, now=now, token_seed=242
        )
        session_b, digest_b = _seed_sign_in_session(
            engine, user_id=user_b, now=now, token_seed=243
        )
        shared_new_digest = (60_300).to_bytes(4, "big") * 8
        collision_requests = (
            _rotation_request(
                user_id=user_a,
                session_id=session_a,
                old_digest=digest_a,
                new_digest=shared_new_digest,
                observed_at=now + timedelta(minutes=1),
                user_lock_key=1_000_242,
                digest_lock_key=1_010_300,
            ),
            _rotation_request(
                user_id=user_b,
                session_id=session_b,
                old_digest=digest_b,
                new_digest=shared_new_digest,
                observed_at=now + timedelta(minutes=1),
                user_lock_key=1_000_243,
                digest_lock_key=1_010_300,
            ),
        )
        start = Event()

        def collision_worker(request: ApplicationSessionRotationRequest) -> str:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            try:
                return _rotate_application_session(runtime, request)[0]
            except PersistenceConflictError:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = tuple(
                executor.submit(collision_worker, request)
                for request in collision_requests
            )
            start.set()
            collision_outcomes = sorted(future.result(timeout=20) for future in futures)
        with engine.connect() as connection:
            digest_owner_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.session_token_hash == shared_new_digest
                    )
                )
                or 0
            )
            audit_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(SecurityAuditEventRow.event_name == "session_rotated")
                )
                or 0
            )
        if (
            collision_outcomes != ["conflict", "rotated"]
            or digest_owner_count != 1
            or audit_count != 1
        ):
            raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_rotation_touch_and_revoke_concurrency(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "application_session_rotation_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        user_id, _identity_id = _seed_sign_in_identity(
            engine, seed=244, now=now - timedelta(minutes=5)
        )
        session_id, old_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=5),
            token_seed=244,
        )
        shared_lock_key = 1_000_244
        new_digest = (60_244).to_bytes(4, "big") * 8
        rotation = _rotation_request(
            user_id=user_id,
            session_id=session_id,
            old_digest=old_digest,
            new_digest=new_digest,
            observed_at=now + timedelta(minutes=1),
            user_lock_key=shared_lock_key,
            digest_lock_key=1_010_244,
        )
        touch = _current_session_touch_request(
            user_id=user_id,
            session_id=session_id,
            token_hash=old_digest,
            lock_key=shared_lock_key,
            observed_at=now,
        )
        start = Event()

        def rotation_worker() -> tuple[
            str,
            UUID | None,
            UUID | None,
            datetime | None,
            datetime | None,
            datetime | None,
            int | None,
        ]:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _rotate_application_session(runtime, rotation)

        def touch_worker() -> tuple[str, datetime | None, datetime | None, bool]:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _touch_current_session(runtime, touch)

        with ThreadPoolExecutor(max_workers=2) as executor:
            rotation_future = executor.submit(rotation_worker)
            touch_future = executor.submit(touch_worker)
            start.set()
            rotation_result = rotation_future.result(timeout=20)
            touch_result = touch_future.result(timeout=20)
        if rotation_result[0] != "rotated" or touch_result not in (
            (
                "available",
                touch.observed_at,
                touch.observed_at + timedelta(hours=12),
                True,
            ),
            ("unavailable", None, None, False),
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            touch_row = connection.execute(
                select(
                    ApplicationSessionRow.session_token_hash,
                    ApplicationSessionRow.last_seen_at,
                    ApplicationSessionRow.idle_expires_at,
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.rotation_counter,
                ).where(ApplicationSessionRow.session_id == session_id)
            ).one()
            audit_counts = {
                str(event_name): int(event_count)
                for event_name, event_count in connection.execute(
                    select(
                        SecurityAuditEventRow.event_name,
                        func.count(),
                    )
                    .where(
                        SecurityAuditEventRow.application_session_id == session_id,
                        SecurityAuditEventRow.event_name.in_(
                            ("session_rotated", "session_touched")
                        ),
                    )
                    .group_by(SecurityAuditEventRow.event_name)
                )
            }
        expected_touch_audits = 1 if touch_result[0] == "available" else 0
        if (
            tuple(touch_row)
            != (
                new_digest,
                rotation.observed_at,
                rotation.observed_at + timedelta(hours=12),
                None,
                1,
            )
            or audit_counts.get("session_rotated", 0) != 1
            or audit_counts.get("session_touched", 0) != expected_touch_audits
        ):
            raise FoundationVerificationError(category)

        _cleanup_activation_state(engine)
        user_id, _identity_id = _seed_sign_in_identity(
            engine, seed=245, now=now - timedelta(minutes=5)
        )
        session_id, old_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=5),
            token_seed=245,
        )
        shared_lock_key = 1_000_245
        new_digest = (60_245).to_bytes(4, "big") * 8
        rotation = _rotation_request(
            user_id=user_id,
            session_id=session_id,
            old_digest=old_digest,
            new_digest=new_digest,
            observed_at=now,
            user_lock_key=shared_lock_key,
            digest_lock_key=1_010_245,
        )
        revocation = _current_session_revocation_request(
            user_id=user_id,
            session_id=session_id,
            token_hash=old_digest,
            lock_key=shared_lock_key,
            observed_at=now,
        )
        start = Event()

        def competing_rotation_worker() -> str:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _rotate_application_session(runtime, rotation)[0]

        def revocation_worker() -> str:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _revoke_current_session(runtime, revocation)[0]

        with ThreadPoolExecutor(max_workers=2) as executor:
            competing_rotation_future = executor.submit(competing_rotation_worker)
            revocation_future = executor.submit(revocation_worker)
            start.set()
            outcomes = (
                competing_rotation_future.result(timeout=20),
                revocation_future.result(timeout=20),
            )
        if outcomes not in (("rotated", "unavailable"), ("unavailable", "revoked")):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            revocation_row = connection.execute(
                select(
                    ApplicationSessionRow.session_token_hash,
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.revocation_reason,
                    ApplicationSessionRow.rotation_counter,
                ).where(ApplicationSessionRow.session_id == session_id)
            ).one()
            audit_counts = {
                str(event_name): int(event_count)
                for event_name, event_count in connection.execute(
                    select(SecurityAuditEventRow.event_name, func.count())
                    .where(
                        SecurityAuditEventRow.application_session_id == session_id,
                        SecurityAuditEventRow.event_name.in_(
                            ("session_rotated", "session_revoked")
                        ),
                    )
                    .group_by(SecurityAuditEventRow.event_name)
                )
            }
        if outcomes[0] == "rotated":
            if tuple(revocation_row) != (
                new_digest,
                None,
                None,
                1,
            ) or audit_counts != {"session_rotated": 1}:
                raise FoundationVerificationError(category)
        else:
            if tuple(revocation_row) != (
                old_digest,
                revocation.observed_at,
                "user_logout",
                0,
            ) or audit_counts != {"session_revoked": 1}:
                raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_rotation_sign_in_and_eviction_concurrency(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "application_session_rotation_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        _reset_registration_control(engine)
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=146, now=now - timedelta(minutes=5)
        )
        session_id, old_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=5),
            token_seed=146,
        )
        shared_lock_key = 1_000_246
        new_digest = (60_246).to_bytes(4, "big") * 8
        rotation = _rotation_request(
            user_id=user_id,
            session_id=session_id,
            old_digest=old_digest,
            new_digest=new_digest,
            observed_at=now + timedelta(minutes=1),
            user_lock_key=shared_lock_key,
            digest_lock_key=1_010_246,
        )
        attempt = _consumed_activation_attempt(
            runtime, seed=146, now=now, intent="sign_in"
        )
        sign_in = replace(
            _sign_in_request(
                attempt,
                seed=146,
                observed_at=now + timedelta(minutes=2),
                user_id=user_id,
                identity_id=identity_id,
            ),
            user_session_set_lock_key=shared_lock_key,
        )
        start = Event()

        def rotation_worker() -> str:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _rotate_application_session(runtime, rotation)[0]

        def sign_in_worker() -> tuple[str, bool]:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _sign_in(runtime, sign_in)

        with ThreadPoolExecutor(max_workers=2) as executor:
            rotation_future = executor.submit(rotation_worker)
            sign_in_future = executor.submit(sign_in_worker)
            start.set()
            rotation_outcome = rotation_future.result(timeout=20)
            sign_in_outcome = sign_in_future.result(timeout=20)
        with engine.connect() as connection:
            ordinary_target = connection.execute(
                select(
                    ApplicationSessionRow.session_token_hash,
                    ApplicationSessionRow.rotation_counter,
                    ApplicationSessionRow.revoked_at,
                ).where(ApplicationSessionRow.session_id == session_id)
            ).one()
            active_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revoked_at.is_(None),
                        ApplicationSessionRow.idle_expires_at > sign_in.observed_at,
                        ApplicationSessionRow.absolute_expires_at > sign_in.observed_at,
                    )
                )
                or 0
            )
        if (
            rotation_outcome != "rotated"
            or sign_in_outcome != ("issued", False)
            or tuple(ordinary_target) != (new_digest, 1, None)
            or active_count != 2
        ):
            raise FoundationVerificationError(category)

        _cleanup_activation_state(engine)
        _reset_registration_control(engine)
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=147, now=now - timedelta(minutes=20)
        )
        target_session, target_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=10),
            token_seed=147,
        )
        other_sessions = tuple(
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now - timedelta(minutes=10 - offset),
                token_seed=147 + offset,
            )[0]
            for offset in range(1, 10)
        )
        shared_lock_key = 1_000_247
        rotated_digest = (60_247).to_bytes(4, "big") * 8
        rotation = _rotation_request(
            user_id=user_id,
            session_id=target_session,
            old_digest=target_digest,
            new_digest=rotated_digest,
            observed_at=now + timedelta(minutes=1),
            user_lock_key=shared_lock_key,
            digest_lock_key=1_010_247,
        )
        attempt = _consumed_activation_attempt(
            runtime, seed=147, now=now, intent="sign_in"
        )
        sign_in = replace(
            _sign_in_request(
                attempt,
                seed=147,
                observed_at=now + timedelta(minutes=2),
                user_id=user_id,
                identity_id=identity_id,
            ),
            user_session_set_lock_key=shared_lock_key,
        )
        start = Event()

        with ThreadPoolExecutor(max_workers=2) as executor:
            rotation_future = executor.submit(rotation_worker)
            sign_in_future = executor.submit(sign_in_worker)
            start.set()
            rotation_outcome = rotation_future.result(timeout=20)
            sign_in_outcome = sign_in_future.result(timeout=20)
        with engine.connect() as connection:
            capacity_target = connection.execute(
                select(
                    ApplicationSessionRow.session_token_hash,
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.revocation_reason,
                    ApplicationSessionRow.rotation_counter,
                ).where(ApplicationSessionRow.session_id == target_session)
            ).one()
            active_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revoked_at.is_(None),
                        ApplicationSessionRow.idle_expires_at > sign_in.observed_at,
                        ApplicationSessionRow.absolute_expires_at > sign_in.observed_at,
                    )
                )
                or 0
            )
            evicted_rows = tuple(
                connection.execute(
                    select(ApplicationSessionRow.session_id).where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revocation_reason
                        == "session_capacity_eviction",
                    )
                ).scalars()
            )
            eviction_audit_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(SecurityAuditEventRow.event_name == "session_evicted")
                )
                or 0
            )
        if sign_in_outcome != ("issued", False) or active_count != 10:
            raise FoundationVerificationError(category)
        if rotation_outcome == "rotated":
            if (
                tuple(capacity_target) != (rotated_digest, None, None, 1)
                or len(evicted_rows) != 1
                or evicted_rows[0] not in other_sessions
            ):
                raise FoundationVerificationError(category)
        elif rotation_outcome == "unavailable":
            if tuple(capacity_target) != (
                target_digest,
                sign_in.observed_at,
                "session_capacity_eviction",
                0,
            ) or evicted_rows != (target_session,):
                raise FoundationVerificationError(category)
        else:
            raise FoundationVerificationError(category)
        if eviction_audit_count != 1:
            raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)
        _reset_registration_control(engine)


def _wait_for_backend_lock_wait(engine: Engine, backend_pid: int) -> None:
    deadline = monotonic() + 10
    while monotonic() < deadline:
        with engine.connect() as connection:
            waiting = bool(
                connection.scalar(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_stat_activity "
                        "WHERE pid = :backend_pid AND wait_event_type = 'Lock')"
                    ),
                    {"backend_pid": backend_pid},
                )
            )
        if waiting:
            return
        sleep(0.01)
    raise FoundationVerificationError("application_session_rotation_failed")


def _verify_rotation_digest_lock_concurrency(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "application_session_rotation_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        user_a, _identity_a = _seed_sign_in_identity(engine, seed=248, now=now)
        user_b, _identity_b = _seed_sign_in_identity(engine, seed=249, now=now)
        session_a, digest_a = _seed_sign_in_session(
            engine, user_id=user_a, now=now, token_seed=248
        )
        session_b, digest_b = _seed_sign_in_session(
            engine, user_id=user_b, now=now, token_seed=249
        )
        shared_digest_lock_key = 1_010_248
        requests = (
            _rotation_request(
                user_id=user_a,
                session_id=session_a,
                old_digest=digest_a,
                new_digest=(60_248).to_bytes(4, "big") * 8,
                observed_at=now + timedelta(minutes=1),
                user_lock_key=1_000_248,
                digest_lock_key=shared_digest_lock_key,
            ),
            _rotation_request(
                user_id=user_b,
                session_id=session_b,
                old_digest=digest_b,
                new_digest=(60_249).to_bytes(4, "big") * 8,
                observed_at=now + timedelta(minutes=1),
                user_lock_key=1_000_249,
                digest_lock_key=shared_digest_lock_key,
            ),
        )
        start = Event()

        def rotation_worker(request: ApplicationSessionRotationRequest) -> str:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _rotate_application_session(runtime, request)[0]

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = tuple(
                executor.submit(rotation_worker, request) for request in requests
            )
            start.set()
            outcomes = tuple(future.result(timeout=20) for future in futures)
        if outcomes != ("rotated", "rotated"):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            rows = tuple(
                connection.execute(
                    select(
                        ApplicationSessionRow.session_id,
                        ApplicationSessionRow.session_token_hash,
                        ApplicationSessionRow.rotation_counter,
                    ).where(
                        ApplicationSessionRow.session_id.in_((session_a, session_b))
                    )
                )
            )
        expected_rows = {
            (request.current_session_id, request.new_session_token_hash, 1)
            for request in requests
        }
        if set(rows) != expected_rows:
            raise FoundationVerificationError(category)

        _cleanup_activation_state(engine)
        _reset_registration_control(engine)
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=150, now=now - timedelta(minutes=5)
        )
        target_session, old_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=5),
            token_seed=150,
        )
        shared_new_digest = (60_250).to_bytes(4, "big") * 8
        shared_user_lock_key = 1_000_250
        shared_digest_lock_key = 1_010_250
        rotation = _rotation_request(
            user_id=user_id,
            session_id=target_session,
            old_digest=old_digest,
            new_digest=shared_new_digest,
            observed_at=now + timedelta(minutes=1),
            user_lock_key=shared_user_lock_key,
            digest_lock_key=shared_digest_lock_key,
        )
        attempt = _consumed_activation_attempt(
            runtime, seed=150, now=now, intent="sign_in"
        )
        sign_in = replace(
            _sign_in_request(
                attempt,
                seed=150,
                observed_at=now + timedelta(minutes=2),
                user_id=user_id,
                identity_id=identity_id,
                session_token_hash=shared_new_digest,
            ),
            user_session_set_lock_key=shared_user_lock_key,
            session_digest_lock_key=shared_digest_lock_key,
        )
        sign_in_pid: list[int] = []
        sign_in_started = Event()
        rotation_started = Event()

        def blocked_sign_in_worker() -> tuple[str, bool]:
            with runtime.factories.auth() as session:
                session.begin()
                sign_in_pid.append(
                    int(session.scalar(text("SELECT pg_catalog.pg_backend_pid()")) or 0)
                )
                sign_in_started.set()
                result = PostgresqlAuthPersistenceGateway(
                    session, lambda: None
                ).sign_in_existing_binding_and_issue_application_session(sign_in)
                session.commit()
            return (str(result.outcome), bool(result.replayed))

        def losing_rotation_worker() -> str:
            rotation_started.set()
            try:
                _rotate_application_session(runtime, rotation)
            except PersistenceConflictError:
                return "conflict"
            return "unexpected"

        with engine.connect() as blocker:
            blocker.begin()
            blocker.execute(
                text("SELECT pg_catalog.pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": shared_digest_lock_key},
            )
            with ThreadPoolExecutor(max_workers=2) as executor:
                sign_in_future = executor.submit(blocked_sign_in_worker)
                if not sign_in_started.wait(timeout=10) or not sign_in_pid:
                    raise FoundationVerificationError(category)
                _wait_for_backend_lock_wait(engine, sign_in_pid[0])
                rotation_future = executor.submit(losing_rotation_worker)
                if not rotation_started.wait(timeout=10):
                    raise FoundationVerificationError(category)
                blocker.commit()
                sign_in_outcome = sign_in_future.result(timeout=20)
                rotation_outcome = rotation_future.result(timeout=20)
        with engine.connect() as connection:
            target = connection.execute(
                select(
                    ApplicationSessionRow.session_token_hash,
                    ApplicationSessionRow.rotation_counter,
                    ApplicationSessionRow.last_seen_at,
                ).where(ApplicationSessionRow.session_id == target_session)
            ).one()
            digest_owners = tuple(
                connection.execute(
                    select(ApplicationSessionRow.session_id).where(
                        ApplicationSessionRow.session_token_hash == shared_new_digest
                    )
                ).scalars()
            )
            rotation_audit_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(SecurityAuditEventRow.event_name == "session_rotated")
                )
                or 0
            )
        if (
            sign_in_outcome != ("issued", False)
            or rotation_outcome != "conflict"
            or tuple(target) != (old_digest, 0, now - timedelta(minutes=5))
            or digest_owners != (sign_in.session_id,)
            or rotation_audit_count != 0
        ):
            raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)
        _reset_registration_control(engine)


def _verify_rotation_search_path_poisoning(
    engine: Engine,
    _runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "application_session_rotation_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        user_id, _identity_id = _seed_sign_in_identity(engine, seed=252, now=now)
        session_id, old_digest = _seed_sign_in_session(
            engine, user_id=user_id, now=now, token_seed=252
        )
        request = _rotation_request(
            user_id=user_id,
            session_id=session_id,
            old_digest=old_digest,
            new_digest=(60_252).to_bytes(4, "big") * 8,
            observed_at=now + timedelta(minutes=1),
            user_lock_key=1_000_252,
            digest_lock_key=1_010_252,
        )
        with engine.connect() as connection:
            transaction = connection.begin()
            connection.execute(text("SET LOCAL search_path = pg_temp"))
            connection.execute(
                text(
                    "CREATE TEMP TABLE application_sessions (session_id uuid, "
                    "session_token_hash bytea, rotation_counter integer)"
                )
            )
            connection.execute(
                text(
                    "CREATE FUNCTION pg_temp.rotate_application_session("
                    "uuid, uuid, bytea, bytea, bigint, bigint, jsonb, "
                    "timestamptz, uuid, uuid) RETURNS TABLE ("
                    "outcome text, user_id uuid, session_id uuid, "
                    "last_seen_at timestamptz, idle_expires_at timestamptz, "
                    "absolute_expires_at timestamptz, rotation_counter integer) "
                    "LANGUAGE SQL AS 'SELECT ''unavailable''::text, NULL::uuid, "
                    "NULL::uuid, NULL::timestamptz, NULL::timestamptz, "
                    "NULL::timestamptz, NULL::integer'"
                )
            )
            connection.execute(text("SET LOCAL ROLE gmi_auth_runtime"))
            with Session(bind=connection) as session:
                result = PostgresqlAuthPersistenceGateway(
                    session, lambda: None
                ).rotate_application_session(request)
                if result.outcome != "rotated" or result.rotation_counter != 1:
                    raise FoundationVerificationError(category)
            transaction.rollback()
        with engine.connect() as connection:
            row = connection.execute(
                select(
                    ApplicationSessionRow.session_token_hash,
                    ApplicationSessionRow.last_seen_at,
                    ApplicationSessionRow.rotation_counter,
                ).where(ApplicationSessionRow.session_id == session_id)
            ).one()
            audit_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(
                        SecurityAuditEventRow.security_audit_event_id
                        == request.session_rotated_event_id
                    )
                )
                or 0
            )
        if tuple(row) != (old_digest, now, 0) or audit_count != 0:
            raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_rotation_migration_lifecycle(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
    role_state: _TaskRoleState,
) -> None:
    category: FailureCategory = "application_session_rotation_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        user_id, _identity_id = _seed_sign_in_identity(engine, seed=251, now=now)
        session_id, old_digest = _seed_sign_in_session(
            engine, user_id=user_id, now=now, token_seed=251
        )
        new_digest = (70_251).to_bytes(4, "big") * 8
        request = _rotation_request(
            user_id=user_id,
            session_id=session_id,
            old_digest=old_digest,
            new_digest=new_digest,
            observed_at=now + timedelta(minutes=1),
            user_lock_key=1_020_251,
            digest_lock_key=1_030_251,
        )
        if _rotate_application_session(runtime, request)[0] != "rotated":
            raise FoundationVerificationError(category)
        try:
            with migration_engine.connect() as connection:
                _run_alembic(connection, "downgrade", "g16r0009")
        except FoundationVerificationError:
            with engine.connect() as connection:
                if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,):
                    raise FoundationVerificationError(category) from None
        else:
            raise FoundationVerificationError(category)

        with engine.begin() as connection:
            connection.execute(
                delete(SecurityAuditEventRow).where(
                    SecurityAuditEventRow.event_name == "session_rotated"
                )
            )
        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16r0009")
        with engine.connect() as connection:
            preserved = connection.execute(
                select(
                    ApplicationSessionRow.session_token_hash,
                    ApplicationSessionRow.last_seen_at,
                    ApplicationSessionRow.idle_expires_at,
                    ApplicationSessionRow.rotation_counter,
                    ApplicationSessionRow.safe_client_metadata,
                ).where(ApplicationSessionRow.session_id == session_id)
            ).one()
            if (
                _current_revision(connection) != ("g16r0009",)
                or _schema_function_count(connection) != 10
                or tuple(preserved)
                != (
                    new_digest,
                    request.observed_at,
                    request.observed_at + timedelta(hours=12),
                    1,
                    dict(request.safe_client_metadata),
                )
            ):
                raise FoundationVerificationError(category)
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)

        _cleanup_activation_state(engine)
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql(
                "CREATE VIEW gmi.g16u_dependency_probe AS SELECT outcome FROM "
                "gmi.rotate_application_session(NULL::uuid, NULL::uuid, "
                "NULL::bytea, NULL::bytea, NULL::bigint, NULL::bigint, "
                "NULL::jsonb, NULL::timestamptz, NULL::uuid, NULL::uuid)"
            )
        try:
            with migration_engine.connect() as connection:
                _run_alembic(connection, "downgrade", "g16r0009")
        except FoundationVerificationError:
            with engine.connect() as connection:
                if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,):
                    raise FoundationVerificationError(category) from None
        else:
            raise FoundationVerificationError(category)
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql("DROP VIEW gmi.g16u_dependency_probe RESTRICT")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_application_session_rotation(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
    role_state: _TaskRoleState,
) -> None:
    _verify_rotation_success_and_replay(engine, runtime)
    _verify_rotation_unavailable_and_conflicts(engine, runtime)
    _verify_rotation_concurrency(engine, runtime)
    _verify_rotation_touch_and_revoke_concurrency(engine, runtime)
    _verify_rotation_sign_in_and_eviction_concurrency(engine, runtime)
    _verify_rotation_digest_lock_concurrency(engine, runtime)
    _verify_rotation_search_path_poisoning(engine, runtime)
    _verify_rotation_migration_lifecycle(engine, migration_engine, runtime, role_state)


def _list_active_own_session_summaries(
    runtime: _RoleSpecificRuntime,
    *,
    user_id: UUID,
    observed_at: datetime,
) -> tuple[AuthenticatedApplicationSessionSummary, ...]:
    with PostgresqlAuthenticatedPersistenceUnitOfWork(
        runtime.factories.authenticated,
        owner_user_id=user_id,
    ) as unit:
        result = unit.application_sessions.list_active_summaries(
            user_id,
            observed_at=observed_at,
        )
        unit.commit()
    return result


def _other_session_revocation_request(
    *,
    user_id: UUID,
    current_session_id: UUID,
    current_digest: bytes,
    target_session_id: UUID,
    observed_at: datetime,
    user_lock_key: int,
    event_id: UUID | None = None,
) -> OtherApplicationSessionRevocationRequest:
    return OtherApplicationSessionRevocationRequest(
        expected_user_id=user_id,
        current_session_id=current_session_id,
        current_session_token_hash=current_digest,
        target_session_id=target_session_id,
        user_session_set_lock_key=user_lock_key,
        observed_at=observed_at,
        session_revoked_event_id=event_id or uuid4(),
        correlation_id=uuid4(),
    )


def _all_session_revocation_request(
    *,
    user_id: UUID,
    current_session_id: UUID,
    current_digest: bytes,
    observed_at: datetime,
    user_lock_key: int,
    event_id: UUID | None = None,
) -> AllApplicationSessionsRevocationRequest:
    return AllApplicationSessionsRevocationRequest(
        expected_user_id=user_id,
        current_session_id=current_session_id,
        current_session_token_hash=current_digest,
        user_session_set_lock_key=user_lock_key,
        observed_at=observed_at,
        all_sessions_revoked_event_id=event_id or uuid4(),
        correlation_id=uuid4(),
    )


def _revoke_one_other_own_session(
    runtime: _RoleSpecificRuntime,
    request: OtherApplicationSessionRevocationRequest,
) -> tuple[str, UUID | None, UUID | None, datetime | None, str | None]:
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        result = unit.gateway.revoke_one_other_own_application_session(request)
        unit.commit()
    return (
        str(result.outcome),
        result.user_id,
        result.session_id,
        result.revoked_at,
        result.revocation_reason,
    )


def _revoke_all_own_sessions(
    runtime: _RoleSpecificRuntime,
    request: AllApplicationSessionsRevocationRequest,
) -> tuple[str, UUID | None, datetime | None, int | None]:
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        result = unit.gateway.revoke_all_application_sessions(request)
        unit.commit()
    return (
        str(result.outcome),
        result.user_id,
        result.revoked_at,
        result.revoked_count,
    )


def _verify_own_session_summary_matrix(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "own_session_management_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    observed_at = now + timedelta(minutes=1)
    try:
        ordinary_user, _identity = _seed_sign_in_identity(
            engine,
            seed=301,
            now=now - timedelta(minutes=10),
        )
        operator_user, _operator_identity = _seed_sign_in_identity(
            engine,
            seed=302,
            now=now - timedelta(minutes=10),
            role="operator_admin",
        )
        inactive_user, _inactive_identity = _seed_sign_in_identity(
            engine,
            seed=303,
            now=now - timedelta(minutes=10),
            status="disabled",
        )
        session_ids = tuple(
            _seed_sign_in_session(
                engine,
                user_id=ordinary_user,
                now=now - timedelta(minutes=10),
                token_seed=seed,
            )[0]
            for seed in (301, 302, 303)
        )
        operator_session, _operator_digest = _seed_sign_in_session(
            engine,
            user_id=operator_user,
            now=now - timedelta(minutes=10),
            token_seed=304,
        )
        _seed_sign_in_session(
            engine,
            user_id=inactive_user,
            now=now - timedelta(minutes=10),
            token_seed=305,
        )
        session_table = cast(Table, ApplicationSessionRow.__table__)
        with engine.begin() as connection:
            connection.execute(
                session_table.update()
                .where(ApplicationSessionRow.session_id == session_ids[0])
                .values(
                    last_seen_at=now - timedelta(minutes=1),
                    safe_client_metadata={
                        "client_kind": "browser",
                        "browser_family": "chrome",
                        "operating_system_family": "windows",
                        "unknown_nested": {"ignored": True},
                    },
                )
            )
            connection.execute(
                session_table.update()
                .where(ApplicationSessionRow.session_id == session_ids[1])
                .values(
                    last_seen_at=now - timedelta(minutes=2),
                    safe_client_metadata={
                        "client_kind": "browser",
                        "browser_family": "firefox",
                    },
                )
            )
            connection.execute(
                session_table.update()
                .where(ApplicationSessionRow.session_id == session_ids[2])
                .values(last_seen_at=now - timedelta(minutes=3))
            )
        summaries = _list_active_own_session_summaries(
            runtime,
            user_id=ordinary_user,
            observed_at=observed_at,
        )
        if (
            not all(
                type(item) is AuthenticatedApplicationSessionSummary
                for item in summaries
            )
            or tuple(item.session_id for item in summaries) != session_ids
            or summaries[0].browser_family != "chrome"
            or summaries[0].operating_system_family != "windows"
            or summaries[1].browser_family != "firefox"
            or summaries[2].browser_family is not None
            or summaries[2].operating_system_family is not None
        ):
            raise FoundationVerificationError(category)
        operator_summaries = _list_active_own_session_summaries(
            runtime,
            user_id=operator_user,
            observed_at=observed_at,
        )
        if tuple(item.session_id for item in operator_summaries) != (operator_session,):
            raise FoundationVerificationError(category)
        if _list_active_own_session_summaries(
            runtime,
            user_id=inactive_user,
            observed_at=observed_at,
        ):
            raise FoundationVerificationError(category)

        with engine.connect() as connection:
            before = tuple(
                connection.execute(
                    select(
                        ApplicationSessionRow.session_id,
                        ApplicationSessionRow.last_seen_at,
                        ApplicationSessionRow.safe_client_metadata,
                    ).where(ApplicationSessionRow.user_id == ordinary_user)
                )
            )
            audit_count = int(
                connection.scalar(
                    select(func.count()).select_from(SecurityAuditEventRow)
                )
                or 0
            )
        _list_active_own_session_summaries(
            runtime,
            user_id=ordinary_user,
            observed_at=observed_at,
        )
        with engine.connect() as connection:
            after = tuple(
                connection.execute(
                    select(
                        ApplicationSessionRow.session_id,
                        ApplicationSessionRow.last_seen_at,
                        ApplicationSessionRow.safe_client_metadata,
                    ).where(ApplicationSessionRow.user_id == ordinary_user)
                )
            )
            after_audit_count = int(
                connection.scalar(
                    select(func.count()).select_from(SecurityAuditEventRow)
                )
                or 0
            )
        if before != after or audit_count != after_audit_count:
            raise FoundationVerificationError(category)

        _cleanup_activation_state(engine)
        ten_user, _identity = _seed_sign_in_identity(
            engine,
            seed=306,
            now=now - timedelta(minutes=10),
        )
        ten_ids = tuple(
            _seed_sign_in_session(
                engine,
                user_id=ten_user,
                now=now - timedelta(minutes=10),
                token_seed=310 + index,
            )[0]
            for index in range(10)
        )
        ten_summaries = _list_active_own_session_summaries(
            runtime,
            user_id=ten_user,
            observed_at=observed_at,
        )
        if len(ten_summaries) != 10 or {
            item.session_id for item in ten_summaries
        } != set(ten_ids):
            raise FoundationVerificationError(category)
        _seed_sign_in_session(
            engine,
            user_id=ten_user,
            now=now - timedelta(minutes=10),
            token_seed=320,
        )
        try:
            _list_active_own_session_summaries(
                runtime,
                user_id=ten_user,
                observed_at=observed_at,
            )
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError(category)

        _cleanup_activation_state(engine)
        invalid_user, _identity = _seed_sign_in_identity(
            engine,
            seed=321,
            now=now - timedelta(minutes=10),
        )
        invalid_session, _digest = _seed_sign_in_session(
            engine,
            user_id=invalid_user,
            now=now - timedelta(minutes=10),
            token_seed=321,
        )
        with engine.begin() as connection:
            connection.execute(
                session_table.update()
                .where(ApplicationSessionRow.session_id == invalid_session)
                .values(safe_client_metadata={"client_kind": "native"})
            )
        try:
            _list_active_own_session_summaries(
                runtime,
                user_id=invalid_user,
                observed_at=observed_at,
            )
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError(category)

        with runtime.factories.authenticated() as session:
            session.begin()
            set_transaction_local_owner_context(session, invalid_user)
            for statement in (
                "SELECT session_token_hash FROM gmi.application_sessions",
                "SELECT rotation_counter FROM gmi.application_sessions",
                "SELECT revocation_reason FROM gmi.application_sessions",
                "UPDATE gmi.application_sessions SET last_seen_at = last_seen_at",
            ):
                try:
                    session.execute(text(statement))
                except SQLAlchemyError:
                    session.rollback()
                    session.begin()
                    set_transaction_local_owner_context(session, invalid_user)
                else:
                    session.rollback()
                    raise FoundationVerificationError(category)
            session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_own_session_mutation_matrix(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "own_session_management_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    observed_at = now + timedelta(minutes=1)
    try:
        user_id, _identity = _seed_sign_in_identity(
            engine,
            seed=330,
            now=now - timedelta(minutes=10),
        )
        actor_id, actor_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=10),
            token_seed=330,
        )
        target_id, _target_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=9),
            token_seed=331,
        )
        foreign_user, _foreign_identity = _seed_sign_in_identity(
            engine,
            seed=331,
            now=now - timedelta(minutes=10),
        )
        foreign_id, _foreign_digest = _seed_sign_in_session(
            engine,
            user_id=foreign_user,
            now=now - timedelta(minutes=10),
            token_seed=332,
        )
        with engine.connect() as connection:
            target_before = connection.execute(
                select(
                    ApplicationSessionRow.user_id,
                    ApplicationSessionRow.session_token_hash,
                    ApplicationSessionRow.created_at,
                    ApplicationSessionRow.last_seen_at,
                    ApplicationSessionRow.idle_expires_at,
                    ApplicationSessionRow.absolute_expires_at,
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.revocation_reason,
                    ApplicationSessionRow.rotation_counter,
                    ApplicationSessionRow.safe_client_metadata,
                ).where(ApplicationSessionRow.session_id == target_id)
            ).one()
            before_values = (
                *tuple(target_before[:6]),
                target_before[8],
                dict(target_before[9]),
            )
        request = _other_session_revocation_request(
            user_id=user_id,
            current_session_id=actor_id,
            current_digest=actor_digest,
            target_session_id=target_id,
            observed_at=observed_at,
            user_lock_key=1_100_330,
        )
        result = _revoke_one_other_own_session(runtime, request)
        if result != (
            "revoked",
            user_id,
            target_id,
            observed_at,
            "user_revoked_session",
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            target_after = connection.execute(
                select(
                    ApplicationSessionRow.user_id,
                    ApplicationSessionRow.session_token_hash,
                    ApplicationSessionRow.created_at,
                    ApplicationSessionRow.last_seen_at,
                    ApplicationSessionRow.idle_expires_at,
                    ApplicationSessionRow.absolute_expires_at,
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.revocation_reason,
                    ApplicationSessionRow.rotation_counter,
                    ApplicationSessionRow.safe_client_metadata,
                ).where(ApplicationSessionRow.session_id == target_id)
            ).one()
            after_values = (
                *tuple(target_after[:6]),
                target_after[8],
                dict(target_after[9]),
            )
            audit = connection.execute(
                select(
                    SecurityAuditEventRow.event_name,
                    SecurityAuditEventRow.outcome,
                    SecurityAuditEventRow.reason_code,
                    SecurityAuditEventRow.subject_user_id,
                    SecurityAuditEventRow.application_session_id,
                ).where(
                    SecurityAuditEventRow.security_audit_event_id
                    == request.session_revoked_event_id
                )
            ).one()
        if (
            before_values != after_values
            or target_after[6] != observed_at
            or target_after[7] != "user_revoked_session"
            or tuple(audit)
            != (
                "session_revoked",
                "succeeded",
                "user_revoked_session",
                user_id,
                target_id,
            )
        ):
            raise FoundationVerificationError(category)

        unavailable_requests = (
            replace(
                request, target_session_id=actor_id, session_revoked_event_id=uuid4()
            ),
            replace(
                request, target_session_id=foreign_id, session_revoked_event_id=uuid4()
            ),
            replace(
                request, target_session_id=uuid4(), session_revoked_event_id=uuid4()
            ),
            replace(request, session_revoked_event_id=uuid4()),
        )
        for unavailable_request in unavailable_requests:
            if _revoke_one_other_own_session(runtime, unavailable_request) != (
                "unavailable",
                None,
                None,
                None,
                None,
            ):
                raise FoundationVerificationError(category)
        collision_target, _digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=8),
            token_seed=333,
        )
        collision = replace(request, target_session_id=collision_target)
        try:
            _revoke_one_other_own_session(runtime, collision)
        except PersistenceConflictError:
            pass
        else:
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            if (
                connection.scalar(
                    select(ApplicationSessionRow.revoked_at).where(
                        ApplicationSessionRow.session_id == collision_target
                    )
                )
                is not None
            ):
                raise FoundationVerificationError(category)

        _cleanup_activation_state(engine)
        all_user, _identity = _seed_sign_in_identity(
            engine,
            seed=340,
            now=now - timedelta(minutes=10),
        )
        active_sessions = tuple(
            _seed_sign_in_session(
                engine,
                user_id=all_user,
                now=now - timedelta(minutes=10 - index),
                token_seed=340 + index,
            )
            for index in range(3)
        )
        excluded_revoked, _digest = _seed_sign_in_session(
            engine,
            user_id=all_user,
            now=now - timedelta(minutes=10),
            token_seed=343,
            revoked=True,
        )
        request_all = _all_session_revocation_request(
            user_id=all_user,
            current_session_id=active_sessions[0][0],
            current_digest=active_sessions[0][1],
            observed_at=observed_at,
            user_lock_key=1_100_340,
        )
        if _revoke_all_own_sessions(runtime, request_all) != (
            "revoked",
            all_user,
            observed_at,
            3,
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            active_rows = tuple(
                connection.execute(
                    select(
                        ApplicationSessionRow.session_id,
                        ApplicationSessionRow.revoked_at,
                        ApplicationSessionRow.revocation_reason,
                    ).where(
                        ApplicationSessionRow.session_id.in_(
                            tuple(session_id for session_id, _digest in active_sessions)
                        )
                    )
                )
            )
            excluded_reason = connection.execute(
                select(
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.revocation_reason,
                ).where(ApplicationSessionRow.session_id == excluded_revoked)
            ).one()
            aggregate_audits = tuple(
                connection.execute(
                    select(
                        SecurityAuditEventRow.event_name,
                        SecurityAuditEventRow.reason_code,
                        SecurityAuditEventRow.application_session_id,
                    ).where(
                        SecurityAuditEventRow.security_audit_event_id
                        == request_all.all_sessions_revoked_event_id
                    )
                )
            )
        if (
            len(active_rows) != 3
            or any(
                row[1:] != (observed_at, "user_revoked_all_sessions")
                for row in active_rows
            )
            or excluded_reason[1] != "synthetic-revocation"
            or tuple((row[0], row[1], row[2]) for row in aggregate_audits)
            != (("all_sessions_revoked", "user_revoked_all_sessions", None),)
            or _revoke_all_own_sessions(runtime, request_all)
            != ("unavailable", None, None, None)
        ):
            raise FoundationVerificationError(category)

        _cleanup_activation_state(engine)
        above_user, _identity = _seed_sign_in_identity(
            engine,
            seed=350,
            now=now - timedelta(minutes=10),
        )
        above_sessions = tuple(
            _seed_sign_in_session(
                engine,
                user_id=above_user,
                now=now - timedelta(minutes=10),
                token_seed=350 + index,
            )
            for index in range(11)
        )
        above_request = _all_session_revocation_request(
            user_id=above_user,
            current_session_id=above_sessions[0][0],
            current_digest=above_sessions[0][1],
            observed_at=observed_at,
            user_lock_key=1_100_350,
        )
        try:
            _revoke_all_own_sessions(runtime, above_request)
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            revoked_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(ApplicationSessionRow.revoked_at.is_not(None))
                )
                or 0
            )
            audit_count = int(
                connection.scalar(
                    select(func.count()).select_from(SecurityAuditEventRow)
                )
                or 0
            )
        if revoked_count or audit_count:
            raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_own_session_concurrency(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    category: FailureCategory = "own_session_management_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        user_id, _identity = _seed_sign_in_identity(
            engine,
            seed=370,
            now=now - timedelta(minutes=10),
        )
        sessions = tuple(
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now - timedelta(minutes=10),
                token_seed=370 + index,
            )
            for index in range(3)
        )
        observed_at = now + timedelta(minutes=1)
        shared_lock = 1_100_370
        one_request = _other_session_revocation_request(
            user_id=user_id,
            current_session_id=sessions[0][0],
            current_digest=sessions[0][1],
            target_session_id=sessions[1][0],
            observed_at=observed_at,
            user_lock_key=shared_lock,
        )
        all_request = _all_session_revocation_request(
            user_id=user_id,
            current_session_id=sessions[0][0],
            current_digest=sessions[0][1],
            observed_at=observed_at,
            user_lock_key=shared_lock,
        )
        start = Event()

        def one_worker() -> str:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            return _revoke_one_other_own_session(runtime, one_request)[0]

        def all_worker() -> tuple[str, int | None]:
            if not start.wait(timeout=10):
                raise FoundationVerificationError(category)
            result = _revoke_all_own_sessions(runtime, all_request)
            return (result[0], result[3])

        with ThreadPoolExecutor(max_workers=2) as executor:
            one_future = executor.submit(one_worker)
            all_future = executor.submit(all_worker)
            start.set()
            one_outcome = one_future.result(timeout=20)
            all_outcome = all_future.result(timeout=20)
        if (one_outcome, all_outcome) not in (
            ("revoked", ("revoked", 2)),
            ("unavailable", ("revoked", 3)),
        ):
            raise FoundationVerificationError(category)
        with engine.connect() as connection:
            rows = tuple(
                connection.execute(
                    select(
                        ApplicationSessionRow.revoked_at,
                        ApplicationSessionRow.revocation_reason,
                    ).where(
                        ApplicationSessionRow.session_id.in_(
                            tuple(session_id for session_id, _digest in sessions)
                        )
                    )
                )
            )
            audit_names = tuple(
                connection.execute(
                    select(SecurityAuditEventRow.event_name).where(
                        SecurityAuditEventRow.subject_user_id == user_id
                    )
                ).scalars()
            )
        if (
            len(rows) != 3
            or any(row[0] != observed_at for row in rows)
            or audit_names.count("all_sessions_revoked") != 1
            or audit_names.count("session_revoked")
            != (1 if one_outcome == "revoked" else 0)
        ):
            raise FoundationVerificationError(category)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_own_session_migration_lifecycle(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
    role_state: _TaskRoleState,
) -> None:
    category: FailureCategory = "own_session_management_failed"
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16t0010")
        with engine.connect() as connection:
            if (
                _current_revision(connection) != ("g16t0010",)
                or _schema_function_count(connection) != 11
                or not connection.scalar(
                    text(
                        "SELECT pg_catalog.has_table_privilege("
                        "'gmi_authenticated_runtime', "
                        "'gmi.application_sessions', 'SELECT')"
                    )
                )
                or not connection.scalar(
                    text(
                        "SELECT pg_catalog.has_column_privilege("
                        "'gmi_authenticated_runtime', "
                        "'gmi.application_sessions', 'last_seen_at', 'UPDATE')"
                    )
                )
            ):
                raise FoundationVerificationError(category)
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)

        user_id, _identity = _seed_sign_in_identity(
            engine,
            seed=380,
            now=now - timedelta(minutes=10),
        )
        actor_id, actor_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=10),
            token_seed=380,
        )
        target_id, _target_digest = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now - timedelta(minutes=10),
            token_seed=381,
        )
        request = _other_session_revocation_request(
            user_id=user_id,
            current_session_id=actor_id,
            current_digest=actor_digest,
            target_session_id=target_id,
            observed_at=now + timedelta(minutes=1),
            user_lock_key=1_100_380,
        )
        if _revoke_one_other_own_session(runtime, request)[0] != "revoked":
            raise FoundationVerificationError(category)
        try:
            with migration_engine.connect() as connection:
                _run_alembic(connection, "downgrade", "g16t0010")
        except FoundationVerificationError:
            with engine.connect() as connection:
                if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,):
                    raise FoundationVerificationError(category) from None
        else:
            raise FoundationVerificationError(category)
        _cleanup_activation_state(engine)

        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql(
                "CREATE VIEW gmi.g16w_dependency_probe AS SELECT outcome FROM "
                "gmi.revoke_all_application_sessions(NULL::uuid, NULL::uuid, "
                "NULL::bytea, NULL::bigint, NULL::timestamptz, NULL::uuid, "
                "NULL::uuid)"
            )
        try:
            with migration_engine.connect() as connection:
                _run_alembic(connection, "downgrade", "g16t0010")
        except FoundationVerificationError:
            with engine.connect() as connection:
                if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,):
                    raise FoundationVerificationError(category) from None
        else:
            raise FoundationVerificationError(category)
        with migration_engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            connection.exec_driver_sql("DROP VIEW gmi.g16w_dependency_probe RESTRICT")

        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16t0010")
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(category) from None
    finally:
        _cleanup_activation_state(engine)


def _verify_own_session_management(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
    role_state: _TaskRoleState,
) -> None:
    _verify_own_session_summary_matrix(engine, runtime)
    _verify_own_session_mutation_matrix(engine, runtime)
    _verify_own_session_concurrency(engine, runtime)
    _verify_own_session_migration_lifecycle(
        engine,
        migration_engine,
        runtime,
        role_state,
    )


def _assert_sign_in_success_state(
    engine: Engine,
    request: ExistingBindingSignInSessionRequest,
) -> None:
    try:
        with engine.connect() as connection:
            identity = connection.execute(
                select(
                    ExternalIdentityRow.normalized_email,
                    ExternalIdentityRow.email_verified,
                    ExternalIdentityRow.last_seen_at,
                ).where(
                    ExternalIdentityRow.external_identity_id
                    == request.expected_external_identity_id
                )
            ).one()
            session_row = (
                connection.execute(
                    text(
                        "SELECT user_id, session_token_hash, created_at, last_seen_at, "
                        "idle_expires_at, absolute_expires_at, revoked_at, "
                        "revocation_reason, rotation_counter, safe_client_metadata "
                        "FROM gmi.application_sessions WHERE session_id = :session_id"
                    ),
                    {"session_id": request.session_id},
                )
                .mappings()
                .first()
            )
            if session_row is None:
                raise FoundationVerificationError("existing_binding_sign_in_failed")
            attempt = (
                connection.execute(
                    text(
                        "SELECT completed_at, sign_in_user_id, "
                        "sign_in_external_identity_id, sign_in_session_id, "
                        "sign_in_replay_digest, activation_user_id, "
                        "activation_external_identity_id, activation_session_id, "
                        "activation_replay_digest FROM gmi.oidc_authorization_attempts "
                        "WHERE authorization_attempt_id = :attempt_id"
                    ),
                    {"attempt_id": request.authorization_attempt_id},
                )
                .mappings()
                .first()
            )
            if attempt is None:
                raise FoundationVerificationError("existing_binding_sign_in_failed")
            audits = tuple(
                connection.execute(
                    text(
                        "SELECT event_name, intent, authorization_attempt_id "
                        "FROM gmi.security_audit_events "
                        "WHERE authorization_attempt_id = :attempt_id "
                        "AND event_name IN ('login_succeeded', 'session_issued')"
                    ),
                    {"attempt_id": request.authorization_attempt_id},
                )
                .mappings()
                .all()
            )
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("existing_binding_sign_in_failed") from None
    if tuple(identity) != (
        request.normalized_email,
        True,
        request.observed_at,
    ):
        raise FoundationVerificationError("existing_binding_sign_in_failed")
    if (
        session_row["user_id"] != request.expected_user_id
        or session_row["session_token_hash"] != request.session_token_hash
        or session_row["created_at"] != request.observed_at
        or session_row["last_seen_at"] != request.observed_at
        or session_row["idle_expires_at"] != request.observed_at + timedelta(hours=12)
        or session_row["absolute_expires_at"]
        != request.observed_at + timedelta(days=30)
        or session_row["revoked_at"] is not None
        or session_row["revocation_reason"] is not None
        or session_row["rotation_counter"] != 0
        or session_row["safe_client_metadata"] != dict(request.safe_client_metadata)
        or attempt["completed_at"] != request.observed_at
        or attempt["sign_in_user_id"] != request.expected_user_id
        or attempt["sign_in_external_identity_id"]
        != request.expected_external_identity_id
        or attempt["sign_in_session_id"] != request.session_id
        or attempt["sign_in_replay_digest"] != request.sign_in_replay_digest
        or any(
            value is not None
            for value in (
                attempt["activation_user_id"],
                attempt["activation_external_identity_id"],
                attempt["activation_session_id"],
                attempt["activation_replay_digest"],
            )
        )
        or {(audit["event_name"], audit["intent"]) for audit in audits}
        != {("login_succeeded", "sign_in"), ("session_issued", "sign_in")}
        or any(audit["authorization_attempt_id"] is None for audit in audits)
    ):
        raise FoundationVerificationError("existing_binding_sign_in_failed")


def _verify_g16q_gateway_downgrade_compatibility(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
    request: ExistingBindingSignInSessionRequest,
) -> None:
    with migration_engine.connect() as connection:
        _run_alembic(connection, "downgrade", "g16n0007")
    with engine.connect() as connection:
        if _current_revision(connection) != ("g16n0007",):
            raise FoundationVerificationError("existing_binding_sign_in_failed")
    if _sign_in(runtime, request) != ("issued", True):
        raise FoundationVerificationError("existing_binding_sign_in_failed")
    with migration_engine.connect() as connection:
        _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
    if _sign_in(runtime, request) != ("issued", True):
        raise FoundationVerificationError("existing_binding_sign_in_failed")


def _concurrent_sign_in_results(
    runtime: _RoleSpecificRuntime,
    requests: tuple[
        ExistingBindingSignInSessionRequest,
        ExistingBindingSignInSessionRequest,
    ],
) -> tuple[tuple[str, bool], tuple[str, bool]]:
    start = Event()

    def worker(request: ExistingBindingSignInSessionRequest) -> tuple[str, bool]:
        if not start.wait(timeout=10):
            raise FoundationVerificationError("existing_binding_sign_in_failed")
        return _sign_in(runtime, request)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = tuple(executor.submit(worker, request) for request in requests)
        start.set()
        results = tuple(future.result(timeout=20) for future in futures)
    return cast(tuple[tuple[str, bool], tuple[str, bool]], tuple(sorted(results)))


def _verify_existing_binding_sign_in(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
    role_state: _TaskRoleState,
) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    stage_category: FailureCategory = "existing_binding_sign_in_failed"
    try:
        _cleanup_activation_state(engine)
        _reset_registration_control(engine)

        for seed, role, paused in ((150, "user", False), (151, "operator_admin", True)):
            stage_category = "existing_binding_sign_in_failed"
            try:
                user_id, identity_id = _seed_sign_in_identity(
                    engine, seed=seed, now=now, role=role
                )
            except SQLAlchemyError:
                raise FoundationVerificationError(stage_category) from None
            if paused:
                with engine.begin() as connection:
                    connection.execute(
                        text(
                            "UPDATE gmi.authentication_control_state "
                            "SET registration_enabled = false, version = version + 1, "
                            "changed_at = transaction_timestamp(), "
                            "changed_by = :changed_by, "
                            "change_reason = 'synthetic' "
                            "WHERE singleton_id = 1"
                        ),
                        {"changed_by": uuid4()},
                    )
            stage_category = "existing_binding_sign_in_failed"
            attempt = _consumed_activation_attempt(
                runtime, seed=seed, now=now, intent="sign_in"
            )
            request = _sign_in_request(
                attempt,
                seed=seed,
                observed_at=now + timedelta(minutes=2),
                user_id=user_id,
                identity_id=identity_id,
            )
            stage_category = "existing_binding_sign_in_failed"
            if _sign_in(runtime, request) != ("issued", False):
                raise FoundationVerificationError(stage_category)
            with engine.connect() as connection:
                durable_session_count = int(
                    connection.scalar(
                        select(func.count())
                        .select_from(ApplicationSessionRow)
                        .where(ApplicationSessionRow.session_id == request.session_id)
                    )
                    or 0
                )
            if durable_session_count != 1:
                raise FoundationVerificationError(stage_category)
            stage_category = "existing_binding_sign_in_failed"
            _assert_sign_in_success_state(engine, request)
            stage_category = "existing_binding_sign_in_failed"
            if _sign_in(runtime, request) != ("issued", True):
                raise FoundationVerificationError(stage_category)
            stage_category = "existing_binding_sign_in_failed"
            _expect_sign_in_conflict(
                runtime, replace(request, session_issued_event_id=uuid4())
            )
            if seed == 150:
                _verify_g16q_gateway_downgrade_compatibility(
                    engine, migration_engine, runtime, request
                )
            stage_category = "existing_binding_sign_in_failed"
            _cleanup_activation_state(engine)
            _reset_registration_control(engine)

        stage_category = "existing_binding_sign_in_failed"
        failure_cases = (
            (152, "sign_up", "active", "sign_in_intent_rejected", False),
            (153, "operator_step_up", "active", "sign_in_intent_rejected", False),
            (154, "sign_in", "active", "identity_not_found", False),
            (155, "sign_in", "disabled", "account_unavailable", True),
            (156, "sign_in", "deletion_pending", "account_unavailable", True),
            (157, "sign_in", "deleted", "account_unavailable", True),
        )
        for seed, intent, status, category, with_identity in failure_cases:
            stage_category = "existing_binding_sign_in_failed"
            if with_identity:
                user_id, identity_id = _seed_sign_in_identity(
                    engine, seed=seed, now=now, status=status
                )
            else:
                user_id, identity_id = uuid4(), uuid4()
            stage_category = "existing_binding_sign_in_failed"
            attempt = _consumed_activation_attempt(
                runtime, seed=seed, now=now, intent=intent
            )
            request = _sign_in_request(
                attempt,
                seed=seed,
                observed_at=now + timedelta(minutes=2),
                user_id=user_id,
                identity_id=identity_id,
            )
            stage_category = "existing_binding_sign_in_failed"
            if _sign_in(runtime, request) != ("unavailable", False):
                raise FoundationVerificationError(stage_category)
            stage_category = "existing_binding_sign_in_failed"
            if _sign_in_category(engine, request.authorization_attempt_id) != category:
                raise FoundationVerificationError(stage_category)
            stage_category = "existing_binding_sign_in_failed"
            if _sign_in(runtime, request) != ("unavailable", True):
                raise FoundationVerificationError(stage_category)
            stage_category = "existing_binding_sign_in_failed"
            _expect_sign_in_conflict(runtime, replace(request, correlation_id=uuid4()))
            stage_category = "existing_binding_sign_in_failed"
            _cleanup_activation_state(engine)

        for seed, mismatch in ((161, "identity"), (162, "user")):
            user_id, identity_id = _seed_sign_in_identity(engine, seed=seed, now=now)
            attempt = _consumed_activation_attempt(
                runtime, seed=seed, now=now, intent="sign_in"
            )
            request = _sign_in_request(
                attempt,
                seed=seed,
                observed_at=now + timedelta(minutes=2),
                user_id=(uuid4() if mismatch == "user" else user_id),
                identity_id=(uuid4() if mismatch == "identity" else identity_id),
            )
            if (
                _sign_in(runtime, request) != ("unavailable", False)
                or _sign_in_category(engine, request.authorization_attempt_id)
                != "identity_not_found"
            ):
                raise FoundationVerificationError(stage_category)
            _cleanup_activation_state(engine)

        for seed, establish_null in ((163, False), (164, True)):
            user_id, identity_id = _seed_sign_in_identity(
                engine,
                seed=seed,
                now=now,
                normalized_email=f"old-{seed}@example.invalid",
            )
            if establish_null:
                with engine.begin() as connection:
                    connection.execute(
                        text(
                            "UPDATE gmi.external_identities "
                            "SET normalized_email = NULL, email_verified = false "
                            "WHERE external_identity_id = :identity_id"
                        ),
                        {"identity_id": identity_id},
                    )
            attempt = _consumed_activation_attempt(
                runtime, seed=seed, now=now, intent="sign_in"
            )
            request = _sign_in_request(
                attempt,
                seed=seed,
                observed_at=now + timedelta(minutes=2),
                user_id=user_id,
                identity_id=identity_id,
                normalized_email=f"new-{seed}@example.invalid",
            )
            if _sign_in(runtime, request) != ("issued", False):
                raise FoundationVerificationError(stage_category)
            _assert_sign_in_success_state(engine, request)
            _cleanup_activation_state(engine)

        email_seed = 165
        user_id, identity_id = _seed_sign_in_identity(engine, seed=email_seed, now=now)
        _other_user, _other_identity = _seed_sign_in_identity(
            engine,
            seed=166,
            now=now,
            normalized_email="occupied-email@example.invalid",
        )
        attempt = _consumed_activation_attempt(
            runtime, seed=email_seed, now=now, intent="sign_in"
        )
        request = _sign_in_request(
            attempt,
            seed=email_seed,
            observed_at=now + timedelta(minutes=2),
            user_id=user_id,
            identity_id=identity_id,
            normalized_email="occupied-email@example.invalid",
        )
        if (
            _sign_in(runtime, request) != ("unavailable", False)
            or _sign_in_category(engine, request.authorization_attempt_id)
            != "normalized_email_conflict"
        ):
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        future_identity_seed = 167
        user_id, identity_id = _seed_sign_in_identity(
            engine,
            seed=future_identity_seed,
            now=now,
            last_seen_at=now + timedelta(minutes=5),
        )
        attempt = _consumed_activation_attempt(
            runtime, seed=future_identity_seed, now=now, intent="sign_in"
        )
        request = _sign_in_request(
            attempt,
            seed=future_identity_seed,
            observed_at=now + timedelta(minutes=2),
            user_id=user_id,
            identity_id=identity_id,
        )
        try:
            _sign_in(runtime, request)
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError(stage_category)
        if _sign_in_category(engine, request.authorization_attempt_id) is not None:
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        nine_seed = 168
        user_id, identity_id = _seed_sign_in_identity(engine, seed=nine_seed, now=now)
        for offset in range(9):
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now,
                token_seed=nine_seed * 10 + offset,
            )
        attempt = _consumed_activation_attempt(
            runtime, seed=nine_seed, now=now, intent="sign_in"
        )
        request = _sign_in_request(
            attempt,
            seed=nine_seed,
            observed_at=now + timedelta(minutes=2),
            user_id=user_id,
            identity_id=identity_id,
        )
        if _sign_in(runtime, request) != ("issued", False):
            raise FoundationVerificationError(stage_category)
        with engine.connect() as connection:
            active_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revoked_at.is_(None),
                        ApplicationSessionRow.idle_expires_at > request.observed_at,
                        ApplicationSessionRow.absolute_expires_at > request.observed_at,
                    )
                )
                or 0
            )
        if active_count != 10:
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        exclusion_seed = 169
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=exclusion_seed, now=now
        )
        for offset in range(5):
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now,
                token_seed=exclusion_seed * 10 + offset,
                idle_delta=timedelta(minutes=2),
            )
        for offset in range(5, 10):
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now,
                token_seed=exclusion_seed * 10 + offset,
                revoked=True,
            )
        attempt = _consumed_activation_attempt(
            runtime, seed=exclusion_seed, now=now, intent="sign_in"
        )
        request = _sign_in_request(
            attempt,
            seed=exclusion_seed,
            observed_at=now + timedelta(minutes=2),
            user_id=user_id,
            identity_id=identity_id,
        )
        if _sign_in(runtime, request) != ("issued", False):
            raise FoundationVerificationError(stage_category)
        with engine.connect() as connection:
            total_rows = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(ApplicationSessionRow.user_id == user_id)
                )
                or 0
            )
            active_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revoked_at.is_(None),
                        ApplicationSessionRow.idle_expires_at > request.observed_at,
                        ApplicationSessionRow.absolute_expires_at > request.observed_at,
                    )
                )
                or 0
            )
        if (total_rows, active_count) != (11, 1):
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        future_session_seed = 170
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=future_session_seed, now=now
        )
        _future_session, _future_hash = _seed_sign_in_session(
            engine,
            user_id=user_id,
            now=now + timedelta(minutes=5),
            token_seed=future_session_seed,
        )
        attempt = _consumed_activation_attempt(
            runtime, seed=future_session_seed, now=now, intent="sign_in"
        )
        request = _sign_in_request(
            attempt,
            seed=future_session_seed,
            observed_at=now + timedelta(minutes=2),
            user_id=user_id,
            identity_id=identity_id,
        )
        try:
            _sign_in(runtime, request)
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError(stage_category)
        if _sign_in_category(engine, request.authorization_attempt_id) is not None:
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        same_attempt_seed = 171
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=same_attempt_seed, now=now
        )
        attempt = _consumed_activation_attempt(
            runtime, seed=same_attempt_seed, now=now, intent="sign_in"
        )
        request = _sign_in_request(
            attempt,
            seed=same_attempt_seed,
            observed_at=now + timedelta(minutes=2),
            user_id=user_id,
            identity_id=identity_id,
        )
        if _concurrent_sign_in_results(runtime, (request, request)) != (
            ("issued", False),
            ("issued", True),
        ):
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        capacity_race_seed = 172
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=capacity_race_seed, now=now
        )
        for offset in range(9):
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now,
                token_seed=capacity_race_seed * 10 + offset,
            )
        attempts = (
            _consumed_activation_attempt(
                runtime, seed=capacity_race_seed, now=now, intent="sign_in"
            ),
            _consumed_activation_attempt(
                runtime, seed=capacity_race_seed + 1, now=now, intent="sign_in"
            ),
        )
        requests = tuple(
            replace(
                _sign_in_request(
                    attempt,
                    seed=seed,
                    observed_at=now + timedelta(minutes=2),
                    user_id=user_id,
                    identity_id=identity_id,
                    provider_subject=(
                        f"synthetic-existing-subject-{capacity_race_seed}"
                    ),
                    normalized_email=f"existing-{capacity_race_seed}@example.invalid",
                ),
                user_session_set_lock_key=900_001,
            )
            for seed, attempt in zip(
                (capacity_race_seed, capacity_race_seed + 1),
                attempts,
                strict=True,
            )
        )
        if _concurrent_sign_in_results(
            runtime,
            cast(
                tuple[
                    ExistingBindingSignInSessionRequest,
                    ExistingBindingSignInSessionRequest,
                ],
                requests,
            ),
        ) != (("issued", False), ("issued", False)):
            raise FoundationVerificationError(stage_category)
        categories = sorted(
            filter(
                None,
                (
                    _sign_in_category(engine, request.authorization_attempt_id)
                    for request in requests
                ),
            )
        )
        with engine.connect() as connection:
            active_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revoked_at.is_(None),
                        ApplicationSessionRow.idle_expires_at > requests[0].observed_at,
                        ApplicationSessionRow.absolute_expires_at
                        > requests[0].observed_at,
                    )
                )
                or 0
            )
            eviction_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(
                        SecurityAuditEventRow.event_name == "session_evicted",
                        SecurityAuditEventRow.authorization_attempt_id.in_(
                            tuple(
                                request.authorization_attempt_id for request in requests
                            )
                        ),
                    )
                )
                or 0
            )
        if categories or active_count != 10 or eviction_count != 1:
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        count_ten_race_seed = 175
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=count_ten_race_seed, now=now
        )
        original_sessions = tuple(
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now,
                token_seed=count_ten_race_seed * 10 + offset,
            )[0]
            for offset in range(10)
        )
        count_ten_attempts = tuple(
            _consumed_activation_attempt(
                runtime, seed=count_ten_race_seed + offset, now=now, intent="sign_in"
            )
            for offset in range(2)
        )
        count_ten_requests = tuple(
            replace(
                _sign_in_request(
                    attempt,
                    seed=count_ten_race_seed + offset,
                    observed_at=now + timedelta(minutes=2),
                    user_id=user_id,
                    identity_id=identity_id,
                    provider_subject=(
                        f"synthetic-existing-subject-{count_ten_race_seed}"
                    ),
                    normalized_email=(
                        f"existing-{count_ten_race_seed}@example.invalid"
                    ),
                ),
                user_session_set_lock_key=900_002,
            )
            for offset, attempt in enumerate(count_ten_attempts)
        )
        if _concurrent_sign_in_results(
            runtime,
            cast(
                tuple[
                    ExistingBindingSignInSessionRequest,
                    ExistingBindingSignInSessionRequest,
                ],
                count_ten_requests,
            ),
        ) != (("issued", False), ("issued", False)):
            raise FoundationVerificationError(stage_category)
        with engine.connect() as connection:
            evicted_sessions = tuple(
                connection.execute(
                    select(ApplicationSessionRow.session_id)
                    .where(
                        ApplicationSessionRow.session_id.in_(original_sessions),
                        ApplicationSessionRow.revocation_reason
                        == "session_capacity_eviction",
                    )
                    .order_by(ApplicationSessionRow.session_id)
                ).scalars()
            )
            active_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revoked_at.is_(None),
                        ApplicationSessionRow.idle_expires_at
                        > count_ten_requests[1].observed_at,
                        ApplicationSessionRow.absolute_expires_at
                        > count_ten_requests[1].observed_at,
                    )
                )
                or 0
            )
            eviction_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(SecurityAuditEventRow.event_name == "session_evicted")
                )
                or 0
            )
        if (
            evicted_sessions != tuple(sorted(original_sessions)[:2])
            or active_count != 10
            or eviction_count != 2
        ):
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        terminal_collision_seed = 177
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=terminal_collision_seed, now=now
        )
        attempt = _consumed_activation_attempt(
            runtime, seed=terminal_collision_seed, now=now, intent="sign_in"
        )
        with engine.connect() as connection:
            occupied_event_id = connection.scalar(
                select(SecurityAuditEventRow.security_audit_event_id)
                .where(
                    SecurityAuditEventRow.authorization_attempt_id
                    == attempt["authorization_attempt_id"]
                )
                .order_by(SecurityAuditEventRow.security_audit_event_id)
                .limit(1)
            )
        if occupied_event_id is None:
            raise FoundationVerificationError(stage_category)
        request = replace(
            _sign_in_request(
                attempt,
                seed=terminal_collision_seed,
                observed_at=now + timedelta(minutes=2),
                user_id=user_id,
                identity_id=identity_id,
            ),
            terminal_event_id=occupied_event_id,
        )
        _expect_sign_in_conflict(runtime, request)
        if _sign_in_category(engine, request.authorization_attempt_id) is not None:
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        advisory_collision_requests = []
        for offset in range(2):
            seed = 178 + offset
            collision_user, collision_identity = _seed_sign_in_identity(
                engine, seed=seed, now=now
            )
            collision_attempt = _consumed_activation_attempt(
                runtime, seed=seed, now=now, intent="sign_in"
            )
            advisory_collision_requests.append(
                replace(
                    _sign_in_request(
                        collision_attempt,
                        seed=seed,
                        observed_at=now + timedelta(minutes=2),
                        user_id=collision_user,
                        identity_id=collision_identity,
                    ),
                    identity_lock_key=910_001,
                    email_lock_key=910_002,
                    user_session_set_lock_key=910_003,
                    session_digest_lock_key=910_004,
                )
            )
        if _concurrent_sign_in_results(
            runtime,
            cast(
                tuple[
                    ExistingBindingSignInSessionRequest,
                    ExistingBindingSignInSessionRequest,
                ],
                tuple(advisory_collision_requests),
            ),
        ) != (("issued", False), ("issued", False)):
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        stage_category = "existing_binding_sign_in_failed"
        collision_seed = 158
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=collision_seed, now=now
        )
        other_user, _other_identity = _seed_sign_in_identity(engine, seed=159, now=now)
        occupied_session, _occupied_hash = _seed_sign_in_session(
            engine, user_id=other_user, now=now, token_seed=159
        )
        attempt = _consumed_activation_attempt(
            runtime, seed=collision_seed, now=now, intent="sign_in"
        )
        request = _sign_in_request(
            attempt,
            seed=collision_seed,
            observed_at=now + timedelta(minutes=2),
            user_id=user_id,
            identity_id=identity_id,
            session_id=occupied_session,
        )
        if (
            _sign_in(runtime, request) != ("unavailable", False)
            or _sign_in_category(engine, request.authorization_attempt_id)
            != "session_issuance_conflict"
        ):
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        stage_category = "existing_binding_sign_in_failed"
        capacity_seed = 160
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=capacity_seed, now=now
        )
        capacity_sessions = tuple(
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now,
                token_seed=capacity_seed * 10 + offset,
            )
            for offset in range(10)
        )
        expected_victim = min(session_id for session_id, _token in capacity_sessions)
        attempt = _consumed_activation_attempt(
            runtime, seed=capacity_seed, now=now, intent="sign_in"
        )
        request = _sign_in_request(
            attempt,
            seed=capacity_seed,
            observed_at=now + timedelta(minutes=2),
            user_id=user_id,
            identity_id=identity_id,
        )
        if _sign_in(runtime, request) != ("issued", False):
            raise FoundationVerificationError(stage_category)
        with engine.connect() as connection:
            active_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(
                        ApplicationSessionRow.user_id == user_id,
                        ApplicationSessionRow.revoked_at.is_(None),
                        ApplicationSessionRow.idle_expires_at > request.observed_at,
                        ApplicationSessionRow.absolute_expires_at > request.observed_at,
                    )
                )
                or 0
            )
            victim = connection.execute(
                select(
                    ApplicationSessionRow.revoked_at,
                    ApplicationSessionRow.revocation_reason,
                ).where(ApplicationSessionRow.session_id == expected_victim)
            ).one()
            eviction_audit = connection.execute(
                select(
                    SecurityAuditEventRow.event_name,
                    SecurityAuditEventRow.outcome,
                    SecurityAuditEventRow.reason_code,
                    SecurityAuditEventRow.application_session_id,
                ).where(
                    SecurityAuditEventRow.security_audit_event_id
                    == request.terminal_event_id
                )
            ).one()
        before_replay = (active_count, tuple(victim), tuple(eviction_audit))
        if (
            before_replay
            != (
                10,
                (request.observed_at, "session_capacity_eviction"),
                (
                    "session_evicted",
                    "succeeded",
                    "session_capacity_eviction",
                    expected_victim,
                ),
            )
            or _sign_in_category(engine, request.authorization_attempt_id) is not None
            or _sign_in(runtime, request) != ("issued", True)
        ):
            raise FoundationVerificationError(stage_category)
        with engine.connect() as connection:
            if (
                int(
                    connection.scalar(
                        select(func.count())
                        .select_from(SecurityAuditEventRow)
                        .where(
                            SecurityAuditEventRow.authorization_attempt_id
                            == request.authorization_attempt_id,
                            SecurityAuditEventRow.event_name == "session_evicted",
                        )
                    )
                    or 0
                )
                != 1
            ):
                raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        over_runtime_seed = 173
        user_id, identity_id = _seed_sign_in_identity(
            engine, seed=over_runtime_seed, now=now
        )
        for offset in range(11):
            _seed_sign_in_session(
                engine,
                user_id=user_id,
                now=now,
                token_seed=over_runtime_seed * 10 + offset,
            )
        attempt = _consumed_activation_attempt(
            runtime, seed=over_runtime_seed, now=now, intent="sign_in"
        )
        request = _sign_in_request(
            attempt,
            seed=over_runtime_seed,
            observed_at=now + timedelta(minutes=2),
            user_id=user_id,
            identity_id=identity_id,
        )
        try:
            _sign_in(runtime, request)
        except PersistenceValidationError:
            pass
        else:
            raise FoundationVerificationError(stage_category)
        with engine.connect() as connection:
            attempt_state = connection.execute(
                select(
                    OidcAuthorizationAttemptRow.completed_at,
                    OidcAuthorizationAttemptRow.failed_at,
                    OidcAuthorizationAttemptRow.failure_category,
                ).where(
                    OidcAuthorizationAttemptRow.authorization_attempt_id
                    == request.authorization_attempt_id
                )
            ).one()
            new_session_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(ApplicationSessionRow)
                    .where(ApplicationSessionRow.session_id == request.session_id)
                )
                or 0
            )
            audit_count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(SecurityAuditEventRow)
                    .where(
                        SecurityAuditEventRow.authorization_attempt_id
                        == request.authorization_attempt_id,
                        SecurityAuditEventRow.event_name.in_(
                            (
                                "login_succeeded",
                                "session_issued",
                                "login_failed",
                                "session_evicted",
                            )
                        ),
                    )
                )
                or 0
            )
        if (
            tuple(attempt_state) != (None, None, None)
            or new_session_count
            or audit_count
        ):
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)

        stage_category = "existing_binding_sign_in_failed"
        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16l0006")
        over_capacity_user, _over_capacity_identity = _seed_sign_in_identity(
            engine, seed=174, now=now
        )
        for offset in range(11):
            _seed_sign_in_session(
                engine,
                user_id=over_capacity_user,
                now=now,
                token_seed=1740 + offset,
            )
        try:
            with migration_engine.connect() as connection:
                _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        except FoundationVerificationError:
            with engine.connect() as connection:
                if _current_revision(connection) != ("g16l0006",):
                    raise FoundationVerificationError(stage_category) from None
        else:
            raise FoundationVerificationError(stage_category)
        _cleanup_activation_state(engine)
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(stage_category) from None
    finally:
        _cleanup_activation_state(engine)
        _reset_registration_control(engine)


def _current_revision(connection: Connection) -> tuple[str, ...]:
    return tuple(
        str(value)
        for value in connection.exec_driver_sql(
            "SELECT version_num FROM public.gmi_alembic_version"
        ).scalars()
    )


def _forbidden_schema_object_counts(connection: Connection) -> tuple[int, ...]:
    return (
        _schema_relation_count(connection, "vmS"),
        _schema_trigger_count(connection),
    )


def _assert_root_state(connection: Connection) -> None:
    if not _schema_exists(connection, "gmi") or not _version_table_exists(connection):
        raise FoundationVerificationError("schema_state_rejected")
    if _current_revision(connection) != (EXPECTED_ALEMBIC_ROOT,):
        raise FoundationVerificationError("schema_state_rejected")
    if inspect(connection).get_table_names(schema="gmi"):
        raise FoundationVerificationError("schema_state_rejected")
    if (
        any(_forbidden_schema_object_counts(connection))
        or _schema_function_count(connection)
        or _schema_policy_count(connection)
    ):
        raise FoundationVerificationError("schema_state_rejected")


_EXPECTED_COLUMNS: Final = {
    "users": (
        ("user_id", "uuid", None, False),
        ("role", "varchar", 32, False),
        ("status", "varchar", 32, False),
        ("created_at", "timestamptz", None, False),
        ("updated_at", "timestamptz", None, False),
        ("deleted_at", "timestamptz", None, True),
    ),
    "external_identities": (
        ("external_identity_id", "uuid", None, False),
        ("user_id", "uuid", None, False),
        ("issuer", "varchar", 2048, False),
        ("subject", "varchar", 512, False),
        ("normalized_email", "varchar", 320, True),
        ("email_verified", "boolean", None, False),
        ("created_at", "timestamptz", None, False),
        ("last_seen_at", "timestamptz", None, False),
    ),
    "authentication_control_state": (
        ("singleton_id", "smallint", None, False),
        ("registration_enabled", "boolean", None, False),
        ("version", "bigint", None, False),
        ("created_at", "timestamptz", None, False),
        ("changed_at", "timestamptz", None, False),
        ("changed_by", "uuid", None, True),
        ("change_reason", "varchar", None, True),
    ),
    "invitations": (
        ("invitation_id", "uuid", None, False),
        ("invited_email", "varchar", 320, False),
        ("token_hash", "bytea", None, False),
        ("created_at", "timestamptz", None, False),
        ("expires_at", "timestamptz", None, False),
        ("consumed_at", "timestamptz", None, True),
        ("consumed_by_user_id", "uuid", None, True),
        ("revoked_at", "timestamptz", None, True),
    ),
    "application_sessions": (
        ("session_id", "uuid", None, False),
        ("user_id", "uuid", None, False),
        ("session_token_hash", "bytea", None, False),
        ("created_at", "timestamptz", None, False),
        ("last_seen_at", "timestamptz", None, False),
        ("idle_expires_at", "timestamptz", None, False),
        ("absolute_expires_at", "timestamptz", None, False),
        ("revoked_at", "timestamptz", None, True),
        ("revocation_reason", "varchar", 120, True),
        ("rotation_counter", "integer", None, False),
        ("safe_client_metadata", "jsonb", None, False),
    ),
    "oidc_authorization_attempts": (
        ("authorization_attempt_id", "uuid", None, False),
        ("handle_digest", "bytea", None, False),
        ("provider_issuer", "varchar", None, False),
        ("client_identity", "varchar", None, False),
        ("intent", "varchar", None, False),
        ("state_digest", "bytea", None, False),
        ("nonce_digest", "bytea", None, False),
        ("sealed_pkce_verifier", "bytea", None, False),
        ("sealing_key_id", "varchar", None, False),
        ("return_destination", "varchar", None, False),
        ("created_at", "timestamptz", None, False),
        ("expires_at", "timestamptz", None, False),
        ("consumed_at", "timestamptz", None, True),
        ("completed_at", "timestamptz", None, True),
        ("failed_at", "timestamptz", None, True),
        ("failure_category", "varchar", None, True),
        ("correlation_id", "uuid", None, False),
        ("activation_user_id", "uuid", None, True),
        ("activation_external_identity_id", "uuid", None, True),
        ("activation_session_id", "uuid", None, True),
        ("activation_replay_digest", "bytea", None, True),
        ("sign_in_user_id", "uuid", None, True),
        ("sign_in_external_identity_id", "uuid", None, True),
        ("sign_in_session_id", "uuid", None, True),
        ("sign_in_replay_digest", "bytea", None, True),
    ),
    "security_audit_events": (
        ("security_audit_event_id", "uuid", None, False),
        ("occurred_at", "timestamptz", None, False),
        ("event_name", "varchar", None, False),
        ("outcome", "varchar", None, False),
        ("reason_code", "varchar", None, True),
        ("authorization_attempt_id", "uuid", None, True),
        ("provider_alias", "varchar", None, False),
        ("intent", "varchar", None, True),
        ("correlation_id", "uuid", None, False),
        ("subject_user_id", "uuid", None, True),
        ("external_identity_id", "uuid", None, True),
        ("application_session_id", "uuid", None, True),
    ),
}

_EXPECTED_PRIMARY_KEYS: Final = {
    "users": ("pk_users", ("user_id",)),
    "external_identities": (
        "pk_external_identities",
        ("external_identity_id",),
    ),
    "authentication_control_state": (
        "pk_authentication_control_state",
        ("singleton_id",),
    ),
    "invitations": ("pk_invitations", ("invitation_id",)),
    "application_sessions": ("pk_application_sessions", ("session_id",)),
    "oidc_authorization_attempts": (
        "pk_oidc_authorization_attempts",
        ("authorization_attempt_id",),
    ),
    "security_audit_events": (
        "pk_security_audit_events",
        ("security_audit_event_id",),
    ),
}

_EXPECTED_FOREIGN_KEYS: Final = {
    "users": (),
    "external_identities": (
        (
            "fk_external_identities_user_id_users",
            ("user_id",),
            "gmi",
            "users",
            ("user_id",),
        ),
    ),
    "authentication_control_state": (),
    "invitations": (
        (
            "fk_invitations_consumed_by_user_id_users",
            ("consumed_by_user_id",),
            "gmi",
            "users",
            ("user_id",),
        ),
    ),
    "application_sessions": (
        (
            "fk_application_sessions_user_id_users",
            ("user_id",),
            "gmi",
            "users",
            ("user_id",),
        ),
    ),
    "oidc_authorization_attempts": (),
    "security_audit_events": (),
}

_EXPECTED_UNIQUE_CONSTRAINTS: Final = {
    "users": (),
    "external_identities": (
        ("uq_external_identities_issuer_subject", ("issuer", "subject")),
        ("uq_external_identities_normalized_email", ("normalized_email",)),
        ("uq_external_identities_user_id", ("user_id",)),
    ),
    "authentication_control_state": (),
    "invitations": (("uq_invitations_token_hash", ("token_hash",)),),
    "application_sessions": (
        (
            "uq_application_sessions_session_token_hash",
            ("session_token_hash",),
        ),
    ),
    "oidc_authorization_attempts": (
        (
            "uq_oidc_authorization_attempts_handle_digest",
            ("handle_digest",),
        ),
        ("uq_oidc_authorization_attempts_nonce_digest", ("nonce_digest",)),
        ("uq_oidc_authorization_attempts_state_digest", ("state_digest",)),
    ),
    "security_audit_events": (),
}

_EXPECTED_CHECKS: Final = {
    "users": {
        "ck_users_deleted_state",
        "ck_users_role_allowed",
        "ck_users_status_allowed",
        "ck_users_updated_at_not_before_created_at",
    },
    "external_identities": {
        "ck_external_identities_issuer_auth_lexical",
        "ck_external_identities_issuer_bounded",
        "ck_external_identities_last_seen_at_not_before_created_at",
        "ck_external_identities_normalized_email_auth_lexical",
        "ck_external_identities_normalized_email_bounded",
        "ck_external_identities_subject_auth_lexical",
        "ck_external_identities_subject_bounded",
        "ck_external_identities_verified_email_present",
    },
    "authentication_control_state": {
        "ck_authentication_control_state_change",
        "ck_authentication_control_state_singleton",
        "ck_authentication_control_state_time",
        "ck_authentication_control_state_version",
    },
    "invitations": {
        "ck_invitations_consumed_at_not_before_created_at",
        "ck_invitations_consumed_or_revoked",
        "ck_invitations_consumed_state",
        "ck_invitations_expires_at_after_created_at",
        "ck_invitations_invited_email_bounded",
        "ck_invitations_revoked_at_not_before_created_at",
        "ck_invitations_token_hash_length",
    },
    "application_sessions": {
        "ck_application_sessions_absolute_expires_at_after_created_at",
        "ck_application_sessions_idle_expires_at_after_created_at",
        "ck_application_sessions_idle_expiry_not_after_absolute_expiry",
        "ck_application_sessions_last_seen_at_not_after_absolute_expiry",
        "ck_application_sessions_last_seen_at_not_before_created_at",
        "ck_application_sessions_revocation_reason_state",
        "ck_application_sessions_revoked_at_not_before_created_at",
        "ck_application_sessions_rotation_counter_nonnegative",
        "ck_application_sessions_safe_client_metadata_object",
        "ck_application_sessions_safe_client_metadata_size",
        "ck_application_sessions_session_token_hash_length",
    },
    "oidc_authorization_attempts": {
        "ck_oidc_authorization_attempts_completion_linkage",
        "ck_oidc_authorization_attempts_activation_replay_digest_32",
        "ck_oidc_authorization_attempts_sign_in_replay_digest_32",
        "ck_oidc_authorization_attempts_client",
        "ck_oidc_authorization_attempts_envelope",
        "ck_oidc_authorization_attempts_failure_category",
        "ck_oidc_authorization_attempts_failure_pair",
        "ck_oidc_authorization_attempts_handle_digest_32",
        "ck_oidc_authorization_attempts_intent",
        "ck_oidc_authorization_attempts_issuer",
        "ck_oidc_authorization_attempts_key_id",
        "ck_oidc_authorization_attempts_nonce_digest_32",
        "ck_oidc_authorization_attempts_return_destination",
        "ck_oidc_authorization_attempts_state_digest_32",
        "ck_oidc_authorization_attempts_terminal_exclusive",
        "ck_oidc_authorization_attempts_time",
    },
    "security_audit_events": {
        "ck_security_audit_events_attempt",
        "ck_security_audit_events_intent",
        "ck_security_audit_events_name",
        "ck_security_audit_events_outcome",
        "ck_security_audit_events_provider",
        "ck_security_audit_events_reason",
        "ck_security_audit_events_subject_links",
        "ck_security_audit_events_time",
    },
}

_EXPECTED_INDEXES: Final = {
    "users": (),
    "external_identities": (("ix_external_identities_user_id", ("user_id",)),),
    "authentication_control_state": (),
    "invitations": (
        ("ix_invitations_consumed_by_user_id", ("consumed_by_user_id",)),
        ("ix_invitations_expires_at", ("expires_at",)),
        ("ix_invitations_invited_email", ("invited_email",)),
    ),
    "application_sessions": (
        (
            "ix_application_sessions_absolute_expires_at",
            ("absolute_expires_at",),
        ),
        (
            "ix_application_sessions_user_absolute_expiry",
            ("user_id", "absolute_expires_at"),
        ),
        (
            "ix_application_sessions_user_active_order",
            ("user_id", "last_seen_at", "created_at", "session_id"),
        ),
        ("ix_application_sessions_user_id", ("user_id",)),
    ),
    "oidc_authorization_attempts": (
        (
            "ix_oidc_authorization_attempts_active_expiry",
            ("expires_at", "authorization_attempt_id"),
        ),
        (
            "ix_oidc_authorization_attempts_completed",
            ("completed_at", "authorization_attempt_id"),
        ),
        (
            "ix_oidc_authorization_attempts_consumed_pending",
            ("consumed_at", "authorization_attempt_id"),
        ),
        (
            "ix_oidc_authorization_attempts_correlation",
            ("correlation_id", "authorization_attempt_id"),
        ),
        (
            "ix_oidc_authorization_attempts_failed",
            ("failed_at", "authorization_attempt_id"),
        ),
        (
            "uq_oidc_authorization_attempts_envelope_nonce",
            ("sealing_key_id", None),
        ),
    ),
    "security_audit_events": (
        (
            "ix_security_audit_events_application_session",
            ("application_session_id", "occurred_at", "security_audit_event_id"),
        ),
        (
            "ix_security_audit_events_attempt",
            (
                "authorization_attempt_id",
                "occurred_at",
                "security_audit_event_id",
            ),
        ),
        (
            "ix_security_audit_events_correlation",
            ("correlation_id", "occurred_at", "security_audit_event_id"),
        ),
        (
            "ix_security_audit_events_external_identity",
            ("external_identity_id", "occurred_at", "security_audit_event_id"),
        ),
        (
            "ix_security_audit_events_name",
            ("event_name", "occurred_at", "security_audit_event_id"),
        ),
        (
            "ix_security_audit_events_occurred",
            ("occurred_at", "security_audit_event_id"),
        ),
        (
            "ix_security_audit_events_subject_user",
            ("subject_user_id", "occurred_at", "security_audit_event_id"),
        ),
    ),
}


def _column_type_signature(type_: object) -> tuple[str, int | None]:
    if isinstance(type_, POSTGRESQL_UUID) and type_.as_uuid:
        return ("uuid", None)
    if isinstance(type_, BYTEA):
        return ("bytea", None)
    if isinstance(type_, JSONB):
        return ("jsonb", None)
    if isinstance(type_, DateTime) and type_.timezone:
        return ("timestamptz", None)
    if isinstance(type_, String):
        return ("varchar", type_.length)
    if isinstance(type_, Boolean):
        return ("boolean", None)
    if isinstance(type_, SmallInteger):
        return ("smallint", None)
    if isinstance(type_, BigInteger):
        return ("bigint", None)
    if isinstance(type_, Integer):
        return ("integer", None)
    raise FoundationVerificationError("schema_state_rejected")


def _assert_exact_table_shape(connection: Connection, table_name: str) -> None:
    inspector = inspect(connection)
    actual_columns = []
    for column in inspector.get_columns(table_name, schema="gmi"):
        type_name, length = _column_type_signature(column["type"])
        if column.get("default") is not None or column.get("identity") is not None:
            raise FoundationVerificationError("schema_state_rejected")
        actual_columns.append(
            (column["name"], type_name, length, bool(column["nullable"]))
        )
    if tuple(actual_columns) != _EXPECTED_COLUMNS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    primary_key = inspector.get_pk_constraint(table_name, schema="gmi")
    actual_primary_key = (
        primary_key.get("name"),
        tuple(primary_key.get("constrained_columns") or ()),
    )
    if actual_primary_key != _EXPECTED_PRIMARY_KEYS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    foreign_keys = []
    for foreign_key in inspector.get_foreign_keys(table_name, schema="gmi"):
        options = foreign_key.get("options") or {}
        if options.get("ondelete") not in (None, "NO ACTION"):
            raise FoundationVerificationError("schema_state_rejected")
        if options.get("onupdate") not in (None, "NO ACTION"):
            raise FoundationVerificationError("schema_state_rejected")
        foreign_keys.append(
            (
                foreign_key.get("name"),
                tuple(foreign_key.get("constrained_columns") or ()),
                foreign_key.get("referred_schema"),
                foreign_key.get("referred_table"),
                tuple(foreign_key.get("referred_columns") or ()),
            )
        )
    if tuple(sorted(foreign_keys)) != _EXPECTED_FOREIGN_KEYS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    unique_constraints = tuple(
        sorted(
            (
                constraint.get("name"),
                tuple(constraint.get("column_names") or ()),
            )
            for constraint in inspector.get_unique_constraints(
                table_name,
                schema="gmi",
            )
        )
    )
    if unique_constraints != _EXPECTED_UNIQUE_CONSTRAINTS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    check_names = {
        constraint.get("name")
        for constraint in inspector.get_check_constraints(table_name, schema="gmi")
    }
    if check_names != _EXPECTED_CHECKS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    indexes = []
    for index in inspector.get_indexes(table_name, schema="gmi"):
        if index.get("duplicates_constraint"):
            continue
        if index.get("unique") and table_name != "oidc_authorization_attempts":
            raise FoundationVerificationError("schema_state_rejected")
        indexes.append((index.get("name"), tuple(index.get("column_names") or ())))
    if tuple(sorted(indexes)) != _EXPECTED_INDEXES[table_name]:
        raise FoundationVerificationError("schema_state_rejected")


def _assert_head_state(connection: Connection) -> int:
    if not _schema_exists(connection, "gmi") or not _version_table_exists(connection):
        raise FoundationVerificationError("schema_state_rejected")
    if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,):
        raise FoundationVerificationError("schema_state_rejected")
    table_names = tuple(sorted(inspect(connection).get_table_names(schema="gmi")))
    if table_names != EXPECTED_DOMAIN_TABLE_NAMES:
        raise FoundationVerificationError("schema_state_rejected")
    if (
        any(_forbidden_schema_object_counts(connection))
        or _schema_column_count(connection) != 107
        or _schema_index_count(connection) != 36
        or _schema_function_count(connection) != 14
        or _schema_policy_count(connection) != 32
    ):
        raise FoundationVerificationError("schema_state_rejected")
    for table_name in EXPECTED_DOMAIN_TABLE_NAMES:
        if table_name in _REPORT_TABLES:
            _assert_report_table_shape(connection, table_name)
        else:
            _assert_exact_table_shape(connection, table_name)
    _assert_report_security(connection)
    return len(table_names)


def _assert_base_state(connection: Connection) -> None:
    if _schema_exists(connection, "gmi"):
        raise FoundationVerificationError("schema_state_rejected")
    if _version_table_exists(connection):
        count = connection.exec_driver_sql(
            "SELECT count(*) FROM public.gmi_alembic_version"
        ).scalar_one()
        if int(count) != 0:
            raise FoundationVerificationError("schema_state_rejected")


def _include_autogenerate_object(
    _object: object,
    name: str | None,
    type_: str,
    _reflected: bool,
    _compare_to: object | None,
) -> bool:
    return not (type_ == "table" and name == "gmi_alembic_version")


def _assert_no_metadata_drift(connection: Connection) -> None:
    options: dict[str, Any] = {
        "target_metadata": POSTGRESQL_METADATA,
        "include_schemas": True,
        "version_table": "gmi_alembic_version",
        "version_table_schema": None,
        "include_object": _include_autogenerate_object,
    }
    migration_context = MigrationContext.configure(connection, opts=options)
    if compare_metadata(migration_context, POSTGRESQL_METADATA):
        raise FoundationVerificationError("metadata_drift_detected")


def _valid_user(*, user_id: UUID, now: datetime) -> UserRow:
    return UserRow(
        user_id=user_id,
        role="user",
        status="active",
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )


def _valid_identity(
    *,
    identity_id: UUID,
    user_id: UUID,
    issuer: str,
    subject: str,
    now: datetime,
) -> ExternalIdentityRow:
    return ExternalIdentityRow(
        external_identity_id=identity_id,
        user_id=user_id,
        issuer=issuer,
        subject=subject,
        normalized_email=f"g16c-{uuid4().hex}@example.invalid",
        email_verified=True,
        created_at=now,
        last_seen_at=now + timedelta(minutes=5),
    )


def _valid_session(
    *,
    session_id: UUID,
    user_id: UUID,
    token_hash: bytes,
    now: datetime,
) -> ApplicationSessionRow:
    return ApplicationSessionRow(
        session_id=session_id,
        user_id=user_id,
        session_token_hash=token_hash,
        created_at=now,
        last_seen_at=now + timedelta(minutes=5),
        idle_expires_at=now + timedelta(hours=1),
        absolute_expires_at=now + timedelta(hours=8),
        revoked_at=now + timedelta(minutes=10),
        revocation_reason="synthetic-revocation",
        rotation_counter=1,
        safe_client_metadata={"client_family": "synthetic"},
    )


def _seed_security_state(engine: Engine) -> _SecurityState:
    now = datetime.now(UTC).replace(microsecond=0)
    user_a, user_b, concurrent_user, disabled_user, deleted_user = (
        uuid4() for _ in range(5)
    )
    identity_a, identity_b, identity_concurrent = (uuid4() for _ in range(3))
    session_a, session_b, session_rotation, session_mixed = (uuid4() for _ in range(4))
    disabled_session, deleted_session = uuid4(), uuid4()
    issuer_a = f"https://synthetic-{uuid4().hex}.example.invalid"
    subject_a = f"synthetic-{uuid4().hex}"
    session_hash_a = secrets.token_bytes(32)
    session_hash_b = secrets.token_bytes(32)
    disabled_session_hash = secrets.token_bytes(32)
    deleted_session_hash = secrets.token_bytes(32)

    def user_row(
        user_id: UUID,
        status: str,
        *,
        deleted_at: datetime | None = None,
    ) -> UserRow:
        return UserRow(
            user_id=user_id,
            role="user",
            status=status,
            created_at=now - timedelta(days=3),
            updated_at=now,
            deleted_at=deleted_at,
        )

    def identity_row(
        identity_id: UUID,
        user_id: UUID,
        issuer: str,
        subject: str,
    ) -> ExternalIdentityRow:
        return ExternalIdentityRow(
            external_identity_id=identity_id,
            user_id=user_id,
            issuer=issuer,
            subject=subject,
            normalized_email=f"synthetic-{uuid4().hex}@example.invalid",
            email_verified=True,
            created_at=now - timedelta(days=2),
            last_seen_at=now - timedelta(hours=1),
        )

    def session_row(
        session_id: UUID,
        user_id: UUID,
        token_hash: bytes,
        *,
        expired: bool = False,
        revoked: bool = False,
    ) -> ApplicationSessionRow:
        created_at = now - timedelta(days=2) if expired else now - timedelta(hours=1)
        absolute_expires_at = (
            now - timedelta(hours=1) if expired else now + timedelta(hours=8)
        )
        idle_expires_at = (
            now - timedelta(hours=2) if expired else now + timedelta(hours=1)
        )
        revoked_at = now - timedelta(minutes=1) if revoked else None
        return ApplicationSessionRow(
            session_id=session_id,
            user_id=user_id,
            session_token_hash=token_hash,
            created_at=created_at,
            last_seen_at=created_at + timedelta(minutes=5),
            idle_expires_at=idle_expires_at,
            absolute_expires_at=absolute_expires_at,
            revoked_at=revoked_at,
            revocation_reason="synthetic-revocation" if revoked else None,
            rotation_counter=0,
            safe_client_metadata={
                "client_kind": "browser",
                "browser_family": "other",
                "operating_system_family": "other",
            },
        )

    try:
        session_factory = create_postgresql_session_factory(engine)
        with session_factory() as session:
            session.add_all(
                (
                    user_row(user_a, "active"),
                    user_row(user_b, "active"),
                    user_row(concurrent_user, "active"),
                    user_row(disabled_user, "disabled"),
                    user_row(deleted_user, "deleted", deleted_at=now),
                )
            )
            session.flush()
            session.add_all(
                (
                    identity_row(identity_a, user_a, issuer_a, subject_a),
                    identity_row(
                        identity_b,
                        user_b,
                        f"https://synthetic-{uuid4().hex}.example.invalid",
                        f"synthetic-{uuid4().hex}",
                    ),
                    identity_row(
                        identity_concurrent,
                        concurrent_user,
                        f"https://synthetic-{uuid4().hex}.example.invalid",
                        f"synthetic-{uuid4().hex}",
                    ),
                    session_row(session_a, user_a, session_hash_a),
                    session_row(session_b, user_b, session_hash_b),
                    session_row(
                        disabled_session,
                        disabled_user,
                        disabled_session_hash,
                        expired=True,
                    ),
                    session_row(
                        deleted_session,
                        deleted_user,
                        deleted_session_hash,
                        revoked=True,
                    ),
                    session_row(
                        session_rotation,
                        user_a,
                        secrets.token_bytes(32),
                    ),
                    session_row(
                        session_mixed,
                        user_a,
                        secrets.token_bytes(32),
                    ),
                )
            )
            session.commit()
    except Exception:
        raise FoundationVerificationError("cross_user_isolation_failed") from None

    return _SecurityState(
        user_a=user_a,
        user_b=user_b,
        concurrent_user=concurrent_user,
        disabled_user=disabled_user,
        deleted_user=deleted_user,
        identity_a=identity_a,
        identity_b=identity_b,
        session_a=session_a,
        session_b=session_b,
        session_rotation=session_rotation,
        session_mixed=session_mixed,
        identity_concurrent=identity_concurrent,
        issuer_a=issuer_a,
        subject_a=subject_a,
        session_hash_a=session_hash_a,
        session_hash_b=session_hash_b,
        disabled_session_hash=disabled_session_hash,
        deleted_session_hash=deleted_session_hash,
        created_at=now,
    )


def _verify_row_round_trip(engine: Engine) -> _RoundTripState:
    session_factory = create_postgresql_session_factory(engine)
    now = datetime.now(UTC).replace(microsecond=0)
    user_id = uuid4()
    identity_id = uuid4()
    session_id = uuid4()
    issuer = f"https://synthetic-{uuid4().hex}.example.invalid"
    subject = f"synthetic-{uuid4().hex}"
    session_token_hash = secrets.token_bytes(32)
    rows = (
        _valid_user(user_id=user_id, now=now),
        _valid_identity(
            identity_id=identity_id,
            user_id=user_id,
            issuer=issuer,
            subject=subject,
            now=now,
        ),
        _valid_session(
            session_id=session_id,
            user_id=user_id,
            token_hash=session_token_hash,
            now=now,
        ),
    )
    try:
        with session_factory() as session:
            session.add(rows[0])
            session.flush()
            session.add_all(rows[1:])
            session.commit()
        with session_factory() as session:
            user = session.get(UserRow, user_id)
            identity = session.get(ExternalIdentityRow, identity_id)
            application_session = session.get(ApplicationSessionRow, session_id)
            if (
                user is None
                or user.role != "user"
                or user.status != "active"
                or user.created_at != now
                or identity is None
                or identity.user_id != user_id
                or identity.issuer != issuer
                or identity.subject != subject
                or application_session is None
                or application_session.user_id != user_id
                or bytes(application_session.session_token_hash) != session_token_hash
                or application_session.rotation_counter != 1
                or application_session.safe_client_metadata
                != {"client_family": "synthetic"}
            ):
                raise FoundationVerificationError("row_round_trip_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("row_round_trip_failed") from None
    return _RoundTripState(
        user_id=user_id,
        issuer=issuer,
        subject=subject,
        session_token_hash=session_token_hash,
        created_at=now,
    )


def _expect_constraint_rejection(
    session_factory: sessionmaker[Session],
    make_rows: Callable[[], Sequence[object]],
) -> None:
    with session_factory() as session:
        session.add_all(make_rows())
        try:
            session.flush()
        except IntegrityError:
            session.rollback()
            return
        session.rollback()
    raise FoundationVerificationError("constraint_matrix_failed")


def _verify_constraint_matrix(engine: Engine, state: _RoundTripState) -> None:
    session_factory = create_postgresql_session_factory(engine)
    now = state.created_at

    def user_with(**changes: object) -> UserRow:
        values: dict[str, object] = {
            "user_id": uuid4(),
            "role": "user",
            "status": "active",
            "created_at": now,
            "updated_at": now,
            "deleted_at": None,
        }
        values.update(changes)
        return UserRow(**values)

    _expect_constraint_rejection(
        session_factory,
        lambda: (user_with(role="unsupported"),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (user_with(status="unsupported"),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (user_with(status="deleted", deleted_at=None),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (user_with(updated_at=now - timedelta(seconds=1)),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            _valid_identity(
                identity_id=uuid4(),
                user_id=state.user_id,
                issuer=state.issuer,
                subject=state.subject,
                now=now,
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            ExternalIdentityRow(
                external_identity_id=uuid4(),
                user_id=state.user_id,
                issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
                subject=f"synthetic-{uuid4().hex}",
                normalized_email=None,
                email_verified=True,
                created_at=now,
                last_seen_at=now,
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            _valid_identity(
                identity_id=uuid4(),
                user_id=uuid4(),
                issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
                subject=f"synthetic-{uuid4().hex}",
                now=now,
            ),
        ),
    )

    def session_with(**changes: object) -> ApplicationSessionRow:
        values: dict[str, object] = {
            "session_id": uuid4(),
            "user_id": state.user_id,
            "session_token_hash": secrets.token_bytes(32),
            "created_at": now,
            "last_seen_at": now,
            "idle_expires_at": now + timedelta(hours=1),
            "absolute_expires_at": now + timedelta(hours=8),
            "revoked_at": None,
            "revocation_reason": None,
            "rotation_counter": 0,
            "safe_client_metadata": {},
        }
        values.update(changes)
        return ApplicationSessionRow(**values)

    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(session_token_hash=b"short"),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(session_token_hash=state.session_token_hash),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(user_id=uuid4()),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            session_with(
                idle_expires_at=now + timedelta(hours=9),
                absolute_expires_at=now + timedelta(hours=8),
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(last_seen_at=now - timedelta(seconds=1)),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(rotation_counter=-1),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(revocation_reason="synthetic-reason"),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            session_with(
                safe_client_metadata=cast(
                    dict[str, object],
                    ["synthetic-non-object"],
                )
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(safe_client_metadata={"payload": "x" * 5000}),),
    )


def _repository_user(user_id: UUID, now: datetime) -> UserRecord:
    return UserRecord(
        user_id=user_id,
        role="user",
        status="active",
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )


def _repository_identity(
    *,
    identity_id: UUID,
    user_id: UUID,
    issuer: str,
    subject: str,
    now: datetime,
) -> ExternalIdentityRecord:
    return ExternalIdentityRecord(
        external_identity_id=identity_id,
        user_id=user_id,
        issuer=issuer,
        subject=subject,
        normalized_email=f"g16d-{uuid4().hex}@example.invalid",
        email_verified=True,
        created_at=now,
        last_seen_at=now,
    )


def _repository_session(
    *,
    session_id: UUID,
    user_id: UUID,
    token_hash: bytes,
    now: datetime,
) -> ApplicationSessionRecord:
    return ApplicationSessionRecord(
        session_id=session_id,
        user_id=user_id,
        session_token_hash=token_hash,
        created_at=now,
        last_seen_at=now,
        idle_expires_at=now + timedelta(hours=1),
        absolute_expires_at=now + timedelta(hours=8),
        revoked_at=None,
        revocation_reason=None,
        rotation_counter=0,
        safe_client_metadata={"client_family": "synthetic"},
    )


class _SyntheticBodyError(RuntimeError):
    """Private verifier-only exception for context rollback acceptance."""


def _verify_repository_create_read_and_uow(engine: Engine) -> _RepositoryState:
    session_factory = create_postgresql_session_factory(engine)
    now = datetime.now(UTC).replace(microsecond=0)
    state = _RepositoryState(
        user_id=uuid4(),
        identity_id=uuid4(),
        session_id=uuid4(),
        issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
        subject=f"synthetic-{uuid4().hex}",
        session_token_hash=secrets.token_bytes(32),
        created_at=now,
    )
    try:
        committed_uow = PostgresqlPersistenceUnitOfWork(session_factory)
        with committed_uow as unit_of_work:
            shared_session = unit_of_work._session
            repositories = (
                unit_of_work.users,
                unit_of_work.external_identities,
                unit_of_work.application_sessions,
            )
            if shared_session is None or any(
                getattr(repository, "_session", None) is not shared_session
                for repository in repositories
            ):
                raise FoundationVerificationError("unit_of_work_failed")
            unit_of_work.users.add(_repository_user(state.user_id, now))
            unit_of_work.external_identities.add(
                _repository_identity(
                    identity_id=state.identity_id,
                    user_id=state.user_id,
                    issuer=state.issuer,
                    subject=state.subject,
                    now=now,
                )
            )
            unit_of_work.application_sessions.add(
                _repository_session(
                    session_id=state.session_id,
                    user_id=state.user_id,
                    token_hash=state.session_token_hash,
                    now=now,
                )
            )
            unit_of_work.commit()
        if committed_uow._session is not None:
            raise FoundationVerificationError("unit_of_work_failed")

        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            user = unit_of_work.users.get(state.user_id)
            identity = unit_of_work.external_identities.get_by_issuer_subject(
                state.issuer,
                state.subject,
            )
            identities = unit_of_work.external_identities.list_for_user(
                state.user_id,
                limit=16,
            )
            application_session = unit_of_work.application_sessions.get_by_token_hash(
                state.session_token_hash
            )
            application_sessions = unit_of_work.application_sessions.list_for_user(
                state.user_id,
                limit=100,
            )
            if (
                user != _repository_user(state.user_id, now)
                or identity is None
                or identity.external_identity_id != state.identity_id
                or identities != (identity,)
                or application_session is None
                or application_session.session_id != state.session_id
                or application_sessions != (application_session,)
            ):
                raise FoundationVerificationError("repository_round_trip_failed")

        rollback_user_id = uuid4()
        rollback_identity_id = uuid4()
        rollback_uow = PostgresqlPersistenceUnitOfWork(session_factory)
        with rollback_uow as unit_of_work:
            unit_of_work.users.add(_repository_user(rollback_user_id, now))
            unit_of_work.external_identities.add(
                _repository_identity(
                    identity_id=rollback_identity_id,
                    user_id=rollback_user_id,
                    issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
                    subject=f"synthetic-{uuid4().hex}",
                    now=now,
                )
            )
            unit_of_work.rollback()
        if rollback_uow._session is not None:
            raise FoundationVerificationError("unit_of_work_failed")
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            if unit_of_work.users.get(rollback_user_id) is not None:
                raise FoundationVerificationError("unit_of_work_failed")

        exception_user_id = uuid4()
        exception_uow = PostgresqlPersistenceUnitOfWork(session_factory)
        marker = _SyntheticBodyError()
        try:
            with exception_uow as unit_of_work:
                unit_of_work.users.add(_repository_user(exception_user_id, now))
                raise marker
        except _SyntheticBodyError as error:
            if error is not marker:
                raise FoundationVerificationError("unit_of_work_failed") from None
        else:
            raise FoundationVerificationError("unit_of_work_failed")
        if exception_uow._session is not None:
            raise FoundationVerificationError("unit_of_work_failed")
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            if unit_of_work.users.get(exception_user_id) is not None:
                raise FoundationVerificationError("unit_of_work_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("repository_round_trip_failed") from None
    return state


def _expect_persistence_error(
    session_factory: sessionmaker[Session],
    expected: type[PersistenceError],
    operation: Callable[[PostgresqlPersistenceUnitOfWork], object],
    failure_category: FailureCategory,
) -> None:
    try:
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            operation(unit_of_work)
    except expected:
        return
    except Exception:
        raise FoundationVerificationError(failure_category) from None
    raise FoundationVerificationError(failure_category)


def _verify_repository_transitions(
    engine: Engine,
    state: _RepositoryState,
) -> _RepositoryState:
    session_factory = create_postgresql_session_factory(engine)
    now = state.created_at
    try:
        lifecycle_at = now + timedelta(minutes=1)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            updated = unit_of_work.users.update_lifecycle(
                state.user_id,
                role="operator_admin",
                status="disabled",
                updated_at=lifecycle_at,
                deleted_at=None,
            )
            if updated.user_id != state.user_id or updated.created_at != now:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed = unit_of_work.users.update_lifecycle(
                state.user_id,
                role="operator_admin",
                status="disabled",
                updated_at=lifecycle_at,
                deleted_at=None,
            )
            if replayed != updated:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceNotFoundError,
            lambda unit_of_work: unit_of_work.users.update_lifecycle(
                uuid4(),
                role="user",
                status="active",
                updated_at=lifecycle_at,
                deleted_at=None,
            ),
            "repository_transition_failed",
        )

        observed_at = now + timedelta(minutes=2)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            observed = unit_of_work.external_identities.update_observation(
                state.identity_id,
                user_id=state.user_id,
                normalized_email=None,
                email_verified=False,
                last_seen_at=observed_at,
            )
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed_observation = unit_of_work.external_identities.update_observation(
                state.identity_id,
                user_id=state.user_id,
                normalized_email=None,
                email_verified=False,
                last_seen_at=observed_at,
            )
            if replayed_observation != observed:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.external_identities.update_observation(
                state.identity_id,
                user_id=state.user_id,
                normalized_email=None,
                email_verified=False,
                last_seen_at=observed_at - timedelta(seconds=1),
            ),
            "repository_transition_failed",
        )
        _expect_persistence_error(
            session_factory,
            PersistenceNotFoundError,
            lambda unit_of_work: unit_of_work.external_identities.update_observation(
                state.identity_id,
                user_id=uuid4(),
                normalized_email=None,
                email_verified=False,
                last_seen_at=observed_at,
            ),
            "repository_transition_failed",
        )

        rotated_hash = secrets.token_bytes(32)
        last_seen_at = now + timedelta(minutes=5)
        idle_expires_at = now + timedelta(hours=2)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            rotated = unit_of_work.application_sessions.rotate(
                state.session_id,
                user_id=state.user_id,
                expected_rotation_counter=0,
                new_session_token_hash=rotated_hash,
                last_seen_at=last_seen_at,
                idle_expires_at=idle_expires_at,
                safe_client_metadata={"client_family": "rotated"},
            )
            if rotated.rotation_counter != 1:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed_rotation = unit_of_work.application_sessions.rotate(
                state.session_id,
                user_id=state.user_id,
                expected_rotation_counter=0,
                new_session_token_hash=rotated_hash,
                last_seen_at=last_seen_at,
                idle_expires_at=idle_expires_at,
                safe_client_metadata={"client_family": "rotated"},
            )
            if replayed_rotation != rotated:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.application_sessions.rotate(
                state.session_id,
                user_id=state.user_id,
                expected_rotation_counter=0,
                new_session_token_hash=secrets.token_bytes(32),
                last_seen_at=last_seen_at,
                idle_expires_at=idle_expires_at,
                safe_client_metadata={"client_family": "rotated"},
            ),
            "repository_transition_failed",
        )
        _expect_persistence_error(
            session_factory,
            PersistenceNotFoundError,
            lambda unit_of_work: unit_of_work.application_sessions.revoke(
                state.session_id,
                user_id=uuid4(),
                revoked_at=now + timedelta(minutes=6),
                revocation_reason=None,
            ),
            "repository_transition_failed",
        )
        session_revoked_at = now + timedelta(minutes=6)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            session_revoked = unit_of_work.application_sessions.revoke(
                state.session_id,
                user_id=state.user_id,
                revoked_at=session_revoked_at,
                revocation_reason="synthetic",
            )
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed_session_revocation = unit_of_work.application_sessions.revoke(
                state.session_id,
                user_id=state.user_id,
                revoked_at=session_revoked_at,
                revocation_reason="synthetic",
            )
            if replayed_session_revocation != session_revoked:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.application_sessions.revoke(
                state.session_id,
                user_id=state.user_id,
                revoked_at=session_revoked_at + timedelta(seconds=1),
                revocation_reason="synthetic",
            ),
            "repository_transition_failed",
        )
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.application_sessions.rotate(
                state.session_id,
                user_id=state.user_id,
                expected_rotation_counter=1,
                new_session_token_hash=secrets.token_bytes(32),
                last_seen_at=last_seen_at,
                idle_expires_at=idle_expires_at,
                safe_client_metadata={},
            ),
            "repository_transition_failed",
        )
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("repository_transition_failed") from None
    return replace(state, session_token_hash=rotated_hash)


def _verify_repository_error_translation(
    engine: Engine,
    state: _RepositoryState,
) -> None:
    session_factory = create_postgresql_session_factory(engine)
    now = state.created_at
    duplicate_session = _repository_session(
        session_id=uuid4(),
        user_id=state.user_id,
        token_hash=state.session_token_hash,
        now=now,
    )
    invalid_user = UserRecord(
        user_id=uuid4(),
        role="user",
        status="active",
        created_at=now,
        updated_at=now - timedelta(seconds=1),
        deleted_at=None,
    )
    _expect_persistence_error(
        session_factory,
        PersistenceConflictError,
        lambda unit_of_work: unit_of_work.external_identities.add(
            _repository_identity(
                identity_id=uuid4(),
                user_id=state.user_id,
                issuer=state.issuer,
                subject=state.subject,
                now=now,
            )
        ),
        "error_translation_failed",
    )
    _expect_persistence_error(
        session_factory,
        PersistenceConflictError,
        lambda unit_of_work: unit_of_work.application_sessions.add(duplicate_session),
        "error_translation_failed",
    )
    _expect_persistence_error(
        session_factory,
        PersistenceValidationError,
        lambda unit_of_work: unit_of_work.external_identities.add(
            _repository_identity(
                identity_id=uuid4(),
                user_id=uuid4(),
                issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
                subject=f"synthetic-{uuid4().hex}",
                now=now,
            )
        ),
        "error_translation_failed",
    )
    _expect_persistence_error(
        session_factory,
        PersistenceValidationError,
        lambda unit_of_work: unit_of_work.users.add(invalid_user),
        "error_translation_failed",
    )
    _expect_persistence_error(
        session_factory,
        PersistenceNotFoundError,
        lambda unit_of_work: unit_of_work.users.update_lifecycle(
            uuid4(),
            role="user",
            status="active",
            updated_at=now,
            deleted_at=None,
        ),
        "error_translation_failed",
    )


def _expect_statement_rejected(
    session_factory: AuthenticatedPostgresqlSessionFactory
    | PreAuthPostgresqlSessionFactory
    | OperatorPostgresqlSessionFactory,
    statement: str,
    parameters: dict[str, object] | None = None,
) -> None:
    with session_factory() as session:
        try:
            session.execute(text(statement), parameters or {})
        except SQLAlchemyError:
            session.rollback()
            return
        session.rollback()
    raise FoundationVerificationError("column_command_restrictions_failed")


def _authenticated_ids(
    session_factory: AuthenticatedPostgresqlSessionFactory,
    owner_user_id: UUID,
    table_name: str,
    id_column: str,
) -> tuple[UUID, ...]:
    with session_factory() as session:
        session.begin()
        set_transaction_local_owner_context(session, owner_user_id)
        values = tuple(
            cast(UUID, value)
            for value in session.execute(
                text(
                    f'SELECT "{id_column}" FROM gmi."{table_name}" '
                    f'ORDER BY "{id_column}"'
                )
            ).scalars()
        )
        session.rollback()
        return values


def _verify_context_and_cross_user_isolation(
    runtime: _RoleSpecificRuntime,
    state: _SecurityState,
) -> None:
    factory = runtime.factories.authenticated
    try:
        with factory() as session:
            if int(session.scalar(text("SELECT count(*) FROM gmi.users")) or 0):
                raise FoundationVerificationError("missing_context_default_deny_failed")
            session.rollback()
        with factory() as session:
            session.begin()
            session.execute(
                text("SELECT pg_catalog.set_config('app.current_user_id', '', true)")
            )
            if int(session.scalar(text("SELECT count(*) FROM gmi.users")) or 0):
                raise FoundationVerificationError("missing_context_default_deny_failed")
            session.rollback()
        with factory() as session:
            session.begin()
            session.execute(
                text(
                    "SELECT pg_catalog.set_config("
                    "'app.current_user_id', 'malformed-context', true)"
                )
            )
            try:
                session.execute(text("SELECT count(*) FROM gmi.users"))
            except SQLAlchemyError:
                session.rollback()
            else:
                session.rollback()
                raise FoundationVerificationError(
                    "malformed_context_fail_closed_failed"
                )

        expected: dict[UUID, dict[str, tuple[UUID, ...]]] = {
            state.user_a: {
                "users": (state.user_a,),
                "external_identities": (state.identity_a,),
                "application_sessions": (
                    state.session_a,
                    state.session_rotation,
                    state.session_mixed,
                ),
            },
            state.user_b: {
                "users": (state.user_b,),
                "external_identities": (state.identity_b,),
                "application_sessions": (state.session_b,),
            },
            state.concurrent_user: {
                "users": (state.concurrent_user,),
                "external_identities": (state.identity_concurrent,),
                "application_sessions": (),
            },
        }
        id_columns = {
            "users": "user_id",
            "external_identities": "external_identity_id",
            "application_sessions": "session_id",
        }
        for owner_user_id, table_expectations in expected.items():
            for table_name, expected_ids in table_expectations.items():
                actual = _authenticated_ids(
                    factory,
                    owner_user_id,
                    table_name,
                    id_columns[table_name],
                )
                if set(actual) != set(expected_ids):
                    raise FoundationVerificationError("cross_user_isolation_failed")

            with PostgresqlAuthenticatedPersistenceUnitOfWork(
                factory,
                owner_user_id=owner_user_id,
            ) as unit_of_work:
                user = unit_of_work.users.get(owner_user_id)
                identities = unit_of_work.external_identities.list_for_user(
                    owner_user_id,
                    limit=10,
                )
                sessions = unit_of_work.application_sessions.list_active_summaries(
                    owner_user_id,
                    observed_at=state.created_at,
                )
                if (
                    user is None
                    or user.user_id not in table_expectations["users"]
                    or {record.external_identity_id for record in identities}
                    != set(table_expectations["external_identities"])
                    or {record.session_id for record in sessions}
                    != set(table_expectations["application_sessions"])
                ):
                    raise FoundationVerificationError(
                        "application_predicate_rls_agreement_failed"
                    )

        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory,
            owner_user_id=state.user_a,
        ) as unit_of_work:
            if (
                unit_of_work.users.get(state.user_b) is not None
                or unit_of_work.external_identities.list_for_user(
                    state.user_b,
                    limit=10,
                )
                or unit_of_work.application_sessions.list_active_summaries(
                    state.user_b,
                    observed_at=state.created_at,
                )
            ):
                raise FoundationVerificationError("cross_user_isolation_failed")
            try:
                unit_of_work.external_identities.update_observation(
                    state.identity_b,
                    user_id=state.user_b,
                    normalized_email=None,
                    email_verified=False,
                    last_seen_at=state.created_at,
                )
            except PersistenceNotFoundError:
                pass
            else:
                raise FoundationVerificationError("cross_user_isolation_failed")

        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory,
            owner_user_id=state.user_b,
        ) as unit_of_work:
            if (
                unit_of_work.users.get(state.user_a) is not None
                or unit_of_work.external_identities.list_for_user(
                    state.user_a,
                    limit=10,
                )
                or unit_of_work.application_sessions.list_active_summaries(
                    state.user_a,
                    observed_at=state.created_at,
                )
            ):
                raise FoundationVerificationError("cross_user_isolation_failed")
            try:
                unit_of_work.external_identities.update_observation(
                    state.identity_a,
                    user_id=state.user_a,
                    normalized_email=None,
                    email_verified=False,
                    last_seen_at=state.created_at,
                )
            except PersistenceNotFoundError:
                pass
            else:
                raise FoundationVerificationError("cross_user_isolation_failed")

        with factory() as session:
            session.begin()
            set_transaction_local_owner_context(session, state.user_a)
            locked = session.scalar(
                text(
                    "SELECT session_id FROM gmi.application_sessions "
                    "WHERE session_id = :session_id"
                ),
                {"session_id": state.session_b},
            )
            if locked is not None:
                raise FoundationVerificationError("cross_user_isolation_failed")
            try:
                session.execute(text("SELECT count(*) FROM gmi.invitations"))
            except SQLAlchemyError:
                session.rollback()
            else:
                session.rollback()
                raise FoundationVerificationError("cross_user_isolation_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("cross_user_isolation_failed") from None


def _verify_column_command_and_owner_restrictions(
    runtime: _RoleSpecificRuntime,
    migration_factory: sessionmaker[Session],
    state: _SecurityState,
) -> None:
    factory = runtime.factories.authenticated
    statements = (
        (
            "UPDATE gmi.users SET role = 'operator_admin' WHERE user_id = :id",
            state.user_a,
        ),
        ("UPDATE gmi.users SET status = 'disabled' WHERE user_id = :id", state.user_a),
        ("UPDATE gmi.users SET deleted_at = now() WHERE user_id = :id", state.user_a),
        (
            "UPDATE gmi.external_identities SET user_id = :owner "
            "WHERE external_identity_id = :id",
            state.identity_a,
        ),
        (
            "UPDATE gmi.external_identities SET issuer = 'changed' "
            "WHERE external_identity_id = :id",
            state.identity_a,
        ),
        (
            "UPDATE gmi.external_identities SET subject = 'changed' "
            "WHERE external_identity_id = :id",
            state.identity_a,
        ),
        (
            "UPDATE gmi.application_sessions SET user_id = :owner "
            "WHERE session_id = :id",
            state.session_a,
        ),
        (
            "UPDATE gmi.application_sessions SET created_at = now() "
            "WHERE session_id = :id",
            state.session_a,
        ),
        (
            "UPDATE gmi.application_sessions SET absolute_expires_at = now() "
            "WHERE session_id = :id",
            state.session_a,
        ),
    )
    try:
        for statement, record_id in statements:
            with factory() as session:
                session.begin()
                set_transaction_local_owner_context(session, state.user_a)
                try:
                    session.execute(
                        text(statement),
                        {"id": record_id, "owner": state.user_b},
                    )
                except SQLAlchemyError:
                    session.rollback()
                    continue
                session.rollback()
                raise FoundationVerificationError("column_command_restrictions_failed")

        for table_name in EXPECTED_DOMAIN_TABLE_NAMES:
            if table_name in _REPORT_TABLES:
                continue
            for statement in (
                f"INSERT INTO gmi.{table_name} DEFAULT VALUES",
                f"DELETE FROM gmi.{table_name}",
                f"TRUNCATE TABLE gmi.{table_name}",
            ):
                _expect_statement_rejected(factory, statement)

        for statement in (
            "CREATE TABLE gmi.request_created(id integer)",
            "ALTER TABLE gmi.users DISABLE ROW LEVEL SECURITY",
            "ALTER TABLE gmi.users FORCE ROW LEVEL SECURITY",
        ):
            _expect_statement_rejected(factory, statement)

        with migration_factory() as session, session.begin():
            session.execute(text('SET LOCAL ROLE "gmi_schema_owner"'))
            for table_name in EXPECTED_DOMAIN_TABLE_NAMES:
                if int(
                    session.scalar(text(f"SELECT count(*) FROM gmi.{table_name}")) or 0
                ):
                    raise FoundationVerificationError("table_owner_force_rls_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "column_command_restrictions_failed"
        ) from None


def _verify_preauth_projection_boundary(
    runtime: _RoleSpecificRuntime,
    state: _SecurityState,
) -> None:
    factory = runtime.factories.pre_auth
    try:
        for table_name in EXPECTED_DOMAIN_TABLE_NAMES:
            _expect_statement_rejected(
                factory,
                f"SELECT count(*) FROM gmi.{table_name}",
            )
        for statement in (
            "UPDATE gmi.users SET status = status",
            "INSERT INTO gmi.users DEFAULT VALUES",
            "DELETE FROM gmi.users",
        ):
            _expect_statement_rejected(factory, statement)

        with PostgresqlPreAuthPersistenceUnitOfWork(factory) as unit_of_work:
            assert unit_of_work._session is not None
            if (
                str(unit_of_work._session.scalar(text("SHOW transaction_read_only")))
                != "on"
                or _session_context_value(unit_of_work._session) is not None
            ):
                raise FoundationVerificationError(
                    "preauth_projection_round_trip_failed"
                )
            resolver = unit_of_work.resolver
            identity = resolver.resolve_external_identity(
                state.issuer_a,
                state.subject_a,
            )
            if (
                identity is None
                or identity.external_identity_id != state.identity_a
                or resolver.resolve_external_identity(state.issuer_a, "absent")
                is not None
            ):
                raise FoundationVerificationError(
                    "preauth_projection_round_trip_failed"
                )
            active_session = resolver.resolve_application_session(state.session_hash_a)
            disabled_session = resolver.resolve_application_session(
                state.disabled_session_hash
            )
            deleted_session = resolver.resolve_application_session(
                state.deleted_session_hash
            )
            if (
                active_session is None
                or disabled_session is None
                or disabled_session.user_status != "disabled"
                or deleted_session is None
                or deleted_session.user_status != "deleted"
                or deleted_session.revoked_at is None
                or resolver.resolve_application_session(secrets.token_bytes(32))
                is not None
            ):
                raise FoundationVerificationError(
                    "preauth_projection_round_trip_failed"
                )

            forbidden_fields = {
                "issuer",
                "subject",
                "token_hash",
                "session_token_hash",
                "normalized_email",
                "safe_client_metadata",
                "revocation_reason",
                "cookie",
                "csrf",
                "credential",
                "authenticated",
                "accepted",
            }
            projections = (
                identity,
                active_session,
                disabled_session,
                deleted_session,
            )
            for projection in projections:
                assert projection is not None
                if forbidden_fields & {field.name for field in fields(projection)}:
                    raise FoundationVerificationError(
                        "preauth_projection_round_trip_failed"
                    )

        with factory() as session:
            direct_identity = session.execute(
                text(
                    "SELECT external_identity_id FROM "
                    "gmi.preauth_resolve_external_identity(:issuer, :subject)"
                ),
                {"issuer": state.issuer_a, "subject": state.subject_a},
            ).scalar_one_or_none()
            direct_session = session.execute(
                text(
                    "SELECT session_id FROM "
                    "gmi.preauth_resolve_application_session(:token_hash)"
                ),
                {"token_hash": state.session_hash_a},
            ).scalar_one_or_none()
            direct_absent_identity = session.execute(
                text(
                    "SELECT external_identity_id FROM "
                    "gmi.preauth_resolve_external_identity(:issuer, :subject)"
                ),
                {"issuer": state.issuer_a, "subject": "absent"},
            ).scalar_one_or_none()
            direct_absent_session = session.execute(
                text(
                    "SELECT session_id FROM "
                    "gmi.preauth_resolve_application_session(:token_hash)"
                ),
                {"token_hash": secrets.token_bytes(32)},
            ).scalar_one_or_none()
            if (
                None in (direct_identity, direct_session)
                or direct_absent_identity is not None
                or direct_absent_session is not None
            ):
                raise FoundationVerificationError(
                    "preauth_projection_round_trip_failed"
                )
            session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "preauth_projection_round_trip_failed"
        ) from None


def _verify_search_path_poisoning(
    runtime: _RoleSpecificRuntime,
    state: _SecurityState,
) -> None:
    try:
        with runtime.factories.pre_auth() as session:
            session.begin()
            session.execute(text("CREATE TEMP TABLE users(user_id uuid)"))
            session.execute(
                text(
                    "CREATE FUNCTION pg_temp.preauth_resolve_external_identity("
                    "text, text) RETURNS TABLE("
                    "external_identity_id uuid, user_id uuid, user_role text, "
                    "user_status text, user_updated_at timestamptz, "
                    "user_deleted_at timestamptz) LANGUAGE SQL AS "
                    "'SELECT NULL::uuid, NULL::uuid, NULL::text, NULL::text, "
                    "NULL::timestamptz, NULL::timestamptz WHERE false'"
                )
            )
            resolver = PostgresqlPreAuthResolver(session, lambda: None)
            projection = resolver.resolve_external_identity(
                state.issuer_a,
                state.subject_a,
            )
            if (
                projection is None
                or projection.external_identity_id != state.identity_a
            ):
                raise FoundationVerificationError(
                    "search_path_poisoning_resistance_failed"
                )
            session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "search_path_poisoning_resistance_failed"
        ) from None


def _verify_referential_conflict_privacy(
    runtime: _RoleSpecificRuntime,
    state: _SecurityState,
) -> None:
    try:
        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated,
            owner_user_id=state.user_a,
        ) as unit_of_work:
            repository = unit_of_work.application_sessions
            if any(
                hasattr(repository, name)
                for name in ("add", "get", "list_for_user", "rotate", "revoke")
            ):
                raise FoundationVerificationError("referential_conflict_privacy_failed")
            assert unit_of_work._session is not None
            try:
                unit_of_work._session.execute(
                    text(
                        "UPDATE gmi.application_sessions "
                        "SET session_token_hash = :token_hash "
                        "WHERE session_id = :session_id"
                    ),
                    {
                        "session_id": state.session_a,
                        "token_hash": state.session_hash_b,
                    },
                )
            except SQLAlchemyError:
                unit_of_work.rollback()
            else:
                unit_of_work.rollback()
                raise FoundationVerificationError("referential_conflict_privacy_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "referential_conflict_privacy_failed"
        ) from None


def _verify_security_pool_isolation(
    runtime: _RoleSpecificRuntime,
    state: _SecurityState,
) -> None:
    try:
        factory = runtime.factories.authenticated
        with factory() as session_a:
            session_a.begin()
            shared_pid = _session_backend_pid(session_a)
            set_transaction_local_owner_context(session_a, state.user_a)
            if set(
                session_a.execute(text("SELECT user_id FROM gmi.users")).scalars()
            ) != {state.user_a}:
                raise FoundationVerificationError(
                    "security_pool_context_isolation_failed"
                )
            session_a.commit()
        with factory() as session_b:
            session_b.begin()
            if _session_backend_pid(session_b) != shared_pid:
                raise FoundationVerificationError(
                    "security_pool_context_isolation_failed"
                )
            set_transaction_local_owner_context(session_b, state.user_b)
            if set(
                session_b.execute(text("SELECT user_id FROM gmi.users")).scalars()
            ) != {state.user_b}:
                raise FoundationVerificationError(
                    "security_pool_context_isolation_failed"
                )
            session_b.commit()
        with factory() as session_none:
            if _session_backend_pid(session_none) != shared_pid or int(
                session_none.scalar(text("SELECT count(*) FROM gmi.users")) or 0
            ):
                raise FoundationVerificationError(
                    "security_pool_context_isolation_failed"
                )
            session_none.rollback()
        with runtime.factories.pre_auth() as preauth_session:
            if _session_context_value(preauth_session) is not None:
                raise FoundationVerificationError(
                    "security_pool_context_isolation_failed"
                )
            preauth_session.rollback()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "security_pool_context_isolation_failed"
        ) from None


def _set_bounded_concurrency_timeouts(session: Session) -> None:
    session.execute(text("SET LOCAL lock_timeout = '5s'"))
    session.execute(text("SET LOCAL statement_timeout = '10s'"))


def _verify_concurrent_security_mutations(
    runtime: _RoleSpecificRuntime,
    state: _SecurityState,
) -> None:
    factory = runtime.factories.authenticated

    try:
        identity_locked = Event()
        release_identity = Event()

        def update_identity_first() -> str:
            with PostgresqlAuthenticatedPersistenceUnitOfWork(
                factory,
                owner_user_id=state.concurrent_user,
            ) as unit_of_work:
                assert unit_of_work._session is not None
                _set_bounded_concurrency_timeouts(unit_of_work._session)
                unit_of_work.external_identities.update_observation(
                    state.identity_concurrent,
                    user_id=state.concurrent_user,
                    normalized_email=None,
                    email_verified=False,
                    last_seen_at=state.created_at + timedelta(minutes=2),
                )
                identity_locked.set()
                if not release_identity.wait(timeout=10):
                    raise FoundationVerificationError(
                        "concurrent_identity_mutation_failed"
                    )
                unit_of_work.commit()
            return "updated"

        def update_identity_stale() -> str:
            if not identity_locked.wait(timeout=10):
                raise FoundationVerificationError("concurrent_identity_mutation_failed")
            try:
                with PostgresqlAuthenticatedPersistenceUnitOfWork(
                    factory,
                    owner_user_id=state.concurrent_user,
                ) as unit_of_work:
                    assert unit_of_work._session is not None
                    _set_bounded_concurrency_timeouts(unit_of_work._session)
                    unit_of_work.external_identities.update_observation(
                        state.identity_concurrent,
                        user_id=state.concurrent_user,
                        normalized_email=None,
                        email_verified=False,
                        last_seen_at=state.created_at,
                    )
                    unit_of_work.commit()
            except PersistenceConflictError:
                return "conflict"
            return "unexpected"

        with ThreadPoolExecutor(max_workers=2) as executor:
            first_future = executor.submit(update_identity_first)
            if not identity_locked.wait(timeout=10):
                raise FoundationVerificationError("concurrent_identity_mutation_failed")
            stale_future = executor.submit(update_identity_stale)
            release_identity.set()
            identity_outcomes = {
                first_future.result(timeout=20),
                stale_future.result(timeout=20),
            }
        if identity_outcomes != {"updated", "conflict"}:
            raise FoundationVerificationError("concurrent_identity_mutation_failed")

    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "concurrent_session_mutation_failed"
        ) from None


def _assert_invitation_head_absent(connection: Connection) -> None:
    invitation_objects = tuple(
        int(value or 0)
        for value in connection.execute(
            text(
                "SELECT "
                "(SELECT count(*) FROM pg_catalog.pg_class AS relation "
                "JOIN pg_catalog.pg_namespace AS namespace "
                "ON namespace.oid = relation.relnamespace "
                "WHERE namespace.nspname = 'gmi' "
                "AND relation.relname = 'invitations'), "
                "(SELECT count(*) FROM pg_catalog.pg_policy AS policy "
                "JOIN pg_catalog.pg_class AS relation "
                "ON relation.oid = policy.polrelid "
                "JOIN pg_catalog.pg_namespace AS namespace "
                "ON namespace.oid = relation.relnamespace "
                "WHERE namespace.nspname = 'gmi' "
                "AND relation.relname = 'invitations'), "
                "(SELECT count(*) FROM pg_catalog.pg_proc AS proc "
                "JOIN pg_catalog.pg_namespace AS namespace "
                "ON namespace.oid = proc.pronamespace "
                "WHERE namespace.nspname = 'gmi' "
                "AND proc.proname = 'preauth_resolve_invitation')"
            )
        ).one()
    )
    if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,) or any(
        invitation_objects
    ):
        raise FoundationVerificationError("invitation_head_absence_failed")


def _assert_historical_invitation_contract(
    connection: Connection,
    *,
    expected_rows: int = 0,
) -> None:
    try:
        if _current_revision(connection) != ("g16g0003",):
            raise FoundationVerificationError("invitation_downgrade_recreation_failed")
        if tuple(sorted(inspect(connection).get_table_names(schema="gmi"))) != (
            HISTORICAL_DOMAIN_TABLE_NAMES
        ):
            raise FoundationVerificationError("invitation_downgrade_recreation_failed")
        _assert_exact_table_shape(connection, "invitations")
        invitation_state = connection.execute(
            text(
                "SELECT pg_catalog.pg_get_userbyid(relation.relowner), "
                "relation.relrowsecurity, relation.relforcerowsecurity, "
                "(SELECT count(*) FROM gmi.invitations) "
                "FROM pg_catalog.pg_class AS relation "
                "JOIN pg_catalog.pg_namespace AS namespace "
                "ON namespace.oid = relation.relnamespace "
                "WHERE namespace.nspname = 'gmi' "
                "AND relation.relname = 'invitations' "
                "AND relation.relkind = 'r'"
            )
        ).one_or_none()
        if invitation_state is None or tuple(invitation_state) != (
            "gmi_schema_owner",
            True,
            True,
            expected_rows,
        ):
            raise FoundationVerificationError("invitation_downgrade_recreation_failed")

        policy = connection.execute(
            text(
                "SELECT policyname, permissive, roles, cmd, qual, with_check "
                "FROM pg_catalog.pg_policies WHERE schemaname = 'gmi' "
                "AND tablename = 'invitations'"
            )
        ).one_or_none()
        if (
            policy is None
            or str(policy[0]) != "rls_invitations_preauth_function_select"
            or str(policy[1]) != "PERMISSIVE"
            or tuple(policy[2]) != ("gmi_preauth_function_owner",)
            or str(policy[3]) != "SELECT"
            or str(policy[4]).strip("() ") != "true"
            or policy[5] is not None
            or _schema_policy_count(connection) != 9
        ):
            raise FoundationVerificationError("invitation_downgrade_recreation_failed")

        function = connection.execute(
            text(
                "SELECT pg_catalog.oidvectortypes(proc.proargtypes), "
                "pg_catalog.pg_get_function_result(proc.oid), owner.rolname, "
                "language.lanname, proc.provolatile, proc.proisstrict, "
                "proc.prosecdef, proc.proleakproof, proc.proconfig, "
                "EXISTS (SELECT 1 FROM pg_catalog.aclexplode(COALESCE("
                "proc.proacl, pg_catalog.acldefault('f', proc.proowner))) "
                "AS privilege WHERE privilege.grantee = 0 "
                "AND privilege.privilege_type = 'EXECUTE'), "
                "EXISTS (SELECT 1 FROM pg_catalog.aclexplode(COALESCE("
                "proc.proacl, pg_catalog.acldefault('f', proc.proowner))) "
                "AS privilege JOIN pg_catalog.pg_roles AS grantee "
                "ON grantee.oid = privilege.grantee "
                "WHERE grantee.rolname = 'gmi_preauth_runtime' "
                "AND privilege.privilege_type = 'EXECUTE' "
                "AND NOT privilege.is_grantable) "
                "FROM pg_catalog.pg_proc AS proc "
                "JOIN pg_catalog.pg_namespace AS namespace "
                "ON namespace.oid = proc.pronamespace "
                "JOIN pg_catalog.pg_roles AS owner ON owner.oid = proc.proowner "
                "JOIN pg_catalog.pg_language AS language "
                "ON language.oid = proc.prolang "
                "WHERE namespace.nspname = 'gmi' "
                "AND proc.proname = 'preauth_resolve_invitation'"
            )
        ).one_or_none()
        expected_result = (
            "TABLE(invitation_id uuid, invited_email text, "
            "created_at timestamp with time zone, "
            "expires_at timestamp with time zone, "
            "consumed_at timestamp with time zone, "
            "consumed_by_user_id uuid, revoked_at timestamp with time zone)"
        )
        if (
            function is None
            or tuple(function)
            != (
                "bytea",
                expected_result,
                "gmi_preauth_function_owner",
                "sql",
                "s",
                True,
                True,
                False,
                ["search_path=pg_catalog, gmi, pg_temp"],
                False,
                True,
            )
            or _schema_function_count(connection) != 3
        ):
            raise FoundationVerificationError("invitation_downgrade_recreation_failed")

        table_grants = tuple(
            connection.execute(
                text(
                    "SELECT COALESCE(grantee.rolname, 'PUBLIC'), privilege_type "
                    "FROM pg_catalog.pg_class AS relation "
                    "JOIN pg_catalog.pg_namespace AS namespace "
                    "ON namespace.oid = relation.relnamespace "
                    "CROSS JOIN LATERAL pg_catalog.aclexplode(relation.relacl) "
                    "AS privilege LEFT JOIN pg_catalog.pg_roles AS grantee "
                    "ON grantee.oid = privilege.grantee "
                    "WHERE namespace.nspname = 'gmi' "
                    "AND relation.relname = 'invitations' "
                    "AND privilege.grantee <> relation.relowner"
                )
            )
        )
        column_grants = tuple(
            sorted(
                tuple(row)
                for row in connection.execute(
                    text(
                        "SELECT attribute.attname, grantee.rolname, "
                        "privilege_type, is_grantable "
                        "FROM pg_catalog.pg_attribute AS attribute "
                        "JOIN pg_catalog.pg_class AS relation "
                        "ON relation.oid = attribute.attrelid "
                        "JOIN pg_catalog.pg_namespace AS namespace "
                        "ON namespace.oid = relation.relnamespace "
                        "CROSS JOIN LATERAL pg_catalog.aclexplode(attribute.attacl) "
                        "AS privilege JOIN pg_catalog.pg_roles AS grantee "
                        "ON grantee.oid = privilege.grantee "
                        "WHERE namespace.nspname = 'gmi' "
                        "AND relation.relname = 'invitations' "
                        "AND attribute.attnum > 0 AND NOT attribute.attisdropped"
                    )
                )
            )
        )
        expected_columns = tuple(
            sorted(
                (column, "gmi_preauth_function_owner", "SELECT", False)
                for column in (
                    "invitation_id",
                    "invited_email",
                    "token_hash",
                    "created_at",
                    "expires_at",
                    "consumed_at",
                    "consumed_by_user_id",
                    "revoked_at",
                )
            )
        )
        if table_grants or column_grants != expected_columns:
            raise FoundationVerificationError("invitation_downgrade_recreation_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "invitation_downgrade_recreation_failed"
        ) from None


def _insert_historical_invitation(
    connection: Connection,
    *,
    token_hash: bytes,
) -> UUID:
    invitation_id = uuid4()
    now = datetime.now(UTC).replace(microsecond=0)
    connection.execute(
        text(
            "INSERT INTO gmi.invitations ("
            "invitation_id, invited_email, token_hash, created_at, expires_at, "
            "consumed_at, consumed_by_user_id, revoked_at) VALUES ("
            ":invitation_id, :invited_email, :token_hash, :created_at, :expires_at, "
            "NULL, NULL, NULL)"
        ),
        {
            "invitation_id": invitation_id,
            "invited_email": f"g16i-{uuid4().hex}@example.invalid",
            "token_hash": token_hash,
            "created_at": now,
            "expires_at": now + timedelta(hours=1),
        },
    )
    return invitation_id


def _expect_invitation_upgrade_rejected(
    migration_engine: Engine,
    category: FailureCategory,
) -> None:
    try:
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
    except FoundationVerificationError as error:
        if error.category == "migration_failed":
            return
    raise FoundationVerificationError(category)


def _verify_invitation_removal_lifecycle(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    dependency_name = "g16i_invitation_dependency_probe"
    try:
        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16g0003")
        with engine.connect() as connection:
            _assert_historical_invitation_contract(connection)

        token_hash = secrets.token_bytes(32)
        with engine.begin() as connection:
            invitation_id = _insert_historical_invitation(
                connection,
                token_hash=token_hash,
            )
        with runtime.factories.pre_auth() as session:
            resolved = session.execute(
                text(
                    "SELECT invitation_id FROM "
                    "gmi.preauth_resolve_invitation(:token_hash)"
                ),
                {"token_hash": token_hash},
            ).scalar_one_or_none()
            if resolved != invitation_id:
                raise FoundationVerificationError(
                    "invitation_downgrade_recreation_failed"
                )
            session.rollback()
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM gmi.invitations WHERE invitation_id = :id"),
                {"id": invitation_id},
            )
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        with engine.connect() as connection:
            _assert_invitation_head_absent(connection)

        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16g0003")
        rejection_hash = secrets.token_bytes(32)
        with engine.begin() as connection:
            rejected_id = _insert_historical_invitation(
                connection,
                token_hash=rejection_hash,
            )
        _expect_invitation_upgrade_rejected(
            migration_engine,
            "invitation_nonempty_rejection_failed",
        )
        with engine.connect() as connection:
            _assert_historical_invitation_contract(connection, expected_rows=1)
            preserved = connection.scalar(
                text(
                    "SELECT invitation_id FROM gmi.invitations "
                    "WHERE token_hash = :token_hash"
                ),
                {"token_hash": rejection_hash},
            )
            if preserved != rejected_id:
                raise FoundationVerificationError(
                    "invitation_nonempty_rejection_failed"
                )
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM gmi.invitations WHERE invitation_id = :id"),
                {"id": rejected_id},
            )
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        with engine.connect() as connection:
            _assert_invitation_head_absent(connection)

        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16g0003")
        with engine.begin() as connection:
            connection.exec_driver_sql(
                f'CREATE VIEW gmi."{dependency_name}" AS '
                "SELECT invitation_id FROM gmi.invitations"
            )
        _expect_invitation_upgrade_rejected(
            migration_engine,
            "invitation_dependency_rejection_failed",
        )
        with engine.connect() as connection:
            _assert_historical_invitation_contract(connection)
            if dependency_name not in inspect(connection).get_view_names(schema="gmi"):
                raise FoundationVerificationError(
                    "invitation_dependency_rejection_failed"
                )
        with engine.begin() as connection:
            connection.exec_driver_sql(f'DROP VIEW gmi."{dependency_name}" RESTRICT')
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        with engine.connect() as connection:
            _assert_invitation_head_absent(connection)
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("invitation_cleanup_failed") from None


def _assert_account_foundation_security_removed(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> None:
    try:
        with engine.connect() as connection:
            if _current_revision(connection) != ("g16c0002",):
                raise FoundationVerificationError("security_downgrade_reupgrade_failed")
            if tuple(sorted(inspect(connection).get_table_names(schema="gmi"))) != (
                HISTORICAL_DOMAIN_TABLE_NAMES
            ):
                raise FoundationVerificationError("security_downgrade_reupgrade_failed")
            if _schema_function_count(connection) or _schema_policy_count(connection):
                raise FoundationVerificationError("security_downgrade_reupgrade_failed")
            flags = tuple(
                connection.execute(
                    text(
                        "SELECT relrowsecurity, relforcerowsecurity, "
                        "pg_catalog.pg_get_userbyid(relowner) "
                        "FROM pg_catalog.pg_class AS relation "
                        "JOIN pg_catalog.pg_namespace AS namespace "
                        "ON namespace.oid = relation.relnamespace "
                        "WHERE namespace.nspname = 'gmi' "
                        "AND relation.relname = ANY(CAST(:table_names AS text[]))"
                    ),
                    {"table_names": list(HISTORICAL_DOMAIN_TABLE_NAMES)},
                )
            )
            if len(flags) != 4 or any(
                tuple(row) != (False, False, "gmi_schema_owner") for row in flags
            ):
                raise FoundationVerificationError("security_downgrade_reupgrade_failed")
            if (
                _direct_schema_privileges(connection)
                or _direct_table_privileges(connection)
                or _direct_column_privileges(connection)
            ):
                raise FoundationVerificationError("security_downgrade_reupgrade_failed")

        for session_factory in (
            runtime.factories.authenticated,
            runtime.factories.pre_auth,
            runtime.factories.operator,
        ):
            for table_name in HISTORICAL_DOMAIN_TABLE_NAMES:
                _expect_statement_rejected(
                    session_factory,
                    f"SELECT count(*) FROM gmi.{table_name}",
                )
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError(
            "security_downgrade_reupgrade_failed"
        ) from None


def _verify_unexpected_owner_rejection(
    engine: Engine,
    migration_engine: Engine,
) -> None:
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE gmi.users OWNER TO gmi_operator_function_owner"
            )
        try:
            with migration_engine.connect() as connection:
                _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        except FoundationVerificationError as error:
            if error.category != "migration_failed":
                raise FoundationVerificationError(
                    "unexpected_owner_rejection_failed"
                ) from None
        else:
            raise FoundationVerificationError("unexpected_owner_rejection_failed")

        with engine.connect() as connection:
            owners: dict[str, str] = {
                str(row[0]): str(row[1])
                for row in connection.execute(
                    text(
                        "SELECT relation.relname, "
                        "pg_catalog.pg_get_userbyid(relation.relowner) "
                        "FROM pg_catalog.pg_class AS relation "
                        "JOIN pg_catalog.pg_namespace AS namespace "
                        "ON namespace.oid = relation.relnamespace "
                        "WHERE namespace.nspname = 'gmi' "
                        "AND relation.relname = ANY(CAST(:table_names AS text[]))"
                    ),
                    {"table_names": list(HISTORICAL_DOMAIN_TABLE_NAMES)},
                )
            }
            if (
                _current_revision(connection) != ("g16c0002",)
                or owners.get("users") != "gmi_operator_function_owner"
                or any(
                    owner != "gmi_schema_owner"
                    for table_name, owner in owners.items()
                    if table_name != "users"
                )
                or _schema_function_count(connection)
                or _schema_policy_count(connection)
                or _direct_table_privileges(connection)
                or _direct_column_privileges(connection)
            ):
                raise FoundationVerificationError("unexpected_owner_rejection_failed")
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE gmi.users OWNER TO gmi_schema_owner"
            )
    except FoundationVerificationError:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE IF EXISTS gmi.users OWNER TO gmi_schema_owner"
            )
        raise
    except Exception:
        raise FoundationVerificationError("unexpected_owner_rejection_failed") from None


def _revoke_version_table_privilege(engine: Engine) -> None:
    try:
        with engine.begin() as connection:
            if _version_table_exists(connection):
                connection.exec_driver_sql(
                    "REVOKE SELECT, INSERT, UPDATE, DELETE "
                    "ON TABLE public.gmi_alembic_version FROM gmi_schema_owner"
                )
                remaining = int(
                    connection.execute(
                        text(
                            "SELECT count(*) FROM pg_catalog.pg_class AS relation "
                            "JOIN pg_catalog.pg_namespace AS namespace "
                            "ON namespace.oid = relation.relnamespace "
                            "CROSS JOIN LATERAL pg_catalog.aclexplode("
                            "relation.relacl) AS privilege "
                            "JOIN pg_catalog.pg_roles AS grantee "
                            "ON grantee.oid = privilege.grantee "
                            "WHERE namespace.nspname = 'public' "
                            "AND relation.relname = 'gmi_alembic_version' "
                            "AND grantee.rolname = 'gmi_schema_owner'"
                        )
                    ).scalar_one()
                )
                if remaining:
                    raise FoundationVerificationError("cleanup_failed")
                connection.exec_driver_sql(
                    "ALTER TABLE public.gmi_alembic_version OWNER TO CURRENT_USER"
                )
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("cleanup_failed") from None


def _delete_round_trip_rows(engine: Engine) -> None:
    session_factory = create_postgresql_session_factory(engine)
    try:
        with session_factory() as session:
            session.execute(delete(ApplicationSessionRow))
            session.execute(delete(ExternalIdentityRow))
            session.execute(delete(UserRow))
            session.commit()
        with session_factory() as session:
            counts = tuple(
                session.scalar(select(func.count()).select_from(row_type))
                for row_type in (
                    ApplicationSessionRow,
                    ExternalIdentityRow,
                    UserRow,
                )
            )
        if any(int(value or 0) for value in counts):
            raise FoundationVerificationError("row_round_trip_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("row_round_trip_failed") from None


def _probe_transaction_rollback(engine: Engine) -> None:
    session_factory = create_postgresql_session_factory(engine)
    probe_id = uuid4()
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        with session_factory() as session:
            session.add(_valid_user(user_id=probe_id, now=now))
            session.flush()
            session.rollback()
        with session_factory() as session:
            if session.get(UserRow, probe_id) is not None:
                raise FoundationVerificationError("transaction_rollback_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("transaction_rollback_failed") from None


def _drop_empty_version_table(connection: Connection) -> None:
    if not _version_table_exists(connection):
        return
    count = connection.exec_driver_sql(
        "SELECT count(*) FROM public.gmi_alembic_version"
    ).scalar_one()
    if int(count) != 0:
        raise FoundationVerificationError("cleanup_failed")
    connection.exec_driver_sql("DROP TABLE public.gmi_alembic_version")


def _assert_clean_state(connection: Connection) -> None:
    if _schema_exists(connection, "gmi") or _version_table_exists(connection):
        raise FoundationVerificationError("cleanup_failed")
    counts = (
        _non_system_schema_count(connection),
        _non_system_relation_count(connection),
        _non_system_function_count(connection),
        _non_system_trigger_count(connection),
        _non_system_policy_count(connection),
    )
    if any(counts):
        raise FoundationVerificationError("cleanup_failed")


def _cleanup_database(engine: Engine, migration_engine: Engine | None = None) -> None:
    try:
        executor = migration_engine if migration_engine is not None else engine
        with executor.connect() as connection:
            _run_alembic(connection, "downgrade", "base")
        with engine.begin() as connection:
            if _schema_exists(connection, "gmi"):
                connection.exec_driver_sql('DROP SCHEMA "gmi"')
            _drop_empty_version_table(connection)
        with engine.connect() as connection:
            _assert_clean_state(connection)
    except Exception:
        raise FoundationVerificationError("cleanup_failed") from None


@dataclass(frozen=True)
class _ReportFixture:
    candidate: PersistedAutomaticReportCandidate
    row: dict[str, Any]
    artifacts: tuple[dict[str, Any], ...]


def _report_request(
    operation: EligibleAutomaticReportOperation, report_id: str
) -> AutomaticReportHistorySaveRequest:
    """Build only synthetic/mock inputs, before opening a report transaction."""
    result = run_research_report_example(
        "synthetic-foundation",
        settings=AppSettings.model_construct(
            provider="mock",
            research_report_provider="mock",
            openai_api_key=None,
            openai_model=None,
            research_report_openai_model=None,
            igdb_client_id=None,
            igdb_client_secret=None,
            project_storage_root=None,
            report_history_root=None,
            database_url=None,
        ),
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: report_id,
    )
    report = result.report.model_copy(
        update={
            "source_records": tuple(
                source.model_copy(
                    update={"provider_source_id": ("123", "Q456", "570")[i]}
                )
                if i < 3
                else source
                for i, source in enumerate(result.report.source_records)
            ),
            "markdown": result.report.markdown + "\nSynthetic UTF-8: 游戏 café.\n",
        }
    )
    family = OPERATION_REPORT_FAMILY[operation]
    metadata: dict[str, Any] = {"report_family": family}
    descriptor: dict[str, Any] = {
        "operation": operation,
        "report_family": family,
        "selected_title": "Example",
    }
    provider = report.provider_metadata
    run = AutomaticReportRunMetadata(
        schema_version=report.schema_version,
        report_contract_version=report.report_contract_version,
        report_id=report.report_id,
        generated_at=report.generated_at,
        provider=provider.provider,
        provider_mode=provider.mode,
        extractor_model=provider.extractor_model,
        extractor_prompt_version=provider.extractor_prompt_version,
        synthesizer_model=provider.synthesizer_model,
        synthesizer_prompt_version=provider.synthesizer_prompt_version,
        provider_call_count=provider.provider_call_count,
    )
    exported: PublishedAutomaticReportJson = report
    if family == "igdb_game_profile":
        metadata["igdb_source_id"] = "123"
        descriptor.update(igdb_id=123, research_object_revision=1)
    elif family == "wikidata_game_profile":
        common = dict(
            wikidata_qid="Q456",
            selected_match_id="gim-111111111111",
            aggregation_revision="agr-222222222222",
            selection_revision=1,
        )
        metadata.update(common)
        descriptor.update(common, requested_language="en")
    elif family == "igdb_wikidata_game_profile":
        binding = G11cSelectionBinding.model_validate(
            {
                "selected_match_id": "gim-111111111111",
                "selected_title": "Example",
                "match_classification": "strong_match",
                "aggregation_revision": "agr-222222222222",
                "selection_revision": 1,
                "source_revalidation_status": (
                    {"provider": "wikidata", "status": "revalidated"},
                    {"provider": "igdb", "status": "revalidated"},
                ),
                "fresh_cross_source_relation": "revalidated",
            }
        )
        coverage = G11cSourceCoverage.model_validate(
            {
                "collected_source_count": 2,
                "publication_mode": "combined",
                "sources": tuple(
                    {
                        "provider": name,
                        "status": "collected",
                        "source_id": report.source_records[index].source_id,
                        "source_error_code": None,
                        "explanation": "Synthetic collected source.",
                    }
                    for name, index in (("wikidata", 1), ("igdb", 0))
                ),
            }
        )
        exported = SelectedIgdbWikidataResearchReportJsonExport(
            selection_binding=binding,
            source_coverage=coverage,
            conflict_groups=(),
            report=report,
            markdown=render_selected_igdb_wikidata_outer_markdown(
                binding, coverage, (), report.markdown
            ),
        )
        common = dict(
            selected_match_id=binding.selected_match_id,
            aggregation_revision=binding.aggregation_revision,
            selection_revision=1,
        )
        metadata.update(
            common,
            igdb_source_id="123",
            wikidata_qid="Q456",
            collected_source_count=2,
            publication_mode="combined",
            conflict_group_count=0,
        )
        descriptor.update(
            common,
            match_classification="strong_match",
            requested_language="en",
            member_source_references=(
                {
                    "provider": "wikidata",
                    "record_id": "pir-111111111111",
                    "provider_record_id": "Q456",
                    "selected_record_title": "Example",
                },
                {
                    "provider": "igdb",
                    "record_id": "pir-222222222222",
                    "provider_record_id": 123,
                    "selected_record_title": "Example",
                },
            ),
        )
    else:
        metadata.update(
            igdb_source_id="123", steam_app_id=570, steam_expected_title="Example"
        )
        descriptor.update(
            igdb_id=123,
            steam_app_id=570,
            steam_expected_title="Example",
            research_object_revision=1,
        )
        if "player_feedback" in family:
            metadata.update(
                collected_language_pair_count=0,
                collected_source_count=2,
                english_status="source_unavailable",
                simplified_chinese_status="source_unavailable",
            )
    return AutomaticReportHistorySaveRequest(
        operation=operation,
        rendered_markdown=exported.markdown,
        json_export=exported,
        run_metadata=run,
        operation_metadata=TypeAdapter(
            AutomaticReportSafeOperationMetadata
        ).validate_python(metadata),
        regeneration_descriptor=AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER.validate_python(
            descriptor
        ),
    )


def _report_projection(
    candidate: PersistedAutomaticReportCandidate, owner: UUID, saved_at: datetime
) -> dict[str, Any]:
    version = 1 if candidate.regeneration_descriptor is None else 2
    return {
        "owner_user_id": owner,
        "report_id": candidate.report_id,
        "operation": candidate.operation,
        "report_family": candidate.report_family,
        "saved_at": saved_at,
        "generated_at": candidate.report.generated_at,
        "public_schema_version": candidate.report.schema_version,
        "report_contract_version": candidate.report.report_contract_version,
        "outer_schema_version": None
        if candidate.outer_report is None
        else candidate.outer_report.schema_version,
        "research_object_id": candidate.research_object.research_object_id,
        "research_object_title": candidate.research_object.title,
        "research_object_metadata": candidate.research_object.model_dump(mode="json"),
        "metadata_version": version,
        "lineage_version": version,
        "root_report_id": candidate.report_id,
        "parent_report_id": None,
        "generation_number": 0,
        "refinement_kind": "initial",
        "refinement_note": candidate.lineage_request.refinement_note,
        "scope_sha256": candidate.scope_sha256,
        "parent_snapshot": None,
        "regeneration_descriptor": None
        if candidate.regeneration_descriptor is None
        else candidate.regeneration_descriptor.model_dump(mode="json"),
        "source_summary": [s.model_dump(mode="json") for s in candidate.sources],
        "section_status_summary": candidate.section_statuses.model_dump(mode="json"),
        "provider_summary": candidate.provider.model_dump(mode="json"),
        "safe_operation_metadata": candidate.operation_metadata.model_dump(mode="json"),
        # PG target-contract fixture only. No retention policy executes here.
        "retention_metadata": {
            "policy": "per_user_latest_five",
            "retention_limit": 5,
            "secure_erase_guaranteed": False,
        },
        "lifecycle_state": "active",
        "retired_at": None,
        "retirement_reason": None,
    }


def _report_fixture(
    owner: UUID,
    report_id: str,
    operation: EligibleAutomaticReportOperation,
    *,
    legacy: bool = False,
) -> _ReportFixture:
    request = _report_request(operation, report_id)
    candidate = (
        normalize_legacy_published_automatic_report(
            operation=request.operation,
            rendered_markdown=request.rendered_markdown,
            json_export=request.json_export,
            run_metadata=request.run_metadata,
            operation_metadata=request.operation_metadata,
            lineage=request.lineage,
        )
        if legacy
        else normalize_published_automatic_report(request)
    )
    row = _report_projection(candidate, owner, datetime(2026, 8, 2, tzinfo=UTC))
    artifacts = tuple(
        {
            "owner_user_id": owner,
            "report_id": report_id,
            "artifact_kind": kind,
            "media_type": media,
            "content": content,
            "byte_count": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "created_at": row["saved_at"],
        }
        for kind, media, content in (
            (
                "markdown",
                "text/markdown; charset=utf-8",
                candidate.report_markdown_bytes,
            ),
            ("json", "application/json", candidate.report_json_bytes),
        )
    )
    fixture = _ReportFixture(candidate, row, artifacts)
    _validate_report_fixture(fixture)
    return fixture


def _validate_report_fixture(fixture: _ReportFixture) -> None:
    """Verifier-only canonical/projection validation, never a publication service."""
    try:
        artifacts = {a["artifact_kind"]: a for a in fixture.artifacts}
        if len(fixture.artifacts) != 2 or set(artifacts) != {"markdown", "json"}:
            raise ValueError()
        for kind, artifact in artifacts.items():
            content = artifact["content"]
            content.decode("utf-8", "strict")
            if (
                not 1 <= len(content) <= 1048576
                or artifact["byte_count"] != len(content)
                or artifact["sha256"] != hashlib.sha256(content).hexdigest()
                or artifact["report_id"] != fixture.row["report_id"]
                or artifact["owner_user_id"] != fixture.row["owner_user_id"]
                or artifact["media_type"]
                != (
                    "application/json"
                    if kind == "json"
                    else "text/markdown; charset=utf-8"
                )
                or artifact["created_at"].utcoffset() != timedelta(0)
            ):
                raise ValueError()
        exported: PublishedAutomaticReportJson = TypeAdapter(
            PublishedAutomaticReportJson
        ).validate_json(artifacts["json"]["content"])
        if canonical_public_json_bytes(exported) != artifacts["json"]["content"]:
            raise ValueError()
        metadata: AutomaticReportSafeOperationMetadata = TypeAdapter(
            AutomaticReportSafeOperationMetadata
        ).validate_json(json.dumps(fixture.row["safe_operation_metadata"]))
        values: dict[str, Any] = dict(
            operation=fixture.candidate.operation,
            rendered_markdown=artifacts["markdown"]["content"].decode("utf-8"),
            json_export=exported,
            run_metadata=fixture.candidate.run_metadata,
            operation_metadata=metadata,
            lineage=fixture.candidate.lineage_request,
        )
        if fixture.row["metadata_version"] == 1:
            candidate = normalize_legacy_published_automatic_report(**values)
        else:
            descriptor = AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER.validate_json(
                json.dumps(fixture.row["regeneration_descriptor"])
            )
            candidate = normalize_published_automatic_report(
                AutomaticReportHistorySaveRequest(
                    **values, regeneration_descriptor=descriptor
                )
            )
        if candidate != fixture.candidate:
            raise ValueError()
        expected = _report_projection(
            candidate, fixture.row["owner_user_id"], fixture.row["saved_at"]
        )
        if expected != fixture.row:
            raise ValueError()
        for key in ("saved_at", "generated_at"):
            if fixture.row[key].utcoffset() != timedelta(0):
                raise ValueError()
        lineage_values = {
            key: fixture.row[key]
            for key in (
                "parent_report_id",
                "root_report_id",
                "generation_number",
                "refinement_kind",
                "refinement_note",
                "parent_snapshot",
                "scope_sha256",
            )
        }
        lineage_type = (
            AutomaticReportHistoryLineageV1
            if fixture.row["lineage_version"] == 1
            else AutomaticReportHistoryLineageV2
        )
        lineage_type.model_validate(lineage_values)
    except (ValueError, TypeError, KeyError, AttributeError, ValidationError):
        raise FoundationVerificationError("row_round_trip_failed") from None


_REPORT_TABLE: Final = POSTGRESQL_METADATA.tables["gmi.automatic_reports"]
_ARTIFACT_TABLE: Final = POSTGRESQL_METADATA.tables["gmi.automatic_report_artifacts"]
_REPORT_TABLES: Final[tuple[str, str]] = (
    "automatic_report_artifacts",
    "automatic_reports",
)
_PUBLICATION_RETIREMENT_COLUMNS: Final = (
    "research_object_title",
    "research_object_metadata",
    "refinement_note",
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
_REPORT_OWNER_EXPRESSION: Final = (
    "owner_user_id = "
    "NULLIF(pg_catalog.current_setting('app.current_user_id', true), '')::uuid"
)


def _report_require(condition: bool, category: FailureCategory) -> None:
    if not condition:
        raise FoundationVerificationError(category)


def _report_expression(expression: str | None) -> str:
    return "".join(
        (expression or "")
        .lower()
        .replace("pg_catalog.", "")
        .replace("::text", "")
        .translate(str.maketrans("", "", "()"))
        .split()
    )


def _assert_report_table_shape(connection: Connection, table_name: str) -> None:
    table = POSTGRESQL_METADATA.tables[f"gmi.{table_name}"]
    inspector = inspect(connection)
    rows = tuple(
        connection.execute(
            text(
                "SELECT a.attname, pg_catalog.format_type(a.atttypid,a.atttypmod), "
                "a.attnotnull, a.atthasdef, a.attidentity, a.attgenerated, co.collname "
                "FROM pg_catalog.pg_attribute a "
                "JOIN pg_catalog.pg_class c ON c.oid=a.attrelid "
                "JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace "
                "LEFT JOIN pg_catalog.pg_collation co ON co.oid=a.attcollation "
                "WHERE n.nspname='gmi' AND c.relname=:table AND a.attnum>0 "
                "AND NOT a.attisdropped ORDER BY a.attnum"
            ),
            {"table": table_name},
        )
    )
    expected = tuple(
        (
            c.name,
            str(c.type.compile(dialect=connection.dialect))
            .split(" COLLATE ")[0]
            .lower(),
            not c.nullable,
            False,
            "",
            "",
            "C"
            if c.name in {"report_id", "root_report_id", "parent_report_id"}
            else "default"
            if isinstance(c.type, String)
            else None,
        )
        for c in table.columns
    )
    _report_require(tuple(tuple(r) for r in rows) == expected, "schema_state_rejected")
    pk = inspector.get_pk_constraint(table_name, schema="gmi")
    _report_require(
        (pk["name"], tuple(pk["constrained_columns"]))
        == (table.primary_key.name, tuple(table.primary_key.columns.keys())),
        "schema_state_rejected",
    )
    actual_fks = set()
    for fk in inspector.get_foreign_keys(table_name, schema="gmi"):
        options = fk.get("options") or {}
        _report_require(
            all(
                options.get(key) in (None, "NO ACTION")
                for key in ("ondelete", "onupdate")
            )
            and options.get("deferrable") in (None, False)
            and options.get("initially") in (None, "IMMEDIATE")
            and options.get("match") in (None, "SIMPLE"),
            "schema_state_rejected",
        )
        actual_fks.add(
            (
                fk["name"],
                tuple(fk["constrained_columns"]),
                fk["referred_schema"],
                fk["referred_table"],
                tuple(fk["referred_columns"]),
            )
        )
    expected_fks = {
        (
            fk.name,
            tuple(fk.columns.keys()),
            "gmi",
            fk.referred_table.name,
            tuple(e.column.name for e in fk.elements),
        )
        for fk in table.foreign_key_constraints
    }
    _report_require(actual_fks == expected_fks, "schema_state_rejected")
    _report_require(
        not inspector.get_unique_constraints(table_name, schema="gmi"),
        "schema_state_rejected",
    )
    constraints = tuple(
        connection.execute(
            text(
                "SELECT conname, contype, convalidated, condeferrable, condeferred, "
                "confmatchtype, confupdtype, confdeltype FROM pg_catalog.pg_constraint "
                "WHERE conrelid=CAST(:table AS regclass) AND contype<>'n' "
                "ORDER BY conname"
            ),
            {"table": f"gmi.{table_name}"},
        )
    )
    _report_require(
        {r[0] for r in constraints} == {c.name for c in table.constraints}
        and all(r[2] and not r[3] and not r[4] for r in constraints)
        and all(tuple(r[5:]) == ("s", "a", "a") for r in constraints if r[1] == "f"),
        "schema_state_rejected",
    )
    # PostgreSQL parses both definitions before exact comparison. This temporary
    # verifier-only object has no business keys, rows, privileges or persistence.
    probe = "g17ai_expected_checks"
    connection.exec_driver_sql(
        f"CREATE TEMP TABLE {probe} (LIKE gmi.{table_name} EXCLUDING CONSTRAINTS) "
        "ON COMMIT DROP"
    )
    try:
        for constraint in sorted(table.constraints, key=lambda item: str(item.name)):
            if isinstance(constraint, CheckConstraint):
                connection.exec_driver_sql(
                    f"ALTER TABLE pg_temp.{probe} ADD CONSTRAINT "
                    f"{constraint.name} CHECK ({constraint.sqltext})"
                )
        definitions = text(
            "SELECT conname, pg_catalog.pg_get_constraintdef(oid, false) "
            "FROM pg_catalog.pg_constraint WHERE conrelid=CAST(:table AS regclass) "
            "AND contype='c' ORDER BY conname"
        )
        actual_checks = tuple(
            connection.execute(definitions, {"table": f"gmi.{table_name}"})
        )
        expected_checks = tuple(
            connection.execute(definitions, {"table": f"pg_temp.{probe}"})
        )
        _report_require(actual_checks == expected_checks, "schema_state_rejected")
    finally:
        connection.exec_driver_sql(f"DROP TABLE pg_temp.{probe}")
    index_catalog = tuple(
        connection.execute(
            text(
                "SELECT ci.relname, i.indisunique, i.indisprimary, i.indisvalid, "
                "i.indkey::text, i.indoption::text, "
                "pg_catalog.pg_get_expr(i.indpred,i.indrelid) "
                "FROM pg_catalog.pg_index i "
                "JOIN pg_catalog.pg_class ci ON ci.oid=i.indexrelid "
                "WHERE i.indrelid=CAST(:table AS regclass) ORDER BY ci.relname"
            ),
            {"table": f"gmi.{table_name}"},
        )
    )
    expected_indexes = (
        (("pk_automatic_report_artifacts", True, True, True, "1 2 3", "0 0 0", ""),)
        if table_name == "automatic_report_artifacts"
        else (
            (
                "ix_automatic_reports_owner_active_order",
                False,
                False,
                True,
                "1 5 2",
                "0 3 0",
                _report_expression("lifecycle_state = 'active'"),
            ),
            (
                "ix_automatic_reports_owner_parent",
                False,
                False,
                True,
                "1 16",
                "0 0",
                _report_expression("parent_report_id IS NOT NULL"),
            ),
            ("ix_automatic_reports_owner_root", False, False, True, "1 15", "0 0", ""),
            ("pk_automatic_reports", True, True, True, "1 2", "0 0", ""),
        )
    )
    actual_indexes = tuple(
        (*tuple(r[:6]), _report_expression(r[6])) for r in index_catalog
    )
    _report_require(actual_indexes == expected_indexes, "schema_state_rejected")


def _assert_report_security(
    connection: Connection, *, publication: bool = True
) -> None:
    if publication:
        functions = connection.exec_driver_sql(
            "SELECT p.prosrc,p.proargnames FROM pg_catalog.pg_proc p "
            "JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace "
            "WHERE n.nspname='gmi' AND p.proname='lock_automatic_report_owner'"
        ).all()
        _report_require(
            len(functions) == 1
            and list(functions[0][1]) == ["p_owner_user_id"]
            and hashlib.sha256(functions[0][0].encode("utf-8")).hexdigest()
            == "522b61d2c7380342b5cb43e51e38de15f2130c3a8e9e42fb000aa97dcd4241c6",
            "rls_policy_matrix_failed",
        )
    relations = tuple(
        connection.execute(
            text(
                "SELECT c.relname, c.relkind, c.relpersistence, c.relrowsecurity, "
                "c.relforcerowsecurity, pg_catalog.pg_get_userbyid(c.relowner) "
                "FROM pg_catalog.pg_class c "
                "JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname='gmi' AND c.relname=ANY(:tables) ORDER BY c.relname"
            ),
            {"tables": list(_REPORT_TABLES)},
        )
    )
    _report_require(
        tuple(tuple(r) for r in relations)
        == tuple(
            (name, "r", "p", True, True, "gmi_schema_owner") for name in _REPORT_TABLES
        ),
        "rls_enable_force_failed",
    )
    acl = tuple(
        connection.execute(
            text(
                "SELECT c.relname, "
                "COALESCE(pg_catalog.pg_get_userbyid(a.grantee),'PUBLIC'), "
                "a.privilege_type,a.is_grantable FROM pg_catalog.pg_class c "
                "JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace "
                "CROSS JOIN LATERAL pg_catalog.aclexplode(c.relacl) a "
                "WHERE n.nspname='gmi' AND c.relname=ANY(:tables) "
                "AND a.grantee<>c.relowner ORDER BY 1,2,3"
            ),
            {"tables": list(_REPORT_TABLES)},
        )
    )
    _report_require(
        tuple(tuple(r) for r in acl)
        == tuple(
            (name, "gmi_authenticated_runtime", privilege, False)
            for name in _REPORT_TABLES
            for privilege in ("DELETE", "INSERT", "SELECT")
        ),
        "table_column_grant_matrix_failed",
    )
    column_acls = connection.execute(
        text(
            "SELECT count(*) FROM pg_catalog.pg_attribute a "
            "WHERE a.attrelid=ANY(CAST(:tables AS regclass[])) AND a.attacl IS NOT NULL"
        ),
        {"tables": [f"gmi.{name}" for name in _REPORT_TABLES]},
    ).scalar_one()
    _report_require(
        column_acls == (13 if publication else 0), "table_column_grant_matrix_failed"
    )
    actual_columns = tuple(
        row for row in _direct_column_privileges(connection) if row[0] in _REPORT_TABLES
    )
    expected_columns = (
        tuple(
            sorted(
                (
                    "automatic_reports",
                    name,
                    "gmi_authenticated_runtime",
                    "UPDATE",
                    False,
                )
                for name in _PUBLICATION_RETIREMENT_COLUMNS
            )
        )
        if publication
        else ()
    )
    _report_require(
        actual_columns == expected_columns, "table_column_grant_matrix_failed"
    )
    policies = tuple(
        connection.execute(
            text(
                "SELECT tablename,policyname,permissive,roles,cmd,qual,with_check "
                "FROM pg_catalog.pg_policies WHERE schemaname='gmi' "
                "AND tablename=ANY(:tables) ORDER BY tablename,cmd"
            ),
            {"tables": list(_REPORT_TABLES)},
        )
    )
    _report_require(
        len(policies) == (7 if publication else 6), "rls_policy_matrix_failed"
    )
    for table, name, permissive, roles, cmd, using, check in policies:
        if cmd == "UPDATE":
            _report_require(
                publication
                and table == "automatic_reports"
                and name == "automatic_reports_authenticated_retire"
                and permissive == "PERMISSIVE"
                and list(roles) == ["gmi_authenticated_runtime"]
                and _report_expression(using)
                == _report_expression(
                    _REPORT_OWNER_EXPRESSION + " AND lifecycle_state = 'active'"
                )
                and _report_expression(check)
                == _report_expression(
                    _REPORT_OWNER_EXPRESSION + " AND lifecycle_state = ANY "
                    "(ARRAY['user_deleted', 'retention_evicted'])"
                ),
                "rls_policy_matrix_failed",
            )
            continue
        _report_require(
            cmd in ("SELECT", "INSERT", "DELETE")
            and name == f"{table}_authenticated_{cmd.lower()}"
            and permissive == "PERMISSIVE"
            and list(roles) == ["gmi_authenticated_runtime"],
            "rls_policy_matrix_failed",
        )
        expression, absent = (check, using) if cmd == "INSERT" else (using, check)
        _report_require(
            absent is None
            and _report_expression(expression)
            == _report_expression(_REPORT_OWNER_EXPRESSION),
            "rls_policy_matrix_failed",
        )


def _report_read(
    factory: AuthenticatedPostgresqlSessionFactory,
    owner: UUID,
    report_id: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    with factory() as session:
        with session.begin():
            set_transaction_local_owner_context(session, owner)
            session.execute(text("SET LOCAL TIME ZONE 'UTC'"))
            result = []
            for row in (AutomaticReportRow, AutomaticReportArtifactRow):
                table = row.__table__
                result.append(
                    [
                        dict(r)
                        for r in session.execute(
                            select(table).where(
                                table.c.owner_user_id == owner,
                                table.c.report_id == report_id,
                            )
                        ).mappings()
                    ]
                )
            return result[0], result[1]


def _report_insert(session: Session, fixture: _ReportFixture) -> None:
    session.execute(insert(_REPORT_TABLE).values(fixture.row))
    for artifact in fixture.artifacts:
        session.execute(insert(_ARTIFACT_TABLE).values(artifact))


def _report_clear(factory: AuthenticatedPostgresqlSessionFactory, owner: UUID) -> None:
    with factory() as session:
        with session.begin():
            set_transaction_local_owner_context(session, owner)
            for row in (AutomaticReportArtifactRow, AutomaticReportRow):
                session.execute(delete(row).where(row.owner_user_id == owner))


def _report_reject(
    factory: AuthenticatedPostgresqlSessionFactory,
    owner: UUID,
    statement: Any,
    *,
    sqlstates: tuple[str, ...] = ("23514", "23502"),
    context: str | None = "owner",
) -> tuple[str, str]:
    with factory() as session:
        session.begin()
        try:
            if context == "owner":
                set_transaction_local_owner_context(session, owner)
            elif context is not None:
                session.execute(
                    text(
                        "SELECT pg_catalog.set_config("
                        "'app.current_user_id', :value, true)"
                    ),
                    {"value": context},
                )
            session.execute(statement)
        except SQLAlchemyError as error:
            _report_require(
                getattr(
                    error.orig if hasattr(error, "orig") else None, "sqlstate", None
                )
                in sqlstates,
                "constraint_matrix_failed",
            )
            translated = translate_postgresql_error(error)
            return type(translated).__name__, str(translated)
        else:
            raise FoundationVerificationError("constraint_matrix_failed")
        finally:
            session.rollback()


def _report_tombstone(
    row: dict[str, Any], reason: str = "user_deleted"
) -> dict[str, Any]:
    result = dict(row)
    result.update(
        {
            key: None
            for key in (
                *REPORT_JSON_PROJECTIONS,
                "research_object_title",
                "refinement_note",
            )
        }
    )
    result.update(
        lifecycle_state=reason,
        retirement_reason=reason,
        retired_at=row["saved_at"] + timedelta(seconds=1),
    )
    return result


def _report_child(parent: _ReportFixture, report_id: str) -> dict[str, Any]:
    snapshot = {
        key: parent.row[key]
        for key in (
            "report_id",
            "root_report_id",
            "generation_number",
            "operation",
            "report_family",
            "saved_at",
            "generated_at",
            "research_object_id",
            "research_object_title",
            "scope_sha256",
        )
    }
    lineage = AutomaticReportHistoryLineageV2.model_validate(
        {
            "root_report_id": parent.row["root_report_id"],
            "parent_report_id": parent.row["report_id"],
            "generation_number": 1,
            "refinement_kind": "rerun_same_scope",
            "refinement_note": "Synthetic rerun.",
            "parent_snapshot": snapshot,
            "scope_sha256": parent.row["scope_sha256"],
        }
    )
    return {**parent.row, **lineage.model_dump(mode="json"), "report_id": report_id}


def _verify_report_invalid_values(
    factory: AuthenticatedPostgresqlSessionFactory,
    owner: UUID,
    parent: _ReportFixture,
) -> int:
    """SQL shape negatives only; every attempt has its own rolled-back transaction."""
    table = _REPORT_TABLE
    artifact_table = _ARTIFACT_TABLE
    base = _report_fixture(owner, "report-001122334455", parent.candidate.operation)
    cases: list[dict[str, Any]] = []
    for name in ("report_id", "root_report_id", "parent_report_id"):
        for value in ("report-ABCDEF123456", "report-001122334455\n", "", "report-123"):
            cases.append({name: value})
    cases.extend(
        [
            {"operation": "unknown"},
            {"report_family": "wikidata_game_profile"},
            {"public_schema_version": "schema3c.3"},
            {"report_contract_version": "unknown"},
            {"outer_schema_version": "selected_igdb_wikidata_research_report_v1"},
            {
                "operation": "research_report_igdb_wikidata_game_profile_run",
                "report_family": "igdb_wikidata_game_profile",
                "outer_schema_version": None,
            },
            {
                "operation": "research_report_igdb_wikidata_game_profile_run",
                "report_family": "igdb_wikidata_game_profile",
                "outer_schema_version": "wrong",
            },
            {"metadata_version": 1},
            {"lineage_version": 1},
            {"metadata_version": 3, "lineage_version": 3},
            {"metadata_version": 1, "lineage_version": 1},
            {"research_object_id": "game-ABCDEF123456"},
            {"research_object_id": "game-001122334455\n"},
            {"research_object_title": ""},
            {"research_object_title": "x" * 201},
            {"generation_number": -1},
            {"generation_number": 1000001},
            {"generation_number": 1},
            {"refinement_kind": "unknown"},
            {"refinement_kind": "rerun_same_scope"},
            {"refinement_note": ""},
            {"refinement_note": "x" * 501},
            {"scope_sha256": "A" * 64},
            {"scope_sha256": "0" * 63},
            {"scope_sha256": "0" * 64 + "\n"},
            {"parent_snapshot": {}},
            {"source_summary": []},
            {"source_summary": [{}] * 13},
            {"retired_at": base.row["saved_at"]},
            {"retirement_reason": "user_deleted"},
            {"lifecycle_state": "unknown"},
            {"regeneration_descriptor": None},
            {
                "provider_summary": {"padding": "x" * 140000},
                "retention_metadata": {"padding": "x" * 140000},
            },
        ]
    )
    for column in table.columns:
        if not column.nullable:
            cases.append({column.name: None})
    for name in (
        "research_object_title",
        "research_object_metadata",
        "source_summary",
        "section_status_summary",
        "provider_summary",
        "safe_operation_metadata",
        "retention_metadata",
    ):
        cases.append({name: None})
    for name in REPORT_JSON_PROJECTIONS:
        projection_value: object
        for projection_value in (
            JSONB.NULL,
            "scalar",
            7,
            {} if name == "source_summary" else [],
        ):
            cases.append({name: projection_value})
        cases.append(
            {
                name: [{"padding": "x" * 262144}]
                if name == "source_summary"
                else {"padding": "x" * 262144}
            }
        )
    for name in ("saved_at", "generated_at"):
        for value in ("infinity", "-infinity"):
            cases.append({name: text(f"'{value}'::timestamptz")})
    count = 0
    for changes in cases:
        # RLS rejects a NULL owner before table NOT NULL validation.
        _report_reject(
            factory,
            owner,
            insert(table).values({**base.row, **changes}),
            sqlstates=("42501",)
            if changes == {"owner_user_id": None}
            else ("23514", "23502"),
        )
        count += 1
    child = _report_child(parent, base.row["report_id"])
    for changes in (
        {"parent_report_id": None},
        {"parent_report_id": child["report_id"]},
        {"root_report_id": child["report_id"]},
        {"generation_number": 0},
        {"parent_snapshot": None},
        {"parent_snapshot": JSONB.NULL},
    ):
        _report_reject(factory, owner, insert(table).values({**child, **changes}))
        count += 1
    for reason in ("user_deleted", "retention_evicted"):
        tombstone = _report_tombstone(base.row, reason)
        retired_cases: tuple[dict[str, Any], ...] = (
            {"retired_at": None},
            {"retirement_reason": None},
            {"retirement_reason": "active"},
            {"retired_at": base.row["saved_at"] - timedelta(seconds=1)},
            {"retired_at": text("'infinity'::timestamptz")},
            *(
                {
                    name: "retained"
                    if name in ("research_object_title", "refinement_note")
                    else [{}]
                    if name == "source_summary"
                    else {}
                }
                for name in (
                    *REPORT_JSON_PROJECTIONS,
                    "research_object_title",
                    "refinement_note",
                )
            ),
        )
        for changes in retired_cases:
            _report_reject(
                factory, owner, insert(table).values({**tombstone, **changes})
            )
            count += 1
    # The parent has no artifacts here, so kind uniqueness cannot mask CHECK failures.
    artifact = {**parent.artifacts[0]}
    artifact_cases: list[dict[str, Any]] = [
        {"report_id": "report-001122334455\n"},
        {"artifact_kind": "pdf"},
        {"media_type": "application/json"},
        {"artifact_kind": "json"},
        {"content": b"", "byte_count": 0},
        {"content": b"x" * 1048577, "byte_count": 1048577},
        {"byte_count": 1},
        {"byte_count": -1},
        {"sha256": "A" * 64},
        {"sha256": "0" * 63},
        {"sha256": "0" * 64 + "\n"},
        {"created_at": text("'infinity'::timestamptz")},
        {"created_at": text("'-infinity'::timestamptz")},
        *({column.name: None} for column in artifact_table.columns),
    ]
    for changes in artifact_cases:
        _report_reject(
            factory,
            owner,
            insert(artifact_table).values({**artifact, **changes}),
            sqlstates=("42501",)
            if changes == {"owner_user_id": None}
            else ("23514", "23502"),
        )
        count += 1
    boundary = b"x" * 1048576
    with factory() as session, session.begin():
        set_transaction_local_owner_context(session, owner)
        session.execute(
            insert(artifact_table).values(
                {
                    **artifact,
                    "content": boundary,
                    "byte_count": len(boundary),
                    "sha256": hashlib.sha256(boundary).hexdigest(),
                }
            )
        )
    _, readback = _report_read(factory, owner, parent.row["report_id"])
    _report_require(
        len(readback) == 1
        and readback[0]["content"] == boundary
        and readback[0]["sha256"] == hashlib.sha256(boundary).hexdigest(),
        "row_round_trip_failed",
    )
    with factory() as session, session.begin():
        set_transaction_local_owner_context(session, owner)
        session.execute(
            delete(artifact_table).where(artifact_table.c.owner_user_id == owner)
        )
    return count


def _verify_report_atomicity(
    factory: AuthenticatedPostgresqlSessionFactory,
    owner: UUID,
    fixture: _ReportFixture,
) -> None:
    class ControlledAbort(Exception):
        pass

    for after_artifact in (False, True):
        for exception_exit in (False, True):
            try:
                with factory() as session:
                    with session.begin():
                        set_transaction_local_owner_context(session, owner)
                        session.execute(insert(_REPORT_TABLE).values(fixture.row))
                        if after_artifact:
                            session.execute(
                                insert(_ARTIFACT_TABLE).values(fixture.artifacts[0])
                            )
                        _report_require(
                            _report_read(factory, owner, fixture.row["report_id"])
                            == ([], []),
                            "transaction_rollback_failed",
                        )
                        if exception_exit:
                            raise ControlledAbort()
                        try:
                            raise ControlledAbort()
                        except ControlledAbort:
                            session.rollback()
            except ControlledAbort:
                pass
            _report_require(
                _report_read(factory, owner, fixture.row["report_id"]) == ([], []),
                "transaction_rollback_failed",
            )
    with factory() as session, session.begin():
        set_transaction_local_owner_context(session, owner)
        _report_insert(session, fixture)
        _report_require(
            _report_read(factory, owner, fixture.row["report_id"]) == ([], []),
            "transaction_rollback_failed",
        )
    reports, artifacts = _report_read(factory, owner, fixture.row["report_id"])
    _report_require(
        reports == [fixture.row]
        and sorted(artifacts, key=lambda r: r["artifact_kind"])
        == sorted(fixture.artifacts, key=lambda r: r["artifact_kind"]),
        "row_round_trip_failed",
    )


def _verify_report_owner_matrix(
    runtime: _RoleSpecificRuntime,
    migration_engine: Engine,
    owner_a: UUID,
    owner_b: UUID,
    a: _ReportFixture,
    b: _ReportFixture,
) -> int:
    factory = runtime.factories.authenticated
    report = _REPORT_TABLE
    artifact = _ARTIFACT_TABLE
    count = 0
    for owner, fixture in ((owner_a, a), (owner_b, b)):
        with factory() as session, session.begin():
            set_transaction_local_owner_context(session, owner)
            _report_insert(session, fixture)
        _report_reject(
            factory, owner, insert(report).values(fixture.row), sqlstates=("23505",)
        )
        _report_reject(
            factory,
            owner,
            insert(artifact).values(fixture.artifacts[0]),
            sqlstates=("23505",),
        )
        count += 2
    # Each owner has the same public ID; each artifact attaches locally.
    for owner, fixture, other in ((owner_a, a, owner_b), (owner_b, b, owner_a)):
        _report_require(
            _report_read(factory, owner, fixture.row["report_id"])[0] == [fixture.row],
            "cross_user_isolation_failed",
        )
        with factory() as session, session.begin():
            set_transaction_local_owner_context(session, owner)
            for table in (report, artifact):
                _report_require(
                    not session.execute(
                        select(table).where(table.c.owner_user_id == other)
                    ).all(),
                    "cross_user_isolation_failed",
                )
                result = session.execute(
                    delete(table).where(table.c.owner_user_id == other)
                )
                _report_require(
                    cast(CursorResult[Any], result).rowcount == 0,
                    "cross_user_isolation_failed",
                )
        for table, values in ((report, fixture.row), (artifact, fixture.artifacts[0])):
            _report_reject(
                factory,
                owner,
                insert(table).values({**values, "owner_user_id": other}),
                sqlstates=("42501",),
            )
            count += 1
    for context in (None, "", str(uuid4()), "malformed-owner"):
        for table in (report, artifact):
            for statement in (select(table), delete(table)):
                if context == "malformed-owner":
                    _report_reject(
                        factory,
                        owner_a,
                        statement,
                        context=context,
                        sqlstates=("22P02",),
                    )
                    count += 1
                else:
                    with factory() as session, session.begin():
                        if context is not None:
                            session.execute(
                                text(
                                    "SELECT pg_catalog.set_config("
                                    "'app.current_user_id', :value, true)"
                                ),
                                {"value": context},
                            )
                        result = cast(CursorResult[Any], session.execute(statement))
                        if result.returns_rows:
                            _report_require(
                                not result.all(), "missing_context_default_deny_failed"
                            )
                        else:
                            _report_require(
                                result.rowcount == 0,
                                "missing_context_default_deny_failed",
                            )
            values = a.row if table is report else a.artifacts[0]
            _report_reject(
                factory,
                owner_a,
                insert(table).values(values),
                context=context,
                sqlstates=("22P02",) if context == "malformed-owner" else ("42501",),
            )
            count += 1
    for owner in (owner_a, owner_b):
        for table in (report, artifact):
            for command_sql in (
                f"UPDATE gmi.{table.name} SET report_id=report_id",
                f"TRUNCATE gmi.{table.name}",
                f"ALTER TABLE gmi.{table.name} DISABLE ROW LEVEL SECURITY",
                f"DROP TABLE gmi.{table.name}",
            ):
                _report_reject(factory, owner, text(command_sql), sqlstates=("42501",))
                count += 1
            # GRANT can return a warning/no-op for a non-owner. Require no grant option
            # and verify the ACL stays exact independently after executing it.
            with factory() as session, session.begin():
                set_transaction_local_owner_context(session, owner)
                session.execute(text(f"GRANT SELECT ON gmi.{table.name} TO PUBLIC"))
        for command_sql in (
            "SET ROLE gmi_schema_owner",
            "SET ROLE gmi_auth_function_owner",
            "CREATE TABLE gmi.report_request_object (id integer)",
        ):
            _report_reject(factory, owner, text(command_sql), sqlstates=("42501",))
            count += 1
    for other_factory in (
        runtime.factories.pre_auth,
        runtime.factories.auth,
        runtime.factories.operator,
    ):
        for table_name in _REPORT_TABLES:
            with other_factory() as session:
                try:
                    session.execute(text(f"SELECT * FROM gmi.{table_name}"))
                except SQLAlchemyError as error:
                    _report_require(
                        getattr(getattr(error, "orig", None), "sqlstate", None)
                        == "42501",
                        "table_column_grant_matrix_failed",
                    )
                    session.rollback()
                else:
                    session.rollback()
                    raise FoundationVerificationError(
                        "table_column_grant_matrix_failed"
                    )
    with migration_engine.connect() as connection, connection.begin():
        connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        connection.execute(
            text("SELECT pg_catalog.set_config('app.current_user_id', :owner, true)"),
            {"owner": str(owner_a)},
        )
        for table_name in _REPORT_TABLES:
            _report_require(
                connection.exec_driver_sql(
                    f"SELECT count(*) FROM gmi.{table_name}"
                ).scalar_one()
                == 0,
                "table_owner_force_rls_failed",
            )
    # Foreign keys deliberately test a B-only public ID, not the shared ID above.
    b_only = _report_fixture(owner_b, "report-bbbbbbbbbbbb", a.candidate.operation)
    with factory() as session, session.begin():
        set_transaction_local_owner_context(session, owner_b)
        session.execute(insert(report).values(b_only.row))
    for target in ("report-bbbbbbbbbbbb", "report-cccccccccccc"):
        errors = []
        for field in ("root_report_id", "parent_report_id"):
            child = _report_child(a, "report-aaaabbbbcccc")
            child[field] = target
            errors.append(
                _report_reject(
                    factory, owner_a, insert(report).values(child), sqlstates=("23503",)
                )
            )
            count += 1
        errors.append(
            _report_reject(
                factory,
                owner_a,
                insert(artifact).values({**a.artifacts[0], "report_id": target}),
                sqlstates=("23503",),
            )
        )
        count += 1
        _report_require(
            len(set(errors)) == 1 and errors[0][0] == "PersistenceValidationError",
            "error_translation_failed",
        )
        if target == "report-bbbbbbbbbbbb":
            hidden_error = errors[0]
        else:
            _report_require(errors[0] == hidden_error, "error_translation_failed")
    return count


def _verify_report_pool(
    factory: AuthenticatedPostgresqlSessionFactory,
    owner_a: UUID,
    owner_b: UUID,
) -> None:
    # Sequential reuse must prove the same physical backend, not a fresh connection.
    previous_pid: int | None = None
    for owner, outcome in (
        (owner_a, "commit"),
        (owner_b, "rollback"),
        (owner_a, "exception"),
        (owner_b, "commit"),
    ):
        with factory() as session:
            session.begin()
            pid = int(session.scalar(text("SELECT pg_catalog.pg_backend_pid()")) or 0)
            _report_require(
                previous_pid is None or pid == previous_pid, "pool_reuse_failed"
            )
            _report_require(
                _session_context_value(session) is None, "context_clearing_failed"
            )
            set_transaction_local_owner_context(session, owner)
            rows = (
                session.execute(select(AutomaticReportRow.owner_user_id))
                .scalars()
                .all()
            )
            _report_require(
                bool(rows) and set(rows) == {owner}, "cross_user_isolation_failed"
            )
            previous_pid = pid
            if outcome == "commit":
                session.commit()
            elif outcome == "rollback":
                session.rollback()
            else:
                try:
                    raise RuntimeError("controlled synthetic rollback")
                except RuntimeError:
                    session.rollback()


def _report_database_snapshot(engine: Engine) -> tuple[Any, ...]:
    """Task-admin evidence read; never used to prove ordinary owner access."""
    with engine.connect() as connection:
        return (
            _current_revision(connection),
            *(
                tuple(
                    tuple(r)
                    for r in connection.execute(
                        select(POSTGRESQL_METADATA.tables[f"gmi.{name}"]).order_by(
                            *POSTGRESQL_METADATA.tables[
                                f"gmi.{name}"
                            ].primary_key.columns
                        )
                    )
                )
                for name in _REPORT_TABLES
            ),
            tuple(
                connection.exec_driver_sql(
                    "SELECT c.relname,c.relowner,c.relacl::text,c.relrowsecurity,"
                    "c.relforcerowsecurity FROM pg_catalog.pg_class c "
                    "WHERE c.oid IN ('gmi.automatic_reports'::regclass,"
                    "'gmi.automatic_report_artifacts'::regclass) ORDER BY c.relname"
                )
            ),
            tuple(
                connection.exec_driver_sql(
                    "SELECT conname,pg_catalog.pg_get_constraintdef(oid) "
                    "FROM pg_catalog.pg_constraint WHERE conrelid IN "
                    "('gmi.automatic_reports'::regclass,'gmi.automatic_report_artifacts'::regclass)"
                    " ORDER BY conname"
                )
            ),
            tuple(
                connection.exec_driver_sql(
                    "SELECT tablename,policyname,permissive,roles,cmd,qual,with_check "
                    "FROM pg_catalog.pg_policies WHERE schemaname='gmi' "
                    "AND tablename IN "
                    "('automatic_reports','automatic_report_artifacts') "
                    "ORDER BY policyname"
                )
            ),
            tuple(
                connection.exec_driver_sql(
                    "SELECT tablename,indexname,indexdef FROM pg_catalog.pg_indexes "
                    "WHERE schemaname='gmi' AND tablename IN "
                    "('automatic_reports','automatic_report_artifacts') "
                    "ORDER BY indexname"
                )
            ),
        )


def _report_expect_downgrade_denied(
    engine: Engine,
    migration_engine: Engine,
    *,
    context: str,
    sqlstate: str,
    message: str | None = None,
) -> None:
    before = _report_database_snapshot(engine)
    rejected = False
    with migration_engine.connect() as connection:
        try:
            connection.execute(
                text(
                    "SELECT pg_catalog.set_config('app.current_user_id', :value, false)"
                ),
                {"value": context},
            )
            connection.commit()
            with redirect_stderr(io.StringIO()):
                command.downgrade(_alembic_config(connection), "g16v0011")
        except SQLAlchemyError as error:
            original = getattr(error, "orig", None)
            _report_require(
                getattr(original, "sqlstate", None) == sqlstate, "migration_failed"
            )
            if message is not None:
                _report_require(
                    getattr(getattr(original, "diag", None), "message_primary", None)
                    == message,
                    "migration_failed",
                )
            rejected = True
            connection.rollback()
        finally:
            # Reset test-only context before returning the pooled connection.
            connection.execute(text("RESET app.current_user_id"))
            connection.commit()
    _report_require(
        rejected and _report_database_snapshot(engine) == before, "migration_failed"
    )


def _verify_report_downgrade(
    engine: Engine,
    migration_engine: Engine,
    factory: AuthenticatedPostgresqlSessionFactory,
    owner_a: UUID,
    owner_b: UUID,
    operation: EligibleAutomaticReportOperation,
) -> None:
    for shape, owner in (
        ("complete", owner_a),
        ("report_only", owner_a),
        ("tombstone", owner_a),
        ("other_owner", owner_b),
    ):
        fixture = _report_fixture(owner, "report-d0d0d0d0d0d0", operation)
        with factory() as session, session.begin():
            set_transaction_local_owner_context(session, owner)
            if shape == "tombstone":
                session.execute(
                    insert(_REPORT_TABLE).values(_report_tombstone(fixture.row))
                )
            elif shape == "report_only":
                session.execute(insert(_REPORT_TABLE).values(fixture.row))
            else:
                _report_insert(session, fixture)
        for context in ("", str(owner_b if owner == owner_a else owner_a)):
            _report_expect_downgrade_denied(
                engine,
                migration_engine,
                context=context,
                sqlstate="P0001",
                message="g17ai nonempty downgrade rejected",
            )
            with engine.connect() as connection:
                _assert_head_state(connection)
                _assert_no_metadata_drift(connection)
        _report_clear(factory, owner)
    # Original ownership refusal remains tested at its historical head.
    with migration_engine.connect() as connection:
        _run_alembic(connection, "downgrade", "g17ai0012")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "ALTER TABLE gmi.automatic_reports OWNER TO CURRENT_USER"
        )
    try:
        _report_expect_downgrade_denied(
            engine,
            migration_engine,
            context="",
            sqlstate="P0001",
            message="g17ai downgrade authority rejected",
        )
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE gmi.automatic_reports OWNER TO gmi_schema_owner"
            )
    with migration_engine.connect() as connection:
        _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE VIEW gmi.g17ai_dependency_probe AS "
            "SELECT report_id FROM gmi.automatic_reports"
        )
    try:
        _report_expect_downgrade_denied(
            engine, migration_engine, context="", sqlstate="2BP01"
        )
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP VIEW gmi.g17ai_dependency_probe RESTRICT")
    with migration_engine.connect() as connection:
        _run_alembic(connection, "downgrade", "g16v0011")
    with engine.connect() as connection:
        _report_require(
            _current_revision(connection) == ("g16v0011",)
            and tuple(sorted(inspect(connection).get_table_names(schema="gmi")))
            == (
                "application_sessions",
                "authentication_control_state",
                "external_identities",
                "oidc_authorization_attempts",
                "security_audit_events",
                "users",
            )
            and _schema_column_count(connection) == 69
            and _schema_index_count(connection) == 31
            and _schema_policy_count(connection) == 25
            and _schema_function_count(connection) == 13,
            "migration_failed",
        )
    with migration_engine.connect() as connection:
        _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
    with engine.connect() as connection:
        _assert_head_state(connection)
        _assert_no_metadata_drift(connection)


def _verify_report_validation_boundaries(fixture: _ReportFixture) -> int:
    artifacts = fixture.artifacts
    bad_hash = {**artifacts[0], "sha256": "0" * 64}
    invalid_utf8 = {
        **artifacts[0],
        "content": b"\xff",
        "byte_count": 1,
        "sha256": hashlib.sha256(b"\xff").hexdigest(),
    }
    bad_json = {
        **artifacts[1],
        "content": b"{}",
        "byte_count": 2,
        "sha256": hashlib.sha256(b"{}").hexdigest(),
    }
    mismatched_markdown = {
        **artifacts[0],
        "content": b"other",
        "byte_count": 5,
        "sha256": hashlib.sha256(b"other").hexdigest(),
    }
    cases = (
        replace(fixture, artifacts=(bad_hash, artifacts[1])),
        replace(fixture, artifacts=(invalid_utf8, artifacts[1])),
        replace(fixture, artifacts=(artifacts[0], bad_json)),
        replace(fixture, artifacts=(mismatched_markdown, artifacts[1])),
        replace(fixture, row={**fixture.row, "research_object_title": "Different"}),
        replace(fixture, row={**fixture.row, "regeneration_descriptor": {}}),
        replace(fixture, candidate=replace(fixture.candidate, scope_sha256="0" * 64)),
        replace(fixture, artifacts=(artifacts[0],)),
    )
    for invalid in cases:
        try:
            _validate_report_fixture(invalid)
        except FoundationVerificationError as error:
            _report_require(
                error.category == "row_round_trip_failed", "row_round_trip_failed"
            )
        else:
            raise FoundationVerificationError("row_round_trip_failed")
    return len(cases)


def _verify_history_foundation(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> int:
    factory = runtime.factories.authenticated
    owner_a, owner_b = uuid4(), uuid4()
    operation: EligibleAutomaticReportOperation = (
        "research_report_igdb_game_profile_run"
    )
    a = _report_fixture(owner_a, "report-abcdef012345", operation)
    b = _report_fixture(owner_b, "report-abcdef012345", operation)
    negative_count = _verify_report_validation_boundaries(a)
    now = datetime.now(UTC)
    with engine.begin() as connection:
        connection.execute(
            insert(POSTGRESQL_METADATA.tables["gmi.users"]),
            [
                {
                    "user_id": owner,
                    "role": "user",
                    "status": "active",
                    "created_at": now,
                    "updated_at": now,
                    "deleted_at": None,
                }
                for owner in (owner_a, owner_b)
            ],
        )
    try:
        negative_count += _verify_report_owner_matrix(
            runtime, migration_engine, owner_a, owner_b, a, b
        )
        _verify_report_pool(factory, owner_a, owner_b)
        for index, family_operation in enumerate(LEGACY_REPORT_OPERATIONS):
            for legacy in (False, True):
                fixture = _report_fixture(
                    owner_a,
                    f"report-{index * 2 + int(legacy):012x}",
                    family_operation,
                    legacy=legacy,
                )
                with factory() as session, session.begin():
                    set_transaction_local_owner_context(session, owner_a)
                    _report_insert(session, fixture)
                reports, artifacts = _report_read(
                    factory, owner_a, fixture.row["report_id"]
                )
                _report_require(
                    reports == [fixture.row]
                    and sorted(artifacts, key=lambda r: r["artifact_kind"])
                    == sorted(fixture.artifacts, key=lambda r: r["artifact_kind"]),
                    "row_round_trip_failed",
                )
                _validate_report_fixture(
                    replace(fixture, row=reports[0], artifacts=tuple(artifacts))
                )
        atomic = _report_fixture(owner_a, "report-123456789abc", operation)
        _verify_report_atomicity(factory, owner_a, atomic)
        # Legal initial notes, child snapshots and retired children.
        child = _report_child(a, "report-001100110011")
        initial = _report_fixture(owner_a, "report-002200220022", operation)
        with factory() as session, session.begin():
            set_transaction_local_owner_context(session, owner_a)
            for values in (
                child,
                _report_tombstone(
                    _report_child(a, "report-003300330033"), "retention_evicted"
                ),
                {**initial.row, "refinement_note": "Permitted bounded initial note."},
            ):
                session.execute(insert(_REPORT_TABLE).values(values))
        parent = _report_fixture(owner_a, "report-004400440044", operation)
        with factory() as session, session.begin():
            set_transaction_local_owner_context(session, owner_a)
            session.execute(insert(_REPORT_TABLE).values(parent.row))
        negative_count += _verify_report_invalid_values(factory, owner_a, parent)
        for owner in (owner_a, owner_b):
            _report_clear(factory, owner)
        _verify_report_downgrade(
            engine, migration_engine, factory, owner_a, owner_b, operation
        )
        return negative_count
    finally:
        with engine.connect() as connection:
            present = set(inspect(connection).get_table_names(schema="gmi")) & set(
                _REPORT_TABLES
            )
        if present == set(_REPORT_TABLES):
            for owner in (owner_a, owner_b):
                _report_clear(factory, owner)
        elif present:
            raise FoundationVerificationError("cleanup_failed")
        # Both absent is the verified empty downgrade checkpoint; preserve any
        # original failure without issuing DML against intentionally absent tables.
        with engine.begin() as connection:
            connection.execute(
                delete(UserRow).where(UserRow.user_id.in_((owner_a, owner_b)))
            )
        # End this matrix's pool, including the second checkout used for visibility.
        # Subsequent historical matrices start with their unchanged pool prerequisites.
        runtime.authenticated_engine.dispose()


_PUBLICATION_OPERATION: Final = "research_report_igdb_game_profile_run"
_PUBLICATION_NOW: Final = datetime(2026, 9, 10, tzinfo=UTC)


def _publication_service(
    factory: AuthenticatedPostgresqlSessionFactory,
    when: datetime = _PUBLICATION_NOW,
) -> OwnedAutomaticReportHistoryService:
    return OwnedAutomaticReportHistoryService(
        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=owner
        ),
        clock=lambda: when,
    )


def _publication_expect(
    expected: type[PersistenceError], action: Callable[[], object]
) -> int:
    try:
        action()
    except expected as error:
        _report_require(
            str(error) == expected.message,
            "error_translation_failed",
        )
        return 1
    raise FoundationVerificationError("repository_transition_failed")


def _publication_request(
    number: int, *, parent: str | None = None, note: str | None = None
) -> AutomaticReportHistorySaveRequest:
    request = _report_request(_PUBLICATION_OPERATION, f"report-{number:012x}")
    return request.model_copy(
        update={
            "lineage": request.lineage.model_copy(
                update={
                    "refinement_kind": "rerun_same_scope" if parent else "initial",
                    "parent_report_id": parent,
                    "refinement_note": note,
                }
            )
        }
    )


def _publication_partial(
    request: AutomaticReportHistorySaveRequest, retained: Literal["igdb", "wikidata"]
) -> AutomaticReportHistorySaveRequest:
    outer = request.json_export
    assert isinstance(outer, SelectedIgdbWikidataResearchReportJsonExport)
    coverage = outer.source_coverage.model_copy(
        update={
            "collected_source_count": 1,
            "publication_mode": retained + "_partial",
            "sources": tuple(
                item
                if item.provider == retained
                else item.model_copy(
                    update={
                        "status": "unavailable",
                        "source_id": None,
                        "source_error_code": "source_timeout",
                    }
                )
                for item in outer.source_coverage.sources
            ),
        }
    )
    binding = outer.selection_binding.model_copy(
        update={
            "fresh_cross_source_relation": "relation_unverified",
            "source_revalidation_status": tuple(
                item
                if item.provider == retained
                else item.model_copy(
                    update={
                        "status": "unavailable",
                        "source_error_code": "source_timeout",
                    }
                )
                for item in outer.selection_binding.source_revalidation_status
            ),
        }
    )
    markdown = render_selected_igdb_wikidata_outer_markdown(
        binding, coverage, (), outer.report.markdown
    )
    return request.model_copy(
        update={
            "rendered_markdown": markdown,
            "json_export": outer.model_copy(
                update={
                    "selection_binding": binding,
                    "source_coverage": coverage,
                    "markdown": markdown,
                }
            ),
            "operation_metadata": request.operation_metadata.model_copy(
                update={
                    "collected_source_count": 1,
                    "publication_mode": retained + "_partial",
                    "wikidata_qid" if retained == "igdb" else "igdb_source_id": None,
                }
            ),
        }
    )


def _verify_publication_families(
    factory: AuthenticatedPostgresqlSessionFactory, owner: UUID, other: UUID
) -> int:
    service = _publication_service(factory)
    count = 0
    for index, operation in enumerate(LEGACY_REPORT_OPERATIONS):
        request = _report_request(operation, f"report-{index:012x}")
        variants = [request]
        if "player_feedback" in request.operation_metadata.report_family:
            for pairs in (1, 2):
                variants.append(
                    request.model_copy(
                        update={
                            "operation_metadata": request.operation_metadata.model_copy(
                                update={
                                    "collected_language_pair_count": pairs,
                                    "collected_source_count": 2 + 2 * pairs,
                                    "english_status": "collected",
                                    "simplified_chinese_status": (
                                        "collected"
                                        if pairs == 2
                                        else "source_unavailable"
                                    ),
                                }
                            )
                        }
                    )
                )
        if request.operation_metadata.report_family == "igdb_wikidata_game_profile":
            variants.extend(
                (
                    _publication_partial(request, "igdb"),
                    _publication_partial(request, "wikidata"),
                )
            )
        for variant in variants:
            prepared = prepare_automatic_report_publication(variant)
            validate_prepared_publication(prepared)
            outcome = service.publish(owner, variant)
            _report_require(
                outcome.outcome == "created" and outcome.committed,
                "row_round_trip_failed",
            )
            detail = service.read(owner, prepared.report_id)
            _report_require(
                detail.report_markdown_bytes == prepared.report_markdown_bytes
                and detail.report_json_bytes == prepared.report_json_bytes
                and len(service.list(owner)) == 1
                and service.read_regeneration_context(
                    owner, prepared.report_id
                ).scope_sha256
                == prepared.scope_sha256,
                "row_round_trip_failed",
            )
            count += _publication_expect(
                PersistenceNotFoundError,
                lambda: service.read(other, prepared.report_id),
            )
            _report_require(
                service.delete(owner, prepared.report_id).outcome == "deleted",
                "repository_transition_failed",
            )
            _report_require(
                service.delete(owner, prepared.report_id).outcome == "no_op",
                "repository_transition_failed",
            )
            count += _publication_expect(
                PersistenceConflictError, lambda: service.publish(owner, variant)
            )
            _report_clear(factory, owner)
        legacy = _report_fixture(owner, f"report-{index:012x}", operation, legacy=True)
        with factory() as session, session.begin():
            set_transaction_local_owner_context(session, owner)
            _report_insert(session, legacy)
        _report_require(
            service.read(owner, legacy.row["report_id"]).metadata_version == 1,
            "row_round_trip_failed",
        )
        count += _publication_expect(
            AutomaticReportRegenerationUnavailableError,
            lambda: service.read_regeneration_context(owner, legacy.row["report_id"]),
        )
        _report_require(
            service.delete(owner, legacy.row["report_id"]).committed,
            "transaction_rollback_failed",
        )
        _report_clear(factory, owner)
    shared = _publication_request(101)
    for principal in (owner, other):
        service.publish(principal, shared)
    _report_require(
        service.read(owner, shared.run_metadata.report_id).report.owner_user_id == owner
        and service.read(other, shared.run_metadata.report_id).report.owner_user_id
        == other,
        "cross_user_isolation_failed",
    )
    for principal in (owner, other):
        _report_clear(factory, principal)
    return count


def _verify_publication_retention(
    engine: Engine, factory: AuthenticatedPostgresqlSessionFactory, owner: UUID
) -> int:
    service = _publication_service(factory)
    count = 0
    for index in range(1, 6):
        service.publish(owner, _publication_request(index))
        _report_require(
            len(service.list(owner)) == index, "repository_transition_failed"
        )
    before = service.list(owner)
    replay = _publication_service(
        factory, _PUBLICATION_NOW + timedelta(days=1)
    ).publish(owner, _publication_request(3))
    _report_require(
        replay.outcome == "replayed" and service.list(owner) == before,
        "repository_transition_failed",
    )
    # The largest ID loses the C-collation tie and must roll the whole attempt back.
    count += _publication_expect(
        PersistenceConflictError,
        lambda: service.publish(owner, _publication_request(6)),
    )
    _report_require(service.list(owner) == before, "transaction_rollback_failed")
    saved = service.publish(owner, _publication_request(0))
    _report_require(
        saved.evicted_report_id == "report-000000000005", "repository_transition_failed"
    )
    _report_require(
        [row.report_id for row in service.list(owner)]
        == [f"report-{i:012x}" for i in range(5)],
        "repository_transition_failed",
    )
    _report_require(
        service.reconcile_publication(owner, _publication_request(5)).outcome
        == "indeterminate",
        "repository_transition_failed",
    )
    count += _publication_expect(
        PersistenceConflictError,
        lambda: _publication_service(
            factory, _PUBLICATION_NOW - timedelta(seconds=1)
        ).publish(owner, _publication_request(7)),
    )
    _report_clear(factory, owner)
    # Privileged synthetic corruption setup; owner service must detect the sixth.
    with factory() as session, session.begin():
        set_transaction_local_owner_context(session, owner)
        for index in range(6):
            _report_insert(
                session,
                _report_fixture(owner, f"report-{index:012x}", _PUBLICATION_OPERATION),
            )
    count += _publication_expect(
        AutomaticReportIntegrityError, lambda: service.list(owner)
    )
    count += _publication_expect(
        AutomaticReportIntegrityError,
        lambda: service.publish(owner, _publication_request(8)),
    )
    _report_clear(factory, owner)
    service.publish(owner, _publication_request(1))
    with engine.begin() as connection:
        connection.execute(
            delete(_ARTIFACT_TABLE).where(
                _ARTIFACT_TABLE.c.owner_user_id == owner,
                _ARTIFACT_TABLE.c.artifact_kind == "json",
            )
        )
    for action in (
        lambda: service.read(owner, "report-000000000001"),
        lambda: service.list(owner),
        lambda: service.delete(owner, "report-000000000001"),
        lambda: service.reconcile_publication(owner, _publication_request(1)),
    ):
        count += _publication_expect(AutomaticReportIntegrityError, action)
    _report_clear(factory, owner)
    return count


def _verify_publication_lineage(
    engine: Engine, factory: AuthenticatedPostgresqlSessionFactory, owner: UUID
) -> int:
    service = _publication_service(factory)
    root = _publication_request(1)
    child = _publication_request(
        2, parent=root.run_metadata.report_id, note="Synthetic child."
    )
    grandchild = _publication_request(3, parent=child.run_metadata.report_id)
    for request in (root, child, grandchild):
        service.publish(owner, request)
    detail = service.read(owner, grandchild.run_metadata.report_id)
    _report_require(
        detail.report.generation_number == 2
        and detail.report.root_report_id == root.run_metadata.report_id
        and detail.parent_snapshot_json is not None
        and json.loads(detail.parent_snapshot_json)["report_id"]
        == child.run_metadata.report_id,
        "repository_transition_failed",
    )
    count = _publication_expect(
        PersistenceConflictError,
        lambda: service.publish(
            owner, _publication_request(4, parent="report-ffffffffffff")
        ),
    )
    different = _report_request(
        "research_report_wikidata_game_profile_run", "report-000000000004"
    )
    different = different.model_copy(update={"lineage": child.lineage})
    count += _publication_expect(
        PersistenceConflictError, lambda: service.publish(owner, different)
    )
    changed_scope = _publication_request(4, parent=root.run_metadata.report_id)
    changed_scope = changed_scope.model_copy(
        update={
            "regeneration_descriptor": changed_scope.regeneration_descriptor.model_copy(
                update={"research_object_revision": 2}
            )
        }
    )
    count += _publication_expect(
        PersistenceValidationError, lambda: service.publish(owner, changed_scope)
    )
    changed_scope = _publication_request(4, parent=root.run_metadata.report_id)
    changed_scope = changed_scope.model_copy(
        update={
            "regeneration_descriptor": changed_scope.regeneration_descriptor.model_copy(
                update={"selected_title": "Different selected title"}
            )
        }
    )
    prepare_automatic_report_publication(changed_scope)
    count += _publication_expect(
        PersistenceConflictError, lambda: service.publish(owner, changed_scope)
    )
    service.delete(owner, root.run_metadata.report_id)
    service.delete(owner, child.run_metadata.report_id)
    _report_require(
        service.read(owner, grandchild.run_metadata.report_id) == detail,
        "row_round_trip_failed",
    )
    _report_require(
        service.publish(owner, grandchild).outcome == "replayed",
        "repository_transition_failed",
    )
    service.publish(
        owner, _publication_request(4, parent=grandchild.run_metadata.report_id)
    )
    count += _publication_expect(
        PersistenceConflictError, lambda: service.publish(owner, root)
    )
    count += _publication_expect(
        PersistenceConflictError,
        lambda: service.publish(
            owner, _publication_request(5, parent=child.run_metadata.report_id)
        ),
    )
    # A legal minimal root tombstone cannot supply a new parent.
    count += _publication_expect(
        PersistenceConflictError,
        lambda: service.publish(
            owner, _publication_request(5, parent=root.run_metadata.report_id)
        ),
    )
    _report_clear(factory, owner)
    legacy = _report_fixture(
        owner, root.run_metadata.report_id, _PUBLICATION_OPERATION, legacy=True
    )
    with factory() as session, session.begin():
        set_transaction_local_owner_context(session, owner)
        _report_insert(session, legacy)
    count += _publication_expect(
        PersistenceConflictError, lambda: service.publish(owner, child)
    )
    _report_clear(factory, owner)
    # Full -> partial -> other partial keeps the immutable selected-source scope.
    full = _report_request(
        "research_report_igdb_wikidata_game_profile_run", "report-000000000010"
    )
    service.publish(owner, full)
    partial = _publication_partial(
        _report_request(full.operation, "report-000000000011"), "igdb"
    )
    partial = partial.model_copy(
        update={
            "lineage": child.lineage.model_copy(
                update={"parent_report_id": full.run_metadata.report_id}
            )
        }
    )
    service.publish(owner, partial)
    third = _publication_partial(
        _report_request(full.operation, "report-000000000012"), "wikidata"
    )
    third = third.model_copy(
        update={
            "lineage": child.lineage.model_copy(
                update={"parent_report_id": partial.run_metadata.report_id}
            )
        }
    )
    service.publish(owner, third)
    _report_require(
        service.read(owner, third.run_metadata.report_id).report.generation_number == 2,
        "repository_transition_failed",
    )
    _report_clear(factory, owner)
    # Normal forward clock: retention may retire first root and then parent.
    for index in range(1, 8):
        _publication_service(
            factory, _PUBLICATION_NOW + timedelta(seconds=index)
        ).publish(
            owner,
            _publication_request(
                index, parent=f"report-{index - 1:012x}" if index > 1 else None
            ),
        )
    _report_require(
        service.read(owner, "report-000000000007").report.generation_number == 6,
        "row_round_trip_failed",
    )
    _report_require(
        service.reconcile_publication(owner, root).outcome == "indeterminate",
        "repository_transition_failed",
    )
    _report_clear(factory, owner)
    service.publish(owner, root)
    service.publish(owner, child)
    cap = service.read(owner, child.run_metadata.report_id)
    snapshot = json.loads(cast(bytes, cap.parent_snapshot_json))
    snapshot["generation_number"] = 999_999
    with engine.begin() as connection:
        connection.execute(
            _REPORT_TABLE.update()
            .where(
                _REPORT_TABLE.c.owner_user_id == owner,
                _REPORT_TABLE.c.report_id == child.run_metadata.report_id,
            )
            .values(generation_number=1_000_000, parent_snapshot=snapshot)
        )
    count += _publication_expect(
        PersistenceConflictError, lambda: service.publish(owner, grandchild)
    )
    snapshot["report_id"] = "report-eeeeeeeeeeee"
    with engine.begin() as connection:
        connection.execute(
            _REPORT_TABLE.update()
            .where(
                _REPORT_TABLE.c.owner_user_id == owner,
                _REPORT_TABLE.c.report_id == child.run_metadata.report_id,
            )
            .values(parent_snapshot=snapshot)
        )
    count += _publication_expect(
        AutomaticReportIntegrityError,
        lambda: service.read(owner, child.run_metadata.report_id),
    )
    _report_clear(factory, owner)
    return count


def _verify_publication_atomic_failures(
    engine: Engine, factory: AuthenticatedPostgresqlSessionFactory, owner: UUID
) -> int:
    service = _publication_service(factory)
    for index in range(1, 6):
        service.publish(owner, _publication_request(index))
    before = _report_database_snapshot(engine)
    original_execute = Session.execute
    count = 0
    # The sixth retained report has metadata, markdown, json, artifact deletion,
    # then retirement UPDATE; injection happens after real DML on the real Session.
    for target in range(1, 6):
        executed: list[str] = []

        def execute(session: Session, statement: Any, *args: Any, **kwargs: Any) -> Any:
            result = original_execute(session, statement, *args, **kwargs)
            sql = str(statement)
            if sql.startswith(
                (
                    "INSERT INTO gmi.automatic_report",
                    "DELETE FROM gmi.automatic_report",
                    "UPDATE gmi.automatic_report",
                )
            ):
                executed.append(sql.split()[0])
                if len(executed) == target:
                    raise RuntimeError("controlled publication abort")
            return result

        with patch.object(Session, "execute", execute):
            count += _publication_expect(
                PersistenceOperationError,
                lambda: service.publish(owner, _publication_request(0)),
            )
        _report_require(
            len(executed) == target and _report_database_snapshot(engine) == before,
            "transaction_rollback_failed",
        )
    for target in (1, 2):
        executed = []
        with patch.object(Session, "execute", execute):
            count += _publication_expect(
                PersistenceOperationError,
                lambda: service.delete(owner, "report-000000000001"),
            )
        _report_require(
            len(executed) == target and _report_database_snapshot(engine) == before,
            "transaction_rollback_failed",
        )
    original_stage = PostgresqlAutomaticReportRepository.stage_publication

    def abort_before_commit(
        repository: PostgresqlAutomaticReportRepository,
        prepared: PreparedAutomaticReportPublication,
        saved_at: datetime,
    ) -> Any:
        original_stage(repository, prepared, saved_at)
        raise RuntimeError("controlled pre-commit abort")

    with patch.object(
        PostgresqlAutomaticReportRepository, "stage_publication", abort_before_commit
    ):
        count += _publication_expect(
            PersistenceOperationError,
            lambda: service.publish(owner, _publication_request(0)),
        )
    _report_require(
        _report_database_snapshot(engine) == before, "transaction_rollback_failed"
    )
    _report_clear(factory, owner)
    return count


def _verify_publication_commit_outcomes(
    engine: Engine, factory: AuthenticatedPostgresqlSessionFactory, owner: UUID
) -> int:
    service = _publication_service(factory)
    count = 0
    for failure in ("before_commit", "after_commit", "after_close"):
        commits: list[str] = []
        entries: list[UUID] = []

        class ObservedUnit(PostgresqlAuthenticatedPersistenceUnitOfWork):
            def commit(self) -> None:
                commits.append("attempted")
                if failure == "before_commit":
                    raise RuntimeError("controlled commit transport failure")
                super().commit()
                commits.append("returned")
                if failure == "after_commit":
                    raise RuntimeError("controlled lost commit response")

            def __exit__(self, *args: Any) -> Literal[False]:
                super().__exit__(*args)
                if failure == "after_close":
                    raise RuntimeError("controlled post-commit close failure")
                return False

        def units(owner_user_id: UUID) -> ObservedUnit:
            entries.append(owner_user_id)
            return ObservedUnit(factory, owner_user_id=owner_user_id)

        failing = OwnedAutomaticReportHistoryService(
            units, clock=lambda: _PUBLICATION_NOW
        )
        request = _publication_request(1)
        expected = (
            AutomaticReportPostCommitCloseError
            if failure == "after_close"
            else AutomaticReportCommitUncertainError
        )
        count += _publication_expect(expected, lambda: failing.publish(owner, request))
        _report_require(
            entries == [owner] and commits.count("attempted") == 1,
            "transaction_rollback_failed",
        )
        before = _report_database_snapshot(engine)
        outcome = service.reconcile_publication(owner, request).outcome
        _report_require(
            outcome
            == ("indeterminate" if failure == "before_commit" else "present_exact"),
            "transaction_rollback_failed",
        )
        _report_require(
            _report_database_snapshot(engine) == before, "transaction_rollback_failed"
        )
        if failure != "before_commit":
            divergent = _publication_request(1, note="Different intent.")
            _report_require(
                service.reconcile_publication(owner, divergent).outcome
                == "present_conflict",
                "repository_transition_failed",
            )
            service.delete(owner, request.run_metadata.report_id)
            _report_require(
                service.reconcile_publication(owner, request).outcome
                == "indeterminate",
                "repository_transition_failed",
            )
        _report_clear(factory, owner)

    def unavailable(
        owner_user_id: UUID,
    ) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
        raise PersistenceUnavailableError()

    failing = OwnedAutomaticReportHistoryService(
        unavailable, clock=lambda: _PUBLICATION_NOW
    )
    count += _publication_expect(
        PersistenceUnavailableError,
        lambda: failing.reconcile_publication(owner, _publication_request(1)),
    )
    return count


def _publication_ordered_pair(
    engine: Engine,
    factory: AuthenticatedPostgresqlSessionFactory,
    owner: UUID,
    first: Callable[[PostgresqlAutomaticReportRepository], object],
    second: Callable[[OwnedAutomaticReportHistoryService], object],
    *,
    same_owner: bool = True,
) -> tuple[object, object]:
    started = Event()
    backend: list[int] = []

    class WaitingUnit(PostgresqlAuthenticatedPersistenceUnitOfWork):
        def __enter__(self) -> Any:
            entered = super().__enter__()
            assert self._session is not None
            _set_bounded_concurrency_timeouts(self._session)
            backend.append(int(self._session.scalar(text("SELECT pg_backend_pid()"))))
            started.set()
            return entered

    waiting_service = OwnedAutomaticReportHistoryService(
        lambda principal: WaitingUnit(factory, owner_user_id=principal),
        clock=lambda: _PUBLICATION_NOW,
    )
    # Context exit order releases the transaction even if the lock probe fails.
    with ThreadPoolExecutor(max_workers=2) as executor:
        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=owner
        ) as unit:
            assert unit._session is not None
            _set_bounded_concurrency_timeouts(unit._session)
            first_pid = unit._session.scalar(text("SELECT pg_backend_pid()"))
            provisional = first(unit.automatic_reports)
            future = executor.submit(second, waiting_service)
            _report_require(
                started.wait(timeout=10)
                and len(backend) == 1
                and first_pid != backend[0],
                "concurrent_session_mutation_failed",
            )
            if same_owner:
                _wait_for_backend_lock_wait(engine, backend[0])
                _report_require(not future.done(), "concurrent_session_mutation_failed")
                unit.commit()
                result = future.result(timeout=20)
            else:
                result = future.result(timeout=20)
                _report_require(
                    unit._terminal_outcome is None, "concurrent_session_mutation_failed"
                )
                unit.commit()
    return provisional, result


def _verify_publication_concurrency(
    engine: Engine,
    factory: AuthenticatedPostgresqlSessionFactory,
    owner: UUID,
    other: UUID,
) -> int:
    service = _publication_service(factory)
    count = 0
    prepared = prepare_automatic_report_publication(_publication_request(1))
    for variant in ("different", "exact", "conflict", "other_owner", "save_delete"):
        request = _publication_request(
            2 if variant == "different" else 1,
            note="Divergent." if variant == "conflict" else None,
        )

        def second(waiting: OwnedAutomaticReportHistoryService) -> object:
            if variant == "conflict":
                return _publication_expect(
                    PersistenceConflictError, lambda: waiting.publish(owner, request)
                )
            if variant == "save_delete":
                return waiting.delete(owner, request.run_metadata.report_id)
            return waiting.publish(
                other if variant == "other_owner" else owner, request
            )

        _, result = _publication_ordered_pair(
            engine,
            factory,
            owner,
            lambda repository: repository.stage_publication(prepared, _PUBLICATION_NOW),
            second,
            same_owner=variant != "other_owner",
        )
        if variant == "conflict":
            _report_require(result == 1, "concurrent_session_mutation_failed")
            count += 1
        elif variant == "exact":
            _report_require(
                getattr(result, "outcome") == "replayed",
                "concurrent_session_mutation_failed",
            )
        elif variant == "save_delete":
            _report_require(
                getattr(result, "outcome") == "deleted" and service.list(owner) == (),
                "concurrent_session_mutation_failed",
            )
        else:
            _report_require(
                getattr(result, "outcome") == "created",
                "concurrent_session_mutation_failed",
            )
            _report_require(
                len(service.list(owner)) == (2 if variant == "different" else 1),
                "concurrent_session_mutation_failed",
            )
        for principal in (owner, other):
            _report_clear(factory, principal)
    # Both serialized parent-delete / child-publication orders are observed.
    parent = _publication_request(1)
    child = _publication_request(2, parent=parent.run_metadata.report_id)
    child_prepared = prepare_automatic_report_publication(child)
    service.publish(owner, parent)
    _, rejected = _publication_ordered_pair(
        engine,
        factory,
        owner,
        lambda repository: repository.stage_user_delete(
            parent.run_metadata.report_id, _PUBLICATION_NOW
        ),
        lambda waiting: _publication_expect(
            PersistenceConflictError, lambda: waiting.publish(owner, child)
        ),
    )
    _report_require(rejected == 1, "concurrent_session_mutation_failed")
    count += 1
    _report_clear(factory, owner)
    service.publish(owner, parent)
    _publication_ordered_pair(
        engine,
        factory,
        owner,
        lambda repository: repository.stage_publication(
            child_prepared, _PUBLICATION_NOW
        ),
        lambda waiting: waiting.delete(owner, parent.run_metadata.report_id),
    )
    _report_require(
        service.read(owner, child.run_metadata.report_id).report.generation_number == 1,
        "concurrent_session_mutation_failed",
    )
    _report_clear(factory, owner)
    # Account mutation holds the same users row; lock-after-wait sees disabled.
    started = Event()
    backend: list[int] = []

    class AccountWaitUnit(PostgresqlAuthenticatedPersistenceUnitOfWork):
        def __enter__(self) -> Any:
            entered = super().__enter__()
            assert self._session is not None
            _set_bounded_concurrency_timeouts(self._session)
            backend.append(int(self._session.scalar(text("SELECT pg_backend_pid()"))))
            started.set()
            return entered

    waiting = OwnedAutomaticReportHistoryService(
        lambda principal: AccountWaitUnit(factory, owner_user_id=principal),
        clock=lambda: _PUBLICATION_NOW,
    )
    with ThreadPoolExecutor(max_workers=2) as executor:
        with engine.begin() as connection:
            connection.execute(
                POSTGRESQL_METADATA.tables["gmi.users"]
                .update()
                .where(UserRow.user_id == owner)
                .values(status="disabled")
            )
            future = executor.submit(
                _publication_expect,
                AutomaticReportOwnerUnavailableError,
                lambda: waiting.publish(owner, parent),
            )
            _report_require(
                started.wait(timeout=10) and len(backend) == 1,
                "concurrent_session_mutation_failed",
            )
            _wait_for_backend_lock_wait(engine, backend[0])
        count += future.result(timeout=20)
    with engine.begin() as connection:
        connection.execute(
            POSTGRESQL_METADATA.tables["gmi.users"]
            .update()
            .where(UserRow.user_id == owner)
            .values(status="active")
        )
    _report_require(service.list(owner) == (), "concurrent_session_mutation_failed")
    return count


def _verify_publication_read_snapshots(
    factory: AuthenticatedPostgresqlSessionFactory, owner: UUID
) -> None:
    service = _publication_service(factory)
    original_execute = Session.execute
    for operation in ("read", "list"):
        service.publish(owner, _publication_request(1))
        expected = service.read(owner, "report-000000000001")
        selected, release = Event(), Event()
        statements: list[str] = []

        class ReaderUnit(PostgresqlAuthenticatedPersistenceUnitOfWork):
            def __enter__(self) -> Any:
                entered = super().__enter__()
                assert self._session is not None
                self._session.info["publication_read_probe"] = True
                return entered

        def execute(session: Session, statement: Any, *args: Any, **kwargs: Any) -> Any:
            result = original_execute(session, statement, *args, **kwargs)
            sql = str(statement)
            if session.info.get("publication_read_probe") and "LEFT OUTER JOIN" in sql:
                statements.append("snapshot")
                selected.set()
                if not release.wait(timeout=10):
                    raise FoundationVerificationError(
                        "concurrent_session_mutation_failed"
                    )
            return result

        reader = OwnedAutomaticReportHistoryService(
            lambda principal: ReaderUnit(factory, owner_user_id=principal),
            clock=lambda: _PUBLICATION_NOW,
        )

        def read_snapshot() -> object:
            return (
                reader.read(owner, "report-000000000001")
                if operation == "read"
                else reader.list(owner)
            )

        with (
            patch.object(Session, "execute", execute),
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            future = executor.submit(read_snapshot)
            try:
                _report_require(
                    selected.wait(timeout=10), "concurrent_session_mutation_failed"
                )
                service.delete(owner, "report-000000000001")
            finally:
                release.set()
            actual = future.result(timeout=20)
        _report_require(
            statements == ["snapshot"]
            and actual == (expected if operation == "read" else (expected.report,)),
            "concurrent_session_mutation_failed",
        )
        _publication_expect(
            PersistenceNotFoundError, lambda: service.read(owner, "report-000000000001")
        )
        _report_clear(factory, owner)


def _verify_publication_lock_and_permissions(
    engine: Engine, runtime: _RoleSpecificRuntime, owner: UUID, other: UUID
) -> int:
    factory = runtime.factories.authenticated
    statement = text("SELECT gmi.lock_automatic_report_owner(:owner)")
    count = 0
    missing_owner = uuid4()
    with engine.connect() as connection:
        before = tuple(
            connection.execute(select(UserRow.__table__).order_by(UserRow.user_id))
        )
    for context, argument, expected in (
        (None, owner, False),
        ("", owner, False),
        ("malformed-owner", owner, False),
        (str(other), owner, False),
        (str(owner), None, False),
        (str(owner), owner, True),
        (str(missing_owner), missing_owner, False),
    ):
        with factory() as session, session.begin():
            if context is not None:
                session.execute(
                    text("SELECT set_config('app.current_user_id', :value, true)"),
                    {"value": context},
                )
            # A poisoned caller path/temp users object cannot divert qualified access.
            session.execute(
                text(
                    "CREATE TEMP TABLE users (user_id uuid, status text, "
                    "deleted_at timestamptz) ON COMMIT DROP"
                )
            )
            session.execute(text("SET LOCAL search_path = pg_temp, public"))
            state = tuple(
                session.execute(
                    text(
                        "SELECT current_user, current_setting('search_path'), "
                        "current_setting('app.current_user_id', true)"
                    )
                ).one()
            )
            _report_require(
                session.execute(statement, {"owner": argument}).scalar_one()
                is expected,
                "owner_context_failed",
            )
            _report_require(
                tuple(
                    session.execute(
                        text(
                            "SELECT current_user, current_setting('search_path'), "
                            "current_setting('app.current_user_id', true)"
                        )
                    ).one()
                )
                == state,
                "owner_context_failed",
            )
        if not expected:
            count += 1
    for status in ("disabled", "deletion_pending", "deleted"):
        with engine.begin() as connection:
            connection.execute(
                POSTGRESQL_METADATA.tables["gmi.users"]
                .update()
                .where(UserRow.user_id == owner)
                .values(
                    status=status,
                    deleted_at=_PUBLICATION_NOW if status == "deleted" else None,
                )
            )
        with factory() as session, session.begin():
            set_transaction_local_owner_context(session, owner)
            _report_require(
                session.execute(statement, {"owner": owner}).scalar_one() is False,
                "owner_context_failed",
            )
            count += 1
    with engine.begin() as connection:
        connection.execute(
            POSTGRESQL_METADATA.tables["gmi.users"]
            .update()
            .where(UserRow.user_id == owner)
            .values(status="active", deleted_at=None)
        )
        _report_require(
            tuple(
                connection.execute(select(UserRow.__table__).order_by(UserRow.user_id))
            )
            == before,
            "owner_context_failed",
        )
    for other_factory in (
        runtime.factories.pre_auth,
        runtime.factories.auth,
        runtime.factories.operator,
    ):
        with other_factory() as session:
            try:
                session.execute(statement, {"owner": owner})
            except SQLAlchemyError as error:
                _report_require(
                    getattr(getattr(error, "orig", None), "sqlstate", None) == "42501",
                    "preauth_execute_boundary_failed",
                )
                count += 1
            else:
                raise FoundationVerificationError("preauth_execute_boundary_failed")
            finally:
                session.rollback()
    service = _publication_service(factory)
    service.publish(owner, _publication_request(1))
    for table, columns in (
        (
            _REPORT_TABLE,
            (
                "owner_user_id",
                "report_id",
                "scope_sha256",
                "saved_at",
                "generated_at",
                "root_report_id",
                "generation_number",
            ),
        ),
        (_ARTIFACT_TABLE, ("content", "byte_count", "sha256", "media_type")),
        (POSTGRESQL_METADATA.tables["gmi.users"], ("updated_at",)),
    ):
        for column in columns:
            _report_reject(
                factory,
                owner,
                table.update()
                .where(
                    table.c.owner_user_id == owner
                    if "owner_user_id" in table.c
                    else table.c.user_id == owner
                )
                .values({column: table.c[column]}),
                sqlstates=("42501",),
            )
            count += 1
    _report_reject(
        factory,
        owner,
        _REPORT_TABLE.update()
        .where(_REPORT_TABLE.c.owner_user_id == owner)
        .values(refinement_note="Forbidden active rewrite."),
        sqlstates=("42501",),
    )
    count += 1
    for principal in (owner, other):
        if principal == owner:
            service.delete(owner, "report-000000000001")
        with factory() as session, session.begin():
            set_transaction_local_owner_context(session, principal)
            for lifecycle in ("active", "user_deleted", "retention_evicted"):
                rows = session.execute(
                    _REPORT_TABLE.update()
                    .where(
                        _REPORT_TABLE.c.owner_user_id == owner,
                        _REPORT_TABLE.c.report_id == "report-000000000001",
                    )
                    .values(lifecycle_state=lifecycle)
                    .returning(_REPORT_TABLE.c.report_id)
                ).all()
                _report_require(rows == [], "cross_user_isolation_failed")
                count += 1
    _report_clear(factory, owner)
    return count


def _verify_publication_uow(
    factory: AuthenticatedPostgresqlSessionFactory, owner: UUID
) -> int:
    count = 0
    for terminal in ("commit", "rollback", "implicit_rollback"):
        unit = PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=owner
        )
        count += _publication_expect(
            PersistenceUnitOfWorkStateError, lambda: unit.automatic_reports
        )
        with unit:
            repository = unit.automatic_reports
            _report_require(repository._session is unit._session, "unit_of_work_failed")
            _report_require(
                not any(
                    hasattr(repository, name)
                    for name in ("session", "engine", "commit", "rollback", "close")
                ),
                "unit_of_work_failed",
            )
            if terminal == "commit":
                unit.commit()
            elif terminal == "rollback":
                unit.rollback()
            if terminal != "implicit_rollback":
                count += _publication_expect(
                    PersistenceUnitOfWorkStateError, lambda: unit.automatic_reports
                )
                count += _publication_expect(
                    PersistenceUnitOfWorkStateError, repository.list_active
                )
        count += _publication_expect(
            PersistenceUnitOfWorkStateError, lambda: unit.automatic_reports
        )
        count += _publication_expect(
            PersistenceUnitOfWorkStateError, repository.list_active
        )
        _report_require(
            unit._automatic_reports is None and unit._session is None,
            "unit_of_work_failed",
        )
        with factory() as session:
            _report_require(
                _session_context_value(session) is None,
                "security_pool_context_isolation_failed",
            )
            session.rollback()

    class ControlledAbort(Exception):
        pass

    exceptional = PostgresqlAuthenticatedPersistenceUnitOfWork(
        factory, owner_user_id=owner
    )
    try:
        with exceptional:
            saved = exceptional.automatic_reports
            raise ControlledAbort()
    except ControlledAbort:
        pass
    count += _publication_expect(PersistenceUnitOfWorkStateError, saved.list_active)
    count += _publication_expect(
        PersistenceUnitOfWorkStateError, lambda: exceptional.automatic_reports
    )
    with factory() as session:
        _report_require(
            _session_context_value(session) is None,
            "security_pool_context_isolation_failed",
        )
        session.rollback()
    return count


def _verify_publication_preserving_downgrade(
    engine: Engine,
    migration_engine: Engine,
    factory: AuthenticatedPostgresqlSessionFactory,
    owner: UUID,
) -> None:
    service = _publication_service(factory)
    root = _publication_request(1)
    child = _publication_request(2, parent=root.run_metadata.report_id)
    for request in (root, child, _publication_request(3)):
        service.publish(owner, request)
    service.delete(owner, root.run_metadata.report_id)
    detail = service.read(owner, child.run_metadata.report_id)
    before = _report_database_snapshot(engine)
    with migration_engine.connect() as connection:
        _run_alembic(connection, "downgrade", "g17ai0012")
    after = _report_database_snapshot(engine)
    _report_require(
        before[1:5] == after[1:5] and before[6] == after[6], "migration_failed"
    )
    with engine.connect() as connection:
        _assert_report_security(connection, publication=False)
        _report_require(
            _current_revision(connection) == ("g17ai0012",)
            and _schema_function_count(connection) == 13
            and _schema_policy_count(connection) == 31
            and connection.exec_driver_sql(
                "SELECT to_regprocedure('gmi.lock_automatic_report_owner(uuid)')"
            ).scalar_one()
            is None,
            "migration_failed",
        )
    _report_expect_downgrade_denied(
        engine,
        migration_engine,
        context="",
        sqlstate="P0001",
        message="g17ai nonempty downgrade rejected",
    )
    with migration_engine.connect() as connection:
        _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
    _report_require(_report_database_snapshot(engine) == before, "migration_failed")
    with engine.connect() as connection:
        _assert_report_security(connection)
        _assert_head_state(connection)
    _report_require(
        service.read(owner, child.run_metadata.report_id) == detail,
        "row_round_trip_failed",
    )
    _report_clear(factory, owner)


def _verify_owned_report_publication(
    engine: Engine,
    migration_engine: Engine,
    runtime: _RoleSpecificRuntime,
) -> int:
    """Independent repository/service acceptance; original SQL matrix stays separate."""
    owner, other = uuid4(), uuid4()
    factory = runtime.factories.authenticated
    with engine.begin() as connection:
        connection.execute(
            insert(POSTGRESQL_METADATA.tables["gmi.users"]),
            [
                dict(
                    user_id=principal,
                    role="user",
                    status="active",
                    created_at=_PUBLICATION_NOW,
                    updated_at=_PUBLICATION_NOW,
                    deleted_at=None,
                )
                for principal in (owner, other)
            ],
        )
    try:
        count = _verify_publication_lock_and_permissions(engine, runtime, owner, other)
        count += _verify_publication_families(factory, owner, other)
        count += _verify_publication_retention(engine, factory, owner)
        count += _verify_publication_lineage(engine, factory, owner)
        count += _verify_publication_atomic_failures(engine, factory, owner)
        count += _verify_publication_commit_outcomes(engine, factory, owner)
        count += _verify_publication_concurrency(engine, factory, owner, other)
        _verify_publication_read_snapshots(factory, owner)
        count += _verify_publication_uow(factory, owner)
        _verify_publication_preserving_downgrade(
            engine, migration_engine, factory, owner
        )
        return count
    finally:
        for principal in (owner, other):
            _report_clear(factory, principal)
        with engine.begin() as connection:
            connection.execute(
                delete(UserRow).where(UserRow.user_id.in_((owner, other)))
            )
        runtime.authenticated_engine.dispose()


def _verify_bff_session_http(engine: Engine, runtime: _RoleSpecificRuntime) -> int:
    """Exercise real session services and role UoWs through in-process HTTPS ASGI."""
    from collections.abc import AsyncIterator
    from contextlib import asynccontextmanager
    from threading import get_ident
    from types import TracebackType

    from fastapi.testclient import TestClient
    from httpx2 import Response

    from game_market_intel.api.bff_session_app import create_session_bff_app
    from game_market_intel.api.bff_session_runtime import (
        BffSessionHttpConfig,
        BffSessionRuntime,
        build_bff_session_runtime,
    )
    from game_market_intel.authentication.csrf import CsrfHmacKeyring
    from game_market_intel.authentication.session_security import (
        ApplicationSessionTokenCodec,
        SessionHmacKeyring,
    )
    from game_market_intel.storage.auth import (
        AuthPersistenceGateway,
        AuthPersistenceUnitOfWork,
    )
    from game_market_intel.storage.unit_of_work import (
        AuthenticatedPersistenceUnitOfWork,
    )

    origin = "https://session.example.invalid"
    cookie_name = "__Host-gmi_session"
    # Cross the real touch coalescing window without exceeding DB future skew.
    now = (datetime.now(UTC) - timedelta(minutes=6)).replace(microsecond=0)
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="http", active_key_bytes=b"s" * 32)
    )
    csrf_keys = CsrfHmacKeyring(active_key_id="http", active_key_bytes=b"c" * 32)
    tokens: list[str] = []
    owners: list[UUID] = []
    events: list[tuple[int, str, int]] = []
    units: list[ObservedUnit] = []
    fault: tuple[str, str] | None = None
    negative_count = 0

    def require(condition: bool) -> None:
        if not condition:
            raise FoundationVerificationError("bff_session_http_failed")

    class ObservedGateway:
        def __init__(self, unit: ObservedUnit) -> None:
            self.unit = unit

        def __getattr__(self, name: str) -> Any:
            operation = getattr(self.unit.wrapped.gateway, name)

            def invoke(*args: Any, **kwargs: Any) -> Any:
                self.unit.action = name
                self.unit.mark("operation")
                return operation(*args, **kwargs)

            return invoke

    class ObservedUnit:
        def __init__(self, wrapped: Any, family: str) -> None:
            self.wrapped = wrapped
            self.family = family
            self.action = family
            self.identifier = len(units)
            units.append(self)

        def mark(self, event: str) -> None:
            events.append((self.identifier, event, get_ident()))

        def __enter__(self) -> ObservedUnit:
            self.mark("enter")
            self.wrapped.__enter__()
            return self

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            value: BaseException | None,
            traceback: TracebackType | None,
        ) -> Literal[False]:
            try:
                self.wrapped.__exit__(exc_type, value, traceback)
            finally:
                self.mark("close")
            if fault == (self.action, "close"):
                raise RuntimeError("Synthetic HTTP close failure.")
            return False

        @property
        def gateway(self) -> AuthPersistenceGateway:
            return cast(AuthPersistenceGateway, ObservedGateway(self))

        def __getattr__(self, name: str) -> Any:
            return getattr(self.wrapped, name)

        def commit(self) -> None:
            self.mark("commit")
            if fault == (self.action, "commit_before"):
                raise RuntimeError("Synthetic HTTP commit failure.")
            self.wrapped.commit()
            if fault == (self.action, "commit_after"):
                raise RuntimeError("Synthetic HTTP post-commit failure.")

        def rollback(self) -> None:
            self.mark("rollback")
            self.wrapped.rollback()

    def pre_auth() -> PreAuthPersistenceUnitOfWork:
        return cast(
            PreAuthPersistenceUnitOfWork,
            ObservedUnit(
                PostgresqlPreAuthPersistenceUnitOfWork(runtime.factories.pre_auth),
                "pre_auth",
            ),
        )

    def auth() -> AuthPersistenceUnitOfWork:
        return cast(
            AuthPersistenceUnitOfWork,
            ObservedUnit(
                PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth), "auth"
            ),
        )

    def authenticated(owner: UUID) -> AuthenticatedPersistenceUnitOfWork:
        return cast(
            AuthenticatedPersistenceUnitOfWork,
            ObservedUnit(
                PostgresqlAuthenticatedPersistenceUnitOfWork(
                    runtime.factories.authenticated, owner_user_id=owner
                ),
                "authenticated",
            ),
        )

    @asynccontextmanager
    async def resource() -> AsyncIterator[BffSessionRuntime]:
        yield build_bff_session_runtime(
            token_codec=codec,
            csrf_keyring=csrf_keys,
            pre_auth_uow_factory=pre_auth,
            auth_uow_factory=auth,
            authenticated_uow_factory=authenticated,
            clock=lambda: now,
            uuid_factory=uuid4,
            expected_origin=origin,
        )

    app = create_session_bff_app(
        BffSessionHttpConfig("auth0", origin), runtime_factory=resource
    )

    def seed(owner: UUID, number: int) -> tuple[UUID, str]:
        session_id, _unused = _seed_sign_in_session(
            engine,
            user_id=owner,
            now=now - timedelta(minutes=10),
            token_seed=number,
        )
        issued = codec.issue()
        with engine.begin() as connection:
            connection.execute(
                cast(Table, ApplicationSessionRow.__table__)
                .update()
                .where(ApplicationSessionRow.session_id == session_id)
                .values(session_token_hash=issued.session_digest)
            )
        tokens.append(issued.wire_token)
        return session_id, issued.wire_token

    def new_owner(number: int) -> UUID:
        owner, _identity = _seed_sign_in_identity(
            engine, seed=number, now=now - timedelta(days=1)
        )
        owners.append(owner)
        return owner

    def safe(response: Response) -> None:
        require(len(response.content) <= 16384)
        require(set(response.json()) == {"data", "warnings", "errors"})
        require(response.json()["warnings"] == [])
        for name, value in (
            ("cache-control", "no-store"),
            ("pragma", "no-cache"),
            ("x-content-type-options", "nosniff"),
            ("referrer-policy", "no-referrer"),
            ("vary", "Cookie, Origin"),
        ):
            require(response.headers.get(name) == value)
        require("access-control-allow-origin" not in response.headers)
        ordinary_headers = str(
            [(k, v) for k, v in response.headers.multi_items() if k != "set-cookie"]
        )
        for secret in (*tokens, *(str(owner) for owner in owners)):
            require(secret not in response.text and secret not in ordinary_headers)
        require("postgresql" not in response.text and "SELECT " not in response.text)
        cookie_headers = response.headers.get_list("set-cookie")
        require(len(cookie_headers) <= 1)
        if cookie_headers:
            cookie = cookie_headers[0]
            require(cookie.startswith(cookie_name + "=") and "Domain=" not in cookie)
            for attribute in (
                "Path=/",
                "Secure",
                "HttpOnly",
                "SameSite=Lax",
                "Max-Age=",
                "Expires=",
            ):
                require(attribute in cookie)
        if response.status_code != 200:
            require(response.json()["data"] is None and "c1." not in response.text)

    with TestClient(app, base_url=origin) as client:

        def request(
            method: str,
            path: str,
            token: str | None = None,
            csrf: str | None = None,
        ) -> Response:
            client.cookies.clear()
            headers = {"Origin": origin, "Sec-Fetch-Site": "same-origin"}
            if token is not None:
                headers["Cookie"] = cookie_name + "=" + token
            if method != "GET":
                headers["Content-Type"] = "application/json"
                if csrf is not None:
                    headers["X-GMI-CSRF"] = csrf
            response = client.request(
                method,
                path,
                headers=headers,
                content=None if method == "GET" else b"{}",
            )
            safe(response)
            return response

        def bootstrap(token: str) -> str:
            before = len(units)
            response = request("GET", "/api/v1/session", token)
            require(response.status_code == 200)
            require(response.json()["data"]["authenticated"] is True)
            require("set-cookie" not in response.headers)
            require(sum(u.family == "pre_auth" for u in units[before:]) == 1)
            return str(response.json()["data"]["csrf_token"])

        try:
            before = len(units)
            anonymous = request("GET", "/api/v1/session")
            require(anonymous.json()["data"]["authenticated"] is False)
            require(len(units) == before and "set-cookie" not in anonymous.headers)
            owner, foreign = new_owner(18001), new_owner(18002)
            current_id, old_token = seed(owner, 18001)
            other_id, other_token = seed(owner, 18002)
            foreign_id, foreign_token = seed(foreign, 18003)
            csrf = bootstrap(old_token)
            first = request("GET", "/api/v1/session", old_token).json()["data"]
            require(first["authenticated"] is True and first["csrf_token"] == csrf)
            now += timedelta(minutes=6)
            touched = request("GET", "/api/v1/session", old_token).json()["data"]
            require(touched["authenticated"] is True and touched["csrf_token"] == csrf)
            for field in ("session_id", "created_at", "absolute_expires_at"):
                require(first["session"][field] == touched["session"][field])
            for field in ("last_seen_at", "idle_expires_at"):
                require(touched["session"][field] > first["session"][field])
            require(bootstrap(old_token) == csrf)
            before = len(units)
            inventory = request("GET", "/api/v1/sessions", old_token)
            require(inventory.status_code == 200)
            summaries = inventory.json()["data"]["sessions"]
            require(
                [s["session_id"] for s in summaries] == [str(current_id), str(other_id)]
            )
            require([s["is_current"] for s in summaries] == [True, False])
            require(
                all(
                    s["browser_family"] is None and s["operating_system_family"] is None
                    for s in summaries
                )
            )
            require(sum(u.family == "pre_auth" for u in units[before:]) == 1)
            foreign_csrf = bootstrap(foreign_token)
            denied = request("POST", "/api/v1/session/rotate", old_token, foreign_csrf)
            require(denied.status_code == 403 and "set-cookie" not in denied.headers)
            rotated = request("POST", "/api/v1/session/rotate", old_token, csrf)
            require(rotated.status_code == 200)
            replacement = (
                rotated.headers["set-cookie"].split(";", 1)[0].split("=", 1)[1]
            )
            tokens.append(replacement)
            safe(rotated)
            require(replacement != old_token)
            new_csrf = str(rotated.json()["data"]["csrf_token"])
            require(new_csrf != csrf)
            invalid = request("GET", "/api/v1/session", old_token)
            require(invalid.json()["data"]["authenticated"] is False)
            require("Max-Age=0" in invalid.headers["set-cookie"])
            require(bootstrap(replacement) == new_csrf)
            after_rotation = request("GET", "/api/v1/session", replacement).json()[
                "data"
            ]
            require(
                after_rotation["session"]["session_id"]
                == first["session"]["session_id"]
            )
            require(
                after_rotation["session"]["absolute_expires_at"]
                == first["session"]["absolute_expires_at"]
            )
            require(after_rotation["csrf_token"] == new_csrf)
            stale = request("POST", "/api/v1/session/rotate", replacement, csrf)
            require(stale.status_code == 403)
            rejected = request(
                "DELETE", f"/api/v1/sessions/{foreign_id}", replacement, new_csrf
            )
            missing = request(
                "DELETE", f"/api/v1/sessions/{uuid4()}", replacement, new_csrf
            )
            require(rejected.status_code == missing.status_code == 503)
            require(rejected.content == missing.content)
            require("set-cookie" not in rejected.headers)
            removed = request(
                "DELETE", f"/api/v1/sessions/{other_id}", replacement, new_csrf
            )
            require(removed.status_code == 200 and "set-cookie" not in removed.headers)
            require(
                request("GET", "/api/v1/session", other_token).json()["data"][
                    "authenticated"
                ]
                is False
            )
            logout = request("POST", "/api/v1/auth/logout", replacement, new_csrf)
            require(
                logout.status_code == 200
                and "Max-Age=0" in logout.headers["set-cookie"]
            )
            require(
                request("GET", "/api/v1/session", replacement).json()["data"][
                    "authenticated"
                ]
                is False
            )
            _, all_token = seed(owner, 18004)
            _, sibling_token = seed(owner, 18005)
            all_csrf = bootstrap(all_token)
            revoked = request(
                "POST", "/api/v1/sessions/revoke-all", all_token, all_csrf
            )
            require(
                revoked.status_code == 200
                and "Max-Age=0" in revoked.headers["set-cookie"]
            )
            for token in (all_token, sibling_token):
                require(
                    request("GET", "/api/v1/session", token).json()["data"][
                        "authenticated"
                    ]
                    is False
                )
            require(bootstrap(foreign_token) == foreign_csrf)
            _cleanup_activation_state(engine)

            # Real DML plus before/after commit and post-close failures; no retries.
            for operation, method, path in (
                ("touch_current_application_session", "GET", "/api/v1/session"),
                ("rotate_application_session", "POST", "/api/v1/session/rotate"),
                ("revoke_current_application_session", "POST", "/api/v1/auth/logout"),
                ("revoke_one_other_own_application_session", "DELETE", "other"),
                (
                    "revoke_all_application_sessions",
                    "POST",
                    "/api/v1/sessions/revoke-all",
                ),
            ):
                for point in ("commit_before", "commit_after", "close"):
                    owner = new_owner(18100)
                    current_id, token = seed(owner, 18100)
                    target_id, _target_token = seed(owner, 18101)
                    csrf = bootstrap(token)
                    with engine.begin() as connection:
                        connection.execute(
                            cast(Table, ApplicationSessionRow.__table__)
                            .update()
                            .where(ApplicationSessionRow.session_id == current_id)
                            .values(last_seen_at=now - timedelta(minutes=10))
                        )
                    before = len(units)
                    fault = (operation, point)
                    response = request(
                        method,
                        f"/api/v1/sessions/{target_id}" if path == "other" else path,
                        token,
                        csrf,
                    )
                    fault = None
                    clear = operation in (
                        "rotate_application_session",
                        "revoke_current_application_session",
                        "revoke_all_application_sessions",
                    )
                    require(response.status_code == (401 if clear else 503))
                    require(("set-cookie" in response.headers) is clear)
                    if clear:
                        require("Max-Age=0" in response.headers["set-cookie"])
                    matching = [u for u in units[before:] if u.action == operation]
                    require(len(matching) == 1)
                    selected_events = [
                        event
                        for identifier, event, _thread in events
                        if identifier == matching[0].identifier
                    ]
                    require(selected_events.count("operation") == 1)
                    require(selected_events.count("commit") == 1)
                    require(selected_events[-1] == "close")
                    with engine.connect() as connection:
                        selected_id = target_id if path == "other" else current_id
                        row = (
                            connection.execute(
                                select(ApplicationSessionRow).where(
                                    ApplicationSessionRow.session_id == selected_id
                                )
                            )
                            .mappings()
                            .one()
                        )
                    committed = point != "commit_before"
                    if operation == "touch_current_application_session":
                        require((row["last_seen_at"] == now) is committed)
                    elif operation == "rotate_application_session":
                        require((row["rotation_counter"] == 1) is committed)
                    else:
                        require((row["revoked_at"] is not None) is committed)
                    negative_count += 1
                    _cleanup_activation_state(engine)

            for unit in units:
                selected = [
                    (e, t)
                    for identifier, e, t in events
                    if identifier == unit.identifier
                ]
                require(selected[0][0] == "enter" and selected[-1][0] == "close")
                require(len({t for _e, t in selected}) == 1)
                require(selected[0][1] != get_ident())
            for pool in (
                runtime.authenticated_engine,
                runtime.pre_auth_engine,
                runtime.auth_engine,
            ):
                with pool.connect() as connection:
                    require(
                        connection.scalar(
                            text(
                                "SELECT NULLIF(current_setting("
                                "'app.current_user_id', true), '')"
                            )
                        )
                        is None
                    )
            require(negative_count == 15)
            return negative_count
        except FoundationVerificationError:
            raise
        except Exception:
            raise FoundationVerificationError("bff_session_http_failed") from None
        finally:
            fault = None
            _cleanup_activation_state(engine)


def _verify_bff_authentication_http(
    engine: Engine, runtime: _RoleSpecificRuntime
) -> int:
    """Real Runtime 1-4 and SessionSvc, with only synthetic provider transport."""
    import asyncio
    import base64
    from collections.abc import AsyncIterator
    from contextlib import asynccontextmanager
    from threading import get_ident
    from types import TracebackType
    from urllib.parse import parse_qsl, urlencode, urlsplit

    import httpx
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    from sqlalchemy import event as sqlalchemy_event

    from game_market_intel.api.bff_auth_app import create_authentication_bff_app
    from game_market_intel.api.bff_auth_runtime import (
        BffAuthenticationHttpConfig,
        BffAuthenticationRuntime,
        build_bff_authentication_runtime,
    )
    from game_market_intel.authentication.auth0_profile import (
        Auth0ProviderProfileConfiguration,
    )
    from game_market_intel.authentication.auth_mutation_security import (
        AuthMutationHmacKeyring,
    )
    from game_market_intel.authentication.csrf import CsrfHmacKeyring
    from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
    from game_market_intel.authentication.oidc_initiation import (
        OidcInitiationProviderConfiguration,
    )
    from game_market_intel.authentication.oidc_provider import OidcTokenClientCredential
    from game_market_intel.authentication.oidc_transaction import (
        OidcPkceSealingKeyring,
        OidcTransactionHmacKeyring,
    )
    from game_market_intel.authentication.session_security import (
        ApplicationSessionTokenCodec,
        SessionHmacKeyring,
    )
    from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
    from game_market_intel.storage.unit_of_work import (
        AuthenticatedPersistenceUnitOfWork,
    )

    origin = "https://auth-app.example.invalid"
    issuer = "https://auth-provider.example.invalid"
    client_id = "synthetic-http-client"
    client_secret = secrets.token_urlsafe(32)
    claim_name = "https://claims.example.invalid/claims/auth0-session-attestation"
    cookie_name, transaction_name = "__Host-gmi_session", "__Host-gmi_oidc_tx"
    mutation_headers = {"Origin": origin, "Sec-Fetch-Site": "same-origin"}
    navigation = {
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Site": "cross-site",
    }
    now = datetime.now(UTC).replace(microsecond=0)
    clock_tick = 0.0
    events: list[tuple[int, str, int]] = []
    units: list[AuthenticationHttpUnit] = []
    thread_units: dict[int, int] = {}
    active = 0
    fault: tuple[str, str] | None = None
    case_count = 0
    token_posts = 0
    adapter_closed = False
    protocol_loop: asyncio.AbstractEventLoop | None = None
    codes: dict[str, tuple[str, str, str, str, bool]] = {}
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def require(condition: bool) -> None:
        if not condition:
            raise FoundationVerificationError("bff_authentication_http_failed")

    def b64(value: bytes) -> str:
        return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")

    class ObservedOperations:
        def __init__(self, unit: AuthenticationHttpUnit, target: Any) -> None:
            self.unit, self.target = unit, target

        def __getattr__(self, name: str) -> Any:
            operation = getattr(self.target, name)

            def invoke(*args: Any, **kwargs: Any) -> Any:
                self.unit.action = name
                self.unit.mark("operation")
                return operation(*args, **kwargs)

            return invoke

    class AuthenticationHttpUnit:
        def __init__(self, wrapped: Any, family: str) -> None:
            self.wrapped, self.action = wrapped, family
            self.identifier = len(units)
            units.append(self)

        def mark(self, event: str) -> None:
            events.append((self.identifier, event, get_ident()))

        def __enter__(self) -> AuthenticationHttpUnit:
            nonlocal active
            self.mark("enter")
            self.wrapped.__enter__()
            thread_units[get_ident()] = self.identifier
            active += 1
            return self

        def __exit__(
            self,
            kind: type[BaseException] | None,
            value: BaseException | None,
            traceback: TracebackType | None,
        ) -> Literal[False]:
            nonlocal active
            try:
                self.wrapped.__exit__(kind, value, traceback)
            finally:
                active -= 1
                self.mark("close")
                thread_units.pop(get_ident())
            if fault == (self.action, "close"):
                raise RuntimeError("Synthetic authentication close failure.")
            return False

        def __getattr__(self, name: str) -> Any:
            target = getattr(self.wrapped, name)
            return (
                ObservedOperations(self, target)
                if name in ("gateway", "resolver", "application_sessions")
                else target
            )

        def commit(self) -> None:
            self.mark("commit")
            if fault == (self.action, "commit_before"):
                raise RuntimeError("Synthetic authentication commit failure.")
            self.wrapped.commit()
            if fault == (self.action, "commit_after"):
                raise RuntimeError("Synthetic authentication post-commit failure.")

        def rollback(self) -> None:
            self.mark("rollback")
            self.wrapped.rollback()

    def pre_auth() -> PreAuthPersistenceUnitOfWork:
        return cast(
            PreAuthPersistenceUnitOfWork,
            AuthenticationHttpUnit(
                PostgresqlPreAuthPersistenceUnitOfWork(runtime.factories.pre_auth),
                "pre_auth",
            ),
        )

    def auth() -> AuthPersistenceUnitOfWork:
        return cast(
            AuthPersistenceUnitOfWork,
            AuthenticationHttpUnit(
                PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth), "auth"
            ),
        )

    def authenticated(owner: UUID) -> AuthenticatedPersistenceUnitOfWork:
        return cast(
            AuthenticatedPersistenceUnitOfWork,
            AuthenticationHttpUnit(
                PostgresqlAuthenticatedPersistenceUnitOfWork(
                    runtime.factories.authenticated, owner_user_id=owner
                ),
                "authenticated",
            ),
        )

    class SyntheticProvider(httpx.MockTransport):
        def __init__(self) -> None:
            super().__init__(self.handle)

        async def handle(self, request: httpx.Request) -> httpx.Response:
            nonlocal token_posts, protocol_loop
            loop = asyncio.get_running_loop()
            if protocol_loop is None:
                protocol_loop = loop
            require(protocol_loop is loop and active == 0)
            payload: dict[str, Any]
            if request.url.path == "/.well-known/openid-configuration":
                payload = {
                    "issuer": issuer,
                    "authorization_endpoint": issuer + "/authorize",
                    "token_endpoint": issuer + "/oauth/token",
                    "jwks_uri": issuer + "/jwks",
                    "response_types_supported": ["code"],
                    "subject_types_supported": ["public"],
                    "id_token_signing_alg_values_supported": ["RS256"],
                    "token_endpoint_auth_methods_supported": ["client_secret_basic"],
                    "code_challenge_methods_supported": ["S256"],
                }
            elif request.url.path == "/jwks":
                numbers = key.public_key().public_numbers()
                payload = {
                    "keys": [
                        {
                            "kty": "RSA",
                            "kid": "synthetic-key",
                            "alg": "RS256",
                            "use": "sig",
                            "n": b64(
                                numbers.n.to_bytes(
                                    (numbers.n.bit_length() + 7) // 8, "big"
                                )
                            ),
                            "e": b64(numbers.e.to_bytes(3, "big")),
                        }
                    ]
                }
            elif request.url.path == "/oauth/token":
                token_posts += 1
                require(request.method == "POST")
                require(
                    request.headers.get("authorization")
                    == "Basic "
                    + base64.b64encode(
                        (client_id + ":" + client_secret).encode()
                    ).decode()
                )
                pairs = parse_qsl(request.content.decode("ascii"), strict_parsing=True)
                form = dict(pairs)
                require(
                    len(pairs) == 4
                    and set(form)
                    == {"grant_type", "code", "redirect_uri", "code_verifier"}
                )
                require(
                    form["grant_type"] == "authorization_code"
                    and form["redirect_uri"] == origin + "/api/v1/auth/callback"
                )
                nonce, challenge, subject, email, wrong_claim = codes[form["code"]]
                require(
                    b64(hashlib.sha256(form["code_verifier"].encode()).digest())
                    == challenge
                )
                claims = {
                    "iss": issuer,
                    "sub": subject,
                    "aud": client_id,
                    "iat": int(now.timestamp()),
                    "exp": int(now.timestamp()) + 300,
                    "nonce": "invalid-nonce" if wrong_claim else nonce,
                    "email": email,
                    "email_verified": True,
                    claim_name: {
                        "v": 1,
                        "connection_id": "synthetic-connection",
                        "connection_strategy": "auth0",
                        "password_method_present": True,
                    },
                }
                token = jwt.encode(
                    claims, key, algorithm="RS256", headers={"kid": "synthetic-key"}
                )
                payload = {
                    "access_token": "synthetic-access",
                    "token_type": "Bearer",
                    "id_token": token,
                }
            else:
                raise FoundationVerificationError("bff_authentication_http_failed")
            return httpx.Response(
                200,
                headers={
                    "content-type": "application/json",
                    "cache-control": "max-age=300",
                },
                stream=httpx.ByteStream(json.dumps(payload).encode()),
            )

        async def aclose(self) -> None:
            nonlocal adapter_closed
            require(active == 0 and not adapter_closed)
            adapter_closed = True
            await super().aclose()

    configuration = BffAuthenticationHttpConfig(
        "auth0",
        origin,
        OidcInitiationProviderConfiguration(
            issuer, client_id, origin + "/api/v1/auth/callback", ("openid", "email")
        ),
        Auth0ProviderProfileConfiguration(
            client_id, "synthetic-connection", "Synthetic-Database", claim_name
        ),
    )

    @asynccontextmanager
    async def resources() -> AsyncIterator[BffAuthenticationRuntime]:
        try:
            yield await build_bff_authentication_runtime(
                configuration,
                token_codec=ApplicationSessionTokenCodec(
                    SessionHmacKeyring(
                        active_key_id="g18b", active_key_bytes=secrets.token_bytes(32)
                    )
                ),
                csrf_keyring=CsrfHmacKeyring(
                    active_key_id="g18b", active_key_bytes=secrets.token_bytes(32)
                ),
                transaction_hmac_keyring=OidcTransactionHmacKeyring(
                    active_bundle_key_id="g18b0001",
                    active_handle_key_bytes=secrets.token_bytes(32),
                    active_state_key_bytes=secrets.token_bytes(32),
                    active_nonce_key_bytes=secrets.token_bytes(32),
                ),
                pkce_sealing_keyring=OidcPkceSealingKeyring(
                    active_key_id="g18b", active_key_bytes=secrets.token_bytes(32)
                ),
                auth_mutation_hmac_keyring=AuthMutationHmacKeyring(
                    current_key_id="g18b",
                    current_key_bytes=secrets.token_bytes(32),
                    current_effective_from=now - timedelta(days=1),
                ),
                pre_auth_uow_factory=pre_auth,
                auth_uow_factory=auth,
                authenticated_uow_factory=authenticated,
                clock=lambda: now,
                monotonic_clock=lambda: clock_tick,
                uuid_factory=uuid4,
                entropy_source=secrets.token_bytes,
                endpoint_origin_policy=OidcEndpointOriginPolicy(frozenset({issuer})),
                token_client_credential=OidcTokenClientCredential(
                    client_id, client_secret
                ),
                transport=SyntheticProvider(),
            )
        finally:
            require(active == 0 and adapter_closed)

    def counts() -> tuple[int, int, int]:
        with engine.connect() as connection:
            attempts, users, sessions = (
                int(connection.scalar(select(func.count()).select_from(row)) or 0)
                for row in (OidcAuthorizationAttemptRow, UserRow, ApplicationSessionRow)
            )
        return attempts, users, sessions

    async def run() -> None:
        nonlocal clock_tick, fault, case_count
        app = create_authentication_bff_app(configuration, runtime_factory=resources)
        async with app.router.lifespan_context(app):
            require(not units and protocol_loop is None)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url=origin,
                follow_redirects=False,
            ) as client:

                async def start(route: str = "sign-up") -> httpx.Response:
                    nonlocal clock_tick
                    clock_tick += 61.0
                    response = await client.post(
                        "/api/v1/auth/" + route, headers=mutation_headers, json={}
                    )
                    return response

                def authorize(
                    response: httpx.Response,
                    subject: str,
                    *,
                    wrong: bool = False,
                    email: str | None = None,
                ) -> tuple[str, str]:
                    require(response.status_code == 200)
                    values = dict(
                        parse_qsl(
                            urlsplit(response.json()["data"]["authorization_url"]).query
                        )
                    )
                    code = secrets.token_urlsafe(24)
                    codes[code] = (
                        values["nonce"],
                        values["code_challenge"],
                        subject,
                        email or subject + "@example.invalid",
                        wrong,
                    )
                    return urlencode(
                        {"state": values["state"], "code": code, "iss": issuer}
                    ), str(client.cookies[transaction_name])

                async def callback(query: str, tx: str) -> httpx.Response:
                    response = await client.get(
                        "/api/v1/auth/callback?" + query,
                        headers={**navigation, "Cookie": transaction_name + "=" + tx},
                    )
                    require(
                        response.status_code == 303
                        and response.headers.get("location") == "/"
                        and response.content == b""
                    )
                    for name, value in (
                        ("cache-control", "no-store"),
                        ("pragma", "no-cache"),
                        ("x-content-type-options", "nosniff"),
                        ("referrer-policy", "no-referrer"),
                    ):
                        require(response.headers.get(name) == value)
                    require("access-control-allow-origin" not in response.headers)
                    return response

                async def bootstrap() -> dict[str, Any]:
                    response = await client.get(
                        "/api/v1/session", headers=mutation_headers
                    )
                    require(response.status_code == 200)
                    return cast(dict[str, Any], response.json()["data"])

                require(counts() == (0, 0, 0))
                query, tx = authorize(await start(), "http-owner-a")
                first = await callback(query, tx)
                require(
                    len(first.headers.get_list("set-cookie")) == 2
                    and counts() == (1, 1, 1)
                )
                require(
                    (await bootstrap())["authenticated"] is True and token_posts == 1
                )
                owner_a_cookie = str(client.cookies[cookie_name])
                case_count += 1
                duplicate = await callback(query, tx)
                require(
                    len(duplicate.headers.get_list("set-cookie")) == 1
                    and token_posts == 1
                    and counts() == (1, 1, 1)
                )
                case_count += 1
                query, tx = authorize(await start("sign-in"), "http-owner-a")
                signed_in = await callback(query, tx)
                require(
                    len(signed_in.headers.get_list("set-cookie")) == 2
                    and counts() == (2, 1, 2)
                )
                current = await bootstrap()
                inventory = await client.get(
                    "/api/v1/sessions", headers=mutation_headers
                )
                require(len(inventory.json()["data"]["sessions"]) == 2)
                owner_a_ids = {
                    item["session_id"] for item in inventory.json()["data"]["sessions"]
                }
                old = str(client.cookies[cookie_name])
                rotation = await client.post(
                    "/api/v1/session/rotate",
                    headers={**mutation_headers, "X-GMI-CSRF": current["csrf_token"]},
                    json={},
                )
                require(rotation.status_code == 200)
                replacement = str(client.cookies[cookie_name])
                require(replacement != old)
                rejected = await client.get(
                    "/api/v1/session",
                    headers={**mutation_headers, "Cookie": cookie_name + "=" + old},
                )
                require(rejected.json()["data"]["authenticated"] is False)
                client.cookies.set(
                    cookie_name,
                    replacement,
                    domain="auth-app.example.invalid",
                    path="/",
                )
                current = await bootstrap()
                logged_out = await client.post(
                    "/api/v1/auth/logout",
                    headers={**mutation_headers, "X-GMI-CSRF": current["csrf_token"]},
                    json={},
                )
                require(
                    logged_out.status_code == 200
                    and (await bootstrap())["authenticated"] is False
                )
                case_count += 1
                query, tx = authorize(await start(), "http-owner-b")
                await callback(query, tx)
                inventory = await client.get(
                    "/api/v1/sessions", headers=mutation_headers
                )
                owner_b_ids = {
                    item["session_id"] for item in inventory.json()["data"]["sessions"]
                }
                require(
                    len(owner_b_ids) == 1
                    and owner_a_ids.isdisjoint(owner_b_ids)
                    and counts()[1] == 2
                )
                client.cookies.set(
                    cookie_name,
                    owner_a_cookie,
                    domain="auth-app.example.invalid",
                    path="/",
                )
                require((await bootstrap())["authenticated"] is True)
                case_count += 1
                for route, subject, wrong, email in (
                    ("sign-up", "wrong-claim", True, None),
                    ("sign-in", "absent-binding", False, None),
                    (
                        "sign-up",
                        "email-conflict",
                        False,
                        "http-owner-a@example.invalid",
                    ),
                ):
                    before = counts()
                    query, tx = authorize(
                        await start(route), subject, wrong=wrong, email=email
                    )
                    response = await callback(query, tx)
                    require(
                        len(response.headers.get_list("set-cookie")) == 1
                        and counts()[1:] == before[1:]
                    )
                    require(str(client.cookies[cookie_name]) == owner_a_cookie)
                    case_count += 1
                started = await start()
                values = dict(
                    parse_qsl(
                        urlsplit(started.json()["data"]["authorization_url"]).query
                    )
                )
                before_posts = token_posts
                await callback(
                    urlencode({"state": values["state"], "error": "access_denied"}),
                    str(client.cookies[transaction_name]),
                )
                require(token_posts == before_posts)
                case_count += 1

                for action in (
                    "create_oidc_authorization_attempt",
                    "consume_oidc_authorization_attempt",
                    "activate_verified_self_registered_account",
                    "sign_in_existing_binding_and_issue_application_session",
                ):
                    for point in ("commit_before", "commit_after", "close"):
                        before = counts()
                        is_create = action == "create_oidc_authorization_attempt"
                        is_consume = action == "consume_oidc_authorization_attempt"
                        is_sign_in = (
                            action
                            == "sign_in_existing_binding_and_issue_application_session"
                        )
                        fault = (action, point) if is_create else None
                        started = await start("sign-in" if is_sign_in else "sign-up")
                        durable = point != "commit_before"
                        if is_create:
                            require(
                                started.status_code == 503
                                and "set-cookie" not in started.headers
                            )
                            require(
                                counts()
                                == (before[0] + int(durable), before[1], before[2])
                            )
                        else:
                            query, tx = authorize(
                                started,
                                "http-owner-a"
                                if is_sign_in
                                else "fault-" + str(case_count),
                            )
                            fault = (action, point)
                            posts = token_posts
                            response = await callback(query, tx)
                            require(len(response.headers.get_list("set-cookie")) == 1)
                            require(token_posts == posts + int(not is_consume))
                            extra = int(durable and not is_consume)
                            require(
                                counts()
                                == (
                                    before[0] + 1,
                                    before[1] + (0 if is_sign_in else extra),
                                    before[2] + extra,
                                )
                            )
                        require(
                            str(client.cookies[cookie_name]) == owner_a_cookie
                            and active == 0
                        )
                        fault = None
                        case_count += 1
                for identifier in range(len(units)):
                    sequence = [
                        (event, thread)
                        for serial, event, thread in events
                        if serial == identifier
                    ]
                    require(sequence[0][0] == "enter" and sequence[-1][0] == "close")
                    require(
                        len({thread for _, thread in sequence}) == 1
                        and sequence[0][1] != get_ident()
                    )
                    require(
                        sum(event in ("commit", "rollback") for event, _ in sequence)
                        >= 1
                    )

    def observed_rollback(connection: Connection) -> None:
        del connection
        thread = get_ident()
        identifier = thread_units.get(thread)
        if identifier is not None:
            events.append((identifier, "rollback", thread))

    observed_engines = (
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        runtime.auth_engine,
    )
    for observed_engine in observed_engines:
        sqlalchemy_event.listen(observed_engine, "rollback", observed_rollback)
    try:
        _cleanup_activation_state(engine)
        _reset_registration_control(engine)
        # Read-only UoWs roll back inside their close, below the public facade.
        asyncio.run(run())
        require(adapter_closed and active == 0)
        return case_count
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("bff_authentication_http_failed") from None
    finally:
        fault = None
        for observed_engine in observed_engines:
            sqlalchemy_event.remove(observed_engine, "rollback", observed_rollback)
        _cleanup_activation_state(engine)


def _verify_bff_report_history_http(
    engine: Engine, runtime: _RoleSpecificRuntime
) -> int:
    """Register through HTTP, then exercise real owner-bound report persistence."""
    import asyncio
    import base64
    from collections.abc import AsyncIterator
    from contextlib import asynccontextmanager
    from threading import get_ident
    from types import TracebackType
    from urllib.parse import parse_qsl, urlencode, urlsplit

    import httpx
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    from sqlalchemy import update

    from game_market_intel.api.bff_auth_runtime import BffAuthenticationHttpConfig
    from game_market_intel.api.bff_report_app import create_report_bff_app
    from game_market_intel.api.bff_report_history_runtime import (
        BffReportHistoryRuntime,
        build_report_history_bff_runtime,
    )
    from game_market_intel.authentication.auth0_profile import (
        Auth0ProviderProfileConfiguration,
    )
    from game_market_intel.authentication.auth_mutation_security import (
        AuthMutationHmacKeyring,
    )
    from game_market_intel.authentication.csrf import CsrfHmacKeyring
    from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
    from game_market_intel.authentication.oidc_initiation import (
        OidcInitiationProviderConfiguration,
    )
    from game_market_intel.authentication.oidc_provider import OidcTokenClientCredential
    from game_market_intel.authentication.oidc_transaction import (
        OidcPkceSealingKeyring,
        OidcTransactionHmacKeyring,
    )
    from game_market_intel.authentication.session_security import (
        ApplicationSessionTokenCodec,
        SessionHmacKeyring,
    )
    from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
    from game_market_intel.storage.report_history_ports import (
        AutomaticReportPersistenceUnitOfWork,
    )

    origin, issuer = (
        "https://reports.example.invalid",
        "https://report-provider.example.invalid",
    )
    client_id, secret = "report-http-client", secrets.token_urlsafe(32)
    claim_name = "https://claims.example.invalid/claims/auth0-session-attestation"
    cookie = "__Host-gmi_session"
    headers = {"Origin": origin, "Sec-Fetch-Site": "same-origin"}
    navigation = {
        "Sec-Fetch-Site": "cross-site",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "document",
    }
    now = datetime.now(UTC).replace(microsecond=0)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    codes: dict[str, dict[str, str]] = {}
    calls: list[str] = []
    owners: list[UUID] = []
    events: list[tuple[int, str, int]] = []
    report_actions: list[tuple[str, UUID]] = []
    serial = 0
    active = 0
    fault: str | None = None
    closed = False
    cases = 0

    def require(condition: bool) -> None:
        if not condition:
            raise FoundationVerificationError("bff_report_history_http_failed")

    class Unit:
        def __init__(self, wrapped: Any, owner: UUID | None = None) -> None:
            nonlocal serial
            serial += 1
            self.identifier, self.wrapped, self.owner = serial, wrapped, owner
            self.action = "authentication"

        def mark(self, event: str) -> None:
            events.append((self.identifier, event, get_ident()))

        def __enter__(self) -> Unit:
            nonlocal active
            self.mark("enter")
            self.wrapped.__enter__()
            active += 1
            return self

        def __exit__(
            self,
            kind: type[BaseException] | None,
            value: BaseException | None,
            trace: TracebackType | None,
        ) -> Literal[False]:
            nonlocal active
            try:
                self.wrapped.__exit__(kind, value, trace)
            finally:
                active -= 1
                self.mark("close")
            if self.action == "stage_user_delete" and fault == "close":
                raise RuntimeError("Synthetic report close failure.")
            return False

        def __getattr__(self, name: str) -> Any:
            target = getattr(self.wrapped, name)
            if name != "automatic_reports":
                return target
            unit = self

            class Reports:
                def __getattr__(self, operation: str) -> Any:
                    def invoke(*args: Any, **kwargs: Any) -> Any:
                        unit.action = operation
                        require(type(unit.owner) is UUID)
                        report_actions.append((operation, cast(UUID, unit.owner)))
                        unit.mark(operation)
                        return getattr(target, operation)(*args, **kwargs)

                    return invoke

            return Reports()

        def commit(self) -> None:
            self.mark("commit")
            if self.action == "stage_user_delete" and fault == "commit_before":
                raise RuntimeError("Synthetic report commit failure.")
            self.wrapped.commit()
            if self.action == "stage_user_delete" and fault == "commit_after":
                raise RuntimeError("Synthetic report post-commit failure.")

        def rollback(self) -> None:
            self.mark("rollback")
            self.wrapped.rollback()

    def authenticated(owner_user_id: UUID) -> AutomaticReportPersistenceUnitOfWork:
        return cast(
            AutomaticReportPersistenceUnitOfWork,
            Unit(
                PostgresqlAuthenticatedPersistenceUnitOfWork(
                    runtime.factories.authenticated, owner_user_id=owner_user_id
                ),
                owner_user_id,
            ),
        )

    def b64(value: bytes) -> str:
        return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")

    class Provider(httpx.MockTransport):
        def __init__(self) -> None:
            super().__init__(self.handle)

        async def handle(self, request: httpx.Request) -> httpx.Response:
            require(active == 0)
            calls.append(request.url.path)
            payload: dict[str, Any]
            if request.url.path == "/.well-known/openid-configuration":
                payload = {
                    "issuer": issuer,
                    "authorization_endpoint": issuer + "/authorize",
                    "token_endpoint": issuer + "/oauth/token",
                    "jwks_uri": issuer + "/jwks",
                    "response_types_supported": ["code"],
                    "subject_types_supported": ["public"],
                    "id_token_signing_alg_values_supported": ["RS256"],
                    "token_endpoint_auth_methods_supported": ["client_secret_basic"],
                    "code_challenge_methods_supported": ["S256"],
                }
            elif request.url.path == "/jwks":
                numbers = key.public_key().public_numbers()
                payload = {
                    "keys": [
                        {
                            "kty": "RSA",
                            "kid": "report-key",
                            "alg": "RS256",
                            "use": "sig",
                            "n": b64(
                                numbers.n.to_bytes(
                                    (numbers.n.bit_length() + 7) // 8, "big"
                                )
                            ),
                            "e": b64(numbers.e.to_bytes(3, "big")),
                        }
                    ]
                }
            elif request.url.path == "/oauth/token":
                require(
                    request.headers.get("authorization")
                    == "Basic "
                    + base64.b64encode((client_id + ":" + secret).encode()).decode()
                )
                form = dict(parse_qsl(request.content.decode("ascii")))
                values = codes[form["code"]]
                require(
                    b64(hashlib.sha256(form["code_verifier"].encode()).digest())
                    == values["code_challenge"]
                )
                require(form["redirect_uri"] == origin + "/api/v1/auth/callback")
                claims = {
                    "iss": issuer,
                    "sub": values["subject"],
                    "aud": client_id,
                    "iat": int(now.timestamp()),
                    "exp": int(now.timestamp()) + 300,
                    "nonce": values["nonce"],
                    "email": values["subject"] + "@example.invalid",
                    "email_verified": True,
                    claim_name: {
                        "v": 1,
                        "connection_id": "report-connection",
                        "connection_strategy": "auth0",
                        "password_method_present": True,
                    },
                }
                payload = {
                    "access_token": "synthetic",
                    "token_type": "Bearer",
                    "id_token": jwt.encode(
                        claims, key, algorithm="RS256", headers={"kid": "report-key"}
                    ),
                }
            else:
                raise FoundationVerificationError("bff_report_history_http_failed")
            return httpx.Response(
                200,
                headers={
                    "content-type": "application/json",
                    "cache-control": "max-age=300",
                },
                stream=httpx.ByteStream(json.dumps(payload).encode("utf-8")),
            )

        async def aclose(self) -> None:
            nonlocal closed
            require(active == 0 and not closed)
            closed = True
            await super().aclose()

    configuration = BffAuthenticationHttpConfig(
        "auth0",
        origin,
        OidcInitiationProviderConfiguration(
            issuer, client_id, origin + "/api/v1/auth/callback", ("openid", "email")
        ),
        Auth0ProviderProfileConfiguration(
            client_id, "report-connection", "Synthetic-Database", claim_name
        ),
    )

    @asynccontextmanager
    async def resources() -> AsyncIterator[BffReportHistoryRuntime]:
        try:
            yield await build_report_history_bff_runtime(
                configuration,
                token_codec=ApplicationSessionTokenCodec(
                    SessionHmacKeyring(
                        active_key_id="g18c", active_key_bytes=secrets.token_bytes(32)
                    )
                ),
                csrf_keyring=CsrfHmacKeyring(
                    active_key_id="g18c", active_key_bytes=secrets.token_bytes(32)
                ),
                transaction_hmac_keyring=OidcTransactionHmacKeyring(
                    active_bundle_key_id="g18c0001",
                    active_handle_key_bytes=secrets.token_bytes(32),
                    active_state_key_bytes=secrets.token_bytes(32),
                    active_nonce_key_bytes=secrets.token_bytes(32),
                ),
                pkce_sealing_keyring=OidcPkceSealingKeyring(
                    active_key_id="g18c", active_key_bytes=secrets.token_bytes(32)
                ),
                auth_mutation_hmac_keyring=AuthMutationHmacKeyring(
                    current_key_id="g18c",
                    current_key_bytes=secrets.token_bytes(32),
                    current_effective_from=now - timedelta(days=1),
                ),
                pre_auth_uow_factory=lambda: cast(
                    PreAuthPersistenceUnitOfWork,
                    Unit(
                        PostgresqlPreAuthPersistenceUnitOfWork(
                            runtime.factories.pre_auth
                        )
                    ),
                ),
                auth_uow_factory=lambda: cast(
                    AuthPersistenceUnitOfWork,
                    Unit(PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth)),
                ),
                authenticated_uow_factory=authenticated,
                clock=lambda: now,
                monotonic_clock=monotonic,
                uuid_factory=uuid4,
                entropy_source=secrets.token_bytes,
                endpoint_origin_policy=OidcEndpointOriginPolicy(frozenset({issuer})),
                token_client_credential=OidcTokenClientCredential(client_id, secret),
                transport=Provider(),
            )
        finally:
            require(active == 0 and closed)

    def state(owner: UUID, report_id: str) -> tuple[str | None, int]:
        with engine.connect() as connection:
            lifecycle = connection.scalar(
                select(AutomaticReportRow.lifecycle_state).where(
                    AutomaticReportRow.owner_user_id == owner,
                    AutomaticReportRow.report_id == report_id,
                )
            )
            count = int(
                connection.scalar(
                    select(func.count())
                    .select_from(AutomaticReportArtifactRow)
                    .where(
                        AutomaticReportArtifactRow.owner_user_id == owner,
                        AutomaticReportArtifactRow.report_id == report_id,
                    )
                )
                or 0
            )
        return lifecycle, count

    async def run() -> None:
        nonlocal cases, fault
        app = create_report_bff_app(configuration, runtime_factory=resources)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url=origin,
                follow_redirects=False,
            ) as client:
                credentials: list[tuple[UUID, str, str]] = []
                for subject in ("g18c-owner-a", "g18c-owner-b"):
                    client.cookies.clear()
                    started = await client.post(
                        "/api/v1/auth/sign-up", headers=headers, json={}
                    )
                    require(started.status_code == 200)
                    values = dict(
                        parse_qsl(
                            urlsplit(started.json()["data"]["authorization_url"]).query
                        )
                    )
                    code = secrets.token_urlsafe(24)
                    codes[code] = {**values, "subject": subject}
                    response = await client.get(
                        "/api/v1/auth/callback?"
                        + urlencode({"state": values["state"], "code": code}),
                        headers=navigation,
                    )
                    require(
                        response.status_code == 303
                        and len(response.headers.get_list("set-cookie")) == 2
                    )
                    bootstrap = await client.get("/api/v1/session", headers=headers)
                    data = bootstrap.json()["data"]
                    with engine.connect() as connection:
                        owner = connection.scalar(
                            select(ApplicationSessionRow.user_id).where(
                                ApplicationSessionRow.session_id
                                == UUID(data["session"]["session_id"])
                            )
                        )
                    require(type(owner) is UUID)
                    owners.append(cast(UUID, owner))
                    credentials.append(
                        (
                            cast(UUID, owner),
                            str(client.cookies[cookie]),
                            data["csrf_token"],
                        )
                    )
                    cases += 1
                client.cookies.clear()
                publication = _publication_service(runtime.factories.authenticated, now)
                common_id = "report-000000018c01"
                for index, (owner, wire, csrf) in enumerate(credentials):
                    request = _report_request(
                        LEGACY_REPORT_OPERATIONS[index], common_id
                    )
                    require(publication.publish(owner, request).committed)
                    stored = publication.read(owner, common_id)
                    selected = {**headers, "Cookie": cookie + "=" + wire}
                    before = len(calls)
                    for path in ("/api/v1/reports", "/api/v1/reports/" + common_id):
                        response = await client.get(path, headers=selected)
                        require(
                            response.status_code == 200
                            and "owner_user_id" not in response.text
                        )
                        cases += 1
                    for kind, content in (
                        ("markdown", stored.report_markdown_bytes),
                        ("json", stored.report_json_bytes),
                    ):
                        response = await client.get(
                            f"/api/v1/reports/{common_id}/artifacts/{kind}",
                            headers=selected,
                        )
                        require(
                            response.status_code == 200
                            and response.content == content
                            and response.headers["content-length"] == str(len(content))
                        )
                        require(
                            response.headers["content-disposition"]
                            == 'attachment; filename="'
                            + common_id
                            + ('.md"' if kind == "markdown" else '.json"')
                        )
                        require(
                            response.headers["cache-control"] == "no-store"
                            and response.headers["x-content-type-options"] == "nosniff"
                        )
                        cases += 1
                    require(
                        len(calls) == before
                        and all(actual == owner for _, actual in report_actions[-4:])
                    )
                owner_a, wire_a, csrf_a = credentials[0]
                owner_b, wire_b, csrf_b = credentials[1]
                with engine.begin() as connection:
                    connection.execute(
                        update(UserRow)
                        .where(UserRow.user_id == owner_a)
                        .values(role="operator_admin")
                    )
                a = {**headers, "Cookie": cookie + "=" + wire_a}
                b = {**headers, "Cookie": cookie + "=" + wire_b}
                only_b = "report-000000018c02"
                require(
                    publication.publish(
                        owner_b, _report_request(_PUBLICATION_OPERATION, only_b)
                    ).committed
                )
                for suffix in ("", "/artifacts/markdown", "/artifacts/json"):
                    response = await client.get(
                        "/api/v1/reports/" + only_b + suffix, headers=a
                    )
                    require(
                        response.status_code == 404
                        and response.json()["errors"] == [{"code": "report_not_found"}]
                    )
                    cases += 1
                response = await client.request(
                    "DELETE",
                    "/api/v1/reports/" + only_b,
                    headers={**a, "X-GMI-CSRF": csrf_a},
                    json={},
                )
                require(
                    response.status_code == 200
                    and state(owner_b, only_b) == ("active", 2)
                )
                cases += 1
                for selected in (
                    {**a, "X-GMI-CSRF": csrf_b},
                    {**a, "X-GMI-CSRF": "invalid"},
                ):
                    before = len(report_actions)
                    response = await client.request(
                        "DELETE",
                        "/api/v1/reports/" + common_id,
                        headers=selected,
                        json={},
                    )
                    require(
                        response.status_code == 403 and len(report_actions) == before
                    )
                    cases += 1
                for method, path, selected, body, status in (
                    ("GET", "/api/v1/reports", headers, None, 401),
                    ("GET", "/api/v1/reports?owner_id=" + str(owner_b), a, None, 400),
                    (
                        "GET",
                        "/api/v1/reports/" + common_id + "/artifacts/json",
                        {**a, "Range": "bytes=0-2"},
                        None,
                        400,
                    ),
                    (
                        "DELETE",
                        "/api/v1/reports/" + common_id,
                        {**a, "X-GMI-CSRF": csrf_a},
                        {"owner_id": str(owner_b)},
                        400,
                    ),
                ):
                    before = len(report_actions)
                    response = await client.request(
                        method, path, headers=selected, json=body
                    )
                    require(
                        response.status_code == status and len(report_actions) == before
                    )
                    cases += 1
                child = _publication_request(0x18C03, parent=common_id)
                require(publication.publish(owner_a, child).committed)
                for point in ("commit_before", "commit_after", "close"):
                    report_id = f"report-{0x18C10 + cases:012x}"
                    require(
                        publication.publish(
                            owner_a, _report_request(_PUBLICATION_OPERATION, report_id)
                        ).committed
                    )
                    fault = point
                    before = len(report_actions)
                    response = await client.request(
                        "DELETE",
                        "/api/v1/reports/" + report_id,
                        headers={**a, "X-GMI-CSRF": csrf_a},
                        json={},
                    )
                    fault = None
                    require(
                        response.status_code == 503
                        and "set-cookie" not in response.headers
                    )
                    expected = (
                        "report_delete_response_unavailable"
                        if point == "close"
                        else "report_delete_uncertain"
                    )
                    require(
                        response.json()["errors"] == [{"code": expected}]
                        and len(report_actions) == before + 1
                    )
                    require(
                        state(owner_a, report_id)
                        == (
                            ("active", 2)
                            if point == "commit_before"
                            else ("user_deleted", 0)
                        )
                    )
                    cases += 1
                for _ in range(2):
                    response = await client.request(
                        "DELETE",
                        "/api/v1/reports/" + common_id,
                        headers={**a, "X-GMI-CSRF": csrf_a},
                        json={},
                    )
                    require(
                        response.status_code == 200
                        and response.json()["data"]
                        == {
                            "outcome": "completed",
                            "operation": "delete",
                            "report_id": common_id,
                        }
                    )
                    cases += 1
                require(
                    state(owner_a, common_id) == ("user_deleted", 0)
                    and state(owner_b, common_id) == ("active", 2)
                )
                require(
                    (
                        await client.get("/api/v1/reports/" + common_id, headers=a)
                    ).status_code
                    == 404
                )
                require(
                    (
                        await client.get(
                            "/api/v1/reports/" + child.run_metadata.report_id, headers=a
                        )
                    ).status_code
                    == 200
                )
                cases += 2
                logged_out = await client.post(
                    "/api/v1/auth/logout", headers={**a, "X-GMI-CSRF": csrf_a}, json={}
                )
                require(logged_out.status_code == 200)
                before = len(report_actions)
                require(
                    (await client.get("/api/v1/reports", headers=a)).status_code == 401
                    and len(report_actions) == before
                )
                require(
                    (await client.get("/api/v1/reports", headers=b)).status_code == 200
                )
                cases += 2
                require(calls.count("/oauth/token") == 2)
                current: int | None = None
                for identifier, event, thread in events:
                    require(thread != get_ident())
                    if event == "enter":
                        require(current is None)
                        current = identifier
                    else:
                        require(current == identifier)
                    if event == "close":
                        current = None
                require(current is None and active == 0)
                for identifier in range(1, serial + 1):
                    require(
                        len(
                            {thread for item, _, thread in events if item == identifier}
                        )
                        == 1
                    )

    try:
        with engine.connect() as connection:
            require(
                int(
                    connection.scalar(
                        select(func.count()).select_from(AutomaticReportRow)
                    )
                    or 0
                )
                == 0
            )
        _reset_registration_control(engine)
        asyncio.run(run())
        require(closed and active == 0)
        return cases
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("bff_report_history_http_failed") from None
    finally:
        fault = None
        # Only the newly admitted task owners' fixtures, before historical guards.
        if owners:
            with engine.begin() as connection:
                connection.execute(
                    delete(AutomaticReportArtifactRow).where(
                        AutomaticReportArtifactRow.owner_user_id.in_(owners)
                    )
                )
                connection.execute(
                    delete(AutomaticReportRow).where(
                        AutomaticReportRow.owner_user_id.in_(owners)
                    )
                )
        _cleanup_activation_state(engine)


def _verify_bff_direct_research_http(
    engine: Engine,
    runtime: _RoleSpecificRuntime,
    *,
    continuations: bool = False,
    native_g18f: bool = False,
    configured: bool = False,
    web_bundle_root: Path | None = None,
) -> tuple[int, int, int]:
    """Reuse the same matrix through the API-only or same-origin Web factory."""
    if (
        (native_g18f and not continuations)
        or (configured and not continuations)
        or (configured and native_g18f and web_bundle_root is None)
        or (web_bundle_root is not None and not configured)
    ):
        raise FoundationVerificationError("configuration_rejected")
    import asyncio
    import base64
    from collections.abc import AsyncIterator
    from contextlib import ExitStack, asynccontextmanager
    from threading import get_ident
    from types import TracebackType
    from urllib.parse import parse_qsl, urlencode, urlsplit

    import httpx
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    from pydantic import BaseModel

    from game_market_intel.api.bff_auth_runtime import BffAuthenticationHttpConfig
    from game_market_intel.api.bff_direct_research_http import (
        DIRECT_RESEARCH_OPERATIONS,
    )
    from game_market_intel.api.bff_direct_research_models import DirectFamily
    from game_market_intel.api.bff_direct_research_runtime import (
        BffDirectResearchRuntime,
        build_direct_research_runtime,
    )
    from game_market_intel.api.bff_report_app import create_report_bff_app
    from game_market_intel.api.bff_report_history_runtime import (
        BffReportHistoryRuntime,
        build_report_history_bff_runtime,
    )
    from game_market_intel.authentication.auth0_profile import (
        Auth0ProviderProfileConfiguration,
    )
    from game_market_intel.authentication.auth_mutation_security import (
        AuthMutationHmacKeyring,
    )
    from game_market_intel.authentication.csrf import CsrfHmacKeyring
    from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
    from game_market_intel.authentication.oidc_initiation import (
        OidcInitiationProviderConfiguration,
    )
    from game_market_intel.authentication.oidc_provider import OidcTokenClientCredential
    from game_market_intel.authentication.oidc_transaction import (
        OidcPkceSealingKeyring,
        OidcTransactionHmacKeyring,
    )
    from game_market_intel.authentication.session_security import (
        ApplicationSessionTokenCodec,
        SessionHmacKeyring,
    )
    from game_market_intel.config import AppSettings
    from game_market_intel.identity.game_matches import GameIdentityMatchService
    from game_market_intel.identity.service import (
        IdentityCredentials,
        IdentityResolverService,
    )
    from game_market_intel.identity.transport import IdentityHttpResponse
    from game_market_intel.identity.wikidata import WikidataIdentityService
    from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
    from game_market_intel.sources.igdb_game_profile import (
        ProjectedIgdbGameProfile,
        project_igdb_game_profile,
    )
    from game_market_intel.sources.steam_store_html import (
        SteamStoreProductPageProjectionV1,
        project_steam_store_html,
    )
    from game_market_intel.sources.steam_store_product_page import (
        SteamStoreProductPageError,
    )
    from game_market_intel.sources.steam_user_reviews import (
        SteamReviewLanguage,
        SteamReviewPolarity,
        SteamUserReviewExpectedFailure,
        SteamUserReviewsHttpResponse,
        SteamUserReviewsService,
    )
    from game_market_intel.sources.wikidata_game_profile import (
        ProjectedWikidataGameProfile,
        WikidataGameProfileSourceError,
        project_wikidata_game_profile,
    )
    from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
    from game_market_intel.storage.report_history_ports import (
        AutomaticReportPersistenceUnitOfWork,
    )
    from tools.verification.offline_isolation import (
        attest_offline_cli_guards,
        installed_offline_cli_guards,
    )

    origin, issuer = (
        ("https://g18f.localhost:8443", "https://g18f.localhost:8443")
        if native_g18f
        else (
            "https://reports.example.invalid",
            "https://report-provider.example.invalid",
        )
    )
    client_id, secret = "report-http-client", secrets.token_urlsafe(32)
    claim_name = "https://claims.example.invalid/claims/auth0-session-attestation"
    cookie = "__Host-gmi_session"
    headers = {"Origin": origin, "Sec-Fetch-Site": "same-origin"}
    navigation = {
        "Sec-Fetch-Site": "cross-site",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "document",
    }
    now = datetime.now(UTC).replace(microsecond=0)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    codes: dict[str, dict[str, str]] = {}
    calls: list[str] = []
    owners: list[UUID] = []
    events: list[tuple[int, str, int]] = []
    report_actions: list[tuple[str, UUID]] = []
    serial = 0
    active = 0
    fault: str | None = None
    closed = False
    cases = 0

    def require(condition: bool) -> None:
        if not condition:
            raise FoundationVerificationError("bff_direct_research_http_failed")

    def utc_clock() -> datetime:
        # Native browser interaction uses elapsed wall time; canonical fault
        # matrices retain their explicitly advanced deterministic clock.
        return datetime.now(UTC) if native_g18f else now

    class Unit:
        def __init__(self, wrapped: Any, owner: UUID | None = None) -> None:
            nonlocal serial
            serial += 1
            self.identifier, self.wrapped, self.owner = serial, wrapped, owner
            self.action = "authentication"

        def mark(self, event: str) -> None:
            events.append((self.identifier, event, get_ident()))

        def __enter__(self) -> Unit:
            nonlocal active
            self.mark("enter")
            self.wrapped.__enter__()
            active += 1
            return self

        def __exit__(
            self,
            kind: type[BaseException] | None,
            value: BaseException | None,
            trace: TracebackType | None,
        ) -> Literal[False]:
            nonlocal active
            try:
                self.wrapped.__exit__(kind, value, trace)
            finally:
                active -= 1
                self.mark("close")
            if self.action == "stage_publication" and fault == "close":
                raise RuntimeError("Synthetic report close failure.")
            return False

        def __getattr__(self, name: str) -> Any:
            target = getattr(self.wrapped, name)
            if name != "automatic_reports":
                return target
            unit = self

            class Reports:
                def __getattr__(self, operation: str) -> Any:
                    def invoke(*args: Any, **kwargs: Any) -> Any:
                        unit.action = operation
                        require(type(unit.owner) is UUID)
                        report_actions.append((operation, cast(UUID, unit.owner)))
                        unit.mark(operation)
                        if operation == "stage_publication" and fault == "operation":
                            raise RuntimeError("Synthetic pre-publication failure.")
                        if operation == "stage_publication":
                            before_publication(cast(UUID, unit.owner), args[0])
                        return getattr(target, operation)(*args, **kwargs)

                    return invoke

            return Reports()

        def commit(self) -> None:
            self.mark("commit")
            if self.action == "stage_publication" and fault == "commit_before":
                raise RuntimeError("Synthetic report commit failure.")
            self.wrapped.commit()
            if self.action == "stage_publication" and fault == "commit_after":
                raise RuntimeError("Synthetic report post-commit failure.")

        def rollback(self) -> None:
            self.mark("rollback")
            self.wrapped.rollback()

    def authenticated(owner_user_id: UUID) -> AutomaticReportPersistenceUnitOfWork:
        return cast(
            AutomaticReportPersistenceUnitOfWork,
            Unit(
                PostgresqlAuthenticatedPersistenceUnitOfWork(
                    runtime.factories.authenticated, owner_user_id=owner_user_id
                ),
                owner_user_id,
            ),
        )

    def b64(value: bytes) -> str:
        return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")

    class Provider(httpx.MockTransport):
        def __init__(self) -> None:
            nonlocal closed
            # The restart matrix observes each fresh transport's own close latch.
            closed = False
            self.was_closed = False
            super().__init__(self.handle)

        async def handle(self, request: httpx.Request) -> httpx.Response:
            require(active == 0)
            calls.append(request.url.path)
            payload: dict[str, Any]
            if request.url.path == "/.well-known/openid-configuration":
                payload = {
                    "issuer": issuer,
                    "authorization_endpoint": issuer + "/authorize",
                    "token_endpoint": issuer + "/oauth/token",
                    "jwks_uri": issuer + "/jwks",
                    "response_types_supported": ["code"],
                    "subject_types_supported": ["public"],
                    "id_token_signing_alg_values_supported": ["RS256"],
                    "token_endpoint_auth_methods_supported": ["client_secret_basic"],
                    "code_challenge_methods_supported": ["S256"],
                }
            elif request.url.path == "/jwks":
                numbers = key.public_key().public_numbers()
                payload = {
                    "keys": [
                        {
                            "kty": "RSA",
                            "kid": "report-key",
                            "alg": "RS256",
                            "use": "sig",
                            "n": b64(
                                numbers.n.to_bytes(
                                    (numbers.n.bit_length() + 7) // 8, "big"
                                )
                            ),
                            "e": b64(numbers.e.to_bytes(3, "big")),
                        }
                    ]
                }
            elif request.url.path == "/oauth/token":
                require(
                    request.headers.get("authorization")
                    == "Basic "
                    + base64.b64encode((client_id + ":" + secret).encode()).decode()
                )
                form = dict(parse_qsl(request.content.decode("ascii")))
                values = codes.pop(form["code"]) if native_g18f else codes[form["code"]]
                require(
                    b64(hashlib.sha256(form["code_verifier"].encode()).digest())
                    == values["code_challenge"]
                )
                require(form["redirect_uri"] == origin + "/api/v1/auth/callback")
                issued_at = int(utc_clock().timestamp())
                claims = {
                    "iss": issuer,
                    "sub": values["subject"],
                    "aud": client_id,
                    "iat": issued_at,
                    "exp": issued_at + 300,
                    "nonce": values["nonce"],
                    "email": values["subject"] + "@example.invalid",
                    "email_verified": True,
                    claim_name: {
                        "v": 1,
                        "connection_id": "report-connection",
                        "connection_strategy": "auth0",
                        "password_method_present": True,
                    },
                }
                payload = {
                    "access_token": "synthetic",
                    "token_type": "Bearer",
                    "id_token": jwt.encode(
                        claims, key, algorithm="RS256", headers={"kid": "report-key"}
                    ),
                }
            else:
                raise FoundationVerificationError("bff_direct_research_http_failed")
            return httpx.Response(
                200,
                headers={
                    "content-type": "application/json",
                    "cache-control": "max-age=300",
                },
                stream=httpx.ByteStream(json.dumps(payload).encode("utf-8")),
            )

        async def aclose(self) -> None:
            nonlocal closed
            require(active == 0 and not self.was_closed)
            self.was_closed = True
            closed = True
            await super().aclose()

    configuration = BffAuthenticationHttpConfig(
        "auth0",
        origin,
        OidcInitiationProviderConfiguration(
            issuer, client_id, origin + "/api/v1/auth/callback", ("openid", "email")
        ),
        Auth0ProviderProfileConfiguration(
            client_id, "report-connection", "Synthetic-Database", claim_name
        ),
    )

    @asynccontextmanager
    async def resources() -> AsyncIterator[BffReportHistoryRuntime]:
        try:
            yield await build_report_history_bff_runtime(
                configuration,
                token_codec=ApplicationSessionTokenCodec(
                    SessionHmacKeyring(
                        active_key_id="g18d", active_key_bytes=secrets.token_bytes(32)
                    )
                ),
                csrf_keyring=CsrfHmacKeyring(
                    active_key_id="g18d", active_key_bytes=secrets.token_bytes(32)
                ),
                transaction_hmac_keyring=OidcTransactionHmacKeyring(
                    active_bundle_key_id="g18d0001",
                    active_handle_key_bytes=secrets.token_bytes(32),
                    active_state_key_bytes=secrets.token_bytes(32),
                    active_nonce_key_bytes=secrets.token_bytes(32),
                ),
                pkce_sealing_keyring=OidcPkceSealingKeyring(
                    active_key_id="g18d", active_key_bytes=secrets.token_bytes(32)
                ),
                auth_mutation_hmac_keyring=AuthMutationHmacKeyring(
                    current_key_id="g18d",
                    current_key_bytes=secrets.token_bytes(32),
                    current_effective_from=now - timedelta(days=1),
                ),
                pre_auth_uow_factory=lambda: cast(
                    PreAuthPersistenceUnitOfWork,
                    Unit(
                        PostgresqlPreAuthPersistenceUnitOfWork(
                            runtime.factories.pre_auth
                        )
                    ),
                ),
                auth_uow_factory=lambda: cast(
                    AuthPersistenceUnitOfWork,
                    Unit(PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth)),
                ),
                authenticated_uow_factory=authenticated,
                clock=utc_clock,
                monotonic_clock=monotonic,
                uuid_factory=uuid4,
                entropy_source=secrets.token_bytes,
                endpoint_origin_policy=OidcEndpointOriginPolicy(frozenset({issuer})),
                token_client_credential=OidcTokenClientCredential(client_id, secret),
                transport=Provider(),
            )
        finally:
            require(active == 0 and closed)

    research_now = [100.0]
    research_observations = [0, 0]

    def research_clock() -> float:
        return research_now[0] + (monotonic() if native_g18f else 0.0)

    def no_publication_hook(owner: UUID, prepared: Any) -> None:
        del owner, prepared

    before_publication: Callable[[UUID, Any], None] = no_publication_hook

    NOW = datetime(2026, 9, 11, tzinfo=UTC)
    TITLE = "Synthetic Quest"
    FAMILIES: tuple[DirectFamily, ...] = (
        "igdb",
        "wikidata",
        "combined",
        "steam",
        "feedback",
    )

    def igdb_payload() -> list[dict[str, Any]]:
        return [
            {
                "id": 1942,
                "name": TITLE,
                "url": "https://www.igdb.com/games/synthetic-quest",
                "summary": "A bounded synthetic profile.",
                "storyline": "A synthetic journey.",
                "genres": [{"id": 1, "name": "Adventure"}],
                "game_modes": [{"id": 1, "name": "Single player"}],
                "themes": [{"id": 1, "name": "Fantasy"}],
                "player_perspectives": [{"id": 1, "name": "Third person"}],
                "game_type": {"id": 0, "type": "Main Game"},
                "game_status": {"id": 0, "status": "Released"},
                "version_parent": None,
                "version_title": None,
                "parent_game": None,
                "involved_companies": [],
                "platforms": [{"id": 6, "name": "PC"}],
                "first_release_date": 1_700_000_000,
                "release_dates": [],
            }
        ]

    def wikidata_payload(language: str = "en") -> dict[str, Any]:
        return {
            "entities": {
                "Q42": {
                    "type": "item",
                    "id": "Q42",
                    "labels": {language: {"language": language, "value": TITLE}},
                    "descriptions": {
                        language: {
                            "language": language,
                            "value": "synthetic video game",
                        }
                    },
                    "aliases": {language: []},
                    "claims": {},
                }
            }
        }

    class SyntheticSources:
        def __init__(self) -> None:
            self.calls: list[str] = []
            self.loop: asyncio.AbstractEventLoop | None = None
            self.on_source: Callable[[], None] = lambda: None
            self.source_wait: asyncio.Event | None = None
            self.source_started = asyncio.Event()
            self.source_cleaned = False
            self.age_gate = False
            self.wikidata_unavailable = False
            self.review_failure_languages: set[str] = set()
            self.steam_html = (
                '<!doctype html><html lang="en"><head>'
                '<link rel="canonical" href="https://store.steampowered.com/app/1145360/synthetic/">'
                '<meta property="og:url" content="https://store.steampowered.com/app/1145360/">'
                '</head><body><div class="apphub_AppName">Synthetic Quest</div>'
                '<div class="game_description_snippet">'
                "A synthetic tactical adventure.</div>"
                '<div id="game_area_description"><h2>About This Game</h2>'
                "<p>Explore a bounded synthetic world with tactical choices.</p></div>"
                "</body></html>"
            )

        async def observe(self, action: str) -> None:
            loop = asyncio.get_running_loop()
            if self.loop is None:
                self.loop = loop
            assert loop is self.loop
            self.calls.append(action)
            self.on_source()
            self.source_started.set()
            try:
                if self.source_wait is not None:
                    await self.source_wait.wait()
                await asyncio.sleep(0)
            finally:
                self.source_cleaned = True

        async def acquire(
            self, identifier: int | str, title_or_language: str | None = None
        ) -> Any:
            if isinstance(identifier, str):
                await self.observe("wikidata")
                if self.wikidata_unavailable:
                    raise WikidataGameProfileSourceError(
                        "source_upstream", "private upstream", 503
                    )
                return project_wikidata_game_profile(
                    wikidata_payload(title_or_language or "en"),
                    identifier,
                    title_or_language or "en",
                    retrieved_at=NOW,
                )
            if title_or_language is None:
                await self.observe("igdb")
                return project_igdb_game_profile(
                    igdb_payload(), identifier, retrieved_at=NOW
                )
            await self.observe("steam")
            if self.age_gate:
                raise SteamStoreProductPageError(
                    "source_age_gate_required", "private source", 409
                )
            return project_steam_store_html(
                self.steam_html,
                steam_app_id=identifier,
                expected_title=title_or_language,
                retrieved_at=NOW,
            )

        async def fetch_reviews(
            self,
            steam_app_id: int,
            language: SteamReviewLanguage,
            polarity: SteamReviewPolarity,
        ) -> SteamUserReviewsHttpResponse:
            await self.observe("review:" + language + ":" + polarity)
            if language in self.review_failure_languages:
                raise SteamUserReviewExpectedFailure("request_transport")
            reviews = [
                {
                    "language": language,
                    "review": (
                        "Synthetic sample describes clear tactical choices "
                        "and progression "
                        if language == "english"
                        else "合成样本描述清晰的战术选择与成长过程，仅供离线验证 "
                    )
                    + str(n),
                    "timestamp_created": 1_700_000_000 + n,
                    "timestamp_updated": 1_700_000_100 + n,
                    "voted_up": polarity == "positive",
                    "steam_purchase": True,
                    "received_for_free": False,
                    "written_during_early_access": False,
                    "author": {"steamid": "PRIVATE-REVIEW-AUTHOR"},
                    "recommendationid": "PRIVATE-RECOMMENDATION-" + str(n),
                }
                for n in range(4)
            ]
            body = json.dumps(
                {
                    "success": 1,
                    "reviews": reviews,
                    "query_summary": {"num_reviews": 4},
                    "cursor": "ignored",
                }
            ).encode()
            return SteamUserReviewsHttpResponse(
                200, "application/json; charset=utf-8", "identity", str(len(body)), body
            )

    class IgdbSource:
        def __init__(self, sources: SyntheticSources) -> None:
            self.sources = sources

        async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
            return cast(ProjectedIgdbGameProfile, await self.sources.acquire(igdb_id))

    class WikidataSource:
        def __init__(self, sources: SyntheticSources) -> None:
            self.sources = sources

        async def acquire(
            self, qid: str, requested_language: str
        ) -> ProjectedWikidataGameProfile:
            return cast(
                ProjectedWikidataGameProfile,
                await self.sources.acquire(qid, requested_language),
            )

    class SteamSource:
        def __init__(self, sources: SyntheticSources) -> None:
            self.sources = sources

        async def acquire(
            self, steam_app_id: int, expected_title: str
        ) -> SteamStoreProductPageProjectionV1:
            return cast(
                SteamStoreProductPageProjectionV1,
                await self.sources.acquire(steam_app_id, expected_title),
            )

    class SyntheticIdentityTransport:
        def __init__(self, sources: SyntheticSources) -> None:
            self.sources = sources

        async def acquire_app_token(
            self, client_id: str, client_secret: str, *, timeout_seconds: float
        ) -> IdentityHttpResponse:
            await self.sources.observe("identity_token")
            return self.response(
                {
                    "access_token": "synthetic-token",
                    "expires_in": 3600,
                    "token_type": "bearer",
                }
            )

        async def validate_app_token(
            self, token: str, *, timeout_seconds: float
        ) -> IdentityHttpResponse:
            await self.sources.observe("identity_validate")
            return self.response(
                {"client_id": "synthetic-client", "scopes": [], "expires_in": 3600}
            )

        async def query_games(
            self, client_id: str, token: str, query: str, *, timeout_seconds: float
        ) -> IdentityHttpResponse:
            await self.sources.observe("identity_igdb")
            # Identity search has a narrower wire contract than report collection.
            return self.response(
                [
                    {
                        "id": 1942,
                        "name": TITLE,
                        "slug": "synthetic-quest",
                        "game_type": {"type": "Main Game"},
                        "game_status": {"status": "Released"},
                        "platforms": [{"name": "PC"}],
                        "first_release_date": 1_700_000_000,
                    }
                ]
            )

        async def revoke_app_token(
            self, client_id: str, token: str, *, timeout_seconds: float
        ) -> IdentityHttpResponse:
            await self.sources.observe("identity_revoke")
            return IdentityHttpResponse(200, None, "0", b"")

        @staticmethod
        def response(value: Any) -> IdentityHttpResponse:
            body = json.dumps(value).encode()
            return IdentityHttpResponse(200, "application/json", str(len(body)), body)

        async def search_entities(
            self, game_name: str, language: str, *, timeout_seconds: float
        ) -> WikidataHttpResponse:
            await self.sources.observe("identity_wikidata")
            body = json.dumps(
                {
                    "search": [
                        {
                            "id": "Q42",
                            "label": TITLE,
                            "description": "synthetic video game",
                        }
                    ]
                }
            ).encode()
            return WikidataHttpResponse(
                200, "application/json", str(len(body)), False, body
            )

        async def get_match_entities(
            self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
        ) -> WikidataHttpResponse:
            await self.sources.observe("identity_enrichment")
            body = json.dumps(wikidata_payload(language)).encode()
            return WikidataHttpResponse(
                200, "application/json", str(len(body)), False, body
            )

    class Parsed:
        def __init__(self, parsed: BaseModel) -> None:
            self.output_parsed = parsed

    class SyntheticModel:
        def __init__(self) -> None:
            self.responses = self
            self.calls: list[str] = []
            self.threads: list[int] = []
            self.on_call: Callable[[], None] = lambda: None
            self.close_count = 0

        def close(self) -> None:
            require(active == 0)
            self.close_count += 1

        def parse(
            self,
            *,
            model: str,
            instructions: str,
            input: str,
            text_format: type[BaseModel],
            store: bool,
        ) -> Parsed:
            assert store is False
            self.threads.append(get_ident())
            self.on_call()
            value: dict[str, Any]
            if "primary_fact_ids" in text_format.model_fields:
                self.calls.append("selection")
                payload = json.loads(input.split("\n", 1)[1].rsplit("\n", 1)[0])
                ids = tuple(
                    item["fact_id"] for item in payload["primary_candidates"][:1]
                )
                assert ids
                value = {"primary_fact_ids": ids}
            else:
                self.calls.append("extraction")
                slots = text_format.model_fields["fact_slots"].annotation
                assert isinstance(slots, type) and issubclass(slots, BaseModel)
                drafts: dict[str, Any] = {name: () for name in slots.model_fields}
                payload = json.loads(input.split("\n", 1)[1].rsplit("\n", 1)[0])
                if "steam_short_product_positioning" in drafts:
                    segment = next(
                        segment
                        for source in payload["sources"]
                        if source["source_type"] == "steam_store_app_page"
                        for segment in source["segments"]
                        if "short_description" in segment["locator"]
                    )
                    drafts["steam_short_product_positioning"] = (
                        {
                            "fact_type": "product_positioning",
                            "subject": TITLE,
                            "statement": segment["text"],
                            "classification": "quotation_summary",
                            "source_references": (
                                {
                                    "source_id": segment["source_id"],
                                    "locator": segment["locator"],
                                },
                            ),
                        },
                    )
                value = {"fact_slots": drafts}
            return Parsed(text_format.model_validate(value))

    configured_inputs: dict[str, str] = {}
    configured_engines: list[Engine] = []
    configured_disposals: list[Engine] = []

    def configured_application(
        sources: SyntheticSources, model: SyntheticModel
    ) -> tuple[Any, Any]:
        from unittest.mock import patch

        from game_market_intel.api import bff_application_resources as composition
        from game_market_intel.api import protected_app
        from game_market_intel.sources.steam_store_transport import (
            SteamStoreHttpResponse,
        )
        from game_market_intel.sources.wikidata_game_profile import (
            WikidataGameProfileHttpResponse,
        )

        class SourceTransport(SyntheticIdentityTransport):
            async def query_games(
                self, client_id: str, token: str, query: str, *, timeout_seconds: float
            ) -> IdentityHttpResponse:
                if query.startswith("where id ="):
                    await sources.observe("igdb")
                    return self.response(igdb_payload())
                return await super().query_games(
                    client_id, token, query, timeout_seconds=timeout_seconds
                )

            async def get_entity(
                self, qid: str, language: str, *, timeout_seconds: float
            ) -> WikidataGameProfileHttpResponse:
                await sources.observe("wikidata")
                body = json.dumps(wikidata_payload(language)).encode()
                return WikidataGameProfileHttpResponse(
                    503 if sources.wikidata_unavailable else 200,
                    "application/json",
                    str(len(body)),
                    False,
                    body,
                )

            async def get_linked_item_labels(
                self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
            ) -> WikidataGameProfileHttpResponse:
                raise AssertionError("Synthetic entity has no linked labels.")

            async def fetch_product_page(self, app_id: int) -> SteamStoreHttpResponse:
                await sources.observe("steam")
                if sources.age_gate:
                    return SteamStoreHttpResponse(
                        302,
                        "text/html",
                        "identity",
                        "0",
                        b"",
                        (f"https://store.steampowered.com/agecheck/app/{app_id}/",),
                    )
                body = sources.steam_html.encode()
                return SteamStoreHttpResponse(
                    200, "text/html; charset=utf-8", "identity", str(len(body)), body
                )

        def application_engine(url: URL) -> Engine:
            selected = create_postgresql_engine(url)
            configured_engines.append(selected)
            dispose = selected.dispose

            def observed_dispose() -> None:
                require(active == 0)
                configured_disposals.append(selected)
                dispose()

            composition_patches.enter_context(
                patch.object(selected, "dispose", observed_dispose)
            )
            return selected

        if not configured_inputs:

            def rotating() -> str:
                return json.dumps(
                    {
                        "active": {
                            "key_id": "g18g",
                            "key": b64(secrets.token_bytes(32)),
                        },
                        "retiring": [],
                    }
                )

            configured_inputs.update(
                {
                    "GMI_BFF_MODE": "auth0",
                    "GMI_BFF_EXPECTED_ORIGIN": origin,
                    "GMI_BFF_ISSUER": issuer,
                    "GMI_BFF_CLIENT_ID": client_id,
                    "GMI_BFF_CALLBACK_URI": origin + "/api/v1/auth/callback",
                    "GMI_BFF_CONNECTION_ID": "report-connection",
                    "GMI_BFF_CONNECTION_NAME": "Synthetic-Database",
                    "GMI_BFF_C1_CLAIM": claim_name,
                    "GMI_BFF_OIDC_ORIGINS": json.dumps([issuer]),
                    "GMI_BFF_LOGIN_CLIENT_SECRET": secret,
                    "GMI_BFF_SESSION_KEYS": rotating(),
                    "GMI_BFF_CSRF_KEYS": rotating(),
                    "GMI_BFF_PKCE_KEYS": rotating(),
                    "GMI_BFF_TRANSACTION_KEYS": json.dumps(
                        {
                            "active": {
                                "bundle_key_id": "g18g0001",
                                "handle_key": b64(secrets.token_bytes(32)),
                                "state_key": b64(secrets.token_bytes(32)),
                                "nonce_key": b64(secrets.token_bytes(32)),
                            },
                            "retiring": [],
                        }
                    ),
                    "GMI_BFF_AUTH_MUTATION_KEYS": json.dumps(
                        {
                            "current": {
                                "key_id": "g18g",
                                "key": b64(secrets.token_bytes(32)),
                                "effective_from": (now - timedelta(days=1))
                                .isoformat()
                                .replace("+00:00", "Z"),
                            },
                            "historical": [],
                        }
                    ),
                    "GMI_BFF_IGDB_CLIENT_ID": "synthetic-client",
                    "GMI_BFF_IGDB_CLIENT_SECRET": "synthetic-secret",
                    "GMI_BFF_OPENAI_API_KEY": "synthetic-only",
                    "GMI_BFF_REPORT_MODEL": "synthetic-model",
                }
            )
            for field, selected in (
                ("AUTHENTICATED", runtime.authenticated_engine),
                ("PREAUTH", runtime.pre_auth_engine),
                ("AUTH", runtime.auth_engine),
            ):
                configured_inputs[f"GMI_BFF_{field}_DATABASE_URL"] = (
                    selected.url.update_query_dict(
                        {
                            "sslmode": "disable",
                            "connect_timeout": "5",
                        }
                    ).render_as_string(hide_password=False)
                )
            # Reuse the historical observer around actual, newly composed PG UoWs.
            # No result, owner binding, repository or SQL operation is substituted.
            composition_patches.enter_context(
                patch.object(
                    composition,
                    "PostgresqlAuthenticatedPersistenceUnitOfWork",
                    lambda factory, *, owner_user_id: Unit(
                        PostgresqlAuthenticatedPersistenceUnitOfWork(
                            factory, owner_user_id=owner_user_id
                        ),
                        owner_user_id,
                    ),
                )
            )
            composition_patches.enter_context(
                patch.object(
                    composition,
                    "PostgresqlPreAuthPersistenceUnitOfWork",
                    lambda factory: Unit(
                        PostgresqlPreAuthPersistenceUnitOfWork(factory)
                    ),
                )
            )
            composition_patches.enter_context(
                patch.object(
                    composition,
                    "PostgresqlAuthPersistenceUnitOfWork",
                    lambda factory: Unit(PostgresqlAuthPersistenceUnitOfWork(factory)),
                )
            )

        factories = composition.BffApplicationFactories(
            engine=application_engine,
            oidc_transport=Provider,
            igdb_transport=lambda: SourceTransport(sources),
            wikidata_identity=lambda: SourceTransport(sources),
            wikidata_profile=lambda: SourceTransport(sources),
            steam_transport=lambda: SourceTransport(sources),
            reviews_transport=lambda: sources,
            model_client=lambda _: model,
            utc_clock=utc_clock,
            monotonic_clock=research_clock,
        )
        owners_created: list[composition.BffApplicationResources] = []

        def observe_owner(*args: Any) -> composition.BffApplicationResources:
            owner = composition.BffApplicationResources(*args)
            owners_created.append(owner)
            return owner

        # Observe construction; the factory still receives the actual resource owner.
        with patch.object(protected_app, "BffApplicationResources", observe_owner):
            if web_bundle_root is None:
                app = protected_app.create_protected_app(
                    configured_inputs, factories=factories
                )
            else:
                from game_market_intel.api.protected_web_app import (
                    create_protected_web_app,
                )

                app = create_protected_web_app(
                    {**configured_inputs, "GMI_WEB_BUNDLE_ROOT": str(web_bundle_root)},
                    factories=factories,
                )
        require(len(owners_created) == 1)
        return app, owners_created[0]

    def research_dependencies(
        sources: SyntheticSources, model: SyntheticModel
    ) -> dict[str, Any]:
        """Historical explicit builder matrix retains its existing dependencies."""
        transport = SyntheticIdentityTransport(sources)
        settings_values: dict[str, Any] = {
            "_env_file": None,
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "OPENAI_API_KEY": "synthetic-only",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "synthetic-model",
        }
        return dict(
            settings=AppSettings(**settings_values),
            identity_service=GameIdentityMatchService(
                IdentityResolverService(
                    transport,
                    IdentityCredentials("synthetic-client", "synthetic-secret"),
                ),
                WikidataIdentityService(transport),
            ),
            igdb_source_service=IgdbSource(sources),
            wikidata_source_service=WikidataSource(sources),
            steam_source_service=SteamSource(sources),
            review_source_service=SteamUserReviewsService(
                sources, utc_clock=lambda: NOW
            ),
            monotonic_clock=research_clock,
            openai_client=model,
        )

    def selected_request(
        family: DirectFamily, *, language: str = "en"
    ) -> dict[str, Any]:
        if family == "igdb":
            return {
                "igdb_id": 1942,
                "selected_title": TITLE,
                "research_object_revision": 1,
            }
        if family in ("steam", "feedback"):
            return {
                "igdb_id": 1942,
                "selected_title": TITLE,
                "research_object_revision": 1,
                "steam_app_id": 1145360,
                "steam_expected_title": TITLE,
            }
        if family == "wikidata":
            return {
                "wikidata_qid": "Q42",
                "selected_title": TITLE,
                "selected_match_id": "gim-0123456789ab",
                "aggregation_revision": "agr-0123456789ab",
                "selection_revision": 1,
                "requested_language": language,
            }
        records = ["pir-0123456789ab", "pir-abcdef012345"]
        aggregation = "agr-0123456789ab"
        payload = {
            "schema": "g11a-match-v1",
            "aggregation_revision": aggregation,
            "classification": "possible_match",
            "member_record_ids": sorted(records),
        }
        match_id = (
            "gim-"
            + hashlib.sha256(
                json.dumps(
                    payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode()
            ).hexdigest()[:12]
        )
        return {
            "selected_match_id": match_id,
            "selected_title": TITLE,
            "match_classification": "possible_match",
            "aggregation_revision": aggregation,
            "selection_revision": 1,
            "requested_language": language,
            "member_source_references": [
                {
                    "provider": "wikidata",
                    "record_id": records[0],
                    "provider_record_id": "Q42",
                    "selected_record_title": TITLE,
                },
                {
                    "provider": "igdb",
                    "record_id": records[1],
                    "provider_record_id": 1942,
                    "selected_record_title": TITLE,
                },
            ],
        }

    async def run() -> None:
        nonlocal cases, fault, now
        sources, model = SyntheticSources(), SyntheticModel()
        sources.on_source = lambda: require(active == 0)
        model.on_call = lambda: require(active == 0)
        research_closed = False

        @asynccontextmanager
        async def research_resources(
            history: BffReportHistoryRuntime,
        ) -> AsyncIterator[BffDirectResearchRuntime]:
            nonlocal research_closed
            direct = build_direct_research_runtime(
                history, **research_dependencies(sources, model)
            )
            try:
                yield direct
            finally:
                require(active == 0)
                await direct.aclose()
                research_closed = True

        app = create_report_bff_app(
            configuration,
            runtime_factory=resources,
            research_runtime_factory=research_resources,
        )
        require(sum(len(methods) for methods in app.openapi()["paths"].values()) == 19)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url=origin,
                follow_redirects=False,
            ) as client:
                credentials: list[tuple[UUID, str, str]] = []
                for subject in ("g18d-owner-a", "g18d-owner-b"):
                    client.cookies.clear()
                    started = await client.post(
                        "/api/v1/auth/sign-up", headers=headers, json={}
                    )
                    require(started.status_code == 200)
                    values = dict(
                        parse_qsl(
                            urlsplit(started.json()["data"]["authorization_url"]).query
                        )
                    )
                    code = secrets.token_urlsafe(24)
                    codes[code] = {**values, "subject": subject}
                    response = await client.get(
                        "/api/v1/auth/callback?"
                        + urlencode({"state": values["state"], "code": code}),
                        headers=navigation,
                    )
                    require(response.status_code == 303)
                    bootstrap = await client.get("/api/v1/session", headers=headers)
                    require(bootstrap.status_code == 200)
                    data = bootstrap.json()["data"]
                    with engine.connect() as connection:
                        owner = connection.scalar(
                            select(ApplicationSessionRow.user_id).where(
                                ApplicationSessionRow.session_id
                                == UUID(data["session"]["session_id"])
                            )
                        )
                    require(type(owner) is UUID)
                    owners.append(cast(UUID, owner))
                    credentials.append(
                        (
                            cast(UUID, owner),
                            str(client.cookies[cookie]),
                            data["csrf_token"],
                        )
                    )
                    cases += 1
                client.cookies.clear()
                paths = dict(
                    zip(
                        ("search", *FAMILIES),
                        (path for _, path in DIRECT_RESEARCH_OPERATIONS),
                        strict=True,
                    )
                )
                owner_a, wire_a, csrf_a = credentials[0]
                owner_b, wire_b, csrf_b = credentials[1]
                a = {**headers, "Cookie": cookie + "=" + wire_a, "X-GMI-CSRF": csrf_a}
                b = {**headers, "Cookie": cookie + "=" + wire_b, "X-GMI-CSRF": csrf_b}
                search = await client.post(
                    paths["search"], headers=a, json={"game_name": TITLE}
                )
                require(
                    search.status_code == 200 and search.json()["data"]["matches"] != []
                )
                require(
                    {
                        (item["provider"], item["status"], item["record_count"])
                        for item in search.json()["data"]["provider_statuses"]
                    }
                    == {("igdb", "completed", 1), ("wikidata", "completed", 1)}
                )
                require(
                    {
                        (item["provider"], item["provider_record_id"])
                        for item in search.json()["data"]["provider_records"]
                    }
                    == {("igdb", 1942), ("wikidata", "Q42")}
                )
                require(
                    sources.calls.count("identity_igdb") == 1
                    and sources.calls.count("identity_wikidata") == 1
                )
                cases += 1
                created_a: list[str] = []
                generated_b = ""
                for family, selected_headers, owner in [
                    *((family, a, owner_a) for family in FAMILIES),
                    ("igdb", b, owner_b),
                    ("wikidata", a, owner_a),
                ]:
                    now += timedelta(seconds=1)
                    before = len(model.calls), len(report_actions)
                    response = await client.post(
                        paths[family],
                        headers=selected_headers,
                        json=selected_request(family, language="zh-Hans"),
                    )
                    require(response.status_code == 200)
                    data = response.json()["data"]
                    require(data["history_capture"]["status"] == "saved")
                    identifier = data["history_capture"]["report_id"]
                    require(
                        len(model.calls) == before[0] + 2
                        and len(report_actions) == before[1] + 1
                    )
                    require(report_actions[-1] == ("stage_publication", owner))
                    if owner == owner_a:
                        created_a.append(identifier)
                    else:
                        generated_b = identifier
                    with engine.connect() as connection:
                        rows = (
                            connection.execute(
                                select(AutomaticReportArtifactRow).where(
                                    AutomaticReportArtifactRow.owner_user_id == owner,
                                    AutomaticReportArtifactRow.report_id == identifier,
                                )
                            )
                            .mappings()
                            .all()
                        )
                    require(len(rows) == 2)
                    detail = await client.get(
                        data["history_capture"]["detail_path"], headers=selected_headers
                    )
                    require(detail.status_code == 200)
                    details = detail.json()["data"]
                    require(
                        details["metadata_version"] == 2
                        and details["lineage_version"] == 2
                    )
                    require(
                        details["refinement_kind"] == "initial"
                        and details["summary"]["generation_number"] == 0
                    )
                    for kind in ("markdown", "json"):
                        artifact = details["artifacts"][kind]
                        downloaded = await client.get(
                            artifact["download_path"], headers=selected_headers
                        )
                        require(downloaded.status_code == 200)
                        require(artifact["byte_count"] == len(downloaded.content))
                        require(
                            artifact["sha256"]
                            == hashlib.sha256(downloaded.content).hexdigest()
                        )
                        require(
                            downloaded.headers["content-length"]
                            == str(len(downloaded.content))
                        )
                        require(downloaded.headers["cache-control"] == "no-store")
                        row = next(row for row in rows if row["artifact_kind"] == kind)
                        require(bytes(row["content"]) == downloaded.content)
                        if kind == "markdown":
                            require(
                                data["result"]["rendered_markdown"].encode()
                                == downloaded.content
                            )
                        else:
                            require(
                                data["result"]["json_export"]
                                == json.loads(downloaded.content)
                            )
                    require(
                        "regeneration_descriptor" not in response.text
                        and "PRIVATE-REVIEW" not in response.text
                    )
                    cases += 1
                listed_a = await client.get("/api/v1/reports", headers=a)
                listed_b = await client.get("/api/v1/reports", headers=b)
                require(len(listed_a.json()["data"]["reports"]) == 5)
                require(len(listed_b.json()["data"]["reports"]) == 1)
                require(
                    (
                        await client.get("/api/v1/reports/" + created_a[0], headers=a)
                    ).status_code
                    == 404
                )
                require(
                    (
                        await client.get("/api/v1/reports/" + generated_b, headers=b)
                    ).status_code
                    == 200
                )
                cases += 1
                for suffix in ("", "/artifacts/markdown", "/artifacts/json"):
                    require(
                        (
                            await client.get(
                                "/api/v1/reports/" + generated_b + suffix, headers=a
                            )
                        ).status_code
                        == 404
                    )
                    cases += 1
                for point, capture_status, durable in (
                    ("operation", "save_unavailable", False),
                    ("commit_before", "commit_uncertain", False),
                    ("commit_after", "commit_uncertain", True),
                    ("close", "committed_response_unavailable", True),
                ):
                    # Seven completed admissions above plus these four span a new
                    # synthetic monotonic window without changing production budgets.
                    research_now[0] += 61.0
                    fault = point
                    before = len(model.calls), len(report_actions)
                    response = await client.post(
                        paths["igdb"], headers=a, json=selected_request("igdb")
                    )
                    fault = None
                    require(response.status_code == 200)
                    capture = response.json()["data"]["history_capture"]
                    require(
                        capture["status"] == capture_status
                        and capture["detail_path"] is None
                    )
                    require(
                        len(model.calls) == before[0] + 2
                        and len(report_actions) == before[1] + 1
                    )
                    with engine.connect() as connection:
                        count = connection.scalar(
                            select(func.count())
                            .select_from(AutomaticReportRow)
                            .where(
                                AutomaticReportRow.owner_user_id == owner_a,
                                AutomaticReportRow.report_id == capture["report_id"],
                            )
                        )
                    require(bool(count) is durable)
                    cases += 1
                source_count, model_count, publication_count = (
                    len(sources.calls),
                    len(model.calls),
                    len(report_actions),
                )
                for path in paths.values():
                    denied = await client.post(
                        path, headers={**a, "X-GMI-CSRF": "invalid"}, json={}
                    )
                    require(denied.status_code == 403)
                    cases += 1
                require(
                    (len(sources.calls), len(model.calls), len(report_actions))
                    == (source_count, model_count, publication_count)
                )
                logged_out = await client.post(
                    "/api/v1/auth/logout", headers=a, json={}
                )
                require(logged_out.status_code == 200)
                denied = await client.post(
                    paths["igdb"], headers=a, json=selected_request("igdb")
                )
                require(denied.status_code == 401 and denied.json()["data"] is None)
                require(
                    (len(sources.calls), len(model.calls), len(report_actions))
                    == (source_count, model_count, publication_count)
                )
                cases += 1
                require(calls.count("/oauth/token") == 2)
                require(model.calls == ["extraction", "selection"] * 11)
                require(all(thread != get_ident() for thread in model.threads))
                require(active == 0)
                for identifier in range(1, serial + 1):
                    require(
                        len(
                            {thread for item, _, thread in events if item == identifier}
                        )
                        == 1
                    )
        require(research_closed and closed)
        research_observations[:] = [len(sources.calls), len(model.calls)]

    async def run_continuations() -> None:
        nonlocal cases, fault, now, before_publication
        from game_market_intel.api.bff_report_continuation_http import (
            CONTINUATION_OPERATIONS,
        )
        from game_market_intel.api.bff_report_continuation_runtime import (
            BffReportContinuationRuntime,
            build_report_continuation_runtime,
        )
        from game_market_intel.services.steam_browser_handoff import (
            CAPTURE_METHOD,
            CAPTURE_PROTOCOL,
        )

        sources, model = SyntheticSources(), SyntheticModel()
        sources.on_source = lambda: require(active == 0)
        model.on_call = lambda: require(active == 0)
        direct_holder: list[BffDirectResearchRuntime] = []
        continuation_holder: list[BffReportContinuationRuntime] = []
        lifecycle: list[str] = []

        @asynccontextmanager
        async def research_resources(
            history: BffReportHistoryRuntime,
        ) -> AsyncIterator[BffDirectResearchRuntime]:
            direct = build_direct_research_runtime(
                history, **research_dependencies(sources, model)
            )
            direct_holder.append(direct)
            try:
                yield direct
            finally:
                require(active == 0)
                await direct.aclose()
                lifecycle.append("direct")

        @asynccontextmanager
        async def continuation_resources(
            direct: BffDirectResearchRuntime,
        ) -> AsyncIterator[BffReportContinuationRuntime]:
            continuation = build_report_continuation_runtime(
                direct, monotonic_clock=research_clock, utc_clock=utc_clock
            )
            continuation_holder.append(continuation)
            try:
                yield continuation
            finally:
                require(active == 0)
                await continuation.aclose()
                lifecycle.append("continuation")

        application_owner: Any = None
        if configured:
            app, application_owner = configured_application(sources, model)
        else:
            app = create_report_bff_app(
                configuration,
                runtime_factory=resources,
                research_runtime_factory=research_resources,
                continuation_runtime_factory=continuation_resources,
            )
        require(sum(len(methods) for methods in app.openapi()["paths"].values()) == 28)
        if native_g18f:
            from tools.verification.g18f_protected_workflow import serve_native

            try:
                await serve_native(
                    app, codes, sources, research_now, web_bundle_root=web_bundle_root
                )
            finally:
                with engine.connect() as connection:
                    owners.extend(connection.scalars(select(UserRow.user_id)).all())
            if configured:
                require(application_owner._history is None)
                require(application_owner._direct is None)
                require(len(configured_engines) == 3)
                require(configured_disposals == list(reversed(configured_engines)))
                require(model.close_count == 1 and closed)
            else:
                require(lifecycle == ["continuation", "direct"] and closed)
                require(not continuation_holder[0].registry._records)
            research_observations[:] = [len(sources.calls), len(model.calls)]
            return
        paths = dict(
            zip(
                ("search", *FAMILIES),
                (path for _, path in DIRECT_RESEARCH_OPERATIONS),
                strict=True,
            )
        )
        store, feedback, create, execute, regen_store, regen_feedback = (
            path for _, path in CONTINUATION_OPERATIONS
        )

        def submission(pair: dict[str, Any]) -> dict[str, Any]:
            return dict(
                selected_request("steam"),
                handoff_stage="submit",
                **{
                    name: pair[name]
                    for name in ("pairing_id", "pairing_token", "bridge_nonce")
                },
                capture_method=CAPTURE_METHOD,
                capture_protocol=CAPTURE_PROTOCOL,
                page_url="https://store.steampowered.com/app/1145360/",
                page_html=sources.steam_html.replace(
                    "<!doctype html>", "<!DOCTYPE html>"
                ),
            )

        def publications() -> int:
            return sum(action == "stage_publication" for action, _ in report_actions)

        async with app.router.lifespan_context(app):
            if configured:
                direct = application_owner._direct
                require(type(direct) is BffDirectResearchRuntime)
                direct_holder.append(direct)
                configured_registry = direct.continuations
                require(configured_registry is not None)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url=origin,
                follow_redirects=False,
            ) as client:
                if web_bundle_root is not None:
                    from game_market_intel.api.web_bundle import load_protected_bundle

                    for name, admitted in load_protected_bundle(
                        web_bundle_root
                    ).items():
                        path = "/" if name == "index.html" else "/" + name
                        public = await client.get(path)
                        require(public.status_code == 200)
                        require(public.content == admitted.content)
                        require("set-cookie" not in public.headers)
                        head = await client.head(path)
                        require(head.status_code == 200 and not head.content)
                        require(
                            head.headers["content-length"] == str(len(admitted.content))
                        )
                    require(
                        (await client.get("/gmi-web-bundle.json")).status_code == 404
                    )
                    cases += 1

                async def login(
                    subject: str, returning: bool = False
                ) -> tuple[UUID, dict[str, str]]:
                    nonlocal cases
                    client.cookies.clear()
                    started = await client.post(
                        "/api/v1/auth/" + ("sign-in" if returning else "sign-up"),
                        headers=headers,
                        json={},
                    )
                    require(started.status_code == 200)
                    values = dict(
                        parse_qsl(
                            urlsplit(started.json()["data"]["authorization_url"]).query
                        )
                    )
                    code = secrets.token_urlsafe(24)
                    codes[code] = {**values, "subject": subject}
                    callback = await client.get(
                        "/api/v1/auth/callback?"
                        + urlencode({"state": values["state"], "code": code}),
                        headers=navigation,
                    )
                    require(callback.status_code == 303)
                    bootstrap = await client.get("/api/v1/session", headers=headers)
                    require(bootstrap.status_code == 200)
                    data = bootstrap.json()["data"]
                    with engine.connect() as connection:
                        owner = connection.scalar(
                            select(ApplicationSessionRow.user_id).where(
                                ApplicationSessionRow.session_id
                                == UUID(data["session"]["session_id"])
                            )
                        )
                    require(type(owner) is UUID)
                    selected_owner = cast(UUID, owner)
                    owners.append(selected_owner)
                    wire = str(client.cookies[cookie])
                    client.cookies.clear()
                    cases += 1
                    return selected_owner, dict(
                        headers,
                        Cookie=cookie + "=" + wire,
                        **{"X-GMI-CSRF": data["csrf_token"]},
                    )

                owner_a, a = await login("g18e-owner-a")
                owner_b, b = await login("g18e-owner-b")
                owner_again, a2 = await login("g18e-owner-a", True)
                require(owner_a == owner_again and owner_a != owner_b)
                require(a["Cookie"] != a2["Cookie"])
                if configured:
                    search = await client.post(
                        paths["search"], headers=a, json={"game_name": TITLE}
                    )
                    require(search.status_code == 200)
                    require(bool(search.json()["data"]["matches"]))
                    require(
                        {
                            (item["provider"], item["status"], item["record_count"])
                            for item in search.json()["data"]["provider_statuses"]
                        }
                        == {("igdb", "completed", 1), ("wikidata", "completed", 1)}
                    )
                    cases += 1

                async def generate_parent(
                    family: DirectFamily, browser: bool
                ) -> dict[str, Any]:
                    nonlocal cases, now
                    research_now[0] += 61.0
                    now += timedelta(seconds=1)
                    sources.age_gate = browser
                    response = await client.post(
                        paths[family], headers=a, json=selected_request(family)
                    )
                    if browser:
                        require(response.status_code == 409)
                        require(
                            response.json()["errors"][0]["code"]
                            == "source_age_gate_required"
                        )
                        page_path = store if family == "steam" else feedback
                        begin = dict(selected_request(family), handoff_stage="begin")
                        before = len(sources.calls), len(model.calls), publications()
                        for other in (a2, b):
                            denied = await client.post(
                                page_path, headers=other, json=begin
                            )
                            require(denied.status_code == 409)
                            cases += 1
                        require(
                            (len(sources.calls), len(model.calls), publications())
                            == before
                        )
                        paired = await client.post(page_path, headers=a, json=begin)
                        require(paired.status_code == 200)
                        body = submission(paired.json()["data"])
                        for other in (a2, b):
                            denied = await client.post(
                                page_path, headers=other, json=body
                            )
                            require(denied.status_code == 409)
                            cases += 1
                        response = await client.post(page_path, headers=a, json=body)
                    require(response.status_code == 200)
                    data: dict[str, Any] = response.json()["data"]
                    require(data["history_capture"]["status"] == "saved")
                    return data

                async def new_intent(identifier: str) -> str:
                    response = await client.post(
                        create.replace("{report_id}", identifier), headers=a, json={}
                    )
                    require(response.status_code == 200)
                    require(
                        "regeneration_descriptor" not in response.text
                        and str(owner_a) not in response.text
                    )
                    return str(response.json()["data"]["regeneration_intent_id"])

                async def verify_bytes(data: dict[str, Any]) -> dict[str, Any]:
                    identifier = data["history_capture"]["report_id"]
                    detail = await client.get(
                        "/api/v1/reports/" + identifier, headers=a
                    )
                    require(detail.status_code == 200)
                    value: dict[str, Any] = detail.json()["data"]
                    with engine.connect() as connection:
                        artifacts = (
                            connection.execute(
                                select(AutomaticReportArtifactRow).where(
                                    AutomaticReportArtifactRow.owner_user_id == owner_a,
                                    AutomaticReportArtifactRow.report_id == identifier,
                                )
                            )
                            .mappings()
                            .all()
                        )
                    require(len(artifacts) == 2)
                    for kind in ("markdown", "json"):
                        reference = value["artifacts"][kind]
                        downloaded = await client.get(
                            reference["download_path"], headers=a
                        )
                        require(downloaded.status_code == 200)
                        stored = next(
                            row for row in artifacts if row["artifact_kind"] == kind
                        )
                        require(downloaded.content == bytes(stored["content"]))
                        require(
                            hashlib.sha256(downloaded.content).hexdigest()
                            == reference["sha256"]
                        )
                        if kind == "markdown":
                            require(
                                data["result"]["rendered_markdown"].encode()
                                == downloaded.content
                            )
                        else:
                            require(
                                data["result"]["json_export"]
                                == json.loads(downloaded.content)
                            )
                    require("PRIVATE-REVIEW" not in detail.text)
                    return value

                for family, browser in [
                    *((family, False) for family in FAMILIES),
                    ("steam", True),
                    ("feedback", True),
                ]:
                    parent = await generate_parent(family, browser)
                    parent_id = parent["history_capture"]["report_id"]
                    await verify_bytes(parent)
                    intent = await new_intent(parent_id)
                    before = len(model.calls), publications()
                    request = {"regeneration_intent_id": intent}
                    for other in (a2, b):
                        denied = await client.post(execute, headers=other, json=request)
                        require(denied.status_code == 409)
                    require((len(model.calls), publications()) == before)
                    if browser:
                        child_path = (
                            regen_store if family == "steam" else regen_feedback
                        )
                        denied = await client.post(execute, headers=a, json=request)
                        require(denied.status_code == 409)
                        paired = await client.post(
                            child_path,
                            headers=a,
                            json=dict(request, handoff_stage="begin"),
                        )
                        require(paired.status_code == 200)
                        request = submission(paired.json()["data"])
                        wrong = await client.post(
                            store if family == "steam" else feedback,
                            headers=a,
                            json=request,
                        )
                        require(wrong.status_code == 409)
                    else:
                        child_path = execute
                    sources.age_gate = False
                    now += timedelta(seconds=1)
                    child_response = await client.post(
                        child_path, headers=a, json=request
                    )
                    require(child_response.status_code == 200)
                    child = child_response.json()["data"]
                    require(child["history_capture"]["status"] == "saved")
                    require(
                        len(model.calls) == before[0] + 2
                        and publications() == before[1] + 1
                    )
                    detail = await verify_bytes(child)
                    child_id = child["history_capture"]["report_id"]
                    require(detail["summary"]["parent_report_id"] == parent_id)
                    require(detail["summary"]["root_report_id"] == parent_id)
                    require(detail["summary"]["generation_number"] == 1)
                    require(detail["refinement_kind"] == "rerun_same_scope")
                    with engine.connect() as connection:
                        rows = (
                            connection.execute(
                                select(AutomaticReportRow).where(
                                    AutomaticReportRow.owner_user_id == owner_a,
                                    AutomaticReportRow.report_id.in_(
                                        (parent_id, child_id)
                                    ),
                                )
                            )
                            .mappings()
                            .all()
                        )
                    require(len(rows) == 2)
                    require(rows[0]["scope_sha256"] == rows[1]["scope_sha256"])
                    require(
                        rows[0]["regeneration_descriptor"]
                        == rows[1]["regeneration_descriptor"]
                    )
                    require(rows[0]["operation"] == rows[1]["operation"])
                    replay = await client.post(child_path, headers=a, json=request)
                    require(
                        replay.status_code == 409 and len(model.calls) == before[0] + 2
                    )
                    deleted = await client.request(
                        "DELETE", "/api/v1/reports/" + parent_id, headers=a, json={}
                    )
                    require(deleted.status_code == 200)
                    require(
                        (
                            await client.get("/api/v1/reports/" + child_id, headers=a)
                        ).status_code
                        == 200
                    )
                    require(
                        (
                            await client.get("/api/v1/reports/" + child_id, headers=b)
                        ).status_code
                        == 404
                    )
                    cases += 1

                # A real direct-parent age gate terminates the claimed direct intent.
                parent = await generate_parent("steam", False)
                parent_id = parent["history_capture"]["report_id"]
                intent = await new_intent(parent_id)
                sources.age_gate = True
                before = len(model.calls), publications()
                gated = await client.post(
                    execute, headers=a, json={"regeneration_intent_id": intent}
                )
                require(gated.status_code == 409)
                require((len(model.calls), publications()) == before)
                require(
                    (
                        await client.post(
                            store,
                            headers=a,
                            json=dict(selected_request("steam"), handoff_stage="begin"),
                        )
                    ).status_code
                    == 409
                )
                require(
                    (
                        await client.post(
                            execute, headers=a, json={"regeneration_intent_id": intent}
                        )
                    ).status_code
                    == 409
                )
                cases += 1

                for point in (
                    "after_create",
                    "during_source",
                    "before_locked_publication",
                ):
                    parent = await generate_parent("igdb", False)
                    parent_id = parent["history_capture"]["report_id"]
                    intent = await new_intent(parent_id)
                    history = direct_holder[0].history

                    def retire() -> None:
                        history.reports.delete(owner_a, parent_id)

                    if point == "after_create":
                        deleted = await client.request(
                            "DELETE", "/api/v1/reports/" + parent_id, headers=a, json={}
                        )
                        require(deleted.status_code == 200)
                    elif point == "during_source":

                        def retire_source() -> None:
                            require(active == 0)
                            retire()
                            sources.on_source = lambda: require(active == 0)

                        sources.on_source = retire_source
                    else:

                        def retire_before_publication(
                            owner: UUID, prepared: Any
                        ) -> None:
                            nonlocal before_publication
                            require(
                                owner == owner_a
                                and prepared.parent_report_id == parent_id
                            )
                            before_publication = no_publication_hook
                            retire()

                        before_publication = retire_before_publication
                    before_publication_count = publications()
                    rejected = await client.post(
                        execute, headers=a, json={"regeneration_intent_id": intent}
                    )
                    require(rejected.status_code == 409)
                    require(
                        (
                            await client.post(
                                execute,
                                headers=a,
                                json={"regeneration_intent_id": intent},
                            )
                        ).status_code
                        == 409
                    )
                    with engine.connect() as connection:
                        children = connection.scalar(
                            select(func.count())
                            .select_from(AutomaticReportRow)
                            .where(
                                AutomaticReportRow.owner_user_id == owner_a,
                                AutomaticReportRow.parent_report_id == parent_id,
                            )
                        )
                    require(children == 0)
                    require(
                        publications()
                        == before_publication_count
                        + (1 if point == "before_locked_publication" else 0)
                    )
                    cases += 1

                for point, status, durable in (
                    ("operation", "save_unavailable", False),
                    ("commit_before", "commit_uncertain", False),
                    ("commit_after", "commit_uncertain", True),
                    ("close", "committed_response_unavailable", True),
                ):
                    parent = await generate_parent("igdb", False)
                    parent_id = parent["history_capture"]["report_id"]
                    intent = await new_intent(parent_id)
                    fault = point
                    before = len(model.calls), publications()
                    response = await client.post(
                        execute, headers=a, json={"regeneration_intent_id": intent}
                    )
                    fault = None
                    require(response.status_code == 200)
                    capture = response.json()["data"]["history_capture"]
                    require(
                        capture["status"] == status and capture["detail_path"] is None
                    )
                    require(
                        len(model.calls) == before[0] + 2
                        and publications() == before[1] + 1
                    )
                    with engine.connect() as connection:
                        count = connection.scalar(
                            select(func.count())
                            .select_from(AutomaticReportRow)
                            .where(
                                AutomaticReportRow.owner_user_id == owner_a,
                                AutomaticReportRow.report_id == capture["report_id"],
                            )
                        )
                    require(bool(count) is durable)
                    require(
                        (
                            await client.post(
                                execute,
                                headers=a,
                                json={"regeneration_intent_id": intent},
                            )
                        ).status_code
                        == 409
                    )
                    cases += 1

                parent = await generate_parent("igdb", False)
                intent = await new_intent(parent["history_capture"]["report_id"])
                restart_intent = ""
                if configured:
                    pending_restart = await client.post(
                        create.replace(
                            "{report_id}", parent["history_capture"]["report_id"]
                        ),
                        headers=a2,
                        json={},
                    )
                    require(pending_restart.status_code == 200)
                    restart_intent = pending_restart.json()["data"][
                        "regeneration_intent_id"
                    ]
                    listed = await client.get("/api/v1/reports", headers=a)
                    require(len(listed.json()["data"]["reports"]) == 5)
                    cases += 1
                before_logout = len(sources.calls), len(model.calls), publications()
                logged_out = await client.post(
                    "/api/v1/auth/logout", headers=a, json={}
                )
                require(logged_out.status_code == 200)
                require(
                    (
                        await client.post(
                            execute, headers=a, json={"regeneration_intent_id": intent}
                        )
                    ).status_code
                    == 401
                )
                require(
                    (
                        await client.post(
                            execute, headers=a2, json={"regeneration_intent_id": intent}
                        )
                    ).status_code
                    == 409
                )
                require(
                    (len(sources.calls), len(model.calls), publications())
                    == before_logout
                )
                cases += 1
                require(calls.count("/oauth/token") == 3)
                require(all(thread != get_ident() for thread in model.threads))
                require(active == 0)
                for identifier in range(1, serial + 1):
                    require(
                        len(
                            {thread for item, _, thread in events if item == identifier}
                        )
                        == 1
                    )
        require(closed)
        if configured:
            require(not configured_registry._records)
            require(model.close_count == 1)
            require(configured_disposals == list(reversed(configured_engines)))
            require(
                application_owner._history is None and application_owner._direct is None
            )
            restarted_model = SyntheticModel()
            restarted, restarted_owner = configured_application(
                SyntheticSources(), restarted_model
            )
            require(restarted_owner is not application_owner)
            async with restarted.router.lifespan_context(restarted):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(restarted), base_url=origin
                ) as client:
                    bootstrap = await client.get("/api/v1/session", headers=a2)
                    require(bootstrap.status_code == 200)
                    require(not restarted_owner._direct.continuations._records)
                    lost = await client.post(
                        execute,
                        headers=a2,
                        json={"regeneration_intent_id": restart_intent},
                    )
                    require(lost.status_code == 409)
                    require(not restarted_model.calls)
                    cases += 1
            require(restarted_model.close_count == 1)
            require(len(configured_engines) == len(configured_disposals) == 6)
            require(set(configured_engines) == set(configured_disposals))
        else:
            require(not continuation_holder[0].registry._records)
            require(lifecycle == ["continuation", "direct"])
        research_observations[:] = [len(sources.calls), len(model.calls)]

    try:
        with engine.connect() as connection:
            require(
                int(
                    connection.scalar(
                        select(func.count()).select_from(AutomaticReportRow)
                    )
                    or 0
                )
                == 0
            )
        _reset_registration_control(engine)
        with installed_offline_cli_guards(), ExitStack() as composition_patches:
            attest_offline_cli_guards()
            asyncio.run(run_continuations() if continuations else run())
        require(closed and active == 0)
        if continuations:
            # The parent-deletion race uses two simultaneous task-owned checkouts.
            # Inspect both returned connections before ending this matrix's pool.
            from sqlalchemy.pool import QueuePool

            pool = runtime.authenticated_engine.pool
            require(isinstance(pool, QueuePool) and pool.checkedout() == 0)
            with (
                runtime.factories.authenticated() as first,
                runtime.factories.authenticated() as second,
            ):
                require(_session_backend_pid(first) != _session_backend_pid(second))
                for session in (first, second):
                    require(_session_context_value(session) is None)
                    require(
                        int(session.scalar(text("SELECT count(*) FROM gmi.users")) or 0)
                        == 0
                    )
                    session.rollback()
            require(isinstance(pool, QueuePool) and pool.checkedout() == 0)
        return cases, research_observations[0], research_observations[1]
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("bff_direct_research_http_failed") from None
    finally:
        fault = None
        # Only the newly admitted task owners' fixtures, before historical guards.
        if owners:
            with engine.begin() as connection:
                connection.execute(
                    delete(AutomaticReportArtifactRow).where(
                        AutomaticReportArtifactRow.owner_user_id.in_(owners)
                    )
                )
                connection.execute(
                    delete(AutomaticReportRow).where(
                        AutomaticReportRow.owner_user_id.in_(owners)
                    )
                )
        _cleanup_activation_state(engine)
        if continuations:
            # Match the existing G17AI/G17AJ matrix cleanup: terminate only this
            # verifier-owned pool after checking both connections and draining UoWs.
            # Historical same-connection checks retain their original prerequisites.
            runtime.authenticated_engine.dispose()


# Shared task-owned URL validation remains unchanged.
def _validated_url() -> URL:
    """Read the explicit task-owned synthetic PostgreSQL connection setting."""
    raw_database_url = os.environ.get("GMI_TEST_DATABASE_URL")
    if raw_database_url is None or not raw_database_url.strip():
        raise FoundationVerificationError("configuration_missing")
    try:
        url = parse_postgresql_url(SecretStr(raw_database_url))
    except PostgresqlConfigurationError:
        raise FoundationVerificationError("configuration_rejected") from None
    _task_suffix(url)
    return url


def run_foundation_verification(
    *, native_g18f: bool = False, web_bundle_root: Path | None = None
) -> SafeVerificationSummary:
    """Run canonical gates, plus an explicitly selected Web build and native UI."""

    if web_bundle_root is not None:
        from game_market_intel.api.web_bundle import bundle_root, load_protected_bundle

        try:
            web_bundle_root = bundle_root(str(web_bundle_root))
            load_protected_bundle(web_bundle_root)
        except ValueError:
            raise FoundationVerificationError("configuration_rejected") from None
    url = _validated_url()
    suffix = _task_suffix(url)
    try:
        _assert_revision_graph()
        _assert_capability_role_manifest()
        _assert_pre_auth_function_only_interface()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("revision_graph_rejected") from None
    try:
        engine = create_postgresql_engine(url)
    except Exception:
        raise FoundationVerificationError("configuration_rejected") from None
    database_verified_owned = False
    cluster_verified_owned = False
    server_version_num = 0
    domain_table_count = 0
    role_state: _TaskRoleState | None = None
    role_runtime: _RoleSpecificRuntime | None = None
    migration_engine: Engine | None = None
    try:
        try:
            with engine.connect() as connection:
                server_version_num = _read_server_version(connection)
                _assert_initial_database_empty(connection)
                _assert_task_cluster_ownership(connection, url, suffix)
                database_verified_owned = True
                cluster_verified_owned = True
        except FoundationVerificationError:
            raise
        except Exception:
            raise FoundationVerificationError("connection_failed") from None

        role_state = _new_task_role_state(suffix)
        _provision_task_roles(engine, role_state)
        _assert_role_attributes_and_memberships(engine, role_state)
        _configure_schema_owner_database_create(engine, role_state)
        _configure_migration_bootstrap_privileges(engine, role_state, enabled=True)
        migration_engine = create_postgresql_engine(
            _role_specific_url(url, _principal(role_state, "migration"))
        )
        migration_factory = create_postgresql_session_factory(migration_engine)

        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _configure_migration_bootstrap_privileges(engine, role_state, enabled=False)
        with engine.connect() as connection:
            domain_table_count = _assert_head_state(connection)
            _assert_no_metadata_drift(connection)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)

        state = _verify_row_round_trip(engine)
        _verify_constraint_matrix(engine, state)
        _delete_round_trip_rows(engine)
        _probe_transaction_rollback(engine)
        repository_state = _verify_repository_create_read_and_uow(engine)
        repository_state = _verify_repository_transitions(engine, repository_state)
        _verify_repository_error_translation(engine, repository_state)
        _delete_round_trip_rows(engine)

        with engine.connect() as connection:
            _assert_head_state(connection)
            _assert_no_metadata_drift(connection)

        role_runtime = _build_role_specific_runtime(url, role_state)
        _assert_role_session_separation(url, role_state, role_runtime)
        report_negative_count = _verify_history_foundation(
            engine, migration_engine, role_runtime
        )
        publication_negative_count = _verify_owned_report_publication(
            engine, migration_engine, role_runtime
        )
        _verify_authdb1_persistence(
            engine,
            migration_engine,
            role_runtime,
            role_state,
        )
        _verify_authdb2a_activation(
            engine,
            migration_engine,
            role_runtime,
            role_state,
        )
        _verify_existing_binding_sign_in(
            engine,
            migration_engine,
            role_runtime,
            role_state,
        )
        _verify_current_session_lifecycle(
            engine,
            migration_engine,
            role_runtime,
            role_state,
        )
        _verify_application_session_rotation(
            engine,
            migration_engine,
            role_runtime,
            role_state,
        )
        _verify_own_session_management(
            engine,
            migration_engine,
            role_runtime,
            role_state,
        )
        _verify_transaction_context(role_runtime)
        bff_http_fault_count = _verify_bff_session_http(engine, role_runtime)
        bff_authentication_count = _verify_bff_authentication_http(engine, role_runtime)
        bff_report_count = _verify_bff_report_history_http(engine, role_runtime)
        direct_cases, direct_sources, direct_models = _verify_bff_direct_research_http(
            engine, role_runtime
        )
        continuation_cases, continuation_sources, continuation_models = (
            _verify_bff_direct_research_http(engine, role_runtime, continuations=True)
        )
        configured_cases, configured_sources, configured_models = (
            _verify_bff_direct_research_http(
                engine, role_runtime, continuations=True, configured=True
            )
        )
        web_cases = web_sources = web_models = 0
        if web_bundle_root is not None:
            web_cases, web_sources, web_models = _verify_bff_direct_research_http(
                engine,
                role_runtime,
                continuations=True,
                configured=True,
                web_bundle_root=web_bundle_root,
            )
        if native_g18f:
            _verify_bff_direct_research_http(
                engine,
                role_runtime,
                continuations=True,
                native_g18f=True,
                configured=web_bundle_root is not None,
                web_bundle_root=web_bundle_root,
            )
        _verify_invitation_removal_lifecycle(
            engine,
            migration_engine,
            role_runtime,
        )
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)
        security_state = _seed_security_state(engine)
        _verify_context_and_cross_user_isolation(role_runtime, security_state)
        _verify_column_command_and_owner_restrictions(
            role_runtime,
            migration_factory,
            security_state,
        )
        _verify_preauth_projection_boundary(role_runtime, security_state)
        _verify_search_path_poisoning(role_runtime, security_state)
        _verify_referential_conflict_privacy(role_runtime, security_state)
        _verify_security_pool_isolation(role_runtime, security_state)
        _verify_concurrent_security_mutations(role_runtime, security_state)

        _verify_owner_role_transition_feasibility(
            engine,
            url,
            role_state,
            role_runtime,
        )

        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16c0002")
        _assert_account_foundation_security_removed(engine, role_runtime)

        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)

        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "g16c0002")
        _assert_account_foundation_security_removed(engine, role_runtime)
        _verify_unexpected_owner_rejection(engine, migration_engine)
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)

        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "base")
        with engine.connect() as connection:
            _assert_base_state(connection)

        _configure_migration_bootstrap_privileges(engine, role_state, enabled=True)
        _configure_schema_owner_database_create(engine, role_state)
        with migration_engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        _configure_migration_bootstrap_privileges(engine, role_state, enabled=False)
        with engine.connect() as connection:
            domain_table_count = _assert_head_state(connection)
            _assert_no_metadata_drift(connection)
        _assert_security_ownership_and_grants(engine, role_state)
        _assert_rls_and_function_catalog(engine)

        with migration_engine.connect() as connection:
            _run_alembic(connection, "downgrade", "base")
        with engine.connect() as connection:
            _assert_base_state(connection)

        _cleanup_scratch_objects(engine, role_state)
        _revoke_version_table_privilege(engine)

        role_runtime.dispose()
        role_runtime = None
        migration_engine.dispose()
        migration_engine = None
        _cleanup_task_roles(engine, role_state)
        role_state = None
        cluster_verified_owned = False
        _cleanup_database(engine)
        database_verified_owned = False
        return SafeVerificationSummary(
            postgresql_version=_postgresql_version(server_version_num),
            server_version_num=server_version_num,
            alembic_root=EXPECTED_ALEMBIC_ROOT,
            alembic_head=EXPECTED_ALEMBIC_HEAD,
            revision_count=EXPECTED_REVISION_COUNT,
            domain_table_count=domain_table_count,
            history_foundation="passed",
            history_negative_cases=report_negative_count,
            owned_publication="passed",
            publication_negative_cases=publication_negative_count,
            bff_session_http="passed",
            bff_http_fault_cases=bff_http_fault_count,
            bff_authentication_http="passed",
            bff_authentication_cases=bff_authentication_count,
            bff_owned_history_http="passed",
            bff_owned_history_cases=bff_report_count,
            bff_direct_research_http="passed",
            bff_direct_research_cases=direct_cases,
            bff_direct_source_calls=direct_sources,
            bff_direct_model_calls=direct_models,
            bff_continuation_http="passed",
            bff_continuation_cases=continuation_cases,
            bff_continuation_source_calls=continuation_sources,
            bff_continuation_model_calls=continuation_models,
            bff_configured_application="passed",
            bff_configured_cases=configured_cases,
            bff_configured_source_calls=configured_sources,
            bff_configured_model_calls=configured_models,
            bff_web_application="passed" if web_bundle_root is not None else "not_run",
            bff_web_cases=web_cases,
            bff_web_source_calls=web_sources,
            bff_web_model_calls=web_models,
        )
    except FoundationVerificationError as original_error:
        cleanup_failed = False
        if cluster_verified_owned and role_state is not None:
            try:
                _cleanup_scratch_objects(engine, role_state)
            except FoundationVerificationError:
                cleanup_failed = True
            try:
                _configure_migration_bootstrap_privileges(
                    engine,
                    role_state,
                    enabled=False,
                )
            except FoundationVerificationError:
                cleanup_failed = True
        if database_verified_owned:
            try:
                _cleanup_auth_verification_rows(engine)
            except FoundationVerificationError:
                cleanup_failed = True
            try:
                _cleanup_database(engine, migration_engine)
            except FoundationVerificationError:
                cleanup_failed = True
            database_verified_owned = False
        if migration_engine is not None:
            try:
                migration_engine.dispose()
            except Exception:
                cleanup_failed = True
            migration_engine = None
        if role_runtime is not None:
            try:
                role_runtime.dispose()
            except Exception:
                cleanup_failed = True
            role_runtime = None
        if cluster_verified_owned and role_state is not None:
            try:
                _cleanup_task_roles(engine, role_state)
            except FoundationVerificationError:
                cleanup_failed = True
            role_state = None
            cluster_verified_owned = False
        if cleanup_failed:
            raise FoundationVerificationError("cleanup_failed") from None
        raise original_error
    except Exception:
        cleanup_failed = False
        if cluster_verified_owned and role_state is not None:
            try:
                _cleanup_scratch_objects(engine, role_state)
            except FoundationVerificationError:
                cleanup_failed = True
            try:
                _configure_migration_bootstrap_privileges(
                    engine,
                    role_state,
                    enabled=False,
                )
            except FoundationVerificationError:
                cleanup_failed = True
        if database_verified_owned:
            try:
                _cleanup_auth_verification_rows(engine)
            except FoundationVerificationError:
                cleanup_failed = True
            try:
                _cleanup_database(engine, migration_engine)
            except FoundationVerificationError:
                cleanup_failed = True
            database_verified_owned = False
        if migration_engine is not None:
            try:
                migration_engine.dispose()
            except Exception:
                cleanup_failed = True
            migration_engine = None
        if role_runtime is not None:
            try:
                role_runtime.dispose()
            except Exception:
                cleanup_failed = True
            role_runtime = None
        if cluster_verified_owned and role_state is not None:
            try:
                _cleanup_task_roles(engine, role_state)
            except FoundationVerificationError:
                cleanup_failed = True
            role_state = None
            cluster_verified_owned = False
        if cleanup_failed:
            raise FoundationVerificationError("cleanup_failed") from None
        raise FoundationVerificationError("unexpected_failure") from None
    finally:
        if role_state is not None:
            role_state.clear_credentials()
        engine.dispose()


def _summary_lines(summary: SafeVerificationSummary) -> tuple[str, ...]:
    return (
        f"PostgreSQL version: {summary.postgresql_version}",
        f"server_version_num: {summary.server_version_num}",
        f"Alembic root: {summary.alembic_root}",
        f"Alembic head: {summary.alembic_head}",
        f"revision count: {summary.revision_count}",
        f"domain table count: {summary.domain_table_count}",
        f"report history foundation: {summary.history_foundation}",
        f"report history negative cases: {summary.history_negative_cases}",
        f"owned report publication: {summary.owned_publication}",
        f"publication negative cases: {summary.publication_negative_cases}",
        f"BFF session HTTP: {summary.bff_session_http}",
        f"BFF HTTP transaction fault cases: {summary.bff_http_fault_cases}",
        f"BFF authentication HTTP: {summary.bff_authentication_http}",
        f"BFF authentication cases: {summary.bff_authentication_cases}",
        f"BFF report history HTTP: {summary.bff_owned_history_http}",
        f"BFF report history cases: {summary.bff_owned_history_cases}",
        f"BFF direct research HTTP: {summary.bff_direct_research_http}",
        f"BFF direct research cases: {summary.bff_direct_research_cases}",
        f"BFF direct synthetic source calls: {summary.bff_direct_source_calls}",
        f"BFF direct synthetic model calls: {summary.bff_direct_model_calls}",
        f"BFF report continuation HTTP: {summary.bff_continuation_http}",
        f"BFF report continuation cases: {summary.bff_continuation_cases}",
        "BFF continuation synthetic source calls: "
        f"{summary.bff_continuation_source_calls}",
        "BFF continuation synthetic model calls: "
        f"{summary.bff_continuation_model_calls}",
        f"BFF configured application: {summary.bff_configured_application}",
        f"BFF configured cases: {summary.bff_configured_cases}",
        f"BFF configured synthetic source calls: {summary.bff_configured_source_calls}",
        f"BFF configured synthetic model calls: {summary.bff_configured_model_calls}",
        f"BFF Web application: {summary.bff_web_application}",
        f"BFF Web cases: {summary.bff_web_cases}",
        f"BFF Web synthetic source calls: {summary.bff_web_source_calls}",
        f"BFF Web synthetic model calls: {summary.bff_web_model_calls}",
        f"column count: {summary.column_count}",
        f"index count: {summary.index_count}",
        f"policy count: {summary.policy_count}",
        f"function count: {summary.function_count}",
        "auth function-owner ACL group count: "
        f"{summary.auth_function_owner_acl_group_count}",
        "auth runtime EXECUTE signature count: "
        f"{summary.auth_runtime_execute_signature_count}",
        f"capability role count: {summary.capability_role_count}",
        f"environment login count: {summary.environment_login_count}",
        f"capability membership count: {summary.capability_membership_count}",
        (
            "environment login membership count: "
            f"{summary.environment_login_membership_count}"
        ),
        f"engine family count: {summary.engine_family_count}",
        f"mapping parity: {summary.mapping_parity}",
        f"schema constraint matrix: {summary.schema_constraint_matrix}",
        f"repository create/read: {summary.repository_create_read}",
        f"repository mutation transitions: {summary.repository_mutation_transitions}",
        f"unit of work commit: {summary.unit_of_work_commit}",
        f"unit of work rollback: {summary.unit_of_work_rollback}",
        f"unit of work exception rollback: {summary.unit_of_work_exception_rollback}",
        f"safe error translation: {summary.safe_error_translation}",
        f"capability role manifest: {summary.capability_role_manifest}",
        f"task role provisioning: {summary.task_role_provisioning}",
        f"role attributes: {summary.role_attributes}",
        f"role membership isolation: {summary.role_membership_isolation}",
        f"capability role membership chain: {summary.capability_role_membership_chain}",
        f"schema-owner database create: {summary.schema_owner_database_create}",
        f"function-owner schema privileges: {summary.function_owner_schema_privileges}",
        f"pre-auth function-owner creation: {summary.preauth_function_owner_creation}",
        f"operator function-owner creation: {summary.operator_function_owner_creation}",
        f"PUBLIC EXECUTE removal: {summary.public_execute_removal}",
        f"request-role escalation denied: {summary.request_role_escalation_denied}",
        f"scratch object cleanup: {summary.scratch_object_cleanup}",
        f"session-family separation: {summary.session_family_separation}",
        f"transaction-local owner context: {summary.transaction_local_owner_context}",
        f"commit context clearing: {summary.commit_context_clearing}",
        f"rollback context clearing: {summary.rollback_context_clearing}",
        f"exception context clearing: {summary.exception_context_clearing}",
        f"savepoint context clearing: {summary.savepoint_context_clearing}",
        "failed-transaction context clearing: "
        f"{summary.failed_transaction_context_clearing}",
        f"physical pool reuse isolation: {summary.physical_pool_reuse_isolation}",
        "authenticated UoW context initialization: "
        f"{summary.authenticated_uow_context_initialization}",
        f"pre-auth function-only interface: {summary.pre_auth_function_only_interface}",
        f"security revision: {summary.security_revision}",
        f"object ownership alignment: {summary.object_ownership_alignment}",
        f"Alembic version-table privilege: {summary.alembic_version_table_privilege}",
        f"schema grant matrix: {summary.schema_grant_matrix}",
        f"table/column grant matrix: {summary.table_column_grant_matrix}",
        f"RLS enable/force: {summary.rls_enable_force}",
        f"RLS policy matrix: {summary.rls_policy_matrix}",
        f"pre-auth function contracts: {summary.preauth_function_contracts}",
        f"pre-auth execute boundary: {summary.preauth_execute_boundary}",
        f"missing context default deny: {summary.missing_context_default_deny}",
        f"malformed context fail closed: {summary.malformed_context_fail_closed}",
        f"cross-user read isolation: {summary.cross_user_read_isolation}",
        f"cross-user update isolation: {summary.cross_user_update_isolation}",
        f"column/command restrictions: {summary.column_command_restrictions}",
        "application predicate/RLS agreement: "
        f"{summary.application_predicate_rls_agreement}",
        f"table-owner FORCE RLS: {summary.table_owner_force_rls}",
        f"pre-auth projection round trip: {summary.preauth_projection_round_trip}",
        f"search-path poisoning resistance: {summary.search_path_poisoning_resistance}",
        f"referential conflict privacy: {summary.referential_conflict_privacy}",
        f"pool context isolation: {summary.pool_context_isolation}",
        f"concurrent session mutation: {summary.concurrent_session_mutation}",
        f"concurrent identity mutation: {summary.concurrent_identity_mutation}",
        f"auth function-only interface: {summary.auth_function_only_interface}",
        (f"auth create/replay/concurrency: {summary.auth_create_replay_concurrency}"),
        f"auth failure/cleanup: {summary.auth_failure_cleanup}",
        f"auth downgrade/re-upgrade: {summary.auth_downgrade_reupgrade}",
        f"verified activation matrix: {summary.verified_activation_matrix}",
        f"stable session-eviction matrix: {summary.stable_session_eviction_matrix}",
        f"current-session lifecycle matrix: {summary.current_session_lifecycle_matrix}",
        "application-session rotation matrix: "
        f"{summary.application_session_rotation_matrix}",
        f"own-session management matrix: {summary.own_session_management_matrix}",
        f"security downgrade/re-upgrade: {summary.security_downgrade_reupgrade}",
        f"invitation head absence: {summary.invitation_head_absence}",
        "invitation runtime surface absence: "
        f"{summary.invitation_runtime_surface_absence}",
        f"empty invitation upgrade: {summary.empty_invitation_upgrade}",
        f"nonempty invitation rejection: {summary.nonempty_invitation_rejection}",
        f"external dependency rejection: {summary.external_dependency_rejection}",
        "historical invitation downgrade recreation: "
        f"{summary.historical_invitation_downgrade_recreation}",
        "historical invitation function round trip: "
        f"{summary.historical_invitation_function_round_trip}",
        f"invitation re-upgrade removal: {summary.invitation_reupgrade_removal}",
        f"eight-table mapping parity: {summary.eight_table_mapping_parity}",
        f"thirty-two-policy matrix: {summary.thirty_two_policy_matrix}",
        f"fourteen-function matrix: {summary.fourteen_function_matrix}",
        f"full thirteen-revision lifecycle: {summary.full_thirteen_revision_lifecycle}",
        f"invitation cleanup: {summary.invitation_cleanup}",
        f"unexpected-owner rejection: {summary.unexpected_owner_rejection}",
        f"security cleanup: {summary.security_cleanup}",
        f"mandatory skips: {summary.mandatory_skips}",
        f"role cleanup: {summary.role_cleanup}",
        f"upgrade/downgrade/re-upgrade: {summary.migration_lifecycle}",
        f"cleanup: {summary.cleanup}",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Keep the no-argument contract; accept only one explicit Web-build option."""

    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and not (
        len(arguments) == 2 and arguments[0] == "--web-bundle-root" and arguments[1]
    ):
        print(safe_failure_message("arguments_rejected"), file=sys.stderr)
        return 2
    try:
        summary = (
            run_foundation_verification(web_bundle_root=Path(arguments[1]))
            if arguments
            else run_foundation_verification()
        )
    except FoundationVerificationError as error:
        print(safe_failure_message(error.category), file=sys.stderr)
        return 1
    except Exception:
        print(safe_failure_message("unexpected_failure"), file=sys.stderr)
        return 1
    for line in _summary_lines(summary):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
