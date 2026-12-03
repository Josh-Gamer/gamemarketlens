"""Six-route raw guards, composition modes and shared admission boundaries."""

from __future__ import annotations

import asyncio
from contextlib import ExitStack
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_auth_runtime import BffAuthenticationHttpConfig
from game_market_intel.api.bff_report_app import create_report_bff_app
from game_market_intel.api.bff_report_continuation_http import CONTINUATION_OPERATIONS
from game_market_intel.api.bff_research_admission import (
    BffResearchAdmission,
    ResearchAdmissionRejected,
)
from game_market_intel.services.steam_browser_handoff import SteamBrowserHandoffError

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport, config
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_report_continuation_api import (
        ContinuationMemory,
        continuation_client,
    )
    from test_bff_report_continuation_models import payload
    from test_bff_report_history_api import SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_report_continuation_api import (
        SAME_ORIGIN,
        ContinuationMemory,
        ProtocolTransport,
        SyntheticModel,
        SyntheticSources,
        config,
        continuation_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_report_continuation_models import payload


@pytest.mark.parametrize("index", range(6))
@pytest.mark.parametrize(
    "probe", ["csrf", "origin", "query", "duplicate_csrf", "encoding", "extra"]
)
def test_six_routes_reject_before_sources_and_publication(
    key: rsa.RSAPrivateKey,
    index: int,
    probe: str,
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            selected_headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            path = CONTINUATION_OPERATIONS[index][1].replace(
                "{report_id}", "report-0123456789ab"
            )
            route = (
                "initial",
                "initial",
                "create",
                "run",
                "regeneration",
                "regeneration",
            )[index]
            body = payload(route)  # type: ignore[arg-type]
            expected = 400
            if probe == "csrf":
                selected_headers["X-GMI-CSRF"] = "invalid"
                expected = 403
            elif probe == "origin":
                selected_headers["Origin"] = "https://foreign.example.invalid"
                expected = 403
            elif probe == "query":
                path += "?owner=other"
            elif probe == "encoding":
                selected_headers["Content-Encoding"] = "gzip"
            elif probe == "extra":
                body["owner_user_id"] = "injected"
            raw_headers = list(selected_headers.items())
            if probe == "duplicate_csrf":
                raw_headers.append(("x-gmi-csrf", csrf))
            response = await client.post(path, headers=raw_headers, json=body)
            assert response.status_code == expected, response.text
            secure(response)
            assert not sources.calls and not model.calls and not memory.publications
            assert memory.continuation is not None
            assert not memory.continuation.registry._records

    asyncio.run(run())


def test_disabled_ignores_factories_and_dependency_mode_fails_early() -> None:
    calls: list[str] = []

    def forbidden(*args: Any) -> Any:
        calls.append("called")
        raise AssertionError("No factory may run.")

    disabled = create_report_bff_app(
        BffAuthenticationHttpConfig(),
        runtime_factory=forbidden,
        research_runtime_factory=forbidden,
        continuation_runtime_factory=forbidden,
    )

    async def run() -> None:
        async with disabled.router.lifespan_context(disabled):
            assert disabled.openapi()["paths"] == {}

    asyncio.run(run())
    with pytest.raises(ValueError):
        create_report_bff_app(
            config(), runtime_factory=forbidden, continuation_runtime_factory=forbidden
        )
    for research, continuation, count in (
        (False, False, 29),
        (True, False, 43),
        (True, True, 49),
    ):
        app = create_report_bff_app(
            config(),
            runtime_factory=forbidden,
            research_runtime_factory=forbidden if research else None,
            continuation_runtime_factory=forbidden if continuation else None,
        )
        paths = app.openapi()["paths"]
        assert set(paths["/api/v1/quality-study"]) == {"post"}
        assert set(paths["/api/v1/reports/{report_id}/pdf"]) == {"post"}
        assert set(paths["/api/v1/reports/{report_id}/presentation"]) == {"post"}
        assert set(paths["/api/v1/reports/{report_id}/strategy"]) == {"get", "post"}
        assert set(paths["/api/v1/reports/{report_id}/news"]) == {"get"}
        assert set(paths["/api/v1/reports/{report_id}/news/review"]) == {"post"}
        assert set(paths["/api/v1/reports/{report_id}/market-comparison"]) == {"post"}
        assert set(paths["/api/v1/reports/{report_id}/artwork"]) == {"get", "post"}
        status = paths.get("/api/v1/research-products/{request_id}")
        assert (set(status) if status is not None else None) == (
            {"get"} if research else None
        )
        for path, methods in (
            ("/api/v1/research-products", {"get"}),
            ("/api/v1/research-products/{request_id}/cancel", {"post"}),
            ("/api/v1/research-products/{request_id}/reauthorize", {"post"}),
        ):
            assert (set(paths[path]) if path in paths else None) == (
                methods if research else None
            )
        assert sum(len(methods) for methods in paths.values()) == count
        available = paths.get("/api/v1/research-reports/available-sources")
        assert (set(available) if available is not None else None) == (
            {"post"} if research else None
        )
        for forbidden_path in (
            "/api/v1/reports/publish",
            "/api/v1/reports/import",
            "/api/v1/reports/upload",
            "/api/v1/reports/seed",
        ):
            assert forbidden_path not in paths
    assert not calls


def test_control_concurrency_rate_and_frozen_failure_release() -> None:
    now = [100.0]
    admission = BffResearchAdmission(lambda: now[0])
    with ExitStack() as controls:
        for _ in range(4):
            controls.enter_context(admission.admit("control"))
        with pytest.raises(ResearchAdmissionRejected) as error:
            with admission.admit("control"):
                raise AssertionError("Fifth control entered.")
        assert error.value.status == 429
        with (
            admission.admit("generation", owner=UUID(int=1)),
            admission.admit("search"),
        ):
            pass
    with pytest.raises(SteamBrowserHandoffError):
        with admission.admit("control"):
            raise SteamBrowserHandoffError("source_browser_handoff_stale", "Synthetic.")
    assert admission._active == {"search": 0, "generation": 0, "control": 0}
    for _ in range(55):
        with admission.admit("control"):
            pass
    with pytest.raises(ResearchAdmissionRejected) as full:
        with admission.admit("control"):
            raise AssertionError("Sixty-first control entered.")
    assert full.value.status == 429
    now[0] += 60
    with admission.admit("control"):
        pass
