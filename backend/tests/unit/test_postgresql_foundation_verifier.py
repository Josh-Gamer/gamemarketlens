from __future__ import annotations

from pytest import CaptureFixture, MonkeyPatch

import tools.verification.postgresql_foundation as verifier_module
from tools.verification.postgresql_foundation import (
    EXPECTED_ALEMBIC_REVISION,
    MAXIMUM_SERVER_VERSION_NUM,
    MINIMUM_SERVER_VERSION_NUM,
    SAFE_FAILURE_CATEGORIES,
    SafeVerificationSummary,
    is_supported_server_version,
    is_task_database_name,
    main,
    safe_failure_message,
)


def test_task_database_name_guard_accepts_only_owned_pattern() -> None:
    assert is_task_database_name("gmi_g16b_0123456789ab")
    assert is_task_database_name("gmi_g16b_0123456789abcdef0123456789abcdef")

    assert not is_task_database_name("gmi_g16b_0123456789a")
    assert not is_task_database_name("gmi_g16b_0123456789abcdef0123456789abcdef0")
    assert not is_task_database_name("gmi_g16b_0123456789AB")
    assert not is_task_database_name("gmi")
    assert not is_task_database_name("postgres")
    assert not is_task_database_name("production")


def test_server_version_guard_uses_exact_postgresql_18_boundaries() -> None:
    assert not is_supported_server_version(MINIMUM_SERVER_VERSION_NUM - 1)
    assert is_supported_server_version(MINIMUM_SERVER_VERSION_NUM)
    assert is_supported_server_version(MAXIMUM_SERVER_VERSION_NUM - 1)
    assert not is_supported_server_version(MAXIMUM_SERVER_VERSION_NUM)


def test_safe_summary_contains_only_bounded_fields() -> None:
    summary = SafeVerificationSummary(
        postgresql_version="18.6",
        server_version_num=MINIMUM_SERVER_VERSION_NUM,
        alembic_head=EXPECTED_ALEMBIC_REVISION,
        schema_created=True,
        domain_table_count=0,
    )

    payload = summary.to_safe_dict()

    assert payload == {
        "postgresql_version": "18.6",
        "server_version_num": MINIMUM_SERVER_VERSION_NUM,
        "alembic_head": "g16b0001",
        "schema_created": True,
        "domain_table_count": 0,
        "schema_lifecycle": "passed",
        "transaction_rollback": "passed",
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
        "path",
    )
    assert not any(
        fragment in key.lower() for key in payload for fragment in forbidden_fragments
    )


def test_safe_failure_categories_are_closed_and_non_secret() -> None:
    assert SAFE_FAILURE_CATEGORIES == (
        "arguments_rejected",
        "configuration_missing",
        "configuration_rejected",
        "database_ownership_rejected",
        "connection_failed",
        "server_version_rejected",
        "database_not_empty",
        "revision_graph_rejected",
        "migration_failed",
        "schema_state_rejected",
        "transaction_rollback_failed",
        "metadata_drift_detected",
        "cleanup_failed",
        "unexpected_failure",
    )
    for category in SAFE_FAILURE_CATEGORIES:
        message = safe_failure_message(category)
        assert category in message
        assert "raw-secret-marker" not in message
        assert "postgresql+psycopg://" not in message


def test_expected_alembic_revision_is_exact() -> None:
    assert EXPECTED_ALEMBIC_REVISION == "g16b0001"


def test_command_line_arguments_are_rejected_without_echo(
    capsys: CaptureFixture[str],
) -> None:
    assert main(["raw-secret-marker"]) == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == safe_failure_message("arguments_rejected") + "\n"
    assert "raw-secret-marker" not in captured.err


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
