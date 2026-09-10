"""Opt-in session-only FastAPI composition with explicit resource ownership."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import Response

from game_market_intel.api.bff_session_http import (
    build_bff_session_router,
    safe_error_response,
)
from game_market_intel.api.bff_session_runtime import (
    BffSessionHttpConfig,
    BffSessionRuntime,
    canonical_origin,
)

type BffSessionResourceFactory = Callable[
    [], AbstractAsyncContextManager[BffSessionRuntime]
]


class _SessionResources:
    def __init__(self) -> None:
        self.runtime: BffSessionRuntime | None = None
        self.active = 0
        self.drained = asyncio.Event()
        self.drained.set()

    @asynccontextmanager
    async def borrow(self) -> AsyncIterator[BffSessionRuntime]:
        runtime = self.runtime
        if runtime is None:
            raise RuntimeError("BFF session runtime is unavailable.")
        self.active += 1
        self.drained.clear()
        try:
            yield runtime
        finally:
            self.active -= 1
            if self.active == 0:
                self.drained.set()

    async def quiesce(self) -> None:
        self.runtime = None
        task = asyncio.create_task(self.drained.wait())
        cancelled = False
        while True:
            try:
                await asyncio.shield(task)
                break
            except asyncio.CancelledError:
                if task.cancelled():
                    raise
                cancelled = True
        if cancelled:
            raise asyncio.CancelledError()


def create_session_bff_app(
    config: BffSessionHttpConfig | None = None,
    *,
    runtime_factory: BffSessionResourceFactory | None = None,
) -> FastAPI:
    selected = BffSessionHttpConfig() if config is None else config
    if type(selected) is not BffSessionHttpConfig:
        raise ValueError("BFF session configuration is invalid.")
    selected = BffSessionHttpConfig(selected.mode, selected.expected_origin)
    resources = _SessionResources()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        del application
        if selected.mode == "disabled":
            yield
            return
        if not canonical_origin(selected.expected_origin) or not callable(
            runtime_factory
        ):
            raise RuntimeError("BFF session startup configuration is incomplete.")
        try:
            async with runtime_factory() as runtime:
                if (
                    type(runtime) is not BffSessionRuntime
                    or runtime.expected_origin != selected.expected_origin
                ):
                    raise RuntimeError("BFF session runtime is unavailable.")
                if resources.runtime is not None:
                    raise RuntimeError("BFF session resources are already active.")
                resources.runtime = runtime
                try:
                    yield
                finally:
                    await resources.quiesce()
        except Exception:
            raise RuntimeError("BFF session resource lifecycle failed.") from None

    app = FastAPI(
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> Response:
        del request
        if error.status_code == 404:
            return safe_error_response(404, "not_found")
        if error.status_code == 405:
            return safe_error_response(405, "method_not_allowed")
        return safe_error_response(400, "invalid_request")

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, error: RequestValidationError
    ) -> Response:
        del request, error
        return safe_error_response(400, "invalid_request")

    if selected.mode == "auth0" and selected.expected_origin is not None:
        app.include_router(
            build_bff_session_router(
                expected_origin=selected.expected_origin,
                borrow_runtime=resources.borrow,
            )
        )
    return app
