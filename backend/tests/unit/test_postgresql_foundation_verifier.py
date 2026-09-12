from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path
from uuid import UUID

import pytest
from pytest import CaptureFixture, MonkeyPatch

import tools.verification.postgresql_foundation as verifier_module
from game_market_intel.research_reports.published_results import (
    OPERATION_REPORT_FAMILY,
    EligibleAutomaticReportOperation,
)
from tools.verification.postgresql_foundation import (
    EXPECTED_ALEMBIC_HEAD,
    EXPECTED_ALEMBIC_ROOT,
    EXPECTED_DOMAIN_TABLE_COUNT,
    EXPECTED_DOMAIN_TABLE_NAMES,
    EXPECTED_REVISION_COUNT,
    MAXIMUM_SERVER_VERSION_NUM,
    MINIMUM_SERVER_VERSION_NUM,
    SAFE_FAILURE_CATEGORIES,
    SafeVerificationSummary,
    is_supported_server_version,
    is_task_admin_name,
    is_task_database_name,
    main,
    safe_failure_message,
)


def test_task_database_name_guard_accepts_only_owned_pattern() -> None:
    assert is_task_database_name("gmi_g16w_0123456789ab")
    assert is_task_database_name("gmi_g16w_0123456789abcdef0123456789abcdef")

    assert not is_task_database_name("gmi_g16w_0123456789a")
    assert not is_task_database_name("gmi_g16w_0123456789abcdef0123456789abcdef0")
    assert not is_task_database_name("gmi_g16w_0123456789AB")
    assert not is_task_database_name("gmi_g16u_0123456789ab")
    assert not is_task_database_name("gmi_g16s_0123456789ab")
    assert not is_task_database_name("gmi_g16q_0123456789ab")
    assert not is_task_database_name("gmi_g16k_0123456789ab")
    assert not is_task_database_name("gmi_g16g_0123456789ab")
    assert not is_task_database_name("gmi_g16f1_0123456789ab")
    assert not is_task_database_name("gmi_g16f_0123456789ab")
    assert not is_task_database_name("gmi_g16d_0123456789ab")
    assert not is_task_database_name("gmi")
    assert not is_task_database_name("postgres")
    assert not is_task_database_name("production")


def test_task_admin_name_guard_accepts_only_owned_pattern() -> None:
    assert is_task_admin_name("gmi_g16w_admin_0123456789ab")
    assert is_task_admin_name("gmi_g16w_admin_0123456789abcdef0123456789abcdef")

    assert not is_task_admin_name("gmi_g16w_admin_0123456789a")
    assert not is_task_admin_name("gmi_g16w_admin_0123456789AB")
    assert not is_task_admin_name("gmi_g16u_admin_0123456789ab")
    assert not is_task_admin_name("gmi_g16s_admin_0123456789ab")
    assert not is_task_admin_name("gmi_g16q_admin_0123456789ab")
    assert not is_task_admin_name("gmi_g16k_admin_0123456789ab")
    assert not is_task_admin_name("gmi_g16g_admin_0123456789ab")
    assert not is_task_admin_name("gmi_g16f1_admin_0123456789ab")
    assert not is_task_admin_name("gmi_g16f_admin_0123456789ab")
    assert not is_task_admin_name("postgres")
    assert not is_task_admin_name("gmi_g16f1_0123456789ab")


def test_database_and_admin_suffix_must_match(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "GMI_TEST_DATABASE_URL",
        "postgresql+psycopg://gmi_g16w_admin_0123456789ab:private@127.0.0.1/"
        "gmi_g16w_fedcba987654",
    )

    with pytest.raises(verifier_module.FoundationVerificationError) as raised:
        verifier_module._validated_url()

    assert raised.value.category == "database_ownership_rejected"


def test_server_version_guard_uses_exact_postgresql_18_boundaries() -> None:
    assert not is_supported_server_version(MINIMUM_SERVER_VERSION_NUM - 1)
    assert is_supported_server_version(MINIMUM_SERVER_VERSION_NUM)
    assert is_supported_server_version(MAXIMUM_SERVER_VERSION_NUM - 1)
    assert not is_supported_server_version(MAXIMUM_SERVER_VERSION_NUM)


