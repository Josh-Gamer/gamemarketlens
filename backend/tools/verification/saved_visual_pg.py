"""Standard closed production graph against task PG and MockTransport only.

No presentation factory injection, research dispatch, live credentials or providers.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from pypdf import PdfReader
from sqlalchemy import text

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    SavedReportVisualConfiguration,
)
from game_market_intel.research_reports.joint_publication import (
    joint_run_metadata,
    normalize_joint_publication,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.storage.postgresql.visual_catalog import admit_visual_catalog
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_revalidation_cases import ISSUER
from tools.verification.password_revalidation_http import configured_values
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.publication_fixtures import canonical
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.r6_browser_identity import CLAIM, CLIENT, Identity, management

BACKEND = Path(__file__).resolve().parents[2]


def ledger(admin):
    with admin.connect() as c:
        return tuple(
            c.execute(
                text(
                    "SELECT spent_units,held_units,active_count "
                    "FROM gmi.research_cost_control"
                )
            ).all()
        ), c.scalar(text("SELECT count(*) FROM gmi.research_cost_operations"))


def seed(admin, owner, value, run_id=UUID(int=173)):
    candidate = normalize_joint_publication(
        AutomaticReportHistorySaveRequest(
            operation=value.descriptor.operation,
            rendered_markdown=value.markdown,
            json_export=value,
            run_metadata=joint_run_metadata(value),
            operation_metadata=JointOperationMetadata(
                run_id=run_id,
                manifest_id=UUID(int=171),
                scope_sha256=value.descriptor.scope.sha256,
            ),
            regeneration_descriptor=value.descriptor,
        )
    )
    now = datetime.now(UTC)
    row = pg._report_projection(candidate, owner, now)
    with admin.begin() as c:
        # SC39 publication guards read the parent through owner-scoped RLS.
        # Synthetic setup keeps that guard active rather than disabling triggers.
        c.execute(
            text("SELECT set_config('app.current_user_id',:owner,true)"),
            dict(owner=str(owner)),
        )
        c.execute(pg._REPORT_TABLE.insert().values(row))
        for kind, media, data in (
            ("json", "application/json", candidate.report_json_bytes),
            (
                "markdown",
                "text/markdown; charset=utf-8",
                candidate.report_markdown_bytes,
            ),
        ):
            c.execute(
                pg._ARTIFACT_TABLE.insert().values(
                    owner_user_id=owner,
                    report_id=candidate.report_id,
                    artifact_kind=kind,
                    media_type=media,
                    content=data,
                    byte_count=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                    created_at=now,
                )
            )
    return candidate


class Inputs(dict):
    image_reads = 0

    def __getitem__(self, key):
        if key in {"GMI_BFF_IGDB_CLIENT_ID", "GMI_BFF_IGDB_CLIENT_SECRET"}:
            self.image_reads += 1
        return super().__getitem__(key)

    def get(self, key, default=None):
        return self[key] if key in self else default


@contextmanager
def transports(identity, scenario):
    original_sync, original_async = httpx.Client.__init__, httpx.AsyncClient.__init__

    def wire(request):
        if request.url.host in {"id.twitch.tv", "api.igdb.com", "images.igdb.com"}:
            return scenario.wire(request)
        assert str(request.url).startswith(ISSUER), "Unexpected provider dispatch"
        if (
            request.url.path.startswith("/api/v2/")
            or b"client_credentials" in request.content
        ):
            return management(request)
        return identity.handle(request)

    def sync(self, *args, **kwargs):
        if kwargs.get("transport") is None:
            kwargs["transport"] = httpx.MockTransport(wire)
        original_sync(self, *args, **kwargs)

    def asynchronous(self, *args, **kwargs):
        if kwargs.get("transport") is None:
            kwargs["transport"] = httpx.MockTransport(wire)
        original_async(self, *args, **kwargs)

    async def raw_async(self, request):
        return await httpx.MockTransport(wire).handle_async_request(request)

    with (
        patch.object(httpx.Client, "__init__", sync),
        patch.object(
            httpx.AsyncClient,
            "__init__",
            asynchronous,
        ),
        patch.object(httpx.AsyncHTTPTransport, "handle_async_request", raw_async),
    ):
        yield


def app_inputs(resources):
    _, _, url, roles, receiver, checker, _ = resources
    values = Inputs(configured_values(url, roles, receiver, checker))
    values.update(
        {
            "GMI_BFF_EXPECTED_ORIGIN": ORIGIN,
            "GMI_BFF_CALLBACK_URI": ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_CLIENT_ID": CLIENT,
            "GMI_BFF_C1_CLAIM": CLAIM,
            "GMI_BFF_OIDC_ORIGINS": json.dumps([ISSUER.rstrip("/"), ORIGIN]),
            "GMI_BFF_RESEARCH_MODE": "closed",
            "GMI_BFF_IGDB_CLIENT_ID": "synthetic-client",
            "GMI_BFF_IGDB_CLIENT_SECRET": "synthetic-secret",
        }
    )
    return values


async def login(client, account):
    headers = {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}
    start = await client.post("/api/v1/auth/sign-in", headers=headers, json={})
    assert start.status_code == 200, ("sign-in", start.status_code)
    page = await client.get(start.json()["data"]["authorization_url"])
    attempt = re.search('name="attempt" value="([A-Za-z0-9_-]+)"', page.text)
    assert attempt is not None
    submit = await client.post(
        "/__r6/authorize",
        headers=headers,
        data={"attempt": attempt[1], "account": str(account)},
    )
    assert submit.status_code == 303
    callback = await client.get(
        submit.headers["location"],
        headers={
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Site": "cross-site",
        },
    )
    assert callback.status_code == 303, ("callback", callback.status_code)
    session = await client.get("/api/v1/session", headers=headers)
    assert session.json()["data"]["authenticated"] is True
    return headers | {"X-GMI-CSRF": session.json()["data"]["csrf_token"]}


def receipt(response):
    raw = response.headers["X-GML-Visual-Receipt"]
    return json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))


async def acceptance(resources, candidates, output):
    admin, runtime, _, _, _, _, owners = resources
    before = ledger(admin)
    for index, (owner, candidate) in enumerate(zip(owners, candidates)):
        now = datetime.now(UTC).replace(microsecond=0)
        game = int(candidate.research_object.canonical_source_id)
        config = SavedReportVisualConfiguration(
            "saved-report-visual-v1",
            uuid4(),
            owner,
            candidate.report_id,
            hashlib.sha256(candidate.report_json_bytes).hexdigest(),
            game,
            now - timedelta(seconds=1),
            now + timedelta(minutes=45),
            1,
            1,
            8388608,
            "private-owner",
            "synthetic:standard-entry-offline-only",
        )
        document = json.dumps(config.document())
        with runtime.operator_engine.begin() as c:
            assert c.scalar(
                text(
                    "SELECT gmi.configure_saved_report_visual("
                    "'adopt',CAST(:d AS jsonb))"
                ),
                {"d": document},
            )
        values = app_inputs(resources)
        values[VISUAL_KEY] = document
        scenario = VisualScenario(failure="null-scopes", game_id=game)
        identity = Identity()
        path = "/api/v1/reports/" + candidate.report_id
        with transports(identity, scenario):
            app = create_protected_app(values)  # Deliberately no factories argument.
            identity.attach(app)
            async with app.router.lifespan_context(app):
                assert not scenario.calls and values.image_reads == 0
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app), base_url=ORIGIN
                ) as client:
                    headers = await login(client, 931 + index)
                    assert (
                        await client.get("/api/v1/reports", headers=headers)
                    ).status_code == 200
                    detail = await client.get(path, headers=headers)
                    assert detail.status_code == 200
                    assert (
                        await client.get(path + "/presentation", headers=headers)
                    ).status_code == 405
                    assert (
                        await client.post(
                            path + "/presentation", headers={"Origin": ORIGIN}, json={}
                        )
                    ).status_code == 403
                    assert not scenario.calls and values.image_reads == 0
                    for use in ("web", "pdf") if index == 0 else ("pdf", "web"):
                        suffix = "/presentation" if use == "web" else "/pdf"
                        if use == "web":
                            pair = await asyncio.gather(
                                *(
                                    client.post(path + suffix, headers=headers, json={})
                                    for _ in range(2)
                                )
                            )
                            assert {r.status_code for r in pair} <= {200, 404}
                            successes = [r for r in pair if r.status_code == 200]
                            assert successes
                            assert (
                                sum(not receipt(r)["cache_reused"] for r in successes)
                                == 1
                            )
                            for hit in successes:
                                if receipt(hit)["cache_reused"]:
                                    assert receipt(hit)["requests"] == {}
                            response = next(
                                r for r in successes if not receipt(r)["cache_reused"]
                            )
                        else:
                            response = await client.post(
                                path + suffix, headers=headers, json={}
                            )
                        assert response.status_code == 200, (use, response.status_code)
                        proof = receipt(response)
                        assert len(proof["images"]) == 3, proof
                        assert proof["delivered_bytes"] == len(response.content)
                        assert (
                            proof["delivered_sha256"]
                            == hashlib.sha256(response.content).hexdigest()
                        )
                        for key in (
                            "cache-control",
                            "cdn-cache-control",
                            "cloudflare-cdn-cache-control",
                        ):
                            assert response.headers[key] == "no-store"
                        if use == "pdf":
                            reader = PdfReader(io.BytesIO(response.content))
                            assert len(reader.pages) > 10
                            assert len(reader.pages[0].images) > 0
                            (output / f"standard-{index}.pdf").write_bytes(
                                response.content
                            )
                        else:
                            assert response.headers["x-gml-image-kind"] == "artwork"
                            (output / f"standard-{index}.jpg").write_bytes(
                                response.content
                            )
                        (output / f"receipt-{index}-{use}.json").write_text(
                            json.dumps(proof, indent=2), encoding="utf-8"
                        )
                    assert scenario.calls.count("token") == 2
                    assert scenario.calls.count("metadata") == 2
                    assert scenario.calls.count("cdn") == 6
                    assert scenario.calls.count("revoke") == 2
                    assert values.image_reads == 4
                    before_cache = tuple(scenario.calls)
                    cached = await client.post(
                        path + "/presentation", headers=headers, json={}
                    )
                    assert cached.status_code == 200
                    assert receipt(cached)["cache_reused"] is True
                    assert receipt(cached)["requests"] == {}
                    assert len(receipt(cached)["images"]) == 3
                    assert tuple(scenario.calls) == before_cache
                    assert values.image_reads == 4
                    cookies = httpx.Cookies(client.cookies)
            # A fresh normal application cannot replenish the durable grant.
            rebuilt = create_protected_app(values)
            async with rebuilt.router.lifespan_context(rebuilt):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(rebuilt),
                    base_url=ORIGIN,
                    cookies=cookies,
                ) as client:
                    assert (
                        await client.post(
                            path + "/presentation", headers=headers, json={}
                        )
                    ).status_code == 404
                    assert scenario.calls.count("token") == 2
                    assert values.image_reads == 4
                    original = await client.get(
                        path + "/artifacts/json", headers=headers
                    )
                    assert original.content == candidate.report_json_bytes
                    original = await client.get(
                        path + "/artifacts/markdown", headers=headers
                    )
                    assert original.content == candidate.report_markdown_bytes
            with runtime.operator_engine.begin() as c:
                assert c.scalar(
                    text(
                        "SELECT gmi.configure_saved_report_visual("
                        "'close',CAST(:d AS jsonb))"
                    ),
                    {"d": json.dumps({"admission_id": str(config.admission_id)})},
                )
        print(
            f"Standard entry {index}: Web/PDF, concurrency, restart, originals PASS",
            flush=True,
        )
    assert ledger(admin) == before
    print("Research ledger unchanged; live providers zero", flush=True)


def verify(resources, output):
    admin, runtime, url, roles, _, _, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        from tools.verification.saved_visual_retry_cases import verify_upgrade

        verify_upgrade(resources, migration)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6sc0028")
        with migration.connect() as c:
            admit_visual_catalog(c)
        for kind, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("pre_auth", runtime.pre_auth_engine),
            ("auth", runtime.auth_engine),
        ):
            assert admit_application_database(engine, kind) == "gml-security-v1"
        with admin.connect() as c:
            assert c.scalar(text("SELECT gmi.research_cost_revision()")) == "r6sc0028"
            assert (
                c.scalar(
                    text(
                        "SELECT has_schema_privilege("
                        "'gmi_auth_function_owner','gmi','CREATE')"
                    )
                )
                is False
            )
        value = JointReportExport.model_validate_json(canonical("rich-artwork"))
        candidates = [seed(admin, owner, value) for owner in owners]
        from tools.verification.saved_visual_cases import (
            denied_configurations,
            failure_cases,
        )

        asyncio.run(denied_configurations(resources, candidates[0]))
        asyncio.run(acceptance(resources, candidates, output))
        asyncio.run(failure_cases(resources, output, value))
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    assert args.output.is_absolute()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.verification.saved_visual_pg",
                "--child",
                "--container",
                args.container,
                "--output",
                str(args.output),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output)


if __name__ == "__main__":
    main()
