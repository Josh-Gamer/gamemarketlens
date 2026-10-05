"""Native identities over actual private HTTP, sessions and restricted task PG."""

from __future__ import annotations

import asyncio
import json
import traceback
from datetime import UTC, timedelta
from functools import partial
from unittest.mock import patch
from uuid import uuid4

import httpx
from pydantic import ValidationError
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
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.joint_contract import STREAMS
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.research_trial_configuration import (
    NativeArmDocument,
    TrialArmDocument,
    arm_research_trial,
)
from tests.unit.test_private_research_identity import Wiki
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.itad_fixtures import ITAD_ID, KEY
from tools.verification.joint_fixtures import JointSdkMock
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.password_revalidation_cases import ISSUER, issue
from tools.verification.password_revalidation_http import configured_values
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_trial_http import PREPARE, TrialFixtures


async def verify(
    resources,
    *,
    wikidata_bytes=0,
    visuals=False,
    preparation=False,
    supplement=False,
    edition=False,
    purchase=False,
    steam_review=False,
    entry_parity=None,
):
    admin, runtime, url, roles, receiver, checker, owners = resources

    def clock():
        with admin.connect() as c:
            return c.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)

    streams = tuple(s for s in STREAMS if visuals or s != "igdb")
    uses = [
        dict(
            stream=s,
            version="synthetic:native",
            storage=True,
            model_text=True,
            model_metrics=True,
            display=True,
            export=True,
        )
        for s in streams
    ]
    sources = []
    providers = ("wikidata", "steam", "opencritic", "itad")
    if visuals:
        providers = ("igdb", *providers)
    for provider in providers:
        public = provider in {"wikidata", "steam"}
        sources.append(
            dict(
                provider=provider,
                account_reference="not_applicable"
                if public
                else "synthetic:" + provider,
                permission_snapshot=dict(
                    entitlement="public_no_account" if public else "free_allowance",
                    plan="not_applicable" if public else "synthetic:free",
                    approval_reference="synthetic:native",
                    incremental_spend_ceiling=0,
                    overage_exposure=False,
                    use_versions={
                        s: "synthetic:native"
                        for s in streams
                        if ("steam" if s.startswith("steam_") else s) == provider
                    },
                ),
                request_limit=1000,
                byte_limit=100000000,
            )
        )
    body = dict(
        trial_id=uuid4(),
        owner_user_id=owners[0],
        use_versions=tuple(uses),
        sources=tuple(sources),
    )
    if not visuals:
        try:
            TrialArmDocument.model_validate(body)
        except ValidationError:
            pass
        else:
            raise AssertionError(
                "Legacy operator document admitted native-only sources."
            )
    document = NativeArmDocument.model_validate(body)
    policy = current_cost_policy(synthetic=True)
    with Session(runtime.operator_engine) as session:
        configure_synthetic_cost(
            session, policy, limit=1000, concurrent=1, enabled=False
        )
        for owner in owners:
            configure_synthetic_cost(
                session,
                policy,
                limit=1000,
                concurrent=1,
                enabled=False,
                owner=owner,
                owner_limit=1000,
                owner_concurrent=1,
                eligible=False,
            )
        arm_research_trial(session, document)
        session.commit()
    # Model a previously started, expired trial before explicit private adoption.
    end = clock() - timedelta(seconds=1)
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_trials SET starts_at=:s,ends_at=:e,"
                "retention_until=:r WHERE trial_id=:t"
            ),
            dict(
                s=end - timedelta(days=1),
                e=end,
                r=end + timedelta(days=7),
                t=document.trial_id,
            ),
        )
    with runtime.operator_engine.begin() as c:
        for owner in owners:
            assert (
                c.scalar(
                    text("SELECT gmi.configure_private_research('grant',:t,:u)"),
                    dict(t=document.trial_id, u=owner),
                )["outcome"]
                == "authorized"
            )
    values = configured_values(url, roles, receiver, checker)
    values.update(
        {
            "GMI_BFF_ISSUER": NEW,
            "GMI_BFF_OIDC_ORIGINS": json.dumps([NEW.rstrip("/")]),
            "GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER": ISSUER,
            "GMI_BFF_EXPECTED_ORIGIN": ORIGIN,
            "GMI_BFF_CALLBACK_URI": ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": ORIGIN + "/claims/auth0-session-attestation",
            "GMI_BFF_RESEARCH_MODE": "joint_trial",
            "GMI_BFF_REPORT_MODEL": "gpt-6-luna",
            "GMI_BFF_OPENCRITIC_API_KEY": "synthetic-critic-key",
            "GMI_BFF_ITAD_API_KEY": KEY,
            "GMI_BFF_RESEARCH_TRIAL": json.dumps(
                dict(
                    version="private-research-v2",
                    trial_id=str(document.trial_id),
                    owner_user_id=str(owners[0]),
                )
            ),
        }
    )
    if visuals:
        values["GMI_BFF_IGDB_CLIENT_ID"] = "synthetic-client"
        values["GMI_BFF_IGDB_CLIENT_SECRET"] = "synthetic-secret"
    else:
        values.pop("GMI_BFF_IGDB_CLIENT_ID", None)
        values.pop("GMI_BFF_IGDB_CLIENT_SECRET", None)
    config = load_bff_application_configuration(values)
    gateway = gateway_for(resources, NEW, absent_first=False)
    headers = []
    for owner, seed in zip(owners, (931, 932), strict=True):
        with admin.begin() as c:
            identity = c.scalar(
                text(
                    "UPDATE gmi.external_identities SET subject=:s "
                    "WHERE user_id=:u RETURNING external_identity_id"
                ),
                dict(s="auth0|independent-" + str(seed), u=owner),
            )
        token = ApplicationSessionTokenCodec(config.session_keys).issue()
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            _, signed = await asyncio.to_thread(
                issue,
                runtime,
                owner,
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
    from tools.verification.wikidata_response_fixtures import LargeWikidataFixtures

    fixture = (
        LargeWikidataFixtures(wikidata_bytes or 8192)
        if wikidata_bytes or supplement or steam_review
        else TrialFixtures()
    )
    if edition:
        from tools.verification.edition_base_http import EditionFixtures

        fixture = EditionFixtures()
        if purchase:
            from tools.verification.purchase_review_http import PurchaseFixtures

            fixture = PurchaseFixtures()
    model = JointSdkMock()
    if entry_parity is not None:
        from tools.verification.provider_entry_parity_http import ParityFixtures

        fixture = ParityFixtures()
    elapsed = [0.0]
    from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
    from tools.verification.publication_asset_scenario import VisualScenario

    visual_scenario = VisualScenario(game_id=1950)
    from tools.verification.native_supplement_http import NativeSupplementWiki

    def deny(_request):
        raise AssertionError("Unexpected live/authentication request.")

    identity_factory = (
        NativeSupplementWiki
        if supplement
        else partial(Wiki, "igdb" if visuals else "name_only")
    )
    if entry_parity is not None:
        from tools.verification.provider_entry_parity_http import ParityWiki

        identity_factory = ParityWiki
    app = create_protected_app(
        values,
        factories=BffApplicationFactories(
            oidc_transport=lambda: httpx.MockTransport(deny),
            management_transport=lambda: httpx.MockTransport(deny),
            wikidata_identity=identity_factory,
            igdb_transport=lambda: HttpxIgdbIdentityTransport(
                transport=fixture.transport("igdb")
            ),
            private_visual_transport=lambda: httpx.MockTransport(visual_scenario.wire),
            joint_transport=fixture.transport,
            joint_synthetic=True,
            model_client=lambda _settings: model,
            utc_clock=clock,
            monotonic_clock=lambda: elapsed[0],
        ),
        controlled_account_activation=True,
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
            for header in headers:
                auth = await client.get("/api/v1/session", headers=header)
                assert auth.status_code == 200 and auth.json()["data"]["authenticated"]
                header["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]

            async def post(path, body, index=0):
                elapsed[0] += 61
                with patch(
                    "game_market_intel.api.bff_direct_research_http."
                    "diagnostic_research_failure",
                    traceback.print_exception,
                ):
                    return await client.post(path, json=body, headers=headers[index])

            if entry_parity is not None:
                from tools.verification.provider_entry_parity_http import (
                    verify as verify_parity,
                )

                await verify_parity(client, post, headers, fixture, model, entry_parity)
                return

            if steam_review:
                from tools.verification.steam_identity_http import verify as review

                await review(client, post, headers, fixture, model)
                return

            if edition:
                from tools.verification.edition_base_http import (
                    verify as verify_edition,
                )

                await verify_edition(
                    client, post, headers, fixture, model, purchase=purchase
                )
                return

            if supplement:
                from tools.verification.native_supplement_http import verify as capsule

                await capsule(admin, client, post, headers, fixture, model, owners[0])
                return

            if preparation:
                from tools.verification.preparation_visual_http import verify as prepare

                await prepare(
                    admin, client, post, headers, fixture, visual_scenario, model
                )
                return

            if visuals:
                from tools.verification.native_visual_http import (
                    verify as verify_visuals,
                )

                await verify_visuals(
                    admin,
                    runtime,
                    client,
                    post,
                    headers,
                    fixture,
                    visual_scenario,
                    document.trial_id,
                )
                return

            async def regenerate(parent_id, source):
                path = f"/api/v1/reports/{parent_id}"
                original = await client.get(path, headers=headers[0])
                assert original.status_code == 200
                parent = original.json()["data"]
                before = len(fixture.requests), len(model.requests)
                denied = await post(path + "/regeneration-intents", {}, 1)
                assert denied.status_code == 409, denied.text
                assert denied.json()["errors"][0]["code"] == "continuation_unavailable"
                intent = await post(path + "/regeneration-intents", {})
                assert intent.status_code == 200, intent.text
                assert before == (len(fixture.requests), len(model.requests))
                body = dict(
                    regeneration_intent_id=intent.json()["data"][
                        "regeneration_intent_id"
                    ]
                )
                run_path = "/api/v1/research-reports/regeneration-intents/run"
                child = await post(run_path, body)
                assert child.status_code == 200, child.text
                data = child.json()["data"]
                assert data["history_capture"]["status"] == "saved"
                child_id = data["history_capture"]["report_id"]
                reopened = await client.get(
                    "/api/v1/reports/" + child_id, headers=headers[0]
                )
                assert reopened.status_code == 200
                saved = reopened.json()["data"]
                assert saved["summary"]["parent_report_id"] == parent_id
                assert saved["summary"]["generation_number"] == 1
                assert (
                    saved["json_export"]["descriptor"]
                    == parent["json_export"]["descriptor"]
                )
                assert (
                    saved["json_export"]["report"]["research_object"][
                        "canonical_source"
                    ]
                    == source
                )
                assert child_id != parent_id
                unchanged = await client.get(path, headers=headers[0])
                assert unchanged.json()["data"] == parent
                before = len(fixture.requests), len(model.requests)
                replay = await post(run_path, body)
                assert replay.status_code == 409
                assert before == (len(fixture.requests), len(model.requests))
                assert not any(s == "igdb" for s, _, _ in fixture.requests)

            prepared = await post(
                PREPARE,
                dict(
                    canonical_source="Steam",
                    canonical_source_id="123456",
                    selected_title="Clockwork Orchard",
                    language="en",
                ),
            )
            assert prepared.status_code == 200, prepared.text
            selection = prepared.json()["data"]["selection"]
            assert set(prepared.json()["data"]["bound_streams"]) == {
                "steam_store",
                "steam_reviews",
                "opencritic",
                "itad",
            }
            assert not any(stream == "igdb" for stream, _, _ in fixture.requests)
            denied = await post(GENERATE, dict(selection=selection), 1)
            assert denied.status_code != 200 and not model.requests
            # An old verified relationship can renew from its own real evidence,
            # even when the original Store identity service is unavailable.
            with admin.begin() as c:
                end = clock() - timedelta(seconds=1)
                c.execute(
                    text(
                        "UPDATE gmi.joint_identity_manifests "
                        "SET verified_at=:s,expires_at=:e WHERE owner_user_id=:u"
                    ),
                    dict(s=end - timedelta(days=1), e=end, u=owners[0]),
                )
            fixture.failures["steam_store"] = 503
            response = await post(GENERATE, dict(selection=selection))
            assert response.status_code == 200, response.text
            data = response.json()["data"]
            assert data["history_capture"]["status"] == "saved"
            report = data["result"]["json_export"]
            assert report["igdb_projection"] is None
            assert report["pricing"] and report["critic_evidence"]
            assert report["outcomes"][2]["reason"] == "upstream_unavailable"
            report_id = data["history_capture"]["report_id"]
            assert (
                await client.get(
                    "/api/v1/reports/" + report_id,
                    headers=headers[1],
                )
            ).status_code == 404

            await regenerate(report_id, "Steam")

            # Fresh Wiki preparation and each explicit confirmation retain the
            # real HTTP boundary, source permits and owned PostgreSQL manifests.
            # Independent native children consume the same five owner slots.
            fixture.failures.clear()
            fixture.itad.info["appid"] = None
            fixture.critic.detail.pop("steamId", None)
            prepared = await post(
                PREPARE,
                dict(
                    canonical_source="Wikidata",
                    canonical_source_id="Q42",
                    selected_title="Clockwork Orchard",
                    language="en",
                ),
            )
            assert prepared.status_code == 200, prepared.text
            native = prepared.json()["data"]["selection"]
            assert prepared.json()["data"]["bound_streams"] == ["wikidata"]
            calls = len(model.requests)
            for provider, identity in (("opencritic", "42"), ("itad", ITAD_ID)):
                inspect = dict(
                    action="review_source",
                    stage="inspect",
                    selection=native,
                    provider=provider,
                    provider_id=identity,
                )
                count = len(fixture.requests)
                denied = await post(PREPARE, inspect, 1)
                assert denied.status_code != 200
                assert len(fixture.requests) == count
                review = await post(PREPARE, inspect)
                assert review.status_code == 200, review.text
                candidate = review.json()["data"]
                assert candidate["conflict"] is None
                assert candidate["record"]["steam_app_id"] is None
                confirmation = dict(
                    inspect, stage="confirm", record=candidate["record"]
                )
                confirmed = await post(PREPARE, confirmation)
                assert confirmed.status_code == 200, confirmed.text
                revised = confirmed.json()["data"]["selection"]
                assert (
                    revised["research_object_revision"]
                    > native["research_object_revision"]
                )
                native = revised
                assert len(fixture.requests) == count + 2
                assert all(
                    stream == provider for stream, _, _ in fixture.requests[count:]
                )
                assert len(model.requests) == calls
            before = len(fixture.requests)
            fixture.failures = {} if wikidata_bytes else {"wikidata": 503}
            response = await post(GENERATE, dict(selection=native))
            assert response.status_code == 200, response.text
            data = response.json()["data"]
            assert data["history_capture"]["status"] == "saved"
            assert data["result"]["json_export"]["pricing"]
            assert data["result"]["json_export"]["critic_evidence"]
            assert not any(
                s in {"igdb", "steam_store", "steam_reviews"}
                for s, _, _ in fixture.requests[before:]
            )
            if wikidata_bytes:
                exported = data["result"]["json_export"]
                assert exported["wikidata_projection"] is not None
                assert exported["outcomes"][1]["disposition"] == "acquired"
                assert len(json.dumps(exported["wikidata_projection"])) < 32000
            await regenerate(data["history_capture"]["report_id"], "Wikidata")
            if wikidata_bytes:
                with admin.connect() as c:
                    receipts = c.execute(
                        text(
                            "SELECT request_key,maximum_bytes,received_bytes,completed,"
                            "response_observed FROM gmi.joint_source_permits "
                            "WHERE stream='wikidata' ORDER BY request_key,permit_id"
                        )
                    ).all()
                entities = [row for row in receipts if row[0] == "entity"]
                assert len(entities) == 2
                assert all(
                    tuple(row[1:]) == (1572864, wikidata_bytes, True, True)
                    for row in entities
                )
                assert all(row[1] == 262144 for row in receipts if row[0] == "labels")
            with runtime.operator_engine.begin() as c:
                assert c.scalar(
                    text("SELECT gmi.configure_private_research('revoke',:t,:u)"),
                    dict(t=document.trial_id, u=owners[0]),
                ) == {"outcome": "revoked"}
            before = len(fixture.requests), len(model.requests)
            rejected = await post(GENERATE, dict(selection=selection))
            assert rejected.status_code != 200
            assert before == (len(fixture.requests), len(model.requests))
    print(
        "Native HTTP/PG: no IGDB credentials/allowance; own-ID collection, expired "
        "Store recovery, Wiki response policy, save, native same-scope children, "
        "unchanged parents, cross-owner/replay denial and revocation PASS",
        flush=True,
    )
