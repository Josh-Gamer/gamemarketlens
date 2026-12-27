"""Composition ownership without real SQL or external source/model requests."""

from __future__ import annotations

import asyncio
import traceback
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import URL, Engine

from game_market_intel.api import bff_application_resources as resources_module
from game_market_intel.api.bff_application_capabilities import application_capabilities
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import (
    BffApplicationFactories,
    BffApplicationResources,
)
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.identity.wikidata_transport import HttpxWikidataIdentityClient
from game_market_intel.storage.postgresql.engine import create_postgresql_engine

if TYPE_CHECKING:
    from test_bff_application_config import CANARY, synthetic_configuration
else:
    from tests.unit.test_bff_application_config import CANARY, synthetic_configuration


class OwnedClient:
    def __init__(self, name: str, events: list[str], fail_close: bool = False) -> None:
        self.name, self.events, self.fail_close = name, events, fail_close
        self.responses = self

    def parse(self, **kwargs: Any) -> Any:
        raise AssertionError("Unexpected model request.")

    def close(self) -> None:
        self.events.append("close:" + self.name)
        if self.fail_close:
            raise RuntimeError(CANARY)


class OwnedTransport(httpx.AsyncBaseTransport):
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        raise AssertionError("Unexpected OIDC request.")

    async def aclose(self) -> None:
        self.events.append("close:oidc")


class ResourceProbe:
    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, fail: str = "", fail_close: bool = False
    ) -> None:
        self.events: list[str] = []
        self.engines: list[Engine] = []
        self.fail, self.fail_close = fail, fail_close
        self.monkeypatch = monkeypatch
        self.admissions = 0
        monkeypatch.setattr(resources_module, "admit_application_database", self.admit)

    def acquire(self, name: str) -> None:
        self.events.append("acquire:" + name)
        if self.fail == name:
            raise RuntimeError(CANARY)

    def engine(self, url: URL) -> Engine:
        name = "db" + str(len(self.engines))
        self.acquire(name)
        engine = create_postgresql_engine(url)
        self.engines.append(engine)
        original = engine.dispose

        def dispose() -> None:
            self.events.append("close:" + name)
            original()
            if self.fail_close:
                raise RuntimeError(CANARY)

        self.monkeypatch.setattr(engine, "dispose", dispose)
        return engine

    def admit(self, engine: Engine, category: str) -> str:
        del engine, category
        self.acquire("admit" + str(self.admissions))
        self.admissions += 1
        return "g17aj0013"

    def client(self, name: str) -> Any:
        self.acquire(name)
        return OwnedClient(name, self.events, self.fail_close)

    def oidc(self) -> httpx.AsyncBaseTransport:
        self.acquire("oidc")
        return OwnedTransport(self.events)

    def factories(self) -> BffApplicationFactories:
        return BffApplicationFactories(
            engine=self.engine,
            oidc_transport=self.oidc,
            igdb_transport=lambda: self.client("igdb"),
            wikidata_identity=lambda: self.client("identity"),
            wikidata_profile=lambda: self.client("profile"),
            steam_transport=lambda: self.client("steam"),
            reviews_transport=lambda: self.client("reviews"),
            model_client=lambda settings: self.client("model"),
        )


