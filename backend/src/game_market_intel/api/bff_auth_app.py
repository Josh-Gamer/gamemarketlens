"""Explicit composition: four authentication plus six session routes."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import replace

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import Response

from game_market_intel.api.bff_auth_http import (
    build_bff_authentication_router,
    safe_auth_error,
)
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationHttpConfig,
    BffAuthenticationRuntime,
)
from game_market_intel.api.bff_http_common import await_owned
from game_market_intel.api.bff_http_resources import BffHttpResources
from game_market_intel.api.bff_session_http import build_bff_session_router
from game_market_intel.api.bff_session_runtime import BffSessionRuntime

type BffAuthenticationResourceFactory = Callable[
    [], AbstractAsyncContextManager[BffAuthenticationRuntime]
]


def create_authentication_bff_app(
    config: BffAuthenticationHttpConfig | None = None,
    *,
    runtime_factory: BffAuthenticationResourceFactory | None = None,
) -> FastAPI:
    selected = BffAuthenticationHttpConfig() if config is None else config
    if type(selected) is not BffAuthenticationHttpConfig:
        raise ValueError("BFF authentication configuration is invalid.")
    selected = replace(selected)
    resources = (
        BffHttpResources[BffAuthenticationRuntime]()
        if selected.mode == "auth0"
        else None
    )

    @asynccontextmanager
    async def borrow_session() -> AsyncIterator[BffSessionRuntime]:
        if resources is None:
            raise RuntimeError("BFF authentication resources are unavailable.")
        async with resources.borrow() as runtime:
            runtime.require_available()
            yield runtime.session

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        del application
        if selected.mode == "disabled":
            yield
            return
        try:
            selected.require_enabled()
            assert resources is not None
            if not callable(runtime_factory):
                raise ValueError("Missing BFF authentication resource factory.")
            async with runtime_factory() as runtime:
                if type(runtime) is not BffAuthenticationRuntime:
                    raise RuntimeError("BFF authentication runtime is unavailable.")
                try:
                    runtime.require_available()
                    if runtime.config != selected or resources.runtime is not None:
                        raise RuntimeError("BFF authentication ownership is invalid.")
                    resources.runtime = runtime
                    yield
                finally:
                    try:
                        await resources.quiesce()
                    finally:
                        await await_owned(runtime.aclose, check_cancelled=False)
        except Exception:
            raise RuntimeError(
                "BFF authentication resource lifecycle failed."
            ) from None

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
            return safe_auth_error(404, "not_found")
        if error.status_code == 405:
            return safe_auth_error(405, "method_not_allowed")
        return safe_auth_error(400, "invalid_request")

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, error: RequestValidationError
    ) -> Response:
        del request, error
        return safe_auth_error(400, "invalid_request")

    if resources is not None and selected.expected_origin is not None:
        app.include_router(
            build_bff_authentication_router(
                expected_origin=selected.expected_origin,
                borrow_runtime=resources.borrow,
                public_sign_up_enabled=selected.public_sign_up_enabled,
                administration_enabled=selected.administration_enabled,
                device_login_enabled=selected.device_login_enabled,
                password_candidate=selected.password_candidate,
            )
        )
        app.include_router(
            build_bff_session_router(
                expected_origin=selected.expected_origin,
                borrow_runtime=borrow_session,
            )
        )
    return app