def test_safe_summary_contains_only_bounded_fields() -> None:
    summary = SafeVerificationSummary(
        postgresql_version="18.6",
        server_version_num=MINIMUM_SERVER_VERSION_NUM,
        alembic_root=EXPECTED_ALEMBIC_ROOT,
        alembic_head=EXPECTED_ALEMBIC_HEAD,
        revision_count=EXPECTED_REVISION_COUNT,
        domain_table_count=EXPECTED_DOMAIN_TABLE_COUNT,
        history_foundation="passed",
        history_negative_cases=180,
        owned_publication="passed",
        publication_negative_cases=1,
        bff_session_http="passed",
        bff_authentication_http="passed",
        bff_authentication_cases=20,
        bff_http_fault_cases=15,
        bff_owned_history_http="passed",
        bff_owned_history_cases=29,
        bff_direct_research_http="passed",
        bff_direct_research_cases=25,
        bff_direct_source_calls=24,
        bff_direct_model_calls=22,
        bff_continuation_http="passed",
        bff_continuation_cases=1,
        bff_continuation_source_calls=2,
        bff_continuation_model_calls=2,
        bff_configured_application="passed",
        bff_configured_cases=3,
        bff_configured_source_calls=4,
        bff_configured_model_calls=6,
    )

    payload = summary.to_safe_dict()
    lines = verifier_module._summary_lines(summary)
    assert "BFF direct research HTTP: passed" in lines
    assert "BFF direct research cases: 25" in lines
    assert "BFF direct synthetic source calls: 24" in lines
    assert "BFF direct synthetic model calls: 22" in lines

    assert payload == {
        "postgresql_version": "18.6",
        "server_version_num": MINIMUM_SERVER_VERSION_NUM,
        "alembic_root": "g16b0001",
        "alembic_head": "g17aj0013",
        "revision_count": 13,
        "domain_table_count": 8,
        "history_foundation": "passed",
        "history_negative_cases": 180,
        "owned_publication": "passed",
        "publication_negative_cases": 1,
        "bff_session_http": "passed",
        "bff_http_fault_cases": 15,
        "bff_authentication_http": "passed",
        "bff_authentication_cases": 20,
        "bff_owned_history_http": "passed",
        "bff_owned_history_cases": 29,
        "bff_direct_research_http": "passed",
        "bff_direct_research_cases": 25,
        "bff_direct_source_calls": 24,
        "bff_direct_model_calls": 22,
        "bff_continuation_http": "passed",
        "bff_continuation_cases": 1,
        "bff_continuation_source_calls": 2,
        "bff_continuation_model_calls": 2,
        "bff_configured_application": "passed",
        "bff_configured_cases": 3,
        "bff_configured_source_calls": 4,
        "bff_configured_model_calls": 6,
        "bff_web_application": "not_run",
        "bff_web_cases": 0,
        "bff_web_source_calls": 0,
        "bff_web_model_calls": 0,
        "column_count": 107,
        "index_count": 36,
        "policy_count": 32,
        "function_count": 14,
        "auth_function_owner_acl_group_count": 27,
        "auth_runtime_execute_signature_count": 11,
        "capability_role_count": 8,
        "environment_login_count": 5,
        "capability_membership_count": 3,
        "environment_login_membership_count": 5,
        "engine_family_count": 4,
        "mapping_parity": "passed",
        "schema_constraint_matrix": "passed",
        "repository_create_read": "passed",
        "repository_mutation_transitions": "passed",
        "unit_of_work_commit": "passed",
        "unit_of_work_rollback": "passed",
        "unit_of_work_exception_rollback": "passed",
        "safe_error_translation": "passed",
        "capability_role_manifest": "passed",
        "task_role_provisioning": "passed",
        "role_attributes": "passed",
        "role_membership_isolation": "passed",
        "capability_role_membership_chain": "passed",
        "schema_owner_database_create": "passed",
        "function_owner_schema_privileges": "passed",
        "preauth_function_owner_creation": "passed",
        "operator_function_owner_creation": "passed",
        "public_execute_removal": "passed",
        "request_role_escalation_denied": "passed",
        "scratch_object_cleanup": "passed",
        "session_family_separation": "passed",
        "transaction_local_owner_context": "passed",
        "commit_context_clearing": "passed",
        "rollback_context_clearing": "passed",
        "exception_context_clearing": "passed",
        "savepoint_context_clearing": "passed",
        "failed_transaction_context_clearing": "passed",
        "physical_pool_reuse_isolation": "passed",
        "authenticated_uow_context_initialization": "passed",
        "pre_auth_function_only_interface": "passed",
        "security_revision": "passed",
        "object_ownership_alignment": "passed",
        "alembic_version_table_privilege": "passed",
        "schema_grant_matrix": "passed",
        "table_column_grant_matrix": "passed",
        "rls_enable_force": "passed",
        "rls_policy_matrix": "passed",
        "preauth_function_contracts": "passed",
        "preauth_execute_boundary": "passed",
        "missing_context_default_deny": "passed",
        "malformed_context_fail_closed": "passed",
        "cross_user_read_isolation": "passed",
        "cross_user_update_isolation": "passed",
        "column_command_restrictions": "passed",
        "application_predicate_rls_agreement": "passed",
        "table_owner_force_rls": "passed",
        "preauth_projection_round_trip": "passed",
        "search_path_poisoning_resistance": "passed",
        "referential_conflict_privacy": "passed",
        "pool_context_isolation": "passed",
        "concurrent_session_mutation": "passed",
        "concurrent_identity_mutation": "passed",
        "auth_function_only_interface": "passed",
        "auth_create_replay_concurrency": "passed",
        "auth_failure_cleanup": "passed",
        "auth_downgrade_reupgrade": "passed",
        "verified_activation_matrix": "passed",
        "stable_session_eviction_matrix": "passed",
        "current_session_lifecycle_matrix": "passed",
        "application_session_rotation_matrix": "passed",
        "own_session_management_matrix": "passed",
        "security_downgrade_reupgrade": "passed",
        "invitation_head_absence": "passed",
        "invitation_runtime_surface_absence": "passed",
        "empty_invitation_upgrade": "passed",
        "nonempty_invitation_rejection": "passed",
        "external_dependency_rejection": "passed",
        "historical_invitation_downgrade_recreation": "passed",
        "historical_invitation_function_round_trip": "passed",
        "invitation_reupgrade_removal": "passed",
        "eight_table_mapping_parity": "passed",
        "thirty_two_policy_matrix": "passed",
        "fourteen_function_matrix": "passed",
        "full_thirteen_revision_lifecycle": "passed",
        "invitation_cleanup": "passed",
        "unexpected_owner_rejection": "passed",
        "security_cleanup": "passed",
        "mandatory_skips": 0,
        "role_cleanup": "passed",
        "upgrade/downgrade/re-upgrade": "passed",
        "cleanup": "passed",
    }
    forbidden_fragments = (
        "url",
        "password",
        "username",
        "host",
        "port",
        "database_name",
        "container",
    )
    assert not any(
        fragment in key.lower() for key in payload for fragment in forbidden_fragments
    )


