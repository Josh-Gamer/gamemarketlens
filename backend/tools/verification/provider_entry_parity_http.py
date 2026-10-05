"""Invented cross-source identities through private HTTP and restricted PG."""

from __future__ import annotations

import json

import httpx

from game_market_intel.research_reports.joint_report import JointReportExport
from tests.unit.test_private_research_identity import Wiki
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.research_trial_http import PREPARE, TrialFixtures

ALIAS = "CLOCKWORK ORCHARD Δ"


class ParityWiki(Wiki):
    def __init__(self):
        super().__init__("igdb")

    async def get_match_entities(self, qids, language, *, timeout_seconds):
        response = await super().get_match_entities(
            qids, language, timeout_seconds=timeout_seconds
        )
        payload = json.loads(response.body)
        entity = payload["entities"]["Q42"]
        entity["claims"]["P1733"] = [
            {
                "mainsnak": {
                    "snaktype": "value",
                    "property": "P1733",
                    "datatype": "external-id",
                    "datavalue": {"value": "123456", "type": "string"},
                },
                "type": "statement",
                "rank": "normal",
            }
        ]
        entity["aliases"] = {"mul": [{"language": "mul", "value": ALIAS}]}
        body = json.dumps(payload).encode("utf-8")
        return type(response)(200, "application/json", str(len(body)), False, body)


class ParityFixtures(TrialFixtures):
    def __init__(self):
        super().__init__()
        self.kind = "remake"

    def transport(self, stream):
        inner = super().transport(stream)

        async def wire(request):
            response = await inner.handle_async_request(request)
            if stream == "igdb" and request.url.host == "api.igdb.com":
                rows = response.json()
                for row in rows:
                    row["game_type"] = {"type": self.kind.title()}
                    row["external_games"] = [
                        {"uid": "Q42", "external_game_source": {"name": "Wikidata"}}
                    ]
                return httpx.Response(200, json=rows)
            if stream == "wikidata" and request.url.params["props"] != "labels":
                data = response.json()
                identity = await ParityWiki().get_match_entities(
                    ("Q42",), "en", timeout_seconds=8
                )
                claims = json.loads(identity.body)["entities"]["Q42"]["claims"]
                data["entities"]["Q42"]["claims"]["P31"] = claims["P31"]
                return httpx.Response(200, json=data)
            return response

        return httpx.MockTransport(wire)


async def verify(client, post, headers, fixture, model, output):
    reports = []
    for kind in ("remake", "remaster", "port", "alias"):
        fixture.kind = "main game" if kind == "alias" else kind
        if kind == "alias":
            fixture.store.html = fixture.store.html.replace("Clockwork Orchard", ALIAS)
        before = len(model.requests)
        body = dict(selected_title="Clockwork Orchard", language="en")
        if kind == "alias":
            body.update(igdb_id=1950, wikidata_qid="Q42")
        else:
            body.update(canonical_source="Wikidata", canonical_source_id="Q42")
        prepared = await post(PREPARE, body)
        assert prepared.status_code == 200, prepared.text
        identity = prepared.json()["data"]
        assert "igdb" in identity["bound_streams"], identity
        assert len(model.requests) == before
        steam = identity["steam_candidate"]["binding"]
        assert steam["provider_id"] == "123456"
        assert ALIAS in steam["verified_title_aliases"]
        selection = identity["selection"]
        denied = await post(GENERATE, dict(selection=selection), 1)
        assert denied.status_code != 200 and len(model.requests) == before
        generated = await post(GENERATE, dict(selection=selection))
        assert generated.status_code == 200, generated.text
        data = generated.json()["data"]
        assert data["history_capture"]["status"] == "saved", data["history_capture"]
        report = JointReportExport.model_validate_json(
            json.dumps(data["result"]["json_export"]), strict=True
        )
        assert report.igdb_projection is not None
        assert report.igdb_projection.game_type == fixture.kind.title()
        assert report.descriptor.scope.edition_base is None
        assert report.report.research_object.canonical_source == (
            "IGDB" if kind == "alias" else "Wikidata"
        )
        store_outcome = next(o for o in report.outcomes if o.stream == "steam_store")
        assert store_outcome.disposition == "acquired", store_outcome
        assert len(model.requests) == before + 2
        report_id = data["history_capture"]["report_id"]
        path = "/api/v1/reports/" + report_id
        requests = len(fixture.requests), len(model.requests)
        reopened = await client.get(path, headers=headers[0])
        assert reopened.status_code == 200, reopened.text
        assert reopened.json()["data"]["json_export"] == data["result"]["json_export"]
        assert (await client.get(path, headers=headers[1])).status_code == 404
        assert requests == (len(fixture.requests), len(model.requests))
        (output / (kind + ".json")).write_text(
            report.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        reports.append((path, reopened.json()["data"]))
    for path, original in reports:
        assert (await client.get(path, headers=headers[0])).json()["data"] == original
    print(
        "Entry parity: remake/remaster/port and IGDB-Wikidata Steam alias "
        "prepared, generated, saved and reopened on restricted current-schema PG; "
        "cross-owner denial and unchanged original reports PASS. "
        "Four synthetic reports, eight mock model calls, zero live calls.",
        flush=True,
    )