@pytest.mark.parametrize(
    "fail",
    [
        "db0",
        "admit0",
        "db1",
        "admit1",
        "db2",
        "admit2",
        "oidc",
        "igdb",
        "identity",
        "profile",
        "steam",
        "reviews",
        "model",
    ],
)
def test_each_acquisition_failure_closes_only_owned(
    fail: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    probe = ResourceProbe(monkeypatch, fail)
    app = create_protected_app(synthetic_configuration(), factories=probe.factories())
    assert not probe.events
    with pytest.raises(RuntimeError, match="resource lifecycle failed") as caught:
        with TestClient(app):
            raise AssertionError("Startup should fail.")
    acquired = [
        event.removeprefix("acquire:")
        for event in probe.events
        if event.startswith("acquire:")
        and not event.startswith("acquire:admit")
        and event != "acquire:" + fail
    ]
    closed = [
        event.removeprefix("close:")
        for event in probe.events
        if event.startswith("close:")
    ]
    assert sorted(closed) == sorted(acquired)
    assert len(closed) == len(set(closed))
    assert CANARY not in "".join(traceback.format_exception(caught.value))
    assert CANARY not in caplog.text


def test_pre_adapter_failure_releases_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = ResourceProbe(monkeypatch)
    factories = replace(probe.factories(), monotonic_clock=cast(Any, None))
    with pytest.raises(RuntimeError, match="resource lifecycle failed"):
        with TestClient(
            create_protected_app(synthetic_configuration(), factories=factories)
        ):
            pass
    assert probe.events.count("close:oidc") == 1
    assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]


