"""Actual protected Generate and R5 paths on the task-owned synthetic PG."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx
from sqlalchemy import URL, text
from sqlalchemy.orm import Session

from game_market_intel.api import protected_app
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.authentication.research_session_policy import (
    V1,
    issuance_deadlines,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
)
from tests.unit.test_opencritic_report import profile_inputs, selected
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import installed_offline_cli_guards
from tools.verification.opencritic_fixtures import (
    KEY,
    SENTINEL,
    CriticFixture,
    CriticModel,
)
from tools.verification.password_session_scenarios import CONFIG
from tools.verification.research_cost_runtime import inputs_for

GENERATE = "/api/v1/research-reports/available-sources"
RUN = "/api/v1/research-reports/regeneration-intents/run"
FAMILY = "igdb_opencritic_critic_evidence"


def issue(
    runtime: Any,
    owner: UUID,
    identity: UUID,
    seed: int,
    digest: bytes,
    age: int = 1,
    identity_seed: int | None = None,
    *,
    session_policy: str = V1,
) -> tuple[Any, Any]:
    """Use the existing restricted auth gateway with trusted synthetic claims."""
    now = datetime.now(UTC)
    attempt = pg._auth_attempt_parameters(
        seed, now - timedelta(seconds=age + 1), "sign_in"
    )
    for consume in (False, True):
        with PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth,
            password_candidate=True,
            research_session_policy=session_policy,
        ) as unit:
            if consume:
                result = unit.gateway.consume_oidc_authorization_attempt(
                    handle_digest=attempt["handle_digest"],
                    state_digest=attempt["state_digest"],
                    observed_at=now,
                    audit_event_id=uuid4(),
                    correlation_id=uuid4(),
                )
                assert result.outcome == "consumed"
            else:
                unit.gateway.create_oidc_authorization_attempt(**attempt)
            unit.commit()
    request = replace(
        pg._sign_in_request(
            attempt,
            seed=identity_seed or seed,
            observed_at=now,
            user_id=owner,
            identity_id=identity,
            session_token_hash=digest,
        ),
        verified_auth_time=int(now.timestamp()) - age,
        verified_issued_at=int(now.timestamp()),
    )
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth,
        password_candidate=True,
        research_session_policy=session_policy,
    ) as unit:
        result = unit.gateway.sign_in_existing_binding_and_issue_application_session(
            request
        )
        unit.commit()
    assert result.outcome == "issued" and result.password_policy_applied
    assert result.session_policy_version == session_policy
    assert (result.idle_expires_at, result.absolute_expires_at) == issuance_deadlines(
        session_policy, result.session_created_at, request.verified_auth_time
    )
    return request, result


def values_for(
    url: URL, roles: Any, receiver: URL, fixture: CriticFixture, owner: UUID, mode: str
) -> dict[str, str]:
    values = inputs_for(url, roles)
    values.update(profile_inputs(fixture))
    profile = json.loads(values["GMI_BFF_RESEARCH_OPENCRITIC"])
    profile.update(
        owner=str(owner),
        start=(datetime.now(UTC) - timedelta(minutes=1))
        .isoformat()
        .replace("+00:00", "Z"),
        end=(datetime.now(UTC) + timedelta(minutes=30))
        .isoformat()
        .replace("+00:00", "Z"),
    )
    profile["critic"].update(max_generations=5, max_source_requests=15)
    values.update(
        {
            "GMI_BFF_RESEARCH_MODE": mode,
            "GMI_BFF_RESEARCH_OPENCRITIC": json.dumps(profile),
            "GMI_BFF_OPENCRITIC_API_KEY": KEY,
            "GMI_BFF_ISSUER": CONFIG.issuer,
            "GMI_BFF_EXPECTED_ORIGIN": CONFIG.target_origin,
            "GMI_BFF_CALLBACK_URI": CONFIG.target_origin + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": CONFIG.target_origin
            + "/claims/auth0-session-attestation",
            "GMI_BFF_OIDC_ORIGINS": json.dumps([CONFIG.issuer.rstrip("/")]),
            "GMI_BFF_CONNECTION_ID": CONFIG.connection_id,
            "GMI_BFF_PASSWORD_RECOVERY_MODE": "candidate",
            "GMI_BFF_PASSWORD_TENANT": CONFIG.tenant,
            "GMI_BFF_PASSWORD_KEY_ID": CONFIG.key_id,
            "GMI_BFF_PASSWORD_HMAC_KEY": base64.urlsafe_b64encode(CONFIG.key)
            .rstrip(b"=")
            .decode(),
            "GMI_BFF_PASSWORD_DATABASE_URL": receiver.update_query_dict(
                {"sslmode": "disable", "connect_timeout": "5"}
            ).render_as_string(hide_password=False),
        }
    )
    return values


def ledger(admin: Any) -> tuple[int, int, int, int]:
    with admin.connect() as c:
        row = c.execute(
            text(
                "SELECT spent_units,held_units,active_count "
                "FROM gmi.research_cost_control"
            )
        ).one()
        count = c.scalar(text("SELECT count(*) FROM gmi.research_cost_operations"))
    return (*map(int, row), int(count))


def configure(runtime: Any, owner: UUID | None) -> None:
    with Session(runtime.operator_engine) as session:
        if owner is None:
            configure_synthetic_cost(
                session,
                current_cost_policy(synthetic=True),
                limit=100_000_000_000,
                concurrent=4,
                enabled=True,
            )
        else:
            session.execute(
                text(
                    "SELECT gmi.configure_research_cost("
                    "NULL,0,1,false,:owner,100000000000,4,true)"
                ),
                {"owner": owner},
            )
        session.commit()


async def exercise(
    admin: Any,
    runtime: Any,
    url: URL,
    roles: Any,
    receiver: URL,
    output: Path,
    seed: int,
    action: str,
    records: dict[str, Any],
) -> None:
    fixture, model = CriticFixture(partial=action == "partial"), CriticModel()
    if action == "missing_type":
        from tests.unit.test_opencritic_missing_type import confirmed_fixture

        fixture = confirmed_fixture()
        # Invented surplus rows prove the fixed inspection window through PG.
        for page in (fixture.high, fixture.low):
            excluded = fixture.review(99, 50, "EXCLUDED_LINK_SYNTHETIC_SENTINEL")
            excluded["externalUrl"] = "http://127.0.0.1/never-fetch"
            page.append(excluded)
            page.extend({} for _ in range(7))
            page.extend(
                {"snippet": "UNINSPECTED_SYNTHETIC_SENTINEL"} for _ in range(11)
            )
    now = datetime.now(UTC)
    owner, identity = pg._seed_sign_in_identity(
        admin, seed=seed, now=now - timedelta(hours=1)
    )
    configure(runtime, owner)
    records["owners"].append(owner)
    mode = "closed" if action == "closed" else "opencritic_selected"
    values = values_for(url, roles, receiver, fixture, owner, mode)
    if action in {"initial_root", "missing_type"}:
        profile = json.loads(values["GMI_BFF_RESEARCH_OPENCRITIC"])
        binding = profile["critic"]["binding"]
        binding.pop("selection_revision")
        binding["selection_method"] = "resolve_from_detail"
        if action == "missing_type":
            binding["allow_missing_game_type"] = True
        profile["critic"].update(max_generations=1, max_source_requests=3)
        values["GMI_BFF_RESEARCH_OPENCRITIC"] = json.dumps(profile)
    if action in {"closed", "old_schema"}:

        class UnreadCriticKey(dict[str, str]):
            def get(self, key: str, default: Any = None) -> Any:
                if key == "GMI_BFF_OPENCRITIC_API_KEY":
                    raise AssertionError("Disabled or old-schema key read")
                return super().get(key, default)

        values = UnreadCriticKey(values)
    if action == "missing_key":
        values.pop("GMI_BFF_OPENCRITIC_API_KEY")
    configuration = load_bff_application_configuration(values)
    assert configuration is not None
    token = ApplicationSessionTokenCodec(configuration.session_keys).issue()
    session, issued = issue(runtime, owner, identity, seed, token.session_digest)
    elapsed = [0.0]
    constructions = [0]

    def critic_transport() -> httpx.MockTransport:
        constructions[0] += 1
        return httpx.MockTransport(fixture.handle)

    def deny(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("Unexpected authentication request")

    factories = BffApplicationFactories(
        oidc_transport=lambda: httpx.MockTransport(deny),
        opencritic_transport=critic_transport,
        igdb_transport=lambda: fixture,
        wikidata_identity=lambda: fixture,
        wikidata_profile=lambda: fixture,
        model_client=lambda _settings: model,
        utc_clock=lambda: datetime.now(UTC),
        monotonic_clock=lambda: elapsed[0],
    )
    app = protected_app.create_protected_app(
        values, factories=factories, controlled_account_activation=True
    )
    inventory = {
        (method, path)
        for path, methods in app.openapi()["paths"].items()
        for method in methods
    }
    assert len(inventory) == 29
    wrapped = RenderFreeIngress(
        app,
        host=CONFIG.target_origin.removeprefix("https://"),
        research_mode=mode,
        research_families=() if mode == "closed" else (FAMILY,),
    )
    headers = {
        "Origin": CONFIG.target_origin,
        "Sec-Fetch-Site": "same-origin",
        "Cookie": "__Host-gmi_session=" + token.wire_token,
    }
    before = ledger(admin)
    async with app.router.lifespan_context(app):
        assert not fixture.requests and not model.requests and not fixture.queries
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(wrapped),
            base_url=CONFIG.target_origin.replace("https:", "http:"),
        ) as client:
            auth = await client.get("/api/v1/session", headers=headers)
            assert auth.status_code == 200 and auth.json()["data"]["authenticated"], (
                auth.text
            )
            headers["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]

            async def post(path: str, body: dict[str, Any]) -> httpx.Response:
                elapsed[0] += 61
                return await client.post(path, headers=headers, json=body)

            body = {"selection": selected(fixture).model_dump(mode="json")}

            async def saved(response: httpx.Response, parent: str | None = None) -> str:
                assert response.status_code == 200, response.text
                data = response.json()["data"]
                assert data["history_capture"]["status"] == "saved", data[
                    "history_capture"
                ]
                rid = data["history_capture"]["report_id"]
                detail = await client.get(
                    data["history_capture"]["detail_path"], headers=headers
                )
                assert detail.status_code == 200, detail.text
                public = detail.json()["data"]
                assert public["summary"]["report_family"] == FAMILY
                assert public["summary"]["parent_report_id"] == parent
                assert public["json_export"] == data["result"]["json_export"]
                for kind, artifact in public["artifacts"].items():
                    download = await client.get(
                        artifact["download_path"], headers=headers
                    )
                    assert download.status_code == 200
                    assert len(download.content) == artifact["byte_count"]
                    assert (
                        hashlib.sha256(download.content).hexdigest()
                        == artifact["sha256"]
                    )
                    assert SENTINEL.encode() not in download.content
                    if kind == "json":
                        assert json.loads(download.content) == public["json_export"]
                    else:
                        assert download.text == public["json_export"]["markdown"]
                    records[rid + ":" + kind] = download.content
                records[rid] = public
                records[rid + ":run"] = data["result"]
                records[rid + ":owner"] = owner
                return rid

            if action in {"closed", "old_schema", "missing_key"}:
                response = await post(GENERATE, body)
                assert response.status_code == 503, response.text
                assert (
                    constructions == [0]
                    and not fixture.requests
                    and not fixture.queries
                )
                assert not model.requests and ledger(admin) == before
                assert (
                    await client.get("/api/v1/reports", headers=headers)
                ).status_code == 200
                return
            assert constructions == [1]
            if action == "isolation":
                foreign = records["root"]
                assert (
                    await client.get("/api/v1/reports/" + foreign, headers=headers)
                ).status_code == 404
                for artifact in records[foreign]["artifacts"].values():
                    assert (
                        await client.get(artifact["download_path"], headers=headers)
                    ).status_code == 404
                return

            if action in {
                "source_revoke",
                "source_rotation",
                "model_rotation",
                "source_deadline",
                "model_deadline",
            }:
                if action.endswith("deadline"):
                    # A separate trusted near-D sign-in; no existing proof is extended.
                    token = ApplicationSessionTokenCodec(
                        configuration.session_keys
                    ).issue()
                    session, issued = issue(
                        runtime,
                        owner,
                        identity,
                        seed + 100,
                        token.session_digest,
                        age=292,
                        identity_seed=seed,
                    )
                    headers["Cookie"] = "__Host-gmi_session=" + token.wire_token
                    auth = await client.get("/api/v1/session", headers=headers)
                    assert (
                        auth.status_code == 200 and auth.json()["data"]["authenticated"]
                    ), auth.text
                    headers["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]

                def invalidate() -> None:
                    if action.endswith("deadline"):
                        wait = (
                            issued.absolute_expires_at - datetime.now(UTC)
                        ).total_seconds() + 0.05
                        assert 0 < wait < 10
                        time.sleep(wait)
                    elif action.endswith("rotation"):
                        result = pg._rotate_application_session(
                            runtime,
                            pg._rotation_request(
                                user_id=owner,
                                session_id=session.session_id,
                                old_digest=session.session_token_hash,
                                new_digest=hashlib.sha256(uuid4().bytes).digest(),
                                observed_at=datetime.now(UTC),
                                user_lock_key=700001,
                                digest_lock_key=700002,
                            ),
                        )
                        assert (
                            result[0] == "rotated"
                            and result[5] == issued.absolute_expires_at
                        )
                    else:
                        with admin.begin() as c:
                            c.execute(
                                text(
                                    "UPDATE gmi.application_sessions "
                                    "SET revoked_at=clock_timestamp(),"
                                    "revocation_reason='logout' WHERE session_id=:s"
                                ),
                                {"s": session.session_id},
                            )

                if action.startswith("source"):
                    fixture.on_request = invalidate
                else:
                    original = model.create

                    def changed(**kwargs: Any) -> dict[str, Any]:
                        raw = original(**kwargs)
                        invalidate()
                        return raw

                    model.create = changed
                response = await post(GENERATE, body)
                assert response.status_code == 401, response.text
                assert response.json()["data"] is None
                assert len(fixture.requests) == (
                    1 if action.startswith("source") else 3
                )
                assert len(model.requests) == (0 if action.startswith("source") else 1)
                after = ledger(admin)
                assert after[1:3] == (0, 0)
                assert after[0] - before[0] == (
                    0 if action.startswith("source") else 19_850
                )
                with admin.connect() as c:
                    assert (
                        c.scalar(
                            text(
                                "SELECT count(*) FROM gmi.automatic_reports "
                                "WHERE owner_user_id=:o"
                            ),
                            {"o": owner},
                        )
                        == 0
                    )
                return

            if action in {"initial_root", "missing_type"}:
                matches = await post(
                    "/api/v1/game-identities/matches/resolve",
                    {"game_name": fixture.title, "language": "en"},
                )
                assert matches.status_code == 200, matches.text
                match_data = matches.json()["data"]
                match_name = (
                    "missing_type_matches.json"
                    if action == "missing_type"
                    else "initial_matches.json"
                )
                (output / match_name).write_text(
                    json.dumps(match_data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                assert {
                    record["provider"] for record in match_data["provider_records"]
                } == {"igdb"}
                assert len(fixture.queries) == 1 and not fixture.requests
                body["selection"]["research_object_revision"] = 7
                root = await saved(await post(GENERATE, body))
                projection = records[root]["json_export"]["critic_evidence"]["source"][
                    "projection"
                ]
                if action == "missing_type":
                    assert projection["coverage"] == "partial"
                    assert projection["returned_review_count"] == 42
                    assert projection["excluded_review_count"] == 38
                    assert len(projection["reviews"]) == 4
                    assert "UNINSPECTED_SYNTHETIC_SENTINEL" not in json.dumps(
                        records[root]
                    )
                    assert "EXCLUDED_LINK_SYNTHETIC_SENTINEL" not in json.dumps(
                        records[root]
                    )
                    assert "EXCLUDED_LINK_SYNTHETIC_SENTINEL" not in json.dumps(
                        model.composite_requests
                    )
                    assert projection["limitation"] == (
                        "opencritic_review_links_excluded; "
                        "opencritic_game_type_not_supplied"
                    )
                assert 7 == projection["binding"]["selection_revision"]
                assert (
                    projection["binding"]["selection_method"]
                    == "official_steam_cross_id"
                )
                assert len(fixture.queries) == 2 and len(fixture.requests) == 3
                assert len(model.requests) == 2
                calls = fixture.sources.calls
                assert not any(
                    "wikidata" in call or "enrichment" in call for call in calls
                )
                for event in ("identity_token", "identity_validate", "identity_revoke"):
                    assert calls.count(event) == 2, calls
                after = ledger(admin)
                assert after[0] - before[0] == 39_700 and after[1:3] == (0, 0)
                denied = await post(GENERATE, body)
                assert denied.status_code == 503, denied.text
                intent = await post(
                    "/api/v1/reports/" + root + "/regeneration-intents", {}
                )
                assert intent.status_code == 200, intent.text
                child = await post(
                    RUN,
                    {
                        "regeneration_intent_id": intent.json()["data"][
                            "regeneration_intent_id"
                        ]
                    },
                )
                assert child.status_code == 503, child.text
                assert len(fixture.queries) == 2 and len(fixture.requests) == 3
                assert len(model.requests) == 2 and ledger(admin) == after
                records[action] = root
                return

            if action == "model_unknown":
                # Preserve uncertain usage rather than repeating dispatch.
                original = model.create

                def unknown(**kwargs: Any) -> dict[str, Any]:
                    raw = original(**kwargs)
                    raw["usage"]["input_tokens"] = True
                    return raw

                model.create = unknown
                response = await post(GENERATE, body)
                assert response.status_code == 503, response.text
                assert response.json()["data"] is None
                assert (
                    response.json()["errors"][0]["code"] == "research_attempt_uncertain"
                )
                after = ledger(admin)
                assert after[0] == before[0] and after[1] > 0 and after[2] == 1
                assert len(model.requests) == 1 and len(fixture.requests) == 3
                listing = await client.get("/api/v1/reports", headers=headers)
                assert listing.json()["data"]["reports"] == []
                return

            generated = await post(GENERATE, body)
            root = await saved(generated)
            if action == "partial":
                projection = records[root]["json_export"]["critic_evidence"]["source"][
                    "projection"
                ]
                assert projection["coverage"] == "partial"
                assert projection["top_critic_average"] is None
                assert len(model.requests) == 2 and not model.composite_requests
                records["partial"] = root
                return
            assert action == "root_child"
            records["root"] = root
            intent = await post("/api/v1/reports/" + root + "/regeneration-intents", {})
            assert intent.status_code == 200, intent.text
            child = await saved(
                await post(
                    RUN,
                    {
                        "regeneration_intent_id": intent.json()["data"][
                            "regeneration_intent_id"
                        ]
                    },
                ),
                root,
            )
            records["child"] = child
            assert len(fixture.requests) == 6 and len(model.requests) == 4
            assert ledger(admin)[0] - before[0] == 79_400 and ledger(admin)[1:3] == (
                0,
                0,
            )
            with admin.connect() as c:
                rows = c.execute(
                    text(
                        "SELECT report_id,report_family,regeneration_descriptor,"
                        "scope_sha256 "
                        "FROM gmi.automatic_reports WHERE owner_user_id=:o "
                        "ORDER BY generation_number"
                    ),
                    {"o": owner},
                ).all()
                assert len(rows) == 2 and rows[0][1:] == rows[1][1:]
            for _ in range(3):
                await saved(await post(GENERATE, body))
            full = (len(fixture.requests), len(model.requests), ledger(admin))
            denied = await post(GENERATE, body)
            assert denied.status_code == 409, denied.text
            assert (len(fixture.requests), len(model.requests), ledger(admin)) == full
            listing = await client.get("/api/v1/reports", headers=headers)
            assert len(listing.json()["data"]["reports"]) == 5
            for kind, artifact in records[root]["artifacts"].items():
                original = await client.get(artifact["download_path"], headers=headers)
                assert original.content == records[root + ":" + kind]
            deleted = await client.request(
                "DELETE", "/api/v1/reports/" + child, headers=headers, json={}
            )
            assert deleted.status_code == 200, deleted.text
            assert (
                await client.get("/api/v1/reports/" + child, headers=headers)
            ).status_code == 404
            assert (
                await client.get("/api/v1/reports/" + root, headers=headers)
            ).status_code == 200


def run_exercise(*args: Any, **kwargs: Any) -> None:
    with installed_offline_cli_guards():
        asyncio.run(exercise(*args, **kwargs))
