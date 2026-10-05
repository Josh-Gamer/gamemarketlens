"""Invented edition/base sources through real protected HTTP and restricted PG."""

from __future__ import annotations

import json

import httpx

from game_market_intel.research_reports.joint_report import JointReportExport
from tests.unit.test_edition_base import identity_row, profile_row
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.research_trial_http import PREPARE, TrialFixtures


class EditionFixtures(TrialFixtures):
    def transport(self, stream):
        inner = super().transport(stream)

        async def wire(request):
            if stream == "igdb" and request.url.host == "api.igdb.com":
                query = request.content.decode("utf-8")
                assert "where id = 200;" in query
                self.requests.append((stream, request.method, request.url.path))
                is_profile = "version_parent.summary" in query
                row = profile_row() if is_profile else identity_row()
                parent = self.itad.bound_payload()[0]
                if not is_profile:
                    parent = {
                        key: parent[key]
                        for key in ("id", "name", "game_type", "external_games")
                    }
                    parent["slug"] = "synthetic-quest"
                parent["external_games"].append(
                    {"uid": "Q42", "external_game_source": {"name": "Wikidata"}}
                )
                row["version_parent"] = parent
                return httpx.Response(200, json=[row])
            return await inner.handle_async_request(request)

        return httpx.MockTransport(wire)


async def verify(client, post, headers, fixture, model, *, purchase=False):
    prepared = await post(
        PREPARE,
        dict(
            igdb_id=200,
            selected_title="Clockwork Orchard: Deluxe Edition",
            language="en",
        ),
    )
    assert prepared.status_code == 200, prepared.text
    identity = prepared.json()["data"]
    assert identity["selection"]["igdb_id"] == 200
    assert identity["edition_base"]["igdb_id"] == 1950
    assert "steam_store" in identity["edition_base"]["inherited_streams"]
    assert identity["steam_candidate"]["title"] == "Clockwork Orchard"
    assert not model.requests
    if purchase:
        from tools.verification.purchase_review_http import verify_review

        identity = await verify_review(client, post, headers, fixture, model, identity)
    selection = identity["selection"]
    before = len(fixture.requests)
    denied = await post(GENERATE, dict(selection=selection), 1)
    assert denied.status_code != 200 and not model.requests
    assert len(fixture.requests) == before
    generated = await post(GENERATE, dict(selection=selection))
    assert generated.status_code == 200, generated.text
    data = generated.json()["data"]
    assert data["history_capture"]["status"] == "saved"
    report = JointReportExport.model_validate_json(
        json.dumps(data["result"]["json_export"]), strict=True
    )
    assert report.descriptor.scope.edition_base.igdb_id == 1950
    assert report.edition_base_projection.source_game_id == 1950
    assert report.pricing.binding.igdb_id == 1950
    assert report.report.research_object.canonical_source_id == "200"
    assert report.critic_evidence.projection.binding.igdb_id == 1950
    if purchase:
        from tools.verification.purchase_review_http import verify_export

        verify_export(report, fixture)
    report_id = data["history_capture"]["report_id"]
    path = "/api/v1/reports/" + report_id
    reopened = await client.get(path, headers=headers[0])
    assert reopened.status_code == 200, reopened.text
    parent = reopened.json()["data"]
    assert parent["json_export"] == data["result"]["json_export"]
    assert (await client.get(path, headers=headers[1])).status_code == 404
    before = len(fixture.requests), len(model.requests)
    intent = await post(path + "/regeneration-intents", {})
    assert intent.status_code == 200, intent.text
    assert before == (len(fixture.requests), len(model.requests))
    body = dict(regeneration_intent_id=intent.json()["data"]["regeneration_intent_id"])
    if purchase:
        fixture.store.html = fixture.store.html.replace(
            'data-price-final="2347"', 'data-price-final=""'
        )
    child = await post("/api/v1/research-reports/regeneration-intents/run", body)
    assert child.status_code == 200, child.text
    child_data = child.json()["data"]
    assert child_data["history_capture"]["status"] == "saved"
    assert (
        child_data["result"]["json_export"]["descriptor"]
        == parent["json_export"]["descriptor"]
    )
    if purchase:
        child_report = JointReportExport.model_validate_json(
            json.dumps(child_data["result"]["json_export"]), strict=True
        )
        verify_export(child_report, fixture, missing=True)
    unchanged = await client.get(path, headers=headers[0])
    assert unchanged.json()["data"] == parent
    print(
        "Edition/base HTTP + restricted PG: exact preparation, inherited sources, "
        "generation, save/reopen, owned child, unchanged parent and cross-owner "
        "denial PASS; no migration or live provider/model request.",
        flush=True,
    )
