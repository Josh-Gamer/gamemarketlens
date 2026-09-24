"""Five shared slots and explicit deletion through the actual protected BFF."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text

from tools.verification.opencritic_pg_flow import GENERATE, ledger


async def verify(
    admin: Any,
    client: Any,
    post: Any,
    headers: dict[str, str],
    fixture: Any,
    model: Any,
    root: str,
    scope: dict[str, Any],
    gates: list[str],
) -> list[str]:
    body = {
        "selection": {
            "igdb_id": 1950,
            "selected_title": "Clockwork Orchard",
            "research_object_revision": 1,
        }
    }
    # Expired identity is renewed only by the already budgeted exact-ID reads.
    fixture.failures.clear()
    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.joint_identity_manifests SET "
                "verified_at=statement_timestamp()-interval '25 hours',"
                "expires_at=statement_timestamp()-interval '1 hour' "
                "WHERE owner_user_id=(SELECT owner_user_id FROM "
                "gmi.automatic_reports WHERE report_id=:root)"
            ),
            {"root": root},
        )
    extra = []
    for index in range(3):
        response = await post(GENERATE, body)
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["history_capture"]["status"] == "saved"
        assert data["result"]["json_export"]["descriptor"]["scope"] == scope
        extra.append(data["history_capture"]["report_id"])
        if index == 0:
            assert all(
                row["disposition"] == "acquired"
                for row in data["result"]["json_export"]["outcomes"]
            )
            with admin.connect() as connection:
                assert (
                    connection.scalar(
                        text(
                            "SELECT expires_at>clock_timestamp() AND "
                            "expires_at-verified_at=interval '24 hours' FROM "
                            "gmi.joint_identity_manifests WHERE owner_user_id="
                            "(SELECT owner_user_id FROM gmi.automatic_reports "
                            "WHERE report_id=:root)"
                        ),
                        {"root": root},
                    )
                    is True
                )
            gates.append("joint_expired_manifest_exact_ID_renewal_same_scope_no_search")
            print(gates[-1] + ": PASS", flush=True)
    before = (len(fixture.requests), len(model.requests), ledger(admin))
    refused = await post(GENERATE, body)
    assert refused.status_code == 409, refused.text
    assert (len(fixture.requests), len(model.requests), ledger(admin)) == before
    listing = await client.get("/api/v1/reports", headers=headers)
    assert len(listing.json()["data"]["reports"]) == 5
    for report_id in extra:
        deleted = await client.request(
            "DELETE", "/api/v1/reports/" + report_id, headers=headers, json={}
        )
        assert deleted.status_code == 200, deleted.text
        missing = await client.get("/api/v1/reports/" + report_id, headers=headers)
        assert missing.status_code == 404
        intent = await post(
            "/api/v1/reports/" + report_id + "/regeneration-intents", {}
        )
        assert intent.status_code == 409, intent.text
        assert intent.json()["errors"][0]["code"] == "continuation_unavailable"
    assert (len(fixture.requests), len(model.requests), ledger(admin)) == before
    assert (
        await client.get("/api/v1/reports/" + root, headers=headers)
    ).status_code == 200
    listing = await client.get("/api/v1/reports", headers=headers)
    assert len(listing.json()["data"]["reports"]) == 2
    gates.append(
        "joint_five_slots_full_refusal_zero_IO_explicit_delete_no_auto_eviction"
    )
    print(f"{gates[-1]}: PASS", flush=True)
    return extra
