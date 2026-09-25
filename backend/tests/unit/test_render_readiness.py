"""Readiness is a constant lifespan signal, never a recurring provider probe."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from game_market_intel.api.render_entry import prepare_render_app

if TYPE_CHECKING:
    from test_bff_application_resources import ResourceProbe
    from test_render_entry import render_inputs
    from test_web_bundle import write_bundle
else:
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_render_entry import render_inputs
    from tests.unit.test_web_bundle import write_bundle


def test_ready_only_after_admission_and_false_before_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = prepare_render_app(
        render_inputs(tmp_path, custom=True), factories=probe.factories()
    )
    assert app.state.gmi_web_ready is False
    with TestClient(app, base_url="http://gmi.example.test") as client:
        assert app.state.gmi_web_ready is True
        before = list(probe.events)
        for host in ("gmi.example.test", "www.gmi.example.test", "internal:10000"):
            for method in ("GET", "HEAD"):
                response = client.request(
                    method, "/health/ready", headers={"Host": host}
                )
                assert response.status_code == 204 and not response.content
                for header in (
                    "Cache-Control",
                    "CDN-Cache-Control",
                    "Cloudflare-CDN-Cache-Control",
                ):
                    assert response.headers[header] == "no-store"
                assert "set-cookie" not in response.headers
        assert probe.events == before
        app.state.gmi_web_ready = False
        assert client.get("/health/ready").status_code == 503
        app.state.gmi_web_ready = True
        for method, path in (
            ("POST", "/health/ready"),
            ("GET", "/health/ready?probe=1"),
            ("GET", "/health/%72eady"),
            ("GET", "/health/ready/"),
            ("GET", "/api/v1/session"),
            ("GET", "/"),
        ):
            response = client.request(method, path, headers={"Host": "internal:10000"})
            assert response.status_code == 404
    assert app.state.gmi_web_ready is False


def test_failed_startup_never_reports_ready(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = ResourceProbe(monkeypatch)
    app = prepare_render_app(render_inputs(tmp_path), factories=probe.factories())
    with pytest.raises(ValueError), TestClient(app):
        pass
    assert app.state.gmi_web_ready is False
