"""Actual private A/B search, preparation, publication and isolation over task PG."""

from __future__ import annotations

import asyncio
import json
import traceback
from contextlib import asynccontextmanager
from datetime import timedelta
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
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.joint_contract import STREAMS
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialArmDocument,
    arm_research_trial,
    close_research_trial,
)
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointSdkMock
from tools.verification.opencritic_pg_flow import GENERATE, RUN, ledger
from tools.verification.password_revalidation_cases import issue
from tools.verification.password_revalidation_http import configured_values
from tools.verification.private_research_failures import PrivateFixtures
from tools.verification.private_research_failures import verify as verify_failures
from tools.verification.private_research_supplement import (
    verify as verify_supplement,
)
from tools.verification.private_research_visuals import verify as verify_visuals
from tools.verification.publication_asset_scenario import (
    VisualScenario,
)
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_trial_http import PREPARE, SEARCH


class PrivateWikidata:
    def __init__(self):
        self.requests = []

    async def search_entities(self, game_name, language, *, timeout_seconds):
        self.requests.append((game_name, language))
        raw = b'{"search":[]}'
        return WikidataHttpResponse(200, "application/json", str(len(raw)), False, raw)


@asynccontextmanager
async def diagnostic_lifespan(app):
    async with app.router.lifespan_context(app):
        try:
            yield
        except Exception:
            traceback.print_exc()
            raise


