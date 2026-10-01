"""Real restricted BFF preparation images; all provider traffic is synthetic."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

from PIL import Image
from sqlalchemy import text

from tools.verification.research_trial_http import PREPARE

PATH = "/api/v1/game-identities/trial/presentation"


async def verify(admin, client, post, headers, fixture, scenario, model):
    with admin.connect() as c:
        reports_before = c.scalar(text("SELECT count(*) FROM gmi.automatic_reports"))

    async def prepare(source, source_id, index=0):
        result = await post(
            PREPARE,
            dict(
                canonical_source=source,
                canonical_source_id=source_id,
                selected_title="Clockwork Orchard",
                language="en",
            ),
            index,
        )
        assert result.status_code == 200, result.text
        return result.json()["data"]

    steam = await prepare("Steam", "123456")
    assert "igdb" not in steam["bound_streams"]
    absent = await post(PATH, steam["selection"])
    assert absent.status_code == 404 and not scenario.calls

    chosen = await prepare("Wikidata", "Q42")
    selected = chosen["selection"]
    assert "igdb" in chosen["bound_streams"]
    evidence_calls = len(fixture.requests)
    # Actual same-origin ingress and CSRF boundary, not a direct helper call.
    no_csrf = {k: v for k, v in headers[0].items() if k != "X-GMI-CSRF"}
    denied = await client.post(PATH, json=selected, headers=no_csrf)
    assert denied.status_code == 403 and not scenario.calls
    denied = await post(PATH, selected, 1)
    assert denied.status_code == 404 and not scenario.calls
    malformed = await post(PATH, {**selected, "url": "https://example.invalid"})
    assert malformed.status_code == 400 and not scenario.calls
    wrong = await post(PATH, {**selected, "selected_title": "Another game"})
    assert wrong.status_code == 404 and not scenario.calls

    ready = await post(PATH, selected)
    assert ready.status_code == 200, ready.text
    assert ready.headers["content-type"] == "image/jpeg"
    assert ready.headers["cache-control"] == "no-store"
    assert ready.headers["x-gml-image-synthetic"] == "true"
    assert ready.headers["content-length"] == str(len(ready.content))
    expires = datetime.fromisoformat(ready.headers["x-gml-image-expires"])
    verified = datetime.fromisoformat(chosen["verified_at"])
    assert expires <= verified + timedelta(minutes=15)
    with Image.open(io.BytesIO(ready.content)) as image:
        assert image.format == "JPEG" and image.size == (1600, 900)
    assert scenario.calls == ["token", "validate", "metadata", "cdn", "revoke"]
    assert len(fixture.requests) == evidence_calls and not model.requests
    replay = await post(PATH, selected)
    assert replay.status_code == 200 and replay.content == ready.content
    assert len(scenario.calls) == 5

    # Removing the durable proof blocks cached bytes immediately.
    with admin.begin() as c:
        claim = c.execute(
            text("SELECT manifest_id,proof FROM gmi.prepared_identity_visual_claims")
        ).one()
        c.execute(
            text(
                "UPDATE gmi.prepared_identity_visual_claims "
                "SET proof=jsonb_set(proof,'{session}',to_jsonb('other-session'::text))"
            )
        )
    denied = await post(PATH, selected)
    assert denied.status_code == 404 and len(scenario.calls) == 5
    with admin.begin() as c:
        import json

        c.execute(
            text(
                "UPDATE gmi.prepared_identity_visual_claims "
                "SET proof=CAST(:proof AS jsonb)"
                " WHERE manifest_id=:manifest"
            ),
            dict(proof=json.dumps(claim.proof), manifest=claim.manifest_id),
        )
    assert (await post(PATH, selected)).status_code == 200

    other = await prepare("Wikidata", "Q42", 1)
    other_ready = await post(PATH, other["selection"], 1)
    assert other_ready.status_code == 200 and len(scenario.calls) == 10
    with admin.connect() as c:
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.prepared_identity_visual_claims"))
            == 2
        )
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.automatic_reports"))
            == reports_before
        )
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.joint_identity_manifests "
                "SET revoked=true WHERE manifest_id=:id"
            ),
            dict(id=claim.manifest_id),
        )
    assert (await post(PATH, selected)).status_code == 404
    assert len(scenario.calls) == 10 and not model.requests
    with admin.begin() as c:
        now = datetime.now(UTC)
        c.execute(
            text(
                "UPDATE gmi.joint_identity_manifests "
                "SET verified_at=:before,expires_at=:after WHERE NOT revoked"
            ),
            dict(before=now - timedelta(minutes=16), after=now + timedelta(minutes=30)),
        )
    assert (await post(PATH, other["selection"], 1)).status_code == 404
    assert len(scenario.calls) == 10 and not model.requests
    print(
        "Prepared artwork: restricted A/B ownership, CSRF, exact selection, native "
        "binding, one-image HTTP, cached reauthorization, revocation and expiry PASS; "
        "no report/model/evidence generation.",
        flush=True,
    )
