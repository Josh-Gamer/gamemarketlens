"""C17 actual protected BFF/PG publication with synthetic browser input."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.verification.opencritic_pg_flow import GENERATE, ledger


async def verify(
    admin: Any,
    client: Any,
    post: Any,
    headers: dict[str, str],
    fixture: Any,
    model: Any,
    root: str,
    originals: dict[str, Any],
    output: Path,
    gates: list[str],
) -> str:
    selection = {
        "igdb_id": 1950,
        "selected_title": "Clockwork Orchard",
        "research_object_revision": 1,
    }
    before = (len(fixture.requests), len(model.requests), ledger(admin))
    search = await post(
        "/api/v1/game-identities/matches/resolve",
        {"game_name": "Clockwork Orchard", "language": "en"},
    )
    assert search.status_code == 200, search.text
    candidate = search.json()["data"]["steam_candidate"]
    assert candidate["binding"]["provider_id"] == str(fixture.store.app_id)
    assert candidate["source_url"] == (
        f"https://store.steampowered.com/app/{fixture.store.app_id}/"
    )
    begin = {
        "selection": selection,
        "steam_supplement": {
            "previous_report_id": root,
            "handoff": dict(
                fixture.store.selected_store(),
                handoff_stage="begin",
            ),
        },
    }
    pairing = await post(GENERATE, begin)
    assert pairing.status_code == 200, pairing.text
    pair = pairing.json()["data"]
    assert pair["operation"] == "joint_steam_supplement_pairing"
    assert (len(fixture.requests), len(model.requests), ledger(admin)) == before
    gates.append("c17_discovery_pairing_zero_source_model_or_cost_reservation")
    print(gates[-1] + ": PASS", flush=True)

    handoff = fixture.store.submission(pair)
    submitted = {
        "selection": selection,
        "steam_supplement": {"previous_report_id": root, "handoff": handoff},
    }
    # If a direct Store request escapes the capsule branch, this stream fails.
    fixture.failures["steam_store"] = 503
    response = await post(GENERATE, submitted)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["history_capture"]["status"] == "saved", data
    report_id = data["history_capture"]["report_id"]
    detail = await client.get("/api/v1/reports/" + report_id, headers=headers)
    assert detail.status_code == 200, detail.text
    public = detail.json()["data"]
    exported = public["json_export"]
    assert exported == data["result"]["json_export"]
    assert public["summary"]["root_report_id"] == report_id
    assert public["summary"]["parent_report_id"] is None
    assert public["summary"]["generation_number"] == 0
    provenance = exported["descriptor"]["steam_supplement"]
    assert provenance["previous_report_id"] == root
    assert provenance["relationship"] == "new_input_scope_root"
    store, reviews = exported["outcomes"][2:4]
    assert store["disposition"] == reviews["disposition"] == "acquired"
    assert store["attempt_count"] == store["authorized_dispatch_count"] == 0
    assert store["observed_response_count"] == 0
    assert reviews["observed_response_count"] > 0
    assert all(row[0] != "steam_store" for row in fixture.requests[before[0] :])
    assert len(model.requests) == before[1] + 2
    for kind, artifact in public["artifacts"].items():
        download = await client.get(artifact["download_path"], headers=headers)
        assert download.status_code == 200
        assert len(download.content) == artifact["byte_count"]
        assert hashlib.sha256(download.content).hexdigest() == artifact["sha256"]
        assert pair["pairing_token"].encode() not in download.content
        assert b"page_html" not in download.content
        if kind == "json":
            assert json.loads(download.content) == exported
        (output / ("c17-supplement." + kind)).write_bytes(download.content)
    unchanged = await client.get("/api/v1/reports/" + root, headers=headers)
    assert unchanged.status_code == 200
    for kind, artifact in unchanged.json()["data"]["artifacts"].items():
        download = await client.get(artifact["download_path"], headers=headers)
        assert download.content == originals["root:" + kind]
    gates.append("c17_new_input_root_save_reopen_originals_exact_reviews_independent")
    print(gates[-1] + ": PASS", flush=True)

    settled = (len(fixture.requests), len(model.requests), ledger(admin))
    replay = await post(GENERATE, submitted)
    assert replay.status_code == 409, replay.text
    intent = await post("/api/v1/reports/" + report_id + "/regeneration-intents", {})
    assert intent.status_code == 409, intent.text
    assert (len(fixture.requests), len(model.requests), ledger(admin)) == settled
    # Remove only this verifier's extra saved report; existing R4 slot assertions stay.
    deleted = await client.request(
        "DELETE", "/api/v1/reports/" + report_id, headers=headers, json={}
    )
    assert deleted.status_code == 200, deleted.text
    fixture.failures.pop("steam_store")
    gates.append("c17_consumed_pair_and_old_same_scope_entry_refuse_zero_IO")
    print(f"{gates[-1]}: PASS", flush=True)
    return report_id
