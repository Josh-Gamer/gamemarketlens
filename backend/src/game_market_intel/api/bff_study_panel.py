"""BFF-owned one-shot, zero-retry HTTP for the frozen blind review protocol."""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import httpx
from openai import AsyncOpenAI

from game_market_intel.api.bff_research_observation import _stderr
from game_market_intel.services.experiment_panel_wire import (
    BLIND_HTTP_SECONDS,
    BlindResponses,
)


def check_panel_transport() -> None:
    from game_market_intel.research_reports import blind_wire

    # HTTPX can log peer-supplied reason phrases before our response hook.
    # The SDK and transport debug paths include request data or raw headers.
    if (
        blind_wire.SDK_VERSION != "2.54.0"
        or any(name in os.environ for name in ("OPENAI_CUSTOM_HEADERS", "OPENAI_LOG"))
        or logging.getLogger("httpx").isEnabledFor(logging.INFO)
        or any(
            logging.getLogger(name).isEnabledFor(logging.DEBUG)
            for name in (
                "openai._base_client",
                "openai._response",
                "httpcore.connection",
                "httpcore.http11",
                "httpcore.http2",
            )
        )
    ):
        raise PermissionError("Unsupported study client configuration.")


@contextmanager
def open_panel(
    api_key: str,
    on_request: Callable[[httpx.Request], None] | None,
) -> Iterator[BlindResponses]:
    if not api_key:
        raise PermissionError("Missing study client configuration.")
    check_panel_transport()

    async def observe(request: httpx.Request) -> None:
        if on_request is not None:
            try:
                on_request(request)
            except Exception:
                pass

    with asyncio.Runner() as runner:
        http = httpx.AsyncClient(
            trust_env=False,
            follow_redirects=False,
            event_hooks={"request": [observe]},
        )
        try:
            client = AsyncOpenAI(
                api_key=api_key,
                admin_api_key="",
                organization="",
                project="",
                webhook_secret="",
                base_url="https://api.openai.com/v1",
                timeout=BLIND_HTTP_SECONDS,
                max_retries=0,
                http_client=http,
            )
            # INFO may be disabled. Use the same sink as other BFF receipts.
            yield BlindResponses(client, http, runner, receipt=_stderr)
        finally:
            try:
                runner.run(http.aclose())
            except Exception:
                logging.getLogger(__name__).error("Review client cleanup failed.")