async def verify(resources, prior):
    admin, runtime, url, roles, receiver, checker, owners = resources
    predecessor, handler, gateway, clock = prior
    owner, other = owners
    with Session(runtime.operator_engine) as transaction:
        close_research_trial(transaction, predecessor.trial_id)
        transaction.commit()
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.users SET status='active' WHERE user_id=:u"), {"u": other}
        )
    body = predecessor.model_dump(mode="json")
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
                    "approval_reference": "synthetic:private",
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
    # Represent the existing, elapsed trial before explicit private adoption.
    end = clock() - timedelta(seconds=1)
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_trials "
                "SET starts_at=:s,ends_at=:e,retention_until=:r WHERE trial_id=:t"
            ),
            {
                "s": end - timedelta(days=1),
                "e": end,
                "r": end + timedelta(days=7),
                "t": document.trial_id,
            },
        )
    with runtime.operator_engine.begin() as c:
        for account in owners:
            assert (
                c.scalar(
                    text("SELECT gmi.configure_private_research('grant',:t,:u)"),
                    {"t": document.trial_id, "u": account},
                )["outcome"]
                == "authorized"
            )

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
                    "version": "private-research-v2",
                    "trial_id": str(document.trial_id),
                    "owner_user_id": str(owner),
                }
            ),
        }
    )
    config = load_bff_application_configuration(values)
    headers = []
    for account, seed in zip(owners, (931, 932), strict=True):
        token = ApplicationSessionTokenCodec(config.session_keys).issue()
        with admin.connect() as c:
            identity = c.scalar(
                text(
                    "SELECT external_identity_id FROM gmi.external_identities "
                    "WHERE user_id=:u"
                ),
                {"u": account},
            )
        await asyncio.to_thread(
            issue,
            runtime,
            account,
            identity,
            seed,
            V2,
            revalidate=gateway.ensure,
            digest=token.session_digest,
        )
        headers.append(
            {
                "Origin": ORIGIN,
                "Sec-Fetch-Site": "same-origin",
                "Cookie": "__Host-gmi_session=" + token.wire_token,
            }
        )

    fixture = PrivateFixtures()
    wiki, model = PrivateWikidata(), JointSdkMock()
    visual_scenario = VisualScenario(game_id=1950)
    elapsed = [0.0]
    factories = BffApplicationFactories(
        oidc_transport=lambda: httpx.MockTransport(handler),
        management_transport=lambda: httpx.MockTransport(handler),
        igdb_transport=lambda: HttpxIgdbIdentityTransport(
            transport=fixture.transport("igdb")
        ),
        wikidata_identity=lambda: wiki,
        joint_transport=fixture.transport,
        private_visual_transport=lambda: httpx.MockTransport(visual_scenario.wire),
        joint_synthetic=True,
        model_client=lambda _settings: model,
        utc_clock=clock,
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
    async with diagnostic_lifespan(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(wrapped),
            base_url=ORIGIN.replace("https:", "http:"),
        ) as client:
            for h in headers:
                auth = await client.get("/api/v1/session", headers=h)
                assert auth.status_code == 200 and auth.json()["data"]["authenticated"]
                h["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]

            async def post(path, request, index=0):
                elapsed[0] += 61
                return await client.post(path, headers=headers[index], json=request)

            selected = []
            for index in (0, 1):
                found = await post(
                    SEARCH, {"game_name": "Clockwork Orchard", "language": "en"}, index
                )
                assert found.status_code == 200, found.text
                assert found.json()["data"]["ends_at"] is None
                statuses = found.json()["data"]["matches"]["provider_statuses"]
                assert any(
                    s["provider"] == "wikidata" and s["status"] == "empty"
                    for s in statuses
                )
                prepared = await post(
                    PREPARE,
                    {
                        "igdb_id": 1950,
                        "selected_title": "Clockwork Orchard",
                        "language": "en",
                    },
                    index,
                )
                assert prepared.status_code == 200, prepared.text
                data = prepared.json()["data"]
                assert data["private_access"] and data["trial_ends_at"] is None
                assert data["steam_candidate"]["binding"]["stream"] == "steam_store"
                selected.append(data["selection"])
            assert len(wiki.requests) == 2 and selected[0] != selected[1]
            forged = await post(GENERATE, {"selection": selected[0]}, 1)
            assert forged.status_code != 200 and not model.requests
            await verify_supplement(
                admin, client, post, headers, fixture, model, selected
            )
            await verify_failures(
                admin, client, post, headers, fixture, selected, document.trial_id
            )
            saved = [[], []]
            for index, count in ((0, 5), (1, 1)):
                for _ in range(count):
                    response = await post(
                        GENERATE, {"selection": selected[index]}, index
                    )
                    assert response.status_code == 200, response.text
                    data = response.json()["data"]
                    assert data["history_capture"]["status"] == "saved"
                    saved[index].append(data["history_capture"]["report_id"])
                    assert all(
                        use["retention_until"] is None
                        for use in data["result"]["json_export"]["descriptor"]["scope"][
                            "use_versions"
                        ]
                    )
            before = (len(model.requests), len(fixture.requests), ledger(admin))
            full = await post(GENERATE, {"selection": selected[0]})
            assert full.status_code == 409, full.text
            assert before == (len(model.requests), len(fixture.requests), ledger(admin))
            for target, attacker in ((saved[0][0], 1), (saved[1][0], 0)):
                for method, tail in (
                    ("GET", ""),
                    ("GET", "/artifacts/json"),
                    ("GET", "/artifacts/markdown"),
                    ("DELETE", ""),
                ):
                    result = await client.request(
                        method,
                        "/api/v1/reports/" + target + tail,
                        headers=headers[attacker],
                        **({"json": {}} if method == "DELETE" else {}),
                    )
                    # Delete is deliberately non-enumerating: a foreign ID is
                    # a successful no-op. Its owner must retain every artifact.
                    expected_status = 200 if method == "DELETE" else 404
                    assert result.status_code == expected_status, (
                        method,
                        tail,
                        result.status_code,
                    )
                for tail in ("", "/artifacts/json", "/artifacts/markdown"):
                    own = await client.get(
                        "/api/v1/reports/" + target + tail,
                        headers=headers[1 - attacker],
                    )
                    assert own.status_code == 200, own.text
            deleted = await client.request(
                "DELETE", "/api/v1/reports/" + saved[0][0], headers=headers[0], json={}
            )
            assert deleted.status_code == 200, deleted.text
            parent = saved[0][1]
            # Expire synthetic receipts; fresh identity must renew them.
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.joint_identity_manifests "
                        "SET verified_at=:s,expires_at=:e WHERE owner_user_id=:u"
                    ),
                    {"s": end - timedelta(days=1), "e": end, "u": owner},
                )
                c.execute(
                    text(
                        "UPDATE gmi.joint_source_grants SET starts_at=:s,ends_at=:e "
                        "WHERE owner_user_id=:u"
                    ),
                    {"s": end - timedelta(days=1), "e": end, "u": owner},
                )
            intent = await post(
                "/api/v1/reports/" + parent + "/regeneration-intents", {}
            )
            assert intent.status_code == 200, intent.text
            child = await post(
                RUN,
                {
                    "regeneration_intent_id": intent.json()["data"][
                        "regeneration_intent_id"
                    ],
                },
            )
            assert child.status_code == 200, child.text
            assert child.json()["data"]["history_capture"]["status"] == "saved"
            await verify_visuals(
                admin,
                runtime,
                client,
                post,
                headers,
                saved,
                visual_scenario,
                document.trial_id,
            )
    assert model.closed
    print(
        "Private HTTP: both owners search/prepare/generate; Wikidata queried; "
        "five independent slots; cross-owner denial; "
        "expired-identity regeneration PASS",
        flush=True,
    )
