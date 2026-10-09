"""Export the saved coordinated products through the protected PDF endpoint."""

from __future__ import annotations

import hashlib
import io

from pypdf import PdfReader


async def verify_saved_exports(
    client, headers, parent, child, counters, observations, fixtures, output
):
    before = counters(), len(observations), len(fixtures.requests)
    results = []
    for label, report_id, language in (
        ("root", parent, "en"),
        ("root", parent, "zh-CN"),
        ("root", parent, "zh-TW"),
        ("child", child, "zh-CN"),
    ):
        path = "/api/v1/reports/" + report_id
        strategy = await client.get(path + "/strategy", headers=headers[0])
        assert strategy.status_code == 200, strategy.text
        digest = strategy.json()["data"]["analysis"]["analysis_sha256"]
        reader_version = await client.get(
            path + "/translation?language=" + language, headers=headers[0]
        )
        assert reader_version.status_code == 200, reader_version.text
        assert reader_version.json()["data"]["state"] == "completed"
        selected = dict(headers[0], **{"X-GML-Strategy-SHA256": digest})
        exported = await client.post(
            path + "/pdf?language=" + language, headers=selected, json={}
        )
        assert exported.status_code == 200, exported.text[:200]
        assert exported.headers["content-type"] == "application/pdf"
        assert exported.headers["content-length"] == str(len(exported.content))
        assert exported.headers["x-gml-strategy-sha256"] == digest
        assert exported.headers["cache-control"] == "no-store"
        assert exported.content.startswith(b"%PDF-")
        reader = PdfReader(io.BytesIO(exported.content))
        text = "\n".join(page.extract_text() for page in reader.pages)
        assert "GameMarketLens" in text and digest in "".join(text.split())
        links = sum(len(page.get("/Annots", [])) for page in reader.pages)
        assert links > 0
        name = label + "-" + language + ".pdf"
        (output / name).write_bytes(exported.content)
        denied = await client.post(
            path + "/pdf?language=" + language, headers=headers[1], json={}
        )
        assert denied.status_code == 404
        results.append(
            dict(
                file=name,
                report_id=report_id,
                language=language,
                strategy_sha256=digest,
                sha256=hashlib.sha256(exported.content).hexdigest(),
                bytes=len(exported.content),
                pages=len(reader.pages),
                annotations=links,
                cross_owner_denied=True,
            )
        )
    assert before == (counters(), len(observations), len(fixtures.requests))
    return results
