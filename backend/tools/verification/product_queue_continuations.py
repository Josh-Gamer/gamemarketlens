"""Actual queued regeneration and parsed Steam input on the synthetic database."""

import asyncio
import json
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from tools.verification.opencritic_pg_flow import GENERATE, RUN
from tools.verification.r6_browser_contract import ORIGIN


async def verify(
    resources, app, headers, fixtures, selection, parent, counts, control, configure
):
    admin, _runtime, *_, owners = resources
    results = []
    for kind in ("regeneration", "steam"):
        # Respect the configured per-owner admission window. Do not lift a
        # protection merely to fit several independent functional cases.
        with admin.connect() as connection:
            recent, wait = connection.execute(
                text(
                    "SELECT count(*),greatest(0,extract(epoch FROM "
                    "min(accepted_at)+interval '60 seconds'-clock_timestamp())) "
                    "FROM gmi.product_jobs WHERE owner_user_id=:o "
                    "AND accepted_at>clock_timestamp()-interval '60 seconds'"
                ),
                dict(o=owners[1]),
            ).one()
        if recent >= control["accepted_per_owner_minute"]:
            assert 0 <= wait <= 60
            await asyncio.sleep(float(wait) + 0.05)
        control.update(revision=control["revision"] + 1, claiming=False)
        configure()
        request = uuid4()
        owned = dict(headers[1], **{"Idempotency-Key": str(request)})
        path = "/api/v1/research-products/" + str(request)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as submitter:
            if kind == "regeneration":
                intent = await submitter.post(
                    "/api/v1/reports/" + parent + "/regeneration-intents",
                    headers=headers[1],
                    json={},
                )
                assert intent.status_code == 200, intent.json().get("errors")
                endpoint = RUN
                body = dict(
                    regeneration_intent_id=intent.json()["data"][
                        "regeneration_intent_id"
                    ]
                )
            else:
                before_pairing = counts()
                pairing = await submitter.post(
                    GENERATE,
                    headers=headers[1],
                    json=dict(
                        selection=selection,
                        steam_supplement=dict(
                            handoff=dict(
                                fixtures.store.selected_store(),
                                **selection,
                                handoff_stage="begin",
                            )
                        ),
                    ),
                )
                assert pairing.status_code == 200, pairing.json().get("errors")
                pair = pairing.json()["data"]
                assert pair["operation"] == "joint_steam_supplement_pairing"
                assert counts() == before_pairing
                endpoint = GENERATE
                body = dict(
                    selection=selection,
                    steam_supplement=dict(
                        handoff=dict(fixtures.store.submission(pair), **selection),
                    ),
                )
            before = counts()
            accepted = await submitter.post(endpoint, headers=owned, json=body)
            assert accepted.status_code == 202, (kind, accepted.json().get("errors"))
            assert accepted.json()["data"]["state"] == "queued"
            assert counts() == before
            with admin.connect() as connection:
                stored = connection.scalar(
                    text(
                        "SELECT command_content FROM gmi.product_jobs "
                        "WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    dict(o=owners[1], r=request),
                )
            assert isinstance(stored, bytes)
            encoded = stored.decode("utf-8")
            assert isinstance(json.loads(encoded), dict)
            if kind == "steam":
                for excluded in (
                    pair["pairing_token"],
                    pair["bridge_nonce"],
                    "page_html",
                    "<html",
                    "Cookie",
                ):
                    assert excluded not in encoded
            repeated = await submitter.post(endpoint, headers=owned, json=body)
            assert repeated.status_code == 202 and repeated.json() == accepted.json()
            assert counts() == before
        # The submitting ASGI client is gone; only the owned worker advances it.
        control.update(revision=control["revision"] + 1, claiming=True)
        configure()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as observer:
            async with asyncio.timeout(60):
                while True:
                    response = await observer.get(path, headers=headers[1])
                    assert response.status_code in (200, 202)
                    job = response.json()["data"]
                    if response.status_code == 200:
                        break
                    await asyncio.sleep(1)
            assert job["state"] == "completed", (kind, job)
            report = job["report_id"]
            assert report != parent
            with admin.connect() as connection:
                raw = connection.scalar(
                    text(
                        "SELECT state FROM gmi.daily_product_attempts "
                        "WHERE owner_user_id=:o AND attempt_id=:r"
                    ),
                    dict(o=owners[1], r=request),
                )
                command = connection.scalar(
                    text(
                        "SELECT command_content FROM gmi.product_jobs "
                        "WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    dict(o=owners[1], r=request),
                )
            attempt = ProductAttempt.model_validate_json(json.dumps(raw))
            assert attempt.successful_report and attempt.closed_at is not None
            assert attempt.original.report_id == report and attempt.held_units == 0
            assert command is None and counts()[2] == 0
            assert counts()[3:5] == (before[3] + 1, before[4] + 1)
            artifact = await observer.get(
                "/api/v1/reports/" + report + "/artifacts/json", headers=headers[1]
            )
            assert artifact.status_code == 200
            exported = artifact.json()
            if kind == "steam":
                store = next(
                    row
                    for row in exported["outcomes"]
                    if row["stream"] == "steam_store"
                )
                assert store["disposition"] == "acquired"
                assert store["attempt_count"] == 0
                assert exported["descriptor"]["steam_supplement"] is not None
            else:
                detail = await observer.get(
                    "/api/v1/reports/" + report, headers=headers[1]
                )
                assert detail.status_code == 200
                assert parent in detail.text
            settled = counts()
            replay = await observer.post(endpoint, headers=owned, json=body)
            assert replay.status_code == 200 and replay.json()["data"] == job
            assert counts() == settled
            foreign = await observer.get(path, headers=headers[0])
            assert foreign.status_code == 404
        results.append(
            kind + " accepted once; independent worker saved result; "
            "one successful attempt; purged input; replay and isolation"
        )
    return results
