"""Successor export allowlist and fixed session identity regression cases."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ExportError, ExportSnapshot, build_bundle
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_rotation import _validate_rotated_result
from game_market_intel.storage.auth import ApplicationSessionRotationResult

if TYPE_CHECKING:
    from test_account_export import (
        NOW,
        SENTINEL,
        request_for,
        session_for,
        snapshot_for,
    )
else:
    from tests.unit.test_account_export import (
        NOW,
        SENTINEL,
        request_for,
        session_for,
        snapshot_for,
    )


def test_export_intent_is_owned_bounded_and_excludes_credential_material(
    tmp_path: Path,
) -> None:
    request = request_for(tmp_path)
    rows = snapshot_for(request).rows
    rows.update(
        {table: [] for table in fields.TABLE_PROFILES["r5su0021"] if table not in rows}
    )
    session = session_for(request.owner)
    rows["application_sessions"] = [session]
    rows["session_revocation_intents"] = [
        {
            "intent_id": uuid4(),
            "owner_user_id": request.owner,
            "session_id": session["session_id"],
            "purpose": "revoke_all",
            "target_session_id": None,
            "created_at": NOW,
            "expires_at": NOW + timedelta(minutes=10),
            "authorization_attempt_id": None,
            "state": "pending",
            "credential_digest": SENTINEL,
            "issuer": SENTINEL,
            "subject": SENTINEL,
            "consumed_xid": SENTINEL,
        }
    ]
    snapshot = ExportSnapshot(NOW, NOW, rows, "r5su0021")
    bundle = build_bundle(request, snapshot)
    assert SENTINEL.encode() not in b"".join(bundle.members.values())
    exported = json.loads(bundle.members["session_revocation_intents.json"])
    assert len(exported) == 1
    assert set(exported[0]) == set(
        fields.USABILITY_TABLE_FIELDS["session_revocation_intents"]
    )
    rows["session_revocation_intents"][0]["owner_user_id"] = uuid4()
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, snapshot)
    rows["session_revocation_intents"][0]["owner_user_id"] = request.owner
    rows["session_revocation_intents"][0]["target_session_id"] = uuid4()
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, snapshot)
    rows["session_revocation_intents"][0]["target_session_id"] = None
    rows["session_revocation_intents"].append(
        dict(rows["session_revocation_intents"][0])
    )
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, snapshot)


def test_rotation_preserves_absolute_but_accepts_concurrent_idle() -> None:
    context = SafeAuthenticatedSessionContext(
        uuid4(),
        "user",
        uuid4(),
        NOW,
        NOW,
        NOW + timedelta(minutes=30),
        NOW + timedelta(hours=4),
        b"A" * 32,
        V2,
    )
    value = ApplicationSessionRotationResult(
        "rotated",
        context.user_id,
        context.session_id,
        NOW + timedelta(seconds=2),
        NOW + timedelta(minutes=31),
        context.absolute_expires_at,
        1,
    )
    _validate_rotated_result(
        value,
        context=context,
        observed_at=NOW,
        expected_idle_expires_at=context.idle_expires_at,
    )
    for rejected in (
        replace(value, idle_expires_at=NOW + timedelta(minutes=29)),
        replace(value, absolute_expires_at=NOW + timedelta(hours=5)),
        replace(value, session_id=uuid4()),
        replace(value, user_id=uuid4()),
    ):
        with pytest.raises(ValueError):
            _validate_rotated_result(
                rejected,
                context=context,
                observed_at=NOW,
                expected_idle_expires_at=context.idle_expires_at,
            )
