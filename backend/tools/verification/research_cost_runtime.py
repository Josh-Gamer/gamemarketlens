"""Synthetic configured startup and report IO against the same restricted task PG."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import httpx
from sqlalchemy import URL

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import (
    BffApplicationFactories,
    BffApplicationResources,
)
from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.api.bff_direct_research_runtime import (
    build_direct_research_runtime,
)
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from tools.verification import postgresql_foundation as pg


def inputs_for(url: URL, roles: pg._TaskRoleState) -> dict[str, str]:
    from tests.unit.test_bff_application_config import synthetic_configuration

    inputs = synthetic_configuration()
    for category, field in (
        ("authenticated", "AUTHENTICATED"),
        ("pre_auth", "PREAUTH"),
        ("auth", "AUTH"),
    ):
        role_url = pg._role_specific_url(
            url.update_query_dict({"sslmode": "disable"}),
            pg._principal(roles, category),
        )
        inputs["GMI_BFF_" + field + "_DATABASE_URL"] = role_url.render_as_string(
            hide_password=False
        )
    return inputs


class ClosedClient:
    responses: ClosedClient

    def __init__(self) -> None:
        self.responses = self
        self.closed = False

    def parse(self, **kwargs: Any) -> object:
        raise AssertionError("No provider request is allowed in startup acceptance.")

    def close(self) -> None:
        self.closed = True


def closed_factories() -> BffApplicationFactories:
    def deny(request: httpx.Request) -> httpx.Response:
        raise AssertionError("No external request is allowed.")

    return BffApplicationFactories(
        oidc_transport=lambda: httpx.MockTransport(deny),
        igdb_transport=lambda: cast(Any, ClosedClient()),
        wikidata_identity=lambda: cast(Any, ClosedClient()),
        wikidata_profile=lambda: cast(Any, ClosedClient()),
        steam_transport=lambda: cast(Any, ClosedClient()),
        reviews_transport=lambda: cast(Any, ClosedClient()),
        model_client=lambda settings: cast(Any, ClosedClient()),
    )


def verify_startup(
    url: URL,
    roles: pg._TaskRoleState,
    bundle: Path,
    report_model: str | None = None,
) -> None:
    """Real configured lifespan, public shell, anonymous session and fixed barrier."""

    async def run() -> None:
        inputs = inputs_for(url, roles)
        if report_model is not None:
            inputs["GMI_BFF_REPORT_MODEL"] = report_model
        inputs["GMI_WEB_BUNDLE_ROOT"] = str(bundle)
        app = create_protected_web_app(inputs, factories=closed_factories())
        origin = inputs["GMI_BFF_EXPECTED_ORIGIN"]
        wrapped = RenderFreeIngress(app, host=origin.removeprefix("https://"))
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(wrapped),
                base_url=origin.replace("https:", "http:"),
            ) as client:
                shell = await client.get("/")
                assert shell.status_code == 200 and "gmi-build-profile" in shell.text
                anonymous = await client.get(
                    "/api/v1/session",
                    headers={"Origin": origin, "Sec-Fetch-Site": "same-origin"},
                )
                assert anonymous.status_code == 200
                assert anonymous.json()["data"] == {
                    "authenticated": False,
                    "session": None,
                    "csrf_token": None,
                }
                denied = await client.post("/api/v1/research-reports/synthetic")
                assert denied.status_code == 503
                assert denied.headers["cache-control"] == "no-store"
                assert denied.json() == {
                    "detail": "Research is disabled for deployment verification."
                }
                assert not client.cookies

    asyncio.run(run())


def verify_report_io(
    url: URL,
    roles: pg._TaskRoleState,
    owner: UUID,
    admission: ResearchCostAdmission,
) -> int:
    """Real provider facade, cost UoW and independent report publication/deletion."""
    from tests.unit.test_bff_direct_research_runtime import (
        FAMILIES,
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
        selected_request,
    )

    async def run() -> int:
        configuration = load_bff_application_configuration(inputs_for(url, roles))
        assert configuration is not None
        resources = BffApplicationResources(configuration, closed_factories())
        async with resources.history() as history:
            for family in FAMILIES:
                model = SyntheticModel()
                dependencies = research_dependencies(SyntheticSources(), model)
                dependencies["cost_admission"] = admission
                runtime = build_direct_research_runtime(history, **dependencies)
                try:
                    request = validate_json_body(
                        json.dumps(selected_request(family)).encode("utf-8"), family
                    )
                    prepared = await runtime.generate(family, request, owner=owner)
                    assert len(model.requests) == 2
                    assert [
                        request["max_output_tokens"] for request in model.requests
                    ] == [256, 512]
                    published = await asyncio.to_thread(
                        history.reports.publish, owner, prepared.save_request
                    )
                    assert published.committed
                    await asyncio.to_thread(
                        history.reports.delete, owner, published.report.report_id
                    )
                    assert await asyncio.to_thread(history.reports.list, owner) == ()
                finally:
                    await runtime.aclose()
        return len(FAMILIES) * 2

    return asyncio.run(run())