@pytest.mark.parametrize(
    ("profile", "expected"),
    [
        ("gml-security-v92-receipt-binding", False),
        ("gml-security-v93-traditional-final", True),
        ("gml-security-v94-simplified-repair", True),
        ("gml-security-v95-traditional-repair", True),
        ("gml-security-v96-reviewed-reading", True),
        ("gml-security-v97-cohort-study", True),
        ("gml-security-v98-valley-review", True),
        ("gml-security-v99-valley-redelivery", True),
        ("gml-security-v100-valley-pdf-delivery", True),
        ("gml-security-v101-valley-quote-review", True),
        ("gml-security-v102-returned-steam-readings", True),
        ("gml-security-v103-scoped-language-finals", True),
    ],
)
def test_traditional_final_capability_reaches_the_request_runtime(
    monkeypatch: pytest.MonkeyPatch, profile: str, expected: bool
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = load_bff_application_configuration(synthetic_configuration())
    assert config is not None
    capabilities = application_capabilities(profile) & {
        "strategy",
        "paired_followup",
        "final_repair",
        "traditional_final",
        "simplified_repair",
        "traditional_repair",
        "reviewed_reading",
        "cohort_study",
        "valley_review",
        "valley_redelivery",
        "valley_pdf_delivery",
        "valley_quotes",
        "returned_quotes",
        "scoped_finals",
    }
    monkeypatch.setattr(
        resources_module, "application_capabilities", lambda _: capabilities
    )
    owner = BffApplicationResources(config, probe.factories())

    async def check() -> None:
        async with owner.history() as runtime:
            assert runtime.strategy is not None
            assert runtime.strategy.paired_followup is not None
            assert runtime.strategy.final_repair
            assert runtime.strategy.traditional_final is expected
            assert runtime.strategy.simplified_repair is (
                profile
                in (
                    "gml-security-v94-simplified-repair",
                    "gml-security-v95-traditional-repair",
                    "gml-security-v96-reviewed-reading",
                    "gml-security-v97-cohort-study",
                    "gml-security-v98-valley-review",
                    "gml-security-v99-valley-redelivery",
                    "gml-security-v100-valley-pdf-delivery",
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                )
            )
            assert runtime.strategy.traditional_repair is (
                profile
                in (
                    "gml-security-v95-traditional-repair",
                    "gml-security-v96-reviewed-reading",
                    "gml-security-v97-cohort-study",
                    "gml-security-v98-valley-review",
                    "gml-security-v99-valley-redelivery",
                    "gml-security-v100-valley-pdf-delivery",
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                )
            )
            assert runtime.strategy.reviewed_reading is (
                profile
                in (
                    "gml-security-v96-reviewed-reading",
                    "gml-security-v97-cohort-study",
                    "gml-security-v98-valley-review",
                    "gml-security-v99-valley-redelivery",
                    "gml-security-v100-valley-pdf-delivery",
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                )
            )
            assert runtime.strategy.cohort_study is (
                profile
                in {
                    "gml-security-v97-cohort-study",
                    "gml-security-v98-valley-review",
                    "gml-security-v99-valley-redelivery",
                    "gml-security-v100-valley-pdf-delivery",
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                }
            )
            assert runtime.strategy.valley_review is (
                profile
                in {
                    "gml-security-v98-valley-review",
                    "gml-security-v99-valley-redelivery",
                    "gml-security-v100-valley-pdf-delivery",
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                }
            )
            assert runtime.strategy.valley_redelivery is (
                profile
                in {
                    "gml-security-v99-valley-redelivery",
                    "gml-security-v100-valley-pdf-delivery",
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                }
            )
            assert runtime.strategy.valley_pdf_delivery is (
                profile
                in {
                    "gml-security-v100-valley-pdf-delivery",
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                }
            )
            assert runtime.strategy.valley_quotes is (
                profile
                in {
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                }
            )
            assert runtime.strategy.returned_quotes is (
                profile
                in {
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                }
            )
            assert runtime.strategy.scoped_finals is (
                profile == "gml-security-v103-scoped-language-finals"
            )

    asyncio.run(check())


@pytest.mark.parametrize("fail_close", [False, True])
def test_complete_lifespan_releases_all_clients_before_engines(
    fail_close: bool,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    probe = ResourceProbe(monkeypatch, fail_close=fail_close)
    app = create_protected_app(synthetic_configuration(), factories=probe.factories())

    def run() -> None:
        with TestClient(app, base_url="https://reports.example.invalid") as client:
            response = client.get(
                "/api/v1/reports",
                headers={
                    "Origin": "https://reports.example.invalid",
                    "Sec-Fetch-Site": "same-origin",
                },
            )
            assert response.status_code in (401, 403)
            assert not any(event.startswith("close:") for event in probe.events)

    if fail_close:
        with pytest.raises(RuntimeError, match="resource lifecycle failed"):
            run()
    else:
        run()
    closed = [event for event in probe.events if event.startswith("close:")]
    assert closed == [
        "close:model",
        "close:reviews",
        "close:steam",
        "close:profile",
        "close:identity",
        "close:igdb",
        "close:oidc",
        "close:db2",
        "close:db1",
        "close:db0",
    ]
    assert CANARY not in caplog.text


def test_report_factory_cleanup_preserves_the_running_failure(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    probe = ResourceProbe(monkeypatch, fail_close=True)
    app = create_protected_app(synthetic_configuration(), factories=probe.factories())

    async def run() -> None:
        with pytest.raises(RuntimeError, match="resource lifecycle failed") as caught:
            async with app.router.lifespan_context(app):
                raise PermissionError(CANARY)
        assert caught.value.__notes__[0] == "primary stage=running reason=permission"
        assert "secondary stage=cleanup.research reason=runtime" in (
            caught.value.__notes__
        )
        assert CANARY not in "".join(traceback.format_exception(caught.value))

    asyncio.run(run())
    assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]
    assert CANARY not in caplog.text


def test_report_logging_failure_does_not_abort_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = ResourceProbe(monkeypatch, fail="admit1", fail_close=True)
    app = create_protected_app(synthetic_configuration(), factories=probe.factories())
    sink = Mock(side_effect=TimeoutError(CANARY))
    monkeypatch.setattr(resources_module._LOG, "error", sink)
    with pytest.raises(RuntimeError, match="resource lifecycle failed") as caught:
        with TestClient(app):
            raise AssertionError("Startup should fail.")
    assert caught.value.__notes__[0] == "primary stage=startup reason=runtime"
    assert probe.events[-2:] == ["close:db1", "close:db0"]
    assert sink.call_count >= 3
    assert CANARY not in "".join(traceback.format_exception(caught.value))


def test_two_apps_own_distinct_services(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        config = load_bff_application_configuration(synthetic_configuration())
        assert config is not None
        probes = [ResourceProbe(monkeypatch), ResourceProbe(monkeypatch)]
        owners = [
            BffApplicationResources(
                replace(config, pdf_render_seconds=seconds), probe.factories()
            )
            for probe, seconds in zip(probes, (12, 16), strict=True)
        ]
        async with (
            owners[1].history() as second,
            owners[1].research(second) as direct_b,
            owners[1].continuation(direct_b) as b,
        ):
            async with (
                owners[0].history() as first,
                owners[0].research(first) as direct_a,
                owners[0].continuation(direct_a) as a,
            ):
                assert first is not second
                assert first.pdf.render_seconds == 12
                assert second.pdf.render_seconds == 16
                assert direct_a.history is first and direct_b.history is second
                assert direct_a.admission is not direct_b.admission
                assert a is not b and a.registry is not b.registry
                assert a.direct is direct_a and b.direct is direct_b
                assert direct_a._client is not direct_b._client
                with pytest.raises(RuntimeError):
                    async with owners[0].research(second):
                        pass
            assert owners[0]._history is None and owners[0]._direct is None
            assert probes[0].events.count("close:model") == 1
            assert not any(event.startswith("close:") for event in probes[1].events)
            direct_b.require_available()
            b.require_available()
            assert owners[1]._history is second and owners[1]._direct is direct_b
        for probe in probes:
            assert all(
                probe.events.count("close:db" + str(index)) == 1 for index in range(3)
            )

    asyncio.run(run())


@pytest.mark.parametrize("admission_fails", [False, True])
def test_catalog_refusal_precedes_clients_and_disposes_owned_database(
    admission_fails: bool,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    probe = ResourceProbe(monkeypatch)

    def admit(engine: Engine, category: str) -> str:
        probe.admit(engine, category)
        if admission_fails:
            raise ValueError(CANARY)
        return "gml-security-v30-unknown"

    monkeypatch.setattr(resources_module, "admit_application_database", admit)
    resolve = Mock(wraps=application_capabilities)
    monkeypatch.setattr(resources_module, "application_capabilities", resolve)
    with pytest.raises(RuntimeError, match="resource lifecycle failed") as caught:
        with TestClient(
            create_protected_app(synthetic_configuration(), factories=probe.factories())
        ):
            raise AssertionError("Unadmitted capabilities must not start the app.")
    assert probe.events == ["acquire:db0", "acquire:admit0", "close:db0"]
    if admission_fails:
        resolve.assert_not_called()
    else:
        resolve.assert_called_once_with("gml-security-v30-unknown")
    assert CANARY not in "".join(traceback.format_exception(caught.value))
    assert CANARY not in caplog.text


@pytest.mark.parametrize("injected", [False, True])
def test_private_trial_uses_bounded_title_search_or_exact_injected_client(
    injected: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = load_bff_application_configuration(synthetic_configuration())
    assert config is not None
    keys = Mock(configured=Mock(return_value=False))
    config = replace(config, joint_key_source=keys)
    probe = ResourceProbe(monkeypatch)
    custom = Mock()
    factories = replace(
        probe.factories(),
        wikidata_identity=(lambda: custom) if injected else HttpxWikidataIdentityClient,
    )
    owner = BffApplicationResources(config, factories)
    history = Mock()
    monkeypatch.setattr(owner, "_history", history)
    control = Mock()
    control.config.mode = "joint_trial"
    monkeypatch.setattr(owner, "_controlled", control)
    for name in ("_trial", "_joint_sources", "_cost_admission"):
        monkeypatch.setattr(owner, name, Mock())
    direct = Mock(aclose=AsyncMock())
    build = Mock(return_value=direct)
    monkeypatch.setattr(resources_module, "build_trial_direct_runtime", build)
    request = AsyncMock()
    monkeypatch.setattr(HttpxWikidataIdentityClient, "_request", request)

    async def run() -> None:
        async with owner.research(history) as actual:
            assert actual is direct
            client = build.call_args.args[0].wikidata_identity
            if injected:
                assert client is custom
                request.assert_not_called()
            else:
                await client.search_entities("食蛇者", "zh-hans", timeout_seconds=5)
                args, kwargs = request.call_args
                assert args[0] == "search"
                params = dict(args[1])
                assert params["action"] == "query"
                assert params["srsearch"] == 'inlabel:"食蛇者"'
                assert params["srlimit"] == "5"
                assert kwargs == {"timeout_seconds": 5}
                request.assert_awaited_once()
        direct.aclose.assert_awaited_once()
        assert probe.events.count("close:model") == 1
        assert probe.events.count("close:igdb") == 1

    asyncio.run(run())


def test_sdk_ambient_header_gate_reads_presence_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = load_bff_application_configuration(synthetic_configuration())
    assert config is not None
    monkeypatch.setenv("OPENAI_CUSTOM_HEADERS", CANARY)
    constructor = Mock(side_effect=AssertionError("SDK must not be constructed"))
    monkeypatch.setattr(resources_module, "OpenAI", constructor)
    with pytest.raises(ValueError, match="ambient configuration"):
        resources_module._create_model_client(config.research)
    constructor.assert_not_called()


def test_sc66_rejects_device_login(monkeypatch: pytest.MonkeyPatch) -> None:
    probe = ResourceProbe(monkeypatch)
    monkeypatch.setattr(
        resources_module,
        "admit_application_database",
        lambda *_: "gml-security-v66-event-source-isolation",
    )
    config = load_bff_application_configuration(synthetic_configuration())
    assert config is not None
    http = replace(
        config.http,
        password_candidate=True,
        research_session_policy="r5-research-idle3600-absolute14400-v3",
        device_login_enabled=True,
    )
    owner = BffApplicationResources(replace(config, http=http), probe.factories())

    async def run() -> None:
        with pytest.raises(RuntimeError, match="Device login is unavailable"):
            async with owner.history():
                pytest.fail("SC66 cannot issue a seven-day device login.")

    asyncio.run(run())
    assert probe.events == ["acquire:db0", "close:db0"]


@pytest.mark.parametrize("enabled", [False, True])
def test_queue_opt_in_requires_its_exact_schema_before_resource_acquisition(
    enabled: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs = {
        **synthetic_configuration(),
        "GMI_BFF_RESEARCH_MODE": "closed",
        "GMI_BFF_PRODUCT_QUEUE_ENABLED": "true" if enabled else "false",
    }
    probe = ResourceProbe(monkeypatch)
    app = create_protected_app(inputs, factories=probe.factories())
    assert not probe.events
    if enabled:
        with pytest.raises(RuntimeError, match="resource lifecycle failed"):
            with TestClient(app):
                raise AssertionError(
                    "An older admitted catalog cannot start the queue."
                )
        assert probe.events == ["acquire:db0", "acquire:admit0", "close:db0"]
    else:
        with TestClient(app):
            assert probe.admissions == 3
        assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]


@pytest.mark.parametrize(
    "profile",
    ["gml-security-v38-semantic-validation", "gml-security-v39-product-queue"],
)
def test_disabled_worker_keeps_adopted_task_reads_without_extra_resources(
    profile: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = ResourceProbe(monkeypatch)
    monkeypatch.setattr(
        resources_module, "admit_application_database", lambda *_: profile
    )
    monkeypatch.setattr(
        resources_module, "require_policy_configuration", lambda *_args, **_kw: True
    )
    monkeypatch.setattr(
        resources_module, "require_revalidation_configuration", lambda *_: None
    )
    config = load_bff_application_configuration(
        {
            **synthetic_configuration(),
            "GMI_BFF_RESEARCH_MODE": "closed",
            "GMI_BFF_PRODUCT_QUEUE_ENABLED": "false",
        }
    )
    assert config is not None
    owner = BffApplicationResources(config, probe.factories())

    async def run() -> None:
        async with owner.history() as history:
            assert history.products is not None
            assert history.products.jobs is None
            assert (history.products.retained_jobs is not None) == (
                "product_queue" in application_capabilities(profile)
            )
            assert owner._queue_store is None and owner._queue_worker is None
            assert len(probe.engines) == 3
        assert not owner._product_queue_schema
        assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]

    asyncio.run(run())
