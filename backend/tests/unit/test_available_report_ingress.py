"""The unified report route must pass the actual hosted ingress, not bypass it."""

from __future__ import annotations

import asyncio

import pytest
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api.render_entry import RenderFreeIngress

_PATH = "/api/v1/research-reports/available-sources"


@pytest.mark.parametrize(
    ("mode", "families", "allowed"),
    [
        ("closed", (), False),
        ("joint_selected", ("joint_game_evidence",), True),
        ("joint_trial", ("joint_game_evidence",), True),
    ],
)
def test_available_report_hosted_ingress_keeps_exact_scope_and_body_boundary(
    mode: str, families: tuple[str, ...], allowed: bool
) -> None:
    async def run() -> None:
        base: Scope = {
            "type": "http",
            "scheme": "http",
            "method": "POST",
            "path": _PATH,
            "raw_path": _PATH.encode(),
            "headers": [(b"host", b"synthetic.onrender.com")],
        }
        variants: tuple[dict[str, object], ...] = (
            {},
            {"method": "GET"},
            {"method": "PUT"},
            {"query_string": b"x=1"},
            {"root_path": "/other"},
            {"raw_path": _PATH.replace("api", "%61pi").encode()},
            {"path": _PATH + "/", "raw_path": (_PATH + "/").encode()},
            {"path": _PATH + "/extra", "raw_path": (_PATH + "/extra").encode()},
        )
        for changes in variants:
            scope: Scope = {**base, **changes}
            entered: list[Scope] = []
            sent: list[Message] = []

            async def child(value: Scope, receive: Receive, send: Send) -> None:
                entered.append(value)

            async def receive() -> Message:
                raise AssertionError("Ingress must never consume the report body.")

            async def send(message: Message) -> None:
                sent.append(message)

            ingress = RenderFreeIngress(
                child,
                host="synthetic.onrender.com",
                research_mode=mode,
                research_families=families,
            )
            await ingress(scope, receive, send)
            expected = allowed and not changes
            assert bool(entered) is expected
            if expected:
                assert entered == [{**scope, "scheme": "https"}]
                assert sent == []
            else:
                assert sent[0]["status"] == 503
                assert (b"cache-control", b"no-store") in sent[0]["headers"]

    asyncio.run(run())
