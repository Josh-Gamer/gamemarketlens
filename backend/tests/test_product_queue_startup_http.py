"""Readiness is driven by real ASGI startup through the existing ingress."""

from fastapi import FastAPI
from starlette.testclient import TestClient

from game_market_intel.api.render_entry import RenderFreeIngress
from tools.verification.product_queue_startup import StartupReadiness


def test_ingress_readiness_changes_only_after_real_lifespan() -> None:
    observed = StartupReadiness(FastAPI())
    ingress = RenderFreeIngress(
        observed,
        host="offline.invalid",
        ready=lambda: observed.ready,
    )
    client = TestClient(ingress, base_url="http://offline.invalid")
    before = client.get("/health/ready")
    assert before.status_code == 503 and before.headers["cache-control"] == "no-store"
    with client:
        ready = client.get("/health/ready")
        assert ready.status_code == 204 and ready.content == b""
        assert ready.headers["cache-control"] == "no-store"
        assert client.get("/health/ready?pretend=ready").status_code == 404
    assert observed.ready is False
    assert client.get("/health/ready").status_code == 503
