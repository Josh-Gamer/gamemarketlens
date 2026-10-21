"""Strict, explicit synthetic configuration without ambient fallback."""

from __future__ import annotations

import base64
import json
import traceback
from collections.abc import Iterator, Mapping
from typing import Any

import pytest

from game_market_intel.api.bff_application_config import (
    BFF_CONFIGURATION_KEYS,
    INPUT_LIMITS,
    BffApplicationConfigurationError,
    load_bff_application_configuration,
)

CANARY = "PRIVATE-SYNTHETIC-G18G-CANARY"


def synthetic_configuration() -> dict[str, str]:
    """Task-only key bytes and credentials; never used by production defaults."""

    def key(n: int) -> str:
        return base64.urlsafe_b64encode(bytes([n]) * 32).rstrip(b"=").decode()

    def rotating(n: int) -> str:
        return json.dumps({"active": {"key_id": "g18g", "key": key(n)}, "retiring": []})

    return {
        "GMI_BFF_MODE": "auth0",
        "GMI_BFF_EXPECTED_ORIGIN": "https://reports.example.invalid",
        "GMI_BFF_ISSUER": "https://report-provider.example.invalid",
        "GMI_BFF_CLIENT_ID": "report-http-client",
        "GMI_BFF_CALLBACK_URI": "https://reports.example.invalid/api/v1/auth/callback",
        "GMI_BFF_CONNECTION_ID": "report-connection",
        "GMI_BFF_CONNECTION_NAME": "Synthetic-Database",
        "GMI_BFF_C1_CLAIM": "https://reports.example.invalid/claims/auth0-session-attestation",
        "GMI_BFF_OIDC_ORIGINS": '["https://report-provider.example.invalid"]',
        "GMI_BFF_LOGIN_CLIENT_SECRET": CANARY,
        "GMI_BFF_SESSION_KEYS": rotating(1),
        "GMI_BFF_CSRF_KEYS": rotating(2),
        "GMI_BFF_TRANSACTION_KEYS": json.dumps(
            {
                "active": {
                    "bundle_key_id": "g18g0001",
                    "handle_key": key(3),
                    "state_key": key(4),
                    "nonce_key": key(5),
                },
                "retiring": [],
            }
        ),
        "GMI_BFF_PKCE_KEYS": rotating(6),
        "GMI_BFF_AUTH_MUTATION_KEYS": json.dumps(
            {
                "current": {
                    "key_id": "g18g",
                    "key": key(7),
                    "effective_from": "2026-01-01T00:00:00Z",
                },
                "historical": [],
            }
        ),
        "GMI_BFF_AUTHENTICATED_DATABASE_URL": "postgresql+psycopg://report_app:synthetic@localhost/task_db?sslmode=disable&connect_timeout=5",
        "GMI_BFF_PREAUTH_DATABASE_URL": "postgresql+psycopg://pre_app:synthetic@localhost/task_db?sslmode=disable&connect_timeout=5",
        "GMI_BFF_AUTH_DATABASE_URL": "postgresql+psycopg://auth_app:synthetic@localhost/task_db?sslmode=disable&connect_timeout=5",
        "GMI_BFF_IGDB_CLIENT_ID": "synthetic-client",
        "GMI_BFF_IGDB_CLIENT_SECRET": CANARY,
        "GMI_BFF_OPENAI_API_KEY": CANARY,
        "GMI_BFF_REPORT_MODEL": "synthetic-model",
    }


