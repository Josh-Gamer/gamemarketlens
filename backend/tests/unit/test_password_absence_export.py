"""Owner exports preserve old projections and distinguish typed absence."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ExportError, ExportSnapshot, build_bundle
from game_market_intel.storage.postgresql.account_export import (
    _columns,
    _expected_types,
)

if TYPE_CHECKING:
    from test_account_export import NOW, SENTINEL, request_for, snapshot_for
else:
    from tests.unit.test_account_export import NOW, SENTINEL, request_for, snapshot_for


@pytest.mark.parametrize("revision", ["r5ri0026", "r5na0027"])
def test_exact_old_new_projection_and_owner_integrity(
    tmp_path: Path,
    revision: str,
) -> None:
    request = request_for(tmp_path)
    rows = snapshot_for(request).rows
    profile = fields.TABLE_PROFILES[revision]
    rows.update({name: [] for name in profile if name not in rows})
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
                strict=True,
            )
        )
    ]
    observation = dict(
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
        reset_value=None if revision == "r5na0027" else "1893456000.123456789",
        outcome="observed",
        observation_kind="absent",
        digest=SENTINEL,
    )
    rows["password_revalidation_requests"] = [observation]
    binding = dict(
        owner_user_id=request.owner,
        external_identity_id=identity,
        authorization_attempt_id=uuid4(),
        bound_at=NOW,
        replay_digest=SENTINEL,
        identity_key=SENTINEL,
        session_id=SENTINEL,
    )
    if revision == "r5na0027":
        rows["password_first_bindings"] = [binding]
    snapshot = ExportSnapshot(NOW, NOW, rows, revision)
    bundle = build_bundle(request, snapshot)
    assert SENTINEL.encode() not in b"".join(bundle.members.values())
    exported = json.loads(bundle.members["password_revalidation_requests.json"])[0]
    assert set(exported) == set(profile["password_revalidation_requests"])
    if revision == "r5na0027":
        assert (
            exported["reset_value"] is None and exported["observation_kind"] == "absent"
        )
        assert set(
            json.loads(bundle.members["password_first_bindings.json"])[0]
        ) == set(fields.ABSENCE_TABLE_FIELDS["password_first_bindings"])
        for field in ("owner_user_id", "external_identity_id"):
            original = binding[field]
            binding[field] = uuid4()
            with pytest.raises(ExportError, match="integrity"):
                build_bundle(request, snapshot)
            binding[field] = original
    else:
        assert "observation_kind" not in exported
        assert "password_first_bindings.json" not in bundle.members
    assert "password_change_signals.json" not in bundle.members
    for table, columns in profile.items():
        assert set(_expected_types(table)) >= set(columns)
        selected = _columns(table, "t", columns).as_string()
        assert all('"' + column + '"' in selected for column in columns)
