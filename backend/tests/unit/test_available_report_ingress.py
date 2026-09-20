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
        ("search_only", (), False),
        ("metadata_search", (), False),
        ("igdb_only", (), True),
        ("metadata_selected", ("igdb",), True),
        ("metadata_selected", ("wikidata",), True),
        ("metadata_selected", ("combined",), True),
        ("itad_price_selected", ("igdb_itad_price_snapshot",), True),
        ("steam_store_selected", ("steam",), False),
        ("steam_store_selected", ("steam", "steam_browser"), False),
        ("steam_feedback_selected", ("feedback",), False),
        ("steam_feedback_selected", ("feedback", "feedback_browser"), False),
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