def test_explicit_mapping_and_safe_representations(
    pytestconfig: pytest.Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    del pytestconfig
    for field in (
        *BFF_CONFIGURATION_KEYS,
        "OPENAI_API_KEY",
        "GMI_DATABASE_URL",
        "GMI_RESEARCH_REPORT_PROVIDER",
        "GMI_RESEARCH_REPORT_OPENAI_MODEL",
    ):
        monkeypatch.setenv(field, "poisoned-ambient")
    config = load_bff_application_configuration(synthetic_configuration())
    assert config is not None
    assert config.research.research_report_provider == "openai"
    assert config.research.research_report_openai_model == "synthetic-model"
    assert config.research.database_url is None
    assert config.research.report_history_root is None
    assert config.research.openai_api_key is not None
    assert config.research.openai_api_key.get_secret_value() == CANARY
    assert set(synthetic_configuration()) == set(INPUT_LIMITS)
    for value in (
        config,
        config.databases,
        config.session_keys,
        config.csrf_keys,
        config.transaction_keys,
        config.pkce_keys,
        config.mutation_keys,
        config.endpoint_policy,
        config.login_credential,
        config.research,
    ):
        assert CANARY not in repr(value)


class DisabledInputs(Mapping[str, str]):
    def __getitem__(self, key: str) -> str:
        assert key == "GMI_BFF_MODE"
        return "disabled"

    def __iter__(self) -> Iterator[str]:
        raise AssertionError("Disabled mode must not enumerate configuration.")

    def __len__(self) -> int:
        raise AssertionError("Disabled mode must not enumerate configuration.")


def test_disabled_does_not_inspect_material() -> None:
    assert load_bff_application_configuration({}) is None
    assert load_bff_application_configuration(DisabledInputs()) is None


@pytest.mark.parametrize("mode", ["", "AUTH0", "local", " auth0", "auth0 ", CANARY])
def test_unknown_mode_closed(mode: str) -> None:
    with pytest.raises(BffApplicationConfigurationError, match="GMI_BFF_MODE"):
        load_bff_application_configuration({"GMI_BFF_MODE": mode})


@pytest.mark.parametrize("field", tuple(INPUT_LIMITS)[1:])
@pytest.mark.parametrize("failure", ["missing", "empty", "oversize", "control"])
def test_required_fields_fail_safely(
    field: str, failure: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    values = synthetic_configuration()
    monkeypatch.setenv(field, values[field])
    if failure == "missing":
        del values[field]
    else:
        values[field] = {
            "empty": "",
            "oversize": "x" * (INPUT_LIMITS[field] + 1),
            "control": CANARY + "\n",
        }[failure]
    with pytest.raises(BffApplicationConfigurationError) as caught:
        load_bff_application_configuration(values)
    rendered = "".join(traceback.format_exception(caught.value))
    assert CANARY not in rendered
    assert field in str(caught.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("GMI_BFF_EXPECTED_ORIGIN", "http://reports.example.invalid"),
        (
            "GMI_BFF_CALLBACK_URI",
            "https://elsewhere.example.invalid/api/v1/auth/callback",
        ),
        ("GMI_BFF_ISSUER", "https://elsewhere.example.invalid"),
        ("GMI_BFF_CONNECTION_NAME", "invalid connection"),
        ("GMI_BFF_C1_CLAIM", "https://auth0.com/claims/auth0-session-attestation"),
        (
            "GMI_BFF_PREAUTH_DATABASE_URL",
            "postgresql+psycopg://report_app:p@localhost/task_db?sslmode=disable&connect_timeout=5",
        ),
        (
            "GMI_BFF_AUTH_DATABASE_URL",
            "postgresql+psycopg://postgres:p@localhost/task_db?sslmode=disable&connect_timeout=5",
        ),
        (
            "GMI_BFF_AUTH_DATABASE_URL",
            "postgresql+psycopg://auth_app:p@elsewhere/task_db?sslmode=disable&connect_timeout=5",
        ),
        (
            "GMI_BFF_AUTH_DATABASE_URL",
            "postgresql+psycopg://auth_app:p@localhost/other?sslmode=disable&connect_timeout=5",
        ),
        (
            "GMI_BFF_AUTH_DATABASE_URL",
            "postgresql+psycopg://auth_app:p@localhost/task_db?options=-crole=postgres&connect_timeout=5",
        ),
    ],
)
def test_incompatible_bindings(field: str, value: str) -> None:
    values = synthetic_configuration()
    values[field] = value
    with pytest.raises(BffApplicationConfigurationError):
        load_bff_application_configuration(values)


@pytest.mark.parametrize(
    "bad",
    [
        '{"active":{},"active":{},"retiring":[]}',
        '{"active":{},"retiring":[],"unknown":"x"}',
        '[[[[["x"]]]]]',
        "[" + ",".join(['"x"'] * 129) + "]",
        '{"active":NaN,"retiring":[]}',
        "\ufeff{}",
        "{} trailing",
    ],
)
def test_bounded_json_rejects_ambiguous_material(bad: str) -> None:
    values = synthetic_configuration()
    values["GMI_BFF_SESSION_KEYS"] = bad
    with pytest.raises(BffApplicationConfigurationError):
        load_bff_application_configuration(values)


@pytest.mark.parametrize(
    "change",
    ["padding", "short", "noncanonical", "duplicate_id", "time", "unknown", "count"],
)
def test_rotating_material_contract(change: str) -> None:
    values = synthetic_configuration()
    ring: dict[str, Any] = json.loads(values["GMI_BFF_SESSION_KEYS"])
    if change in ("padding", "short", "noncanonical"):
        ring["active"]["key"] = {
            "padding": ring["active"]["key"] + "=",
            "short": "abc",
            "noncanonical": ring["active"]["key"][:-1] + "F",
        }[change]
    else:
        record = {
            "key_id": "old",
            "key": ring["active"]["key"],
            "retired_at": "2026-01-01T00:00:00Z",
        }
        if change == "duplicate_id":
            record["key_id"] = "g18g"
        elif change == "time":
            record["retired_at"] = "2026-01-01T00:00:00+01:00"
        elif change == "unknown":
            record["extra"] = CANARY
        ring["retiring"] = [record] * (3 if change == "count" else 1)
    values["GMI_BFF_SESSION_KEYS"] = json.dumps(ring)
    # Invalid material must fail the complete loader before resource acquisition.
    with pytest.raises(BffApplicationConfigurationError):
        load_bff_application_configuration(values)


def with_retiring_keys() -> dict[str, str]:
    values = synthetic_configuration()
    for family in ("SESSION", "CSRF", "PKCE"):
        field = f"GMI_BFF_{family}_KEYS"
        data = json.loads(values[field])
        data["retiring"] = [
            {
                "key_id": "old",
                "key": data["active"]["key"],
                "retired_at": "2026-01-01T00:00:00Z",
            }
        ]
        values[field] = json.dumps(data)
    transaction = json.loads(values["GMI_BFF_TRANSACTION_KEYS"])
    transaction["retiring"] = [
        {
            "bundle_key_id": "old00001",
            **{
                field: base64.urlsafe_b64encode(bytes([number]) * 32)
                .rstrip(b"=")
                .decode()
                for number, field in enumerate(
                    ("handle_key", "state_key", "nonce_key"), 11
                )
            },
            "retired_at": "2026-01-01T00:00:00Z",
        }
    ]
    values["GMI_BFF_TRANSACTION_KEYS"] = json.dumps(transaction)
    mutation = json.loads(values["GMI_BFF_AUTH_MUTATION_KEYS"])
    mutation["historical"] = [
        {
            "key_id": "old",
            "key": base64.urlsafe_b64encode(b"h" * 32).rstrip(b"=").decode(),
            "effective_from": "2025-12-01T00:00:00Z",
            "effective_until": "2026-01-01T00:00:00Z",
        }
    ]
    values["GMI_BFF_AUTH_MUTATION_KEYS"] = json.dumps(mutation)
    return values


def test_all_five_keyrings_keep_their_distinct_time_semantics() -> None:
    from datetime import UTC, datetime, timedelta

    config = load_bff_application_configuration(with_retiring_keys())
    assert config is not None
    start = datetime(2026, 1, 1, tzinfo=UTC)
    for ring in (config.session_keys, config.csrf_keys):
        assert ring._verification_key("old", start + timedelta(minutes=11)) is not None
        assert ring._verification_key("old", start + timedelta(days=31)) is None
        assert ring._active_key().key_id == "g18g"
    assert config.pkce_keys._decryption_key("old", observed_at=start) is not None
    assert (
        config.pkce_keys._decryption_key(
            "old", observed_at=start + timedelta(minutes=10)
        )
        is None
    )
    assert (
        config.transaction_keys._verification_bundle("old00001", observed_at=start)
        is not None
    )
    assert (
        config.transaction_keys._verification_bundle(
            "old00001", observed_at=start + timedelta(minutes=10)
        )
        is None
    )
    previous = config.mutation_keys._select_epoch(start - timedelta(seconds=1))
    current = config.mutation_keys._select_epoch(start)
    assert previous is not None and previous.key_id == "old"
    assert current is not None and current.key_id == "g18g"
    assert config.mutation_keys._select_epoch(datetime(2025, 11, 1, tzinfo=UTC)) is None


@pytest.mark.parametrize(
    "change",
    [
        "gap",
        "overlap",
        "empty_epoch",
        "duplicate_id",
        "duplicate_key",
        "wrong_timestamp",
        "noncanonical_timestamp",
        "unknown",
        "too_many",
    ],
)
def test_mutation_epoch_configuration_rejects_ambiguity(change: str) -> None:
    values = with_retiring_keys()
    field = "GMI_BFF_AUTH_MUTATION_KEYS"
    data = json.loads(values[field])
    historical = data["historical"][0]
    if change in ("gap", "overlap", "empty_epoch"):
        historical["effective_until"] = {
            "gap": "2025-12-31T00:00:00Z",
            "overlap": "2026-01-02T00:00:00Z",
            "empty_epoch": historical["effective_from"],
        }[change]
    elif change == "duplicate_id":
        historical["key_id"] = data["current"]["key_id"]
    elif change == "duplicate_key":
        historical["key"] = data["current"]["key"]
    elif change == "wrong_timestamp":
        historical["effective_from"] = "2025-02-30T00:00:00Z"
    elif change == "noncanonical_timestamp":
        historical["effective_from"] = "2025-12-01T00:00:00.000000Z"
    elif change == "unknown":
        historical["retired_at"] = historical["effective_until"]
    else:
        data["historical"] *= 3
    values[field] = json.dumps(data)
    with pytest.raises(BffApplicationConfigurationError) as caught:
        load_bff_application_configuration(values)
    assert CANARY not in "".join(traceback.format_exception(caught.value))


@pytest.mark.parametrize(
    "change", ["duplicate_key", "duplicate_id", "short_id", "time"]
)
def test_transaction_bundle_semantics(change: str) -> None:
    values = with_retiring_keys()
    field = "GMI_BFF_TRANSACTION_KEYS"
    data = json.loads(values[field])
    if change == "duplicate_key":
        data["active"]["nonce_key"] = data["active"]["state_key"]
    elif change == "duplicate_id":
        data["retiring"][0]["bundle_key_id"] = data["active"]["bundle_key_id"]
    elif change == "short_id":
        data["active"]["bundle_key_id"] = "short"
    else:
        data["retiring"][0]["retired_at"] = "2026-01-01T00:00:00+00:00"
    values[field] = json.dumps(data)
    with pytest.raises(BffApplicationConfigurationError):
        load_bff_application_configuration(values)


def test_invalid_unicode_is_secret_safe() -> None:
    values = synthetic_configuration()
    values["GMI_BFF_OPENAI_API_KEY"] = "\ud800"
    with pytest.raises(BffApplicationConfigurationError) as caught:
        load_bff_application_configuration(values)
    assert CANARY not in "".join(traceback.format_exception(caught.value))


@pytest.mark.parametrize("configured,expected", [(None, 12), ("12", 12), ("16", 16)])
def test_pdf_deadline_requires_explicit_bounded_configuration(
    configured: str | None, expected: int
) -> None:
    values = synthetic_configuration()
    if configured is not None:
        values["GMI_BFF_PDF_RENDER_SECONDS"] = configured
    parsed = load_bff_application_configuration(values)
    assert parsed is not None and parsed.pdf_render_seconds == expected


@pytest.mark.parametrize("value", ["", "13", "17", "16.0", " 16", "016", CANARY])
def test_pdf_deadline_rejects_ambiguous_or_unbounded_configuration(value: str) -> None:
    values = {**synthetic_configuration(), "GMI_BFF_PDF_RENDER_SECONDS": value}
    with pytest.raises(BffApplicationConfigurationError) as caught:
        load_bff_application_configuration(values)
    assert "GMI_BFF_PDF_RENDER_SECONDS" in str(caught.value)
    assert CANARY not in str(caught.value)


@pytest.mark.parametrize("configured", [None, "false"])
def test_product_queue_defaults_off(configured: str | None) -> None:
    values = synthetic_configuration()
    if configured is not None:
        values["GMI_BFF_PRODUCT_QUEUE_ENABLED"] = configured
    parsed = load_bff_application_configuration(values)
    assert parsed is not None and parsed.product_queue_enabled is False


@pytest.mark.parametrize("value", ["", "TRUE", " true", "1", CANARY])
def test_product_queue_rejects_ambiguous_configuration(value: str) -> None:
    values = {**synthetic_configuration(), "GMI_BFF_PRODUCT_QUEUE_ENABLED": value}
    with pytest.raises(BffApplicationConfigurationError) as caught:
        load_bff_application_configuration(values)
    assert "GMI_BFF_PRODUCT_QUEUE_ENABLED" in str(caught.value)
    assert CANARY not in str(caught.value)


@pytest.mark.parametrize("mode", ["closed", "joint_trial", "uncontrolled"])
def test_product_queue_is_explicit_and_requires_controlled_operation(mode: str) -> None:
    from game_market_intel.research_reports.cost_policy import LUNA_MODEL

    values = {**synthetic_configuration(), "GMI_BFF_PRODUCT_QUEUE_ENABLED": "true"}
    if mode != "uncontrolled":
        values["GMI_BFF_RESEARCH_MODE"] = mode
    if mode == "joint_trial":
        values["GMI_BFF_REPORT_MODEL"] = LUNA_MODEL
        values["GMI_BFF_RESEARCH_TRIAL"] = json.dumps(
            {
                "version": "private-research-v2",
                "trial_id": "00000000-0000-0000-0000-000000000123",
                "owner_user_id": "00000000-0000-0000-0000-000000000124",
            }
        )
    if mode == "uncontrolled":
        with pytest.raises(BffApplicationConfigurationError, match="PRODUCT_QUEUE"):
            load_bff_application_configuration(values)
    else:
        parsed = load_bff_application_configuration(values)
        assert parsed is not None and parsed.product_queue_enabled is True
