"""Disabled configuration and owner-export privacy for independent checks."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ExportError, ExportSnapshot, build_bundle
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_revalidation_config import (
    REVALIDATION_KEYS,
    revalidation_configuration,
)

if TYPE_CHECKING:
    from test_account_export import NOW, SENTINEL, request_for, snapshot_for
    from test_bff_application_config import synthetic_configuration
else:
    from tests.unit.test_account_export import NOW, SENTINEL, request_for, snapshot_for
    from tests.unit.test_bff_application_config import synthetic_configuration


class DisabledSecrets(Mapping[str, str]):
    def __init__(self) -> None:
        self._data = synthetic_configuration()

    def __getitem__(self, key: str) -> str:
        if key in REVALIDATION_KEYS[1:]:
            raise AssertionError("Disabled optional secret was read.")
        return self._data[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)


def test_disabled_graph_never_reads_optional_independent_secrets() -> None:
    configured = load_bff_application_configuration(DisabledSecrets())
    assert configured is not None
    assert configured.password_revalidation is None


def test_independent_config_binding_and_secret_redaction() -> None:
    values = synthetic_configuration()
    values["GMI_BFF_ISSUER"] = "https://synthetic.us.auth0.com/"
    url = (
        "postgresql+psycopg://check_app:synthetic@localhost/task_db"
        "?sslmode=disable&connect_timeout=5"
    )
    source = dict(zip(REVALIDATION_KEYS, ("candidate", "separate", SENTINEL, url)))
    result = revalidation_configuration(source, values)
    assert result is not None
    assert SENTINEL not in repr(result)
    custom = revalidation_configuration(
        source
        | {"GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER": values["GMI_BFF_ISSUER"]},
        values | {"GMI_BFF_ISSUER": "https://login.synthetic-gmi.example.invalid/"},
    )
    assert custom is not None
    assert custom.management.issuer == "https://login.synthetic-gmi.example.invalid/"
    assert custom.management.management_origin == values["GMI_BFF_ISSUER"]
    assert SENTINEL not in repr(custom)
    for key, value in (
        (REVALIDATION_KEYS[0], "enabled"),
        (REVALIDATION_KEYS[1], values["GMI_BFF_CLIENT_ID"]),
        (REVALIDATION_KEYS[2], values["GMI_BFF_LOGIN_CLIENT_SECRET"]),
        (REVALIDATION_KEYS[3], url.replace("check_app", "auth_app")),
        (REVALIDATION_KEYS[3], url.replace("localhost", "elsewhere.invalid")),
        (REVALIDATION_KEYS[3], url + "&options=bad"),
        (REVALIDATION_KEYS[3], url.replace("connect_timeout=5", "connect_timeout=10")),
    ):
        with pytest.raises(ValueError):
            revalidation_configuration(source | {key: value}, values)


def test_independent_export_is_owned_exact_and_excludes_secrets(tmp_path: Path) -> None:
    request = request_for(tmp_path)
    rows = snapshot_for(request).rows
    rows.update(
        {name: [] for name in fields.TABLE_PROFILES["r5ir0022"] if name not in rows}
    )
    identity = uuid4()
    rows["external_identities"] = [
        dict(
            zip(
                fields.IDENTITY,
                (
                    identity,
                    request.owner,
                    "https://synthetic.us.auth0.com/",
                    "auth0|synthetic-export",
                    "synthetic@example.invalid",
                    True,
                    NOW,
                    NOW,
                ),
            )
        )
    ]
    row = dict(
        request_id=uuid4(),
        external_identity_id=identity,
        owner_user_id=request.owner,
        policy_request_id=uuid4(),
        started_at=NOW,
        deadline=NOW + timedelta(seconds=10),
        valid_until=NOW + timedelta(seconds=600),
        token_permitted=True,
        user_permitted=True,
        received_at=NOW,
        decision_at=NOW,
        confirmed_at=NOW,
        reset_value="1893456000.123456789",
        outcome="observed",
        response_digest=SENTINEL,
        raw_profile=SENTINEL,
        access_token=SENTINEL,
        client_secret=SENTINEL,
    )
    rows["password_revalidation_requests"] = [row]
    snapshot = ExportSnapshot(NOW, NOW, rows, "r5ir0022")
    bundle = build_bundle(request, snapshot)
    assert SENTINEL.encode() not in b"".join(bundle.members.values())
    exported = json.loads(bundle.members["password_revalidation_requests.json"])
    assert set(exported[0]) == set(
        fields.REVALIDATION_TABLE_FIELDS["password_revalidation_requests"]
    )
    assert exported[0]["reset_value"] == "1893456000.123456789"
    for key in ("owner_user_id", "external_identity_id"):
        original = row[key]
        row[key] = uuid4()
        with pytest.raises(ExportError, match="integrity"):
            build_bundle(request, snapshot)
        row[key] = original
