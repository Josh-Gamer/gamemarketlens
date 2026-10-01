"""Native saved-report artwork, namespace isolation and immutable originals."""

from __future__ import annotations

import io

from pypdf import PdfReader

from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_visuals import verify as verify_visuals
from tools.verification.research_trial_http import PREPARE


async def verify(admin, runtime, client, post, headers, fixture, scenario, trial):
    async def generate(source, identity, index=0):
        prepared = await post(
            PREPARE,
            dict(
                canonical_source=source,
                canonical_source_id=identity,
                selected_title="Clockwork Orchard",
                language="en",
            ),
            index,
        )
        assert prepared.status_code == 200, prepared.text
        data = prepared.json()["data"]
        response = await post(GENERATE, dict(selection=data["selection"]), index)
        assert response.status_code == 200, response.text
        saved = response.json()["data"]
        assert saved["history_capture"]["status"] == "saved"
        assert (
            saved["result"]["json_export"]["report"]["research_object"][
                "canonical_source"
            ]
            == source
        )
        return saved["history_capture"]["report_id"], data["bound_streams"]

    # A numeric Steam AppID must not accidentally become an IGDB game ID.
    steam, streams = await generate("Steam", "123456")
    assert "igdb" not in streams
    path = "/api/v1/reports/" + steam
    original = (await client.get(path, headers=headers[0])).content
    assert (await post(path + "/presentation", {})).status_code == 404
    pdf = await post(path + "/pdf", {})
    assert pdf.status_code == 200
    assert len(PdfReader(io.BytesIO(pdf.content)).pages) > 0
    assert not scenario.calls
    assert (await client.get(path, headers=headers[0])).content == original

    # Both owners independently prepare the QID and its explicit IGDB cross-ID.
    saved, originals = [[], []], {}
    for index in (0, 1):
        report, streams = await generate("Wikidata", "Q42", index)
        assert {"wikidata", "igdb"}.issubset(streams)
        saved[index].append(report)
        for kind in ("json", "markdown"):
            artifact = f"/api/v1/reports/{report}/artifacts/{kind}"
            response = await client.get(artifact, headers=headers[index])
            assert response.status_code == 200
            originals[index, artifact] = response.content
        foreign = await post(f"/api/v1/reports/{report}/pdf", {}, 1 - index)
        assert foreign.status_code == 404 and not scenario.calls

    await verify_visuals(
        admin,
        runtime,
        client,
        post,
        headers,
        saved,
        scenario,
        trial,
        report_indices=(0, 0),
    )
    for (index, artifact), expected in originals.items():
        response = await client.get(artifact, headers=headers[index])
        assert response.status_code == 200 and response.content == expected
    print(
        "Native artwork: verified QID/IGDB relation, A/B Web and PDF, Steam "
        "namespace isolation and image-free PDF, immutable JSON/Markdown PASS",
        flush=True,
    )
