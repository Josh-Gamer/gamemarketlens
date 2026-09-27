"""Actual r5na0027 saved joint PDF under required independent observation."""

from __future__ import annotations

import hashlib
import io
from unittest.mock import patch

from pypdf import PdfReader

from game_market_intel.publication.engine import PdfEngine
from tools.verification.opencritic_pg_flow import ledger


async def verify(
    client,
    headers,
    admin,
    owner,
    expire,
    calls,
    detail,
    originals,
    fixture,
    model,
    output,
    passed,
):
    rid = detail["summary"]["report_id"]
    path = "/api/v1/reports/" + rid
    before = ledger(admin)
    source_calls, model_calls = len(fixture.requests), len(model.requests)
    original_render = PdfEngine.render
    observations = len(calls)

    def rendered_then_expired(self, publication, cancelled, *, owner_user_id):
        assert owner_user_id == owner
        data = original_render(
            self, publication, cancelled, owner_user_id=owner_user_id
        )
        expire()
        return data

    with patch.object(PdfEngine, "render", rendered_then_expired):
        response = await client.post(path + "/pdf", headers=headers, json={})
    assert response.status_code == 200, "Protected PG PDF response failed"
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-length"] == str(len(response.content))
    for name in ("cache-control", "cdn-cache-control", "cloudflare-cdn-cache-control"):
        assert response.headers[name] == "no-store"
    assert len(calls) > observations, "Release must refresh the expired observation"
    reader = PdfReader(io.BytesIO(response.content))
    assert len(reader.pages) > 10 and "GameMarketLens" in reader.pages[0].extract_text()
    assert len(fixture.requests) == source_calls and len(model.requests) == model_calls
    assert ledger(admin) == before
    for kind, artifact in detail["artifacts"].items():
        reread = await client.get(artifact["download_path"], headers=headers)
        assert reread.content == originals["root:" + kind]
        assert hashlib.sha256(reread.content).hexdigest() == artifact["sha256"]
    reopened = await client.get(path, headers=headers)
    assert reopened.status_code == 200 and reopened.json()["data"] == detail
    (output / "GameMarketLens-task-pg-synthetic.pdf").write_bytes(response.content)
    passed(
        "actual_PG_BFF_PDF_post_render_required_observation_originals_cost_unchanged"
    )
