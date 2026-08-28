from pydantic import SecretStr
from pytest import MonkeyPatch

from game_market_intel.config import load_settings

PROVIDER_ENV_NAMES = (
    "GMI_PROVIDER",
    "OPENAI_MODEL",
    "GMI_RESEARCH_REPORT_PROVIDER",
    "GMI_RESEARCH_REPORT_OPENAI_MODEL",
    "OPENAI_API_KEY",
    "GMI_IGDB_CLIENT_ID",
    "GMI_IGDB_CLIENT_SECRET",
    "GMI_PROJECT_STORAGE_ROOT",
    "GMI_REPORT_HISTORY_ROOT",
    "GMI_DATABASE_URL",
    "GMI_TEST_DATABASE_URL",
)


def _clear_provider_environment(monkeypatch: MonkeyPatch) -> None:
    for name in PROVIDER_ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


def test_missing_env_file_defaults_to_mock(
    monkeypatch: MonkeyPatch,
) -> None:
    _clear_provider_environment(monkeypatch)

    settings = load_settings("missing.env")

    assert settings.provider == "mock"
    assert settings.openai_api_key is None
    assert settings.openai_model is None
    assert settings.research_report_provider == "mock"
    assert settings.research_report_openai_model is None
    assert settings.database_url is None


def test_settings_load_committed_env_example(monkeypatch: MonkeyPatch) -> None:
    _clear_provider_environment(monkeypatch)

    settings = load_settings(".env.example")

    assert settings.provider == "mock"
    assert settings.openai_api_key is None
    assert settings.openai_model is None
    assert settings.research_report_provider == "mock"
    assert settings.research_report_openai_model is None
    assert settings.report_history_root is None
    assert settings.database_url is None


def test_environment_configures_openai_and_masks_key(
    monkeypatch: MonkeyPatch,
) -> None:
    _clear_provider_environment(monkeypatch)
    credential_marker = "credential-placeholder"
    monkeypatch.setenv("GMI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", credential_marker)
    monkeypatch.setenv("OPENAI_MODEL", "unit-test-model")

    settings = load_settings(None)

    assert settings.provider == "openai"
    assert settings.openai_api_key is not None
    assert settings.openai_api_key.get_secret_value() == credential_marker
    assert settings.openai_model == "unit-test-model"
    assert credential_marker not in repr(settings)


def test_blank_optional_provider_values_are_unset(
    monkeypatch: MonkeyPatch,
) -> None:
    _clear_provider_environment(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "   ")
    monkeypatch.setenv("OPENAI_MODEL", "   ")
    monkeypatch.setenv("GMI_RESEARCH_REPORT_OPENAI_MODEL", "   ")
    monkeypatch.setenv("GMI_REPORT_HISTORY_ROOT", "   ")
    monkeypatch.setenv("GMI_DATABASE_URL", "   ")

    settings = load_settings(None)

    assert settings.openai_api_key is None
    assert settings.openai_model is None
    assert settings.research_report_openai_model is None
    assert settings.report_history_root is None
    assert settings.database_url is None


def test_database_url_is_optional_secret_and_masked(
    monkeypatch: MonkeyPatch,
) -> None:
    _clear_provider_environment(monkeypatch)
    database_url_marker = "postgresql+psycopg://unit_user@/unit_database"
    monkeypatch.setenv("GMI_DATABASE_URL", database_url_marker)

    settings = load_settings(None)

    assert isinstance(settings.database_url, SecretStr)
    assert settings.database_url.get_secret_value() == database_url_marker
    assert database_url_marker not in repr(settings)


def test_report_history_root_is_explicit_and_independent(
    monkeypatch: MonkeyPatch,
) -> None:
    _clear_provider_environment(monkeypatch)
    monkeypatch.setenv("GMI_PROJECT_STORAGE_ROOT", "project-records")
    monkeypatch.setenv("GMI_REPORT_HISTORY_ROOT", "automatic-report-history")

    settings = load_settings(None)

    assert str(settings.project_storage_root) == "project-records"
    assert str(settings.report_history_root) == "automatic-report-history"


def test_research_report_provider_is_independent(
    monkeypatch: MonkeyPatch,
) -> None:
    _clear_provider_environment(monkeypatch)
    monkeypatch.setenv("GMI_PROVIDER", "openai")
    monkeypatch.setenv("GMI_RESEARCH_REPORT_PROVIDER", "mock")
    monkeypatch.setenv("OPENAI_MODEL", "existing-analysis-model")

    settings = load_settings(None)

    assert settings.provider == "openai"
    assert settings.openai_model == "existing-analysis-model"
    assert settings.research_report_provider == "mock"
    assert settings.research_report_openai_model is None


def test_research_report_openai_model_is_loaded_separately(
    monkeypatch: MonkeyPatch,
) -> None:
    _clear_provider_environment(monkeypatch)
    monkeypatch.setenv("GMI_RESEARCH_REPORT_PROVIDER", "openai")
    monkeypatch.setenv("GMI_RESEARCH_REPORT_OPENAI_MODEL", "research-model")

    settings = load_settings(None)

    assert settings.provider == "mock"
    assert settings.research_report_provider == "openai"
    assert settings.research_report_openai_model == "research-model"
