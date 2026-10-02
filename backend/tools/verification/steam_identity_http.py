"""Exact Steam review, pairing and saved evidence through private HTTP/PG."""

from __future__ import annotations

import json

from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.research_trial_http import PREPARE


async def verify(client, post, headers, fixture, model):
    prepared = await post(
        PREPARE,
        dict(
            canonical_source="Wikidata",
            canonical_source_id="Q42",
            selected_title="Clockwork Orchard",
            language="en",
        ),
    )
    assert prepared.status_code == 200, prepared.text
    identity = prepared.json()["data"]
    assert identity["bound_streams"] == ["wikidata"]
    selection = identity["selection"]
    inspect = dict(
        action="review_source",
        stage="inspect",
        selection=selection,
        provider="steam_store",
        provider_id="123456",
    )
    before = len(fixture.requests)
    denied = await post(PREPARE, inspect, 1)
    assert denied.status_code != 200 and len(fixture.requests) == before
    inspected = await post(PREPARE, inspect)
    assert inspected.status_code == 200, inspected.text
    candidate = inspected.json()["data"]
    assert candidate["conflict"] is None
    assert candidate["record"]["steam_app_id"] == 123456
    assert len(fixture.requests) == before + 1 and not model.requests
    confirmed = await post(
        PREPARE, dict(inspect, stage="confirm", record=candidate["record"])
    )
    assert confirmed.status_code == 200, confirmed.text
    revised = confirmed.json()["data"]
    assert (
        revised["selection"]["research_object_revision"]
        > selection["research_object_revision"]
    )
    assert set(revised["bound_streams"]) == {
        "wikidata",
        "steam_store",
        "steam_reviews",
        "opencritic",
        "itad",
    }
    assert revised["steam_candidate"]["binding"]["method"] == (
        "author_confirmed_candidate"
    )
    assert not model.requests
    selection = revised["selection"]
    begin = dict(
        selection=selection,
        steam_supplement=dict(
            previous_report_id=None,
            handoff=dict(
                selection,
                handoff_stage="begin",
                steam_app_id=123456,
                steam_expected_title="Clockwork Orchard",
            ),
        ),
    )
    count = len(fixture.requests)
    paired = await post(GENERATE, begin)
    assert paired.status_code == 200, paired.text
    pair = paired.json()["data"]
    assert pair["research_object"]["steam_app_id"] == 123456
    assert pair["research_object"]["canonical_source"] == "Wikidata"
    assert len(fixture.requests) == count and not model.requests
    capture = fixture.store.submission(pair)
    capture.pop("igdb_id")
    capture.update(pair["research_object"])
    capture["handoff_stage"] = "submit"
    fixture.failures["steam_store"] = 503
    generated = await post(
        GENERATE,
        dict(
            selection=selection,
            steam_supplement=dict(previous_report_id=None, handoff=capture),
        ),
    )
    assert generated.status_code == 200, generated.text
    data = generated.json()["data"]
    assert data["history_capture"]["status"] == "saved"
    exported = data["result"]["json_export"]
    JointReportExport.model_validate_json(json.dumps(exported), strict=True)
    for stream in ("steam_store", "steam_reviews", "itad"):
        outcome = next(row for row in exported["outcomes"] if row["stream"] == stream)
        assert outcome["disposition"] == "acquired", outcome
    assert len(model.requests) == 2
    assert not any(stream == "steam_store" for stream, _, _ in fixture.requests[count:])
    report_id = data["history_capture"]["report_id"]
    path = "/api/v1/reports/" + report_id
    reopened = await client.get(path, headers=headers[0])
    assert reopened.status_code == 200
    public = reopened.json()["data"]
    assert public["json_export"] == exported
    assert (await client.get(path, headers=headers[1])).status_code == 404
    for artifact in public["artifacts"].values():
        result = await client.get(artifact["download_path"], headers=headers[0])
        assert result.status_code == 200
        assert b"page_html" not in result.content
        assert pair["pairing_token"].encode() not in result.content
    print(
        "Steam inspect/confirm, owner isolation, new revision, exact pairing, "
        "capsule publication, independent Reviews/ITAD, saved exports: PASS",
        flush=True,
    )
