"""Synthetic native Steam capsules through actual sessions and restricted task PG."""

from __future__ import annotations

import json

from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from tests.unit.test_private_research_identity import Wiki
from tools.verification.opencritic_pg_flow import GENERATE, ledger
from tools.verification.research_trial_http import PREPARE
from tools.verification.steam_access_http import child_choice, root_choice


class NativeSupplementWiki(Wiki):
    def __init__(self):
        super().__init__("steam")

    async def get_match_entities(self, qids, language, *, timeout_seconds):
        response = await super().get_match_entities(
            qids, language, timeout_seconds=timeout_seconds
        )
        body = json.loads(response.body)
        body["entities"]["Q42"]["claims"]["P1733"][0]["mainsnak"]["datavalue"][
            "value"
        ] = "123456"
        encoded = json.dumps(body).encode("utf-8")
        return WikidataHttpResponse(
            200, "application/json", str(len(encoded)), False, encoded
        )


async def verify(admin, client, post, headers, fixture, model, owner):
    for source, source_id in (("Steam", "123456"), ("Wikidata", "Q42")):
        fixture.store.case = "ok"
        prepared = await post(
            PREPARE,
            dict(
                canonical_source=source,
                canonical_source_id=source_id,
                selected_title="Clockwork Orchard",
                language="en",
            ),
        )
        assert prepared.status_code == 200, prepared.text
        identity = prepared.json()["data"]
        selection = identity["selection"]
        assert "igdb_id" not in selection
        candidate = identity["steam_candidate"]
        assert candidate["binding"]["provider_id"] == "123456"
        fixture.store.case = "age"
        root = await root_choice(
            admin, client, post, headers, fixture, model, selection, owner
        )
        assert root.status_code == 200, root.text
        data = root.json()["data"]
        assert data["history_capture"]["status"] == "saved"
        root_id = data["history_capture"]["report_id"]
        original = await client.get("/api/v1/reports/" + root_id, headers=headers[0])
        assert original.status_code == 200
        original_body = original.json()["data"]
        if source == "Steam":
            await child_choice(admin, client, post, headers, fixture, model, root_id)
        originals = {}
        for kind, artifact in original_body["artifacts"].items():
            response = await client.get(artifact["download_path"], headers=headers[0])
            assert response.status_code == 200
            originals[kind] = response.content

        before = len(fixture.requests), len(model.requests), ledger(admin)
        begin = dict(
            selection=selection,
            steam_supplement=dict(
                previous_report_id=root_id,
                handoff=dict(
                    selection,
                    handoff_stage="begin",
                    steam_app_id=123456,
                    steam_expected_title=candidate["title"],
                ),
            ),
        )
        denied = await post(GENERATE, begin, 1)
        assert denied.status_code != 200
        paired = await post(GENERATE, begin)
        assert paired.status_code == 200, paired.text
        pair = paired.json()["data"]
        assert pair["research_object"]["canonical_source"] == source
        assert "igdb_id" not in pair["research_object"]
        assert (len(fixture.requests), len(model.requests), ledger(admin)) == before
        capture = fixture.store.submission(pair)
        capture.pop("igdb_id")
        capture.update(pair["research_object"])
        capture["handoff_stage"] = "submit"
        submitted = dict(
            selection=selection,
            steam_supplement=dict(previous_report_id=root_id, handoff=capture),
        )
        response = await post(GENERATE, submitted)
        assert response.status_code == 200, response.text
        saved = response.json()["data"]
        assert saved["history_capture"]["status"] == "saved"
        report_id = saved["history_capture"]["report_id"]
        reopened = await client.get("/api/v1/reports/" + report_id, headers=headers[0])
        assert reopened.status_code == 200
        public = reopened.json()["data"]
        exported = public["json_export"]
        assert exported == saved["result"]["json_export"]
        assert exported["igdb_projection"] is None
        assert exported["report"]["research_object"]["canonical_source"] == source
        assert public["summary"]["root_report_id"] == report_id
        assert public["summary"]["parent_report_id"] is None
        assert public["summary"]["generation_number"] == 0
        assert (
            exported["descriptor"]["steam_supplement"]["previous_report_id"] == root_id
        )
        store, reviews = exported["outcomes"][2:4]
        assert store["disposition"] == reviews["disposition"] == "acquired"
        assert store["attempt_count"] == store["authorized_dispatch_count"] == 0
        assert store["observed_response_count"] == 0
        assert reviews["observed_response_count"] > 0
        assert all(s != "steam_store" for s, _, _ in fixture.requests[before[0] :])
        assert len(model.requests) == before[1] + 2
        for artifact in public["artifacts"].values():
            download = await client.get(artifact["download_path"], headers=headers[0])
            assert download.status_code == 200
            assert pair["pairing_token"].encode() not in download.content
            assert b"page_html" not in download.content
        unchanged = await client.get("/api/v1/reports/" + root_id, headers=headers[0])
        assert unchanged.json()["data"] == original_body
        for kind, artifact in original_body["artifacts"].items():
            download = await client.get(artifact["download_path"], headers=headers[0])
            assert download.content == originals[kind]
        settled = len(fixture.requests), len(model.requests), ledger(admin)
        replay = await post(GENERATE, submitted)
        assert replay.status_code == 409, replay.text
        assert (len(fixture.requests), len(model.requests), ledger(admin)) == settled
        foreign = await client.get("/api/v1/reports/" + report_id, headers=headers[1])
        assert foreign.status_code == 404
        print(
            source + " native supplement: exact pairing, zero-IO begin, saved capsule, "
            "independent reviews, unchanged original, cross-owner/replay denial PASS",
            flush=True,
        )
    assert not any(s == "igdb" for s, _, _ in fixture.requests)
