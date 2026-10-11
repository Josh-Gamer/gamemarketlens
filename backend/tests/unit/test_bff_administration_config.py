"""No-MFA administration opt-in retains independent database/password boundaries."""

from collections.abc import Iterator, Mapping
from dataclasses import FrozenInstanceError, fields
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_administration_config import (
    ADMINISTRATION_KEYS,
    AdministrationConfiguration,
    administration_configuration,
)
from game_market_intel.api.bff_application_config import (
    BFF_CONFIGURATION_KEYS,
    BffApplicationConfigurationError,
    load_bff_application_configuration,
)
from game_market_intel.api.bff_configuration_snapshot import BffInputSnapshot

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_password_change_http import candidate
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_password_change_http import candidate

URL = (
    "postgresql+psycopg://admin_operator:private-synthetic@localhost/task_db"
    "?sslmode=disable&connect_timeout=5"
)


def administration_inputs() -> dict[str, str]:
    return {ADMINISTRATION_KEYS[0]: "candidate", ADMINISTRATION_KEYS[1]: URL}


class Disabled(Mapping[str, str]):
    def __getitem__(self, key: str) -> str:
        assert key == ADMINISTRATION_KEYS[0], "Disabled mode read a credential."
        return "disabled"

    def __iter__(self) -> Iterator[str]:
        return iter(ADMINISTRATION_KEYS)

    def __len__(self) -> int:
        return len(ADMINISTRATION_KEYS)


def test_disabled_does_not_read_credentials_or_activate_from_ambient(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(ADMINISTRATION_KEYS[0], "candidate")
    monkeypatch.setenv(ADMINISTRATION_KEYS[1], URL)
    assert administration_configuration({}, {}) is None
    assert administration_configuration(Disabled(), {}) is None
    result = load_bff_application_configuration(synthetic_configuration())
    assert result is not None
    assert result.administration is None and not result.http.administration_enabled


def test_application_opt_in_is_frozen_secret_safe_and_has_no_mfa_condition() -> None:
    values = candidate() | administration_inputs()
    selected = BffInputSnapshot(values, BFF_CONFIGURATION_KEYS)
    values[ADMINISTRATION_KEYS[1]] = "changed-after-snapshot"
    configured = load_bff_application_configuration(selected)
    assert configured is not None and configured.administration is not None
    assert configured.http.administration_enabled and configured.http.password_candidate
    assert configured.administration.database_url.get_secret_value() == URL
    assert [field.name for field in fields(configured.administration)] == [
        "database_url"
    ]
    assert "private-synthetic" not in repr(configured)
    assert "private-synthetic" not in repr(configured.administration)
    with pytest.raises(FrozenInstanceError):
        configured.administration.database_url = SecretStr("changed")  # type: ignore[misc]


def test_opt_in_cannot_remove_password_security() -> None:
    with pytest.raises(BffApplicationConfigurationError, match=ADMINISTRATION_KEYS[0]):
        load_bff_application_configuration(
            synthetic_configuration() | administration_inputs()
        )


@pytest.mark.parametrize("mode", [True, None, "", "enabled", "candidate ", "mfa"])
def test_unknown_modes_are_not_coerced(mode: Any) -> None:
    with pytest.raises(ValueError, match="Administration configuration is invalid"):
        administration_configuration({ADMINISTRATION_KEYS[0]: mode}, {})


@pytest.mark.parametrize(
    "url",
    [
        URL.replace("admin_operator", "postgres"),
        URL.replace("admin_operator", "gmi_schema_owner"),
        URL.replace("admin_operator", "gmi_operator_function_owner"),
        URL.replace("admin_operator", "gmi_operator_runtime"),
        URL.replace("admin_operator", "gmi_administration_runtime"),
        URL.replace("admin_operator", "pg_monitor"),
        URL.replace("private-synthetic@", "@"),
        URL.replace("psycopg", "psycopg2"),
        URL.replace("connect_timeout=5", "connect_timeout=0"),
        URL.replace("sslmode=disable", "sslmode=prefer"),
        URL + "&options=-csession_replication_role%3Dreplica",
        URL + "&sslmode=require",
        URL + "\n",
        "postgresql+psycopg://private-synthetic",
    ],
)
def test_invalid_or_privileged_connection_inputs_are_secret_safe(url: str) -> None:
    with pytest.raises(
        ValueError, match="^Administration configuration is invalid.$"
    ) as caught:
        AdministrationConfiguration(SecretStr(url))
    assert "private-synthetic" not in str(caught.value)
    assert caught.value.__suppress_context__


@pytest.mark.parametrize(
    "other",
    [
        "GMI_BFF_AUTHENTICATED_DATABASE_URL",
        "GMI_BFF_PREAUTH_DATABASE_URL",
        "GMI_BFF_AUTH_DATABASE_URL",
        "GMI_BFF_PASSWORD_DATABASE_URL",
        "GMI_BFF_PASSWORD_REVALIDATION_DATABASE_URL",
    ],
)
def test_operator_cannot_share_any_application_principal(other: str) -> None:
    values = candidate() | administration_inputs()
    values[other] = URL
    with pytest.raises(ValueError, match="Administration configuration is invalid"):
        administration_configuration(values, values)


@pytest.mark.parametrize(
    "url",
    [
        URL.replace("localhost", "other.example.test"),
        URL.replace("localhost", "localhost:6432"),
        URL.replace("task_db", "other_database"),
    ],
)
def test_operator_cannot_target_a_different_database(url: str) -> None:
    values = administration_inputs() | {ADMINISTRATION_KEYS[1]: url}
    with pytest.raises(ValueError, match="Administration configuration is invalid"):
        administration_configuration(values, synthetic_configuration())
