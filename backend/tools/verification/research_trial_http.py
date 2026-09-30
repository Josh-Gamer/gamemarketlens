"""Offline protected trial flow, repeated reports, shared capacity and restart."""

from __future__ import annotations

import asyncio
import json
from copy import deepcopy
from datetime import datetime, timedelta
from uuid import uuid4

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.research_reports.joint_contract import STREAMS
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialArmDocument,
    arm_research_trial,
)
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures, JointSdkMock
from tools.verification.opencritic_pg_flow import GENERATE, RUN, ledger
from tools.verification.password_revalidation_cases import issue
from tools.verification.password_revalidation_http import configured_values
from tools.verification.r6_browser_contract import ORIGIN

SEARCH = "/api/v1/game-identities/matches/resolve"
PREPARE = "/api/v1/game-identities/trial/prepare"


class TrialFixtures(JointFixtures):
    def transport(self, stream):
        original = super().transport(stream)
        if stream not in {"igdb", "opencritic"}:
            return original

        async def wire(request):
            if stream == "opencritic" and request.url.path == "/game/search":
                assert request.method == "GET"
                assert dict(request.url.params) == {"criteria": self.critic.title}
                self.requests.append((stream, request.method, request.url.path))
                return httpx.Response(
                    200,
                    json=[
                        {
                            "id": self.critic.game_id,
                            "name": self.critic.title,
                        }
                    ],
                )
            if request.url.host != "api.igdb.com":
                return await original.handle_async_request(request)
            self.requests.append((stream, request.method, request.url.path))
            query = request.content.decode("utf-8")
            first = self.itad.bound_payload()[0]
            second = deepcopy(first)
            second.update(
                id=1951,
                name="Silver Meadow",
                slug="silver-meadow",
                url="https://www.igdb.com/games/silver-meadow",
                external_games=[],
            )
            if "where id = 1950;" in query:
                rows = [first]
            elif "where id = 1951;" in query:
                rows = [second]
            else:
                assert "search " in query
                rows = [second] if "Silver" in query else [first]
            if "summary" not in query:
                rows = [
                    {
                        **{
                            key: row[key]
                            for key in ("id", "name", "slug", "external_games")
                            if key in row
                        },
                        "game_type": {"type": "Main Game"},
                        "slug": "clockwork-orchard"
                        if row["id"] == 1950
                        else "silver-meadow",
                    }
                    for row in rows
                ]
            return httpx.Response(200, json=rows)

        return httpx.MockTransport(wire)