def test_safe_failure_categories_are_closed_and_non_secret() -> None:
    assert SAFE_FAILURE_CATEGORIES == (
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
    for category in SAFE_FAILURE_CATEGORIES:
        message = safe_failure_message(category)
        assert category in message
        assert "raw-secret-marker" not in message
        assert "postgresql+psycopg://" not in message


def test_expected_revision_and_table_authority_is_exact() -> None:
    assert EXPECTED_ALEMBIC_ROOT == "g16b0001"
    assert EXPECTED_ALEMBIC_HEAD == "g17aj0013"
    assert EXPECTED_REVISION_COUNT == 13
    assert EXPECTED_DOMAIN_TABLE_COUNT == 8
    assert EXPECTED_DOMAIN_TABLE_NAMES == (
        "application_sessions",
        "authentication_control_state",
        "automatic_report_artifacts",
        "automatic_reports",
        "external_identities",
        "oidc_authorization_attempts",
        "security_audit_events",
        "users",
    )


@pytest.mark.parametrize(
    "arguments",
    [
        ["raw-secret-marker"],
        ["--web-bundle-root"],
        ["--web-bundle-root", ""],
        ["--web-bundle-root", "raw-secret-marker", "--extra"],
    ],
)
def test_command_line_arguments_are_rejected_without_echo(
    capsys: CaptureFixture[str], arguments: list[str]
) -> None:
    assert main(arguments) == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == safe_failure_message("arguments_rejected") + "\n"
    assert "raw-secret-marker" not in captured.err


def test_web_option_reaches_canonical_owner_without_echo(
    tmp_path: Path, monkeypatch: MonkeyPatch, capsys: CaptureFixture[str]
) -> None:
    observed: list[Path | None] = []

    def inspect_root(*, web_bundle_root: Path | None = None) -> SafeVerificationSummary:
        observed.append(web_bundle_root)
        raise verifier_module.FoundationVerificationError("configuration_rejected")

    monkeypatch.setattr(verifier_module, "run_foundation_verification", inspect_root)
    assert main(["--web-bundle-root", str(tmp_path)]) == 1
    assert observed == [tmp_path]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == safe_failure_message("configuration_rejected") + "\n"
    assert str(tmp_path) not in captured.err


def test_invalid_web_bundle_stops_before_database_admission(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    def no_database() -> None:
        raise AssertionError("An invalid Web build must precede database admission.")

    monkeypatch.setattr(verifier_module, "_validated_url", no_database)
    with pytest.raises(verifier_module.FoundationVerificationError) as error:
        verifier_module.run_foundation_verification(web_bundle_root=tmp_path)
    assert error.value.category == "configuration_rejected"


def test_unexpected_failure_is_bounded_without_exception_detail(
    capsys: CaptureFixture[str],
    monkeypatch: MonkeyPatch,
) -> None:
    def fail_unexpectedly() -> SafeVerificationSummary:
        raise RuntimeError("raw-secret-marker")

    monkeypatch.setattr(
        verifier_module,
        "run_foundation_verification",
        fail_unexpectedly,
    )

    assert main([]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == safe_failure_message("unexpected_failure") + "\n"
    assert "raw-secret-marker" not in captured.err


def test_unexpected_owner_diagnostic_is_mandatory_and_bounded() -> None:
    source = verifier_module._verify_unexpected_owner_rejection.__code__

    assert "unexpected_owner_rejection_failed" in SAFE_FAILURE_CATEGORIES
    assert source.co_argcount == 2
    assert verifier_module._verify_unexpected_owner_rejection is not None


@pytest.mark.parametrize("operation", tuple(OPERATION_REPORT_FAMILY))
@pytest.mark.parametrize("legacy", (False, True))
def test_report_fixture_validates_all_families_and_metadata_versions(
    operation: EligibleAutomaticReportOperation,
    legacy: bool,
) -> None:
    fixture = verifier_module._report_fixture(
        UUID(int=17001),
        "report-000000017001",
        operation,
        legacy=legacy,
    )
    assert fixture.row["metadata_version"] == (1 if legacy else 2)
    assert (
        fixture.row["regeneration_descriptor"] is None
        if legacy
        else (fixture.row["regeneration_descriptor"] is not None)
    )
    assert len(fixture.artifacts) == 2
    assert any(byte > 127 for byte in fixture.artifacts[0]["content"])
    assert fixture.row["retention_metadata"]["policy"] == "per_user_latest_five"
    assert fixture.candidate.provider.provider_call_count == 0


@pytest.mark.parametrize(
    "mutation",
    (
        "hash",
        "utf8",
        "public_json",
        "markdown_json",
        "projection",
        "descriptor",
        "candidate",
        "missing_artifact",
    ),
)
def test_verifier_rejects_noncanonical_bundle_before_transaction(mutation: str) -> None:
    fixture = verifier_module._report_fixture(
        UUID(int=17002),
        "report-000000017002",
        "research_report_igdb_game_profile_run",
    )
    artifacts = [dict(a) for a in fixture.artifacts]
    row = dict(fixture.row)
    if mutation == "hash":
        artifacts[0]["sha256"] = "f" * 64
    elif mutation in {"utf8", "public_json", "markdown_json"}:
        index = 1 if mutation == "public_json" else 0
        content = {
            "utf8": bytes([255]),
            "public_json": b"{}\n",
            "markdown_json": b"Different Markdown.\n",
        }[mutation]
        artifacts[index].update(
            content=content,
            byte_count=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
        )
    elif mutation == "projection":
        row["research_object_metadata"] = {
            **row["research_object_metadata"],
            "title": "Wrong",
        }
    elif mutation == "descriptor":
        row["regeneration_descriptor"] = {
            **row["regeneration_descriptor"],
            "igdb_id": 999,
        }
    elif mutation == "candidate":
        fixture = replace(
            fixture,
            candidate=replace(fixture.candidate, scope_sha256="f" * 64),
        )
    else:
        artifacts.pop()
    corrupted = replace(fixture, row=row, artifacts=tuple(artifacts))
    with pytest.raises(verifier_module.FoundationVerificationError) as caught:
        verifier_module._validate_report_fixture(corrupted)
    assert caught.value.category == "row_round_trip_failed"
    assert str(caught.value) == "row_round_trip_failed"


def test_security_cleanup_is_part_of_success_and_failure_contracts() -> None:
    """Success remains contingent on database and role cleanup."""
    payload = SafeVerificationSummary(
        postgresql_version="18.6",
        server_version_num=MINIMUM_SERVER_VERSION_NUM,
        alembic_root=EXPECTED_ALEMBIC_ROOT,
        alembic_head=EXPECTED_ALEMBIC_HEAD,
        revision_count=EXPECTED_REVISION_COUNT,
        domain_table_count=EXPECTED_DOMAIN_TABLE_COUNT,
        history_foundation="passed",
        history_negative_cases=180,
        owned_publication="passed",
        publication_negative_cases=1,
        bff_session_http="passed",
        bff_authentication_http="passed",
        bff_authentication_cases=20,
        bff_http_fault_cases=15,
        bff_owned_history_http="passed",
        bff_owned_history_cases=29,
        bff_direct_research_http="passed",
        bff_direct_research_cases=25,
        bff_direct_source_calls=24,
        bff_direct_model_calls=22,
        bff_continuation_http="passed",
        bff_continuation_cases=1,
        bff_continuation_source_calls=2,
        bff_continuation_model_calls=2,
        bff_configured_application="passed",
        bff_configured_cases=3,
        bff_configured_source_calls=4,
        bff_configured_model_calls=6,
    ).to_safe_dict()

    assert payload["security_cleanup"] == "passed"
    assert payload["cleanup"] == "passed"
    assert payload["mandatory_skips"] == 0
    assert "cleanup_failed" in SAFE_FAILURE_CATEGORIES
