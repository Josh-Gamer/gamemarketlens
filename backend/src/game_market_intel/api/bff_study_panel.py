"""BFF-owned one-shot, zero-retry HTTP for the frozen blind review protocol."""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import httpx
from openai import AsyncOpenAI

from game_market_intel.services.experiment_panel_wire import (
    BLIND_HTTP_SECONDS,
    BlindResponses,
)


@contextmanager
def open_panel(
    api_key: str,
    on_request: Callable[[httpx.Request], None] | None,
) -> Iterator[BlindResponses]:
    if not api_key or any(
        name in os.environ for name in ("OPENAI_CUSTOM_HEADERS", "OPENAI_LOG")
    ):
        raise PermissionError("Unsupported study client configuration.")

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
            yield BlindResponses(client, http, runner)
        finally:
            try:
                runner.run(http.aclose())
            except Exception:
                logging.getLogger(__name__).error("Review client cleanup failed.")
