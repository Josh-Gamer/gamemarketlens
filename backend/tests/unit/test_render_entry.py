"""Offline Render preparation: ingress, fee closure and original Web ownership."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api import render_entry
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.bff_direct_research_http import DIRECT_RESEARCH_OPERATIONS
from game_market_intel.api.bff_report_continuation_http import CONTINUATION_OPERATIONS
from game_market_intel.api.render_entry import (
    CA_BUNDLE,
    RenderFreeIngress,
    RenderPreparationError,
    prepare_render_app,
    render_port,
)

if TYPE_CHECKING:
    from test_bff_application_config import (
        CANARY,
        DisabledInputs,
        synthetic_configuration,
    )
    from test_bff_application_resources import ResourceProbe
    from test_web_bundle import write_bundle
else:
    from tests.unit.test_bff_application_config import (
        CANARY,
        DisabledInputs,
        synthetic_configuration,
    )
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_web_bundle import write_bundle

HOST = "gmi-synthetic.onrender.com"
ORIGIN = "https://" + HOST


def render_inputs(root: Path, *, custom: bool = False) -> dict[str, str]:
    origin = "https://gmi.example.test" if custom else ORIGIN
    values = synthetic_configuration()
    values.update(
        {
            "RENDER": "true",
            "RENDER_EXTERNAL_HOSTNAME": HOST,
            "GMI_RENDER_INGRESS": (
                "tls-only-free-custom-origin" if custom else "tls-only-free"
            ),
            "PGSSLROOTCERT": CA_BUNDLE,
            "GMI_BFF_EXPECTED_ORIGIN": origin,
            "GMI_BFF_CALLBACK_URI": origin + "/api/v1/auth/callback",
            "GMI_WEB_BUNDLE_ROOT": str(root),
        }
    )
    for field in tuple(values):
        if field.endswith("_DATABASE_URL"):
            values[field] = (
                values[field]
                .replace("@localhost/", "@ep-synthetic.us-east-2.aws.neon.tech/")
                .replace("sslmode=disable", "sslmode=verify-full")
            )
    return values


@pytest.mark.parametrize(
    "value",
    ["", "0", "01", "-1", "1.0", "65536", "18012", "18013", "19099", "１２", CANARY],
)
def test_bad_port_is_closed_and_redacted(value: str) -> None:
    with pytest.raises(RenderPreparationError) as caught:
        render_port(value)
    assert str(caught.value) == "Render preparation configuration invalid."


def test_port_defaults_and_bounds() -> None:
    assert render_port() == 10000
    assert render_port("1") == 1
    assert render_port("65535") == 65535


def test_disabled_only_reads_mode_and_never_acquires() -> None:
    engine = Mock(side_effect=AssertionError("No resources."))
    sources: tuple[Mapping[str, str], ...] = ({}, DisabledInputs())
    for source in sources:
        app = prepare_render_app(
            source, factories=BffApplicationFactories(engine=engine)
        )
        assert app.routes == []
        with TestClient(app) as client:
            assert client.get("/").status_code == 404
    engine.assert_not_called()


@pytest.mark.parametrize(
    "field",
    [
        "RENDER",
        "RENDER_EXTERNAL_HOSTNAME",
        "GMI_RENDER_INGRESS",
        "PGSSLROOTCERT",
        *(
            key
            for key in synthetic_configuration()
            if key not in {"GMI_BFF_IGDB_CLIENT_ID", "GMI_BFF_IGDB_CLIENT_SECRET"}
        ),
        "GMI_WEB_BUNDLE_ROOT",
    ],
)
def test_missing_fields_never_use_ambient(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    values = render_inputs(tmp_path)
    monkeypatch.setenv(field, values[field])
    del values[field]
    engine = Mock(side_effect=AssertionError("No resources."))
    if field == "GMI_BFF_MODE":
        assert prepare_render_app(values).routes == []
    else:
        with pytest.raises(RenderPreparationError):
            prepare_render_app(values, factories=BffApplicationFactories(engine=engine))
    engine.assert_not_called()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("GMI_BFF_MODE", "local"),
        ("GMI_RENDER_INGRESS", "*"),
        ("RENDER_EXTERNAL_HOSTNAME", "gmi.example.com"),
        ("GMI_BFF_EXPECTED_ORIGIN", "https://other.onrender.com"),
        ("PGSSLROOTCERT", "system"),
        (
            "GMI_BFF_AUTH_DATABASE_URL",
            "postgresql+psycopg://auth_app:synthetic@ep-synthetic-pooler.neon.tech/task_db?sslmode=verify-full&connect_timeout=5",
        ),
        (
            "GMI_BFF_AUTH_DATABASE_URL",
            "postgresql+psycopg://auth_app:synthetic@ep-synthetic.neon.tech/task_db?sslmode=require&connect_timeout=5",
        ),
        ("GMI_BFF_AUTH_DATABASE_URL", CANARY),
        ("GMI_BFF_SESSION_KEYS", CANARY),
    ],
)
def test_invalid_configuration_is_redacted(
    tmp_path: Path, field: str, value: str
) -> None:
    values = render_inputs(tmp_path)
    values[field] = value
    with pytest.raises(RenderPreparationError) as caught:
        prepare_render_app(values)
    assert CANARY not in str(caught.value)


@pytest.mark.parametrize("custom", [False, True])
def test_real_web_factory_unchanged_routes_bundle_and_lifespan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, custom: bool
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    values = render_inputs(tmp_path, custom=custom)
    origin = values["GMI_BFF_EXPECTED_ORIGIN"]
    host = origin.removeprefix("https://")
    assert not probe.events
    # A process restart constructs a fresh app; it cannot reopen an old lifespan.
    monkeypatch.setenv("GMI_RENDER_PROVIDER_ACCESS", "enabled")
    for _ in range(2):
        app = prepare_render_app(values, factories=probe.factories())
        paths = app.openapi()["paths"]
        assert set(paths["/api/v1/quality-study"]) == {"post"}
        assert set(paths["/api/v1/quality-study/valley-quotes"]) == {"post"}
        assert sum(len(methods) for methods in paths.values()) == 29
        assert set(
            app.openapi()["paths"]["/api/v1/reports/{report_id}/news/review"]
        ) == {"post"}
        assert set(
            app.openapi()["paths"]["/api/v1/reports/{report_id}/commercial"]
        ) == {"get"}
        assert set(app.openapi()["paths"]["/api/v1/reports/{report_id}/news"]) == {
            "get"
        }
        assert set(app.openapi()["paths"]["/api/v1/reports/{report_id}/artwork"]) == {
            "get",
            "post",
        }
        assert set(app.openapi()["paths"]["/api/v1/reports/{report_id}/strategy"]) == {
            "get",
            "post",
        }
        assert set(app.openapi()["paths"]["/api/v1/reports/{report_id}/pdf"]) == {
            "post"
        }
        assert set(
            app.openapi()["paths"]["/api/v1/reports/{report_id}/presentation"]
        ) == {"post"}
        assert (
            "/api/v1/research-reports/igdb-itad-price-snapshot"
            not in app.openapi()["paths"]
        )
        with TestClient(app, base_url="http://" + host) as client:
            shell = client.get(
                "/",
                headers={
                    "Forwarded": "host=attacker.invalid;proto=http",
                    "X-Forwarded-Proto": "https",
                    "X-Forwarded-Host": "attacker.invalid",
                },
            )
            assert shell.status_code == 200
            assert shell.content == (tmp_path / "index.html").read_bytes()
            assert "set-cookie" not in shell.headers
            assert CANARY.encode() not in shell.content
            assert client.head("/").content == b""
            for method, path in (*DIRECT_RESEARCH_OPERATIONS, *CONTINUATION_OPERATIONS):
                path = path.replace(
                    "{report_id}", "00000000-0000-0000-0000-000000000001"
                )
                response = client.request(method, path, content=b"synthetic")
                assert response.status_code == 503
                assert response.headers["cache-control"] == "no-store"
            assert (
                client.post("/api/v1/%72esearch-reports/igdb-game-profile").status_code
                == 503
            )
            assert client.get("/api/v1/reports").status_code == 403
            anonymous = client.get(
                "/api/v1/reports",
                headers={"Origin": origin, "Sec-Fetch-Site": "same-origin"},
            )
            assert anonymous.status_code == 401
            for path in ("/.env", "/gmi-web-bundle.json", "/api/health", "/unknown"):
                assert client.get(path).status_code == 404
            assert (
                client.get("/", headers={"Host": "attacker.invalid"}).status_code == 404
            )
        assert probe.events[-3:] == [
            "close:db" + str(len(probe.engines) - n) for n in (1, 2, 3)
        ]
    assert probe.events.count("acquire:oidc") == 2
    assert probe.events.count("close:oidc") == 2
    for name in ("model", "steam", "reviews", "igdb", "identity", "profile"):
        assert probe.events.count("acquire:" + name) == 0
        assert probe.events.count("close:" + name) == 0


@pytest.mark.parametrize("raw", [b"/", b"/%61ssets/index-abcdefgh.js"])
def test_ingress_changes_only_scheme(raw: bytes) -> None:
    async def run() -> None:
        scope: Scope = {
            "type": "http",
            "scheme": "http",
            "method": "GET",
            "path": unquote(raw.decode()),
            "raw_path": raw,
            "headers": [(b"host", HOST.encode()), (b"x-forwarded-for", b"spoofed")],
            "client": ("192.0.2.1", 321),
        }
        observed: list[Scope] = []

        async def child(s: Scope, receive: Receive, send: Send) -> None:
            observed.append(s)

        async def receive() -> Message:
            raise AssertionError("Must not consume body.")

        async def send(message: Message) -> None:
            raise AssertionError("Must not generate response.")

        await RenderFreeIngress(child, host=HOST)(scope, receive, send)
        assert observed == [{**scope, "scheme": "https"}]
        assert scope["scheme"] == "http"

    asyncio.run(run())


def test_start_options_and_safe_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    app = prepare_render_app({})
    factory = Mock(return_value=app)
    runner = Mock()
    monkeypatch.setattr(render_entry, "prepare_render_app", factory)
    monkeypatch.setattr("game_market_intel.api.render_entry.uvicorn.run", runner)
    monkeypatch.setenv("PORT", "10001")
    render_entry.main()
    assert runner.call_args.args == (app,)
    assert runner.call_args.kwargs == {
        "host": "0.0.0.0",
        "port": 10001,
        "workers": 1,
        "reload": False,
        "lifespan": "on",
        "proxy_headers": False,
        "forwarded_allow_ips": "",
        "access_log": False,
        "timeout_graceful_shutdown": 25,
    }
    runner.reset_mock()
    monkeypatch.setenv("PORT", CANARY)
    with pytest.raises(SystemExit) as caught:
        render_entry.main()
    assert caught.value.code == 2
    runner.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    [
        "",
        "missing_pin",
        "range",
        "duplicate",
        "missing_distribution",
        "driver",
        "psycopg-binary",
        "psycopg",
        "fastapi",
        "starlette",
        "openai",
        "httpx",
        "sqlalchemy",
    ],
)
def test_hosted_dependency_gate(
    fault: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import tomllib

    from psycopg import pq

    from game_market_intel import runtime_dependencies as stack
    from tools.verification.ci_pytest_partition import environment

    root = Path(__file__).resolve().parents[3]
    with (root / "backend/pyproject.toml").open("rb") as source:
        requirements: list[str] = tomllib.load(source)["project"]["dependencies"]
    lock = root / ".github/ci-pytest-constraints.txt"
    rows = lock.read_text(encoding="utf-8").splitlines()
    installed = {
        name.lower(): pin
        for name, _, pin in (line.partition("==") for line in rows)
        if pin
    }
    if fault == "missing_pin":
        requirements = [x for x in requirements if not x.startswith("openai==")]
    elif fault == "range":
        requirements = [x.replace("fastapi==", "fastapi>=") for x in requirements]
    elif fault == "duplicate":
        requirements.append("httpx==1.2.3")
    elif fault == "missing_distribution":
        installed.pop("starlette")
    elif fault in installed:
        installed[fault] = CANARY

    declarations = Mock(return_value=requirements)
    monkeypatch.setattr(stack, "requires", declarations)
    monkeypatch.setattr(stack, "version", installed.__getitem__)
    monkeypatch.setattr(pq, "__impl__", "python" if fault == "driver" else "binary")
    start = Mock()
    monkeypatch.setattr(render_entry, "main", start)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("ImageOS", "test")
    monkeypatch.setenv("ImageVersion", "test")
    environment.cache_clear()
    try:
        if fault:
            with pytest.raises(SystemExit) as stopped:
                render_entry._start_verified()
            assert stopped.value.code == 2
            start.assert_not_called()
            with pytest.raises(ValueError) as blocked:
                environment()
            assert CANARY not in str(blocked.value)
        else:
            render_entry._start_verified()
            start.assert_called_once_with()
            assert len(environment()) == 64
        declarations.assert_called_with("game-market-intelligence-agent")
        output = capsys.readouterr()
        assert CANARY not in output.out + output.err
    finally:
        environment.cache_clear()


def test_blueprint_is_one_paid_service_preserving_runtime_environment() -> None:
    # JSON is a YAML subset: inspect the actual Blueprint without new dependencies.
    root = Path(__file__).resolve().parents[3]
    blueprint = json.loads((root / "render.yaml").read_text(encoding="utf-8"))
    assert set(blueprint) == {"services"}
    assert len(blueprint["services"]) == 1
    service = blueprint["services"][0]
    assert set(service) == {
        "type",
        "name",
        "runtime",
        "plan",
        "numInstances",
        "healthCheckPath",
        "maxShutdownDelaySeconds",
        "branch",
        "autoDeployTrigger",
        "buildFilter",
        "buildCommand",
        "startCommand",
        "envVars",
    }
    assert (service["type"], service["runtime"], service["plan"]) == (
        "web",
        "python",
        "1c-2g",
    )
    assert service["numInstances"] == 1
    # G18L bootstraps Off, then permits only native check-gated activation.
    assert service["autoDeployTrigger"] in {"off", "checksPass"}
    assert service["buildFilter"] == {
        "ignoredPaths": [
            "AGENTS.md",
            "PROJECT_HANDOFF.md",
            "PROJECT_PHASE_CONTEXT.md",
            "README.md",
            "docs/**",
        ]
    }
    # Paid-instance declarative state matches the adopted readiness/drain contract.
    # Sync false preserves existing mode/origin wiring; fresh setup remains explicit.
    assert service["healthCheckPath"] == "/health/ready"
    assert service["maxShutdownDelaySeconds"] == 300
    env = {item["key"]: item for item in service["envVars"]}
    for key in ("GMI_BFF_MODE", "GMI_RENDER_INGRESS"):
        assert env[key] == {"key": key, "sync": False}
    assert env["PGSSLROOTCERT"]["value"] == CA_BUNDLE
    assert set(env) == {
        "PYTHON_VERSION",
        "NODE_VERSION",
        "GMI_BFF_MODE",
        "GMI_RENDER_INGRESS",
        "PGSSLROOTCERT",
    }
    assert "VITE_GMI_APP_PROFILE=protected" in service["buildCommand"]
    assert "VITE_GMI_API_BASE=" in service["buildCommand"]
    assert "npm" not in service["startCommand"]
    assert "game_market_intel.api.render_entry" in service["startCommand"]
    assert all(
        word not in json.dumps(service).lower()
        for word in ("alembic", "terraform", "curl", "cron", "worker", "password")
    )
