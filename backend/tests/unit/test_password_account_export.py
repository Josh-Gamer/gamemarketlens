"""R5 exports only attributable metadata and retain all predecessor projections."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ExportError, ExportSnapshot, build_bundle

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


def test_r5_export_whitelists_owned_receipts_and_authentication_basis(
    tmp_path: Path,
) -> None:
    request = request_for(tmp_path)
    rows = snapshot_for(request).rows
    rows.update({table: [] for table in fields.ALL_TABLE_FIELDS if table not in rows})
    session = session_for(request.owner)
    rows["application_sessions"] = [session]
    rows["owner_password_security"] = [
        {
            "owner_user_id": request.owner,
            "reset_text": "2030-01-01T00:00:00.000000001Z",
            "cutoff_second": int(NOW.timestamp()) + 1,
            "decision_at": NOW,
            "secret": SENTINEL,
        }
    ]
    rows["password_change_receipts"] = [
        {
            "namespace": "r5-password-change-v1",
            "delivery_id": uuid4(),
            "owner_user_id": request.owner,
            "reset_text": None,
            "sent_at": NOW,
            "received_at": NOW,
            "decision_at": NOW,
            "outcome": "unorderable",
            "body_digest": SENTINEL,
            "subject": SENTINEL,
        }
    ]
    rows["password_session_evidence"] = [
        {
            "session_id": session["session_id"],
            "owner_user_id": request.owner,
            "authorization_attempt_id": uuid4(),
            "auth_time": int(NOW.timestamp()),
            "issued_at": int(NOW.timestamp()),
            "policy_version": "r5-fresh-auth-300-v1",
            "deadline": NOW,
            "credential_digest": SENTINEL,
        }
    ]
    snapshot = ExportSnapshot(NOW, NOW, rows, "r5ps0017")
    bundle = build_bundle(request, snapshot)
    assert SENTINEL.encode() not in b"".join(bundle.members.values())
    for table, columns in fields.PASSWORD_TABLE_FIELDS.items():
        projection = json.loads(bundle.members[table + ".json"])
        for record in projection:
            assert set(record) == set(columns)
            assert record["owner_user_id"] == str(request.owner)
    rows["password_session_evidence"][0]["session_id"] = uuid4()
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, snapshot)
    rows["password_session_evidence"][0]["session_id"] = session["session_id"]
    rows["password_change_receipts"][0]["owner_user_id"] = uuid4()
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, snapshot)


@pytest.mark.parametrize("revision", ["r4it0016", "r5ps0017"])
def test_required_revision_categories_cannot_be_omitted(
    tmp_path: Path, revision: str
) -> None:
    request = request_for(tmp_path)
    rows = snapshot_for(request).rows
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, ExportSnapshot(NOW, NOW, rows, revision))