async def verify(resources, prior):
    admin, runtime, url, roles, receiver, checker, owners = resources
    document, handler, gateway, database_clock = prior
    owner, _ = owners
    body = document.model_dump(mode="json")
    body["trial_id"] = str(uuid4())
    body["use_versions"] = [
        dict(body["use_versions"][0], stream=stream) for stream in STREAMS
    ]
    body["sources"] = []
    for provider in ("igdb", "wikidata", "steam", "opencritic", "itad"):
        public = provider in {"wikidata", "steam"}
        body["sources"].append(
            {
                "provider": provider,
                "account_reference": "not_applicable"
                if public
                else "synthetic:" + provider,
                "permission_snapshot": {
                    "entitlement": "public_no_account" if public else "free_allowance",
                    "plan": "not_applicable" if public else "synthetic:free",
                    "approval_reference": "synthetic:trial",
                    "incremental_spend_ceiling": 0,
                    "overage_exposure": False,
                    "use_versions": {
                        stream: "synthetic:trial"
                        for stream in STREAMS
                        if ("steam" if stream.startswith("steam_") else stream)
                        == provider
                    },
                },
                "request_limit": 1000,
                "byte_limit": 100000000,
            }
        )
    document = TrialArmDocument.model_validate_json(json.dumps(body))
    with Session(runtime.operator_engine) as transaction:
        arm_research_trial(transaction, document)
        transaction.commit()
    values = configured_values(url, roles, receiver, checker)
    values.update(
        {
            "GMI_BFF_EXPECTED_ORIGIN": ORIGIN,
            "GMI_BFF_CALLBACK_URI": ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": ORIGIN + "/claims/auth0-session-attestation",
            "GMI_BFF_RESEARCH_MODE": "joint_trial",
            "GMI_BFF_REPORT_MODEL": "gpt-6-luna",
            "GMI_BFF_IGDB_CLIENT_ID": "synthetic-client",
            "GMI_BFF_IGDB_CLIENT_SECRET": "synthetic-secret",
            "GMI_BFF_OPENCRITIC_API_KEY": "synthetic-critic-key",
            "GMI_BFF_ITAD_API_KEY": ITAD_KEY,
            "GMI_BFF_RESEARCH_TRIAL": json.dumps(
                {
                    "trial_id": str(document.trial_id),
                    "owner_user_id": str(owner),
                }
            ),
        }
    )
    config = load_bff_application_configuration(values)
    assert config is not None
    token = ApplicationSessionTokenCodec(config.session_keys).issue()
    with admin.connect() as connection:
        identity = connection.scalar(
            text(
                "SELECT external_identity_id FROM gmi.external_identities "
                "WHERE user_id=:owner"
            ),
            {"owner": owner},
        )
    await asyncio.to_thread(
        issue,
        runtime,
        owner,
        identity,
        931,
        V2,
        revalidate=gateway.ensure,
        digest=token.session_digest,
    )
    second_token = ApplicationSessionTokenCodec(config.session_keys).issue()
    await asyncio.to_thread(
        issue,
        runtime,
        owner,
        identity,
        931,
        V2,
        revalidate=gateway.ensure,
        digest=second_token.session_digest,
    )
    headers = {
        "Origin": ORIGIN,
        "Sec-Fetch-Site": "same-origin",
        "Cookie": "__Host-gmi_session=" + token.wire_token,
    }
    fixture = TrialFixtures()
    elapsed = [0.0]
    selected = None
    first_end = None
    saved = []
    for restart in (False, True):
        model = JointSdkMock()
        factories = BffApplicationFactories(
            oidc_transport=lambda: httpx.MockTransport(handler),
            management_transport=lambda: httpx.MockTransport(handler),
            igdb_transport=lambda: HttpxIgdbIdentityTransport(
                transport=fixture.transport("igdb")
            ),
            joint_transport=fixture.transport,
            joint_synthetic=True,
            model_client=lambda _settings: model,
            utc_clock=database_clock,
            monotonic_clock=lambda: elapsed[0],
        )
        app = create_protected_app(
            values, factories=factories, controlled_account_activation=True
        )
        wrapped = RenderFreeIngress(
            app,
            host=ORIGIN.removeprefix("https://"),
            research_mode="joint_trial",
            research_families=("joint_game_evidence",),
        )
        async with app.router.lifespan_context(app):
            print("Trial HTTP lifespan entered", flush=True)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(wrapped),
                base_url=ORIGIN.replace("https:", "http:"),
            ) as client:
                auth = await client.get("/api/v1/session", headers=headers)
                print(
                    (
                        "Trial session",
                        auth.status_code,
                        auth.json().get("data", {}).get("authenticated"),
                    ),
                    flush=True,
                )
                assert (
                    auth.status_code == 200 and auth.json()["data"]["authenticated"]
                ), auth.text
                headers["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]

                async def post(path, request):
                    elapsed[0] += 61
                    return await client.post(path, headers=headers, json=request)

                title, game_id = (
                    ("Silver Meadow", 1951) if restart else ("Clockwork Orchard", 1950)
                )
                found = await post(SEARCH, {"game_name": title, "language": "en"})
                assert found.status_code == 200, found.text
                found_data = found.json()["data"]
                assert found_data["operation"] == "trial_game_search"
                if restart:
                    assert found_data["ends_at"] == first_end
                else:
                    first_end = found_data["ends_at"]
                    for missing_field in ("type", "steamId"):
                        original = fixture.critic.detail.pop(missing_field)
                        try:
                            partial = await post(
                                PREPARE,
                                {
                                    "igdb_id": game_id,
                                    "selected_title": title,
                                    "language": "en",
                                },
                            )
                            assert partial.status_code == 200, partial.text
                            partial_data = partial.json()["data"]
                            assert partial_data["trial_ends_at"] == first_end
                            assert partial_data["fresh_source_requests"] == 9
                            assert set(partial_data["bound_streams"]) == (
                                set(STREAMS) - {"wikidata", "opencritic"}
                            )
                            assert not model.requests
                        finally:
                            fixture.critic.detail[missing_field] = original
                prepared = await post(
                    PREPARE,
                    {
                        "igdb_id": game_id,
                        "selected_title": title,
                        "language": "en",
                    },
                )
                assert prepared.status_code == 200, prepared.text
                prepared_data = prepared.json()["data"]
                assert prepared_data["trial_ends_at"] == first_end
                assert prepared_data["fresh_source_requests"] == (4 if restart else 9)
                assert set(prepared_data["bound_streams"]) == (
                    {"igdb"} if restart else set(STREAMS) - {"wikidata"}
                )
                selected = prepared_data["selection"]
                if not restart:
                    second_headers = dict(
                        headers,
                        Cookie="__Host-gmi_session=" + second_token.wire_token,
                    )
                    second_auth = await client.get(
                        "/api/v1/session", headers=second_headers
                    )
                    assert second_auth.status_code == 200, second_auth.text
                    second_headers["X-GMI-CSRF"] = second_auth.json()["data"][
                        "csrf_token"
                    ]
                    elapsed[0] += 61
                    other = await client.post(
                        PREPARE,
                        headers=second_headers,
                        json={
                            "igdb_id": 1951,
                            "selected_title": "Silver Meadow",
                            "language": "en",
                        },
                    )
                    assert other.status_code == 200, other.text
                    other_data = other.json()["data"]
                    assert other_data["trial_ends_at"] == first_end
                    assert other_data["selection"] != selected
                    assert other_data["bound_streams"] == ["igdb"]
                    # The first session must still generate its original game.
                if restart:
                    insufficient = await post(GENERATE, {"selection": selected})
                    assert insufficient.status_code == 200, insufficient.text
                    assert (
                        insufficient.json()["data"]["status"] == "insufficient_evidence"
                    )
                    assert not model.requests
                    # A different game can legitimately lack enough evidence.
                    # Re-prepare the first game to verify generation after restart.
                    title = "Clockwork Orchard"
                    restored = await post(
                        PREPARE,
                        {
                            "igdb_id": 1950,
                            "selected_title": title,
                            "language": "en",
                        },
                    )
                    assert restored.status_code == 200, restored.text
                    selected = restored.json()["data"]["selection"]
                if not restart:
                    forged = await post(
                        GENERATE,
                        {
                            "selection": dict(selected, igdb_id=1951),
                        },
                    )
                    assert forged.status_code != 200
                for _ in range(1 if restart else 5):
                    if restart:
                        intent = await post(
                            "/api/v1/reports/" + saved[2] + "/regeneration-intents", {}
                        )
                        assert intent.status_code == 200, intent.text
                        response = await post(
                            RUN,
                            {
                                "regeneration_intent_id": intent.json()["data"][
                                    "regeneration_intent_id"
                                ],
                            },
                        )
                    else:
                        response = await post(GENERATE, {"selection": selected})
                    assert response.status_code == 200, response.text
                    data = response.json()["data"]
                    assert data["history_capture"]["status"] == "saved"
                    saved.append(data["history_capture"]["report_id"])
                    exported = data["result"]["json_export"]
                    assert len(exported["report"]["sections"]) == 14
                    expected_retention = datetime.fromisoformat(first_end) + timedelta(
                        days=7
                    )
                    assert all(
                        datetime.fromisoformat(use["retention_until"])
                        == expected_retention
                        for use in exported["descriptor"]["scope"]["use_versions"]
                    )
                    assert {
                        r["stream"]
                        for r in exported["outcomes"]
                        if r["disposition"] == "acquired"
                    } == set(STREAMS) - {"wikidata"}
                    assert (
                        exported["descriptor"]["scope"]["research_object"]["title"]
                        == title
                    )
                    print("Trial generated and saved: " + str(len(saved)), flush=True)
                if not restart:
                    before = (len(fixture.requests), len(model.requests), ledger(admin))
                    refused = await post(GENERATE, {"selection": selected})
                    assert refused.status_code == 409, refused.text
                    assert (
                        len(fixture.requests),
                        len(model.requests),
                        ledger(admin),
                    ) == before
                    for report_id in saved[:2]:
                        deleted = await client.request(
                            "DELETE",
                            "/api/v1/reports/" + report_id,
                            headers=headers,
                            json={},
                        )
                        assert deleted.status_code == 200, deleted.text
                    another = await post(GENERATE, {"selection": selected})
                    assert another.status_code == 200, another.text
                    saved.append(another.json()["data"]["history_capture"]["report_id"])
        assert model.closed
    with admin.connect() as connection:
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM gmi.automatic_reports "
                    "WHERE owner_user_id=:owner "
                    "AND lifecycle_state='active'"
                ),
                {"owner": owner},
            )
            == 5
        )
        assert (
            connection.scalar(
                text(
                    "SELECT starts_at IS NOT NULL "
                    "AND ends_at-starts_at=interval '24 hours' "
                    "AND retention_until-ends_at=interval '7 days' "
                    "FROM gmi.research_trials "
                    "WHERE trial_id=:trial"
                ),
                {"trial": document.trial_id},
            )
            is True
        )
        for provider, requests, maximum in connection.execute(
            text(
                "SELECT provider,requests_occupied,bytes_occupied "
                "FROM gmi.research_trial_sources WHERE trial_id=:trial"
            ),
            {"trial": document.trial_id},
        ):
            entries = (
                connection.execute(
                    text(
                        "SELECT maximum_bytes FROM gmi.research_trial_discovery "
                        "WHERE trial_id=:trial AND provider=:provider "
                        "UNION ALL SELECT p.maximum_bytes "
                        "FROM gmi.joint_source_permits p "
                        "JOIN gmi.joint_source_grants g USING(grant_id) "
                        "JOIN gmi.research_trial_manifests m "
                        "ON m.manifest_id=g.window_reference "
                        "WHERE m.trial_id=:trial AND g.provider=:provider"
                    ),
                    {"trial": document.trial_id, "provider": provider},
                )
                .scalars()
                .all()
            )
            assert requests == len(entries)
            assert maximum == sum(entries)
    print(
        "Trial HTTP: shared allowances, exact retention, seven generations, "
        "five slots, delete and restart PASS",
        flush=True,
    )
