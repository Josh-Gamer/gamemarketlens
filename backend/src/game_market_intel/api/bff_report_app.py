"""Opt-in report BFF: ten authentication/session plus four report operations."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import (
    AbstractAsyncContextManager,
    AsyncExitStack,
    asynccontextmanager,
    contextmanager,
)
from dataclasses import replace

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import Response

from game_market_intel.api.bff_auth_http import build_bff_authentication_router
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationHttpConfig,
    BffAuthenticationRuntime,
)
from game_market_intel.api.bff_business_authorization import BusinessAuthorizationScope
from game_market_intel.api.bff_direct_research_http import build_direct_research_router
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
)
from game_market_intel.api.bff_http_common import await_owned
from game_market_intel.api.bff_http_resources import BffHttpResources
from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.api.bff_report_continuation_http import (
    build_report_continuation_router,
)
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
)
from game_market_intel.api.bff_report_history_http import (
    build_report_history_router,
    safe_report_error,
)
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_session_http import build_bff_session_router
from game_market_intel.api.bff_session_runtime import BffSessionRuntime

type BffReportResourceFactory = Callable[
    [], AbstractAsyncContextManager[BffReportHistoryRuntime]
]
type BffResearchResourceFactory = Callable[
    [BffReportHistoryRuntime], AbstractAsyncContextManager[BffDirectResearchRuntime]
]
type BffContinuationResourceFactory = Callable[
    [BffDirectResearchRuntime],
    AbstractAsyncContextManager[BffReportContinuationRuntime],
]


type BffProductWorkerFactory = Callable[
    [BffDirectResearchRuntime], AbstractAsyncContextManager[BffProductJobWorker]
]


class _ReportLifetime:
    """One lifespan. Only finite labels reach the server's failure traceback."""

    def __init__(self) -> None:
        self.fault = RuntimeError("BFF report resource lifecycle failed.")
        self.first: BaseException | None = None
        self.interrupted: BaseException | None = None

    def record(self, stage: str, error: BaseException) -> None:
        order = "secondary" if self.first is not None else "primary"
        if self.first is None:
            self.first = error
        if not issubclass(type(error), Exception) and self.interrupted is None:
            # A task cancellation can carry an arbitrary caller-supplied message.
            self.interrupted = (
                asyncio.CancelledError()
                if issubclass(type(error), asyncio.CancelledError)
                else error
            )
        reason = "unknown"
        for kind, label in (
            (asyncio.CancelledError, "cancelled"),
            (AssertionError, "assertion"),
            (TimeoutError, "timeout"),
            (PermissionError, "permission"),
            (ValueError, "validation"),
            (RuntimeError, "runtime"),
        ):
            if issubclass(type(error), kind):
                reason = label
                break
        self.fault.add_note(f"{order} stage={stage} reason={reason}")

    @contextmanager
    def release(self, stage: str) -> Iterator[None]:
        try:
            yield
        except BaseException as error:
            self.record(stage, error)

    @asynccontextmanager
    async def child[T](
        self, manager: AbstractAsyncContextManager[T], stage: str
    ) -> AsyncIterator[T]:
        # The stack is closed with aclose(). Capture each exit separately so
        # a later factory failure cannot replace an earlier one.
        entered = False
        try:
            async with manager as value:
                entered = True
                yield value
        except BaseException as error:
            if not entered:
                raise
            self.record(stage, error)

    def finish(self) -> None:
        if self.first is None:
            return
        self.first = None
        if self.interrupted is not None:
            try:
                for note in self.fault.__notes__:
                    BaseException.add_note(self.interrupted, note)
            except Exception:
                pass
            raise self.interrupted from None
        raise self.fault from None


def create_report_bff_app(
    config: BffAuthenticationHttpConfig | None = None,
    *,
    runtime_factory: BffReportResourceFactory | None = None,
    research_runtime_factory: BffResearchResourceFactory | None = None,
    continuation_runtime_factory: BffContinuationResourceFactory | None = None,
    product_worker_factory: BffProductWorkerFactory | None = None,
    password_policy_from_database: bool = False,
) -> FastAPI:
    selected = BffAuthenticationHttpConfig() if config is None else config
    if (
        type(selected) is not BffAuthenticationHttpConfig
        or type(password_policy_from_database) is not bool
        or (password_policy_from_database and not selected.password_candidate)
    ):
        raise ValueError("BFF report configuration is invalid.")
    selected = replace(selected)
    if (
        selected.mode != "disabled"
        and (
            continuation_runtime_factory is not None
            or product_worker_factory is not None
        )
        and research_runtime_factory is None
    ):
        raise ValueError("Research dependents require the direct research factory.")
    resources = (
        BffHttpResources[BffReportHistoryRuntime]()
        if selected.mode == "auth0"
        else None
    )
    direct_runtime: BffDirectResearchRuntime | None = None
    continuation_runtime: BffReportContinuationRuntime | None = None
    product_worker: BffProductJobWorker | None = None

    @asynccontextmanager
    async def borrow_continuation() -> AsyncIterator[BffReportContinuationRuntime]:
        async with borrow_research() as direct:
            continuation = continuation_runtime
            if (
                type(continuation) is not BffReportContinuationRuntime
                or continuation.direct is not direct
            ):
                raise RuntimeError("Continuation resource ownership is invalid.")
            continuation.require_available()
            yield continuation

    @asynccontextmanager
    async def borrow_research() -> AsyncIterator[BffDirectResearchRuntime]:
        if resources is None:
            raise RuntimeError("BFF research resources are unavailable.")
        async with resources.borrow() as history:
            direct = direct_runtime
            if (
                type(direct) is not BffDirectResearchRuntime
                or direct.history is not history
            ):
                raise RuntimeError("BFF research ownership is invalid.")
            direct.require_available()
            yield direct

    @asynccontextmanager
    async def borrow_authentication() -> AsyncIterator[BffAuthenticationRuntime]:
        if resources is None:
            raise RuntimeError("BFF report resources are unavailable.")
        async with resources.borrow() as runtime:
            runtime.require_available()
            yield runtime.authentication

    @asynccontextmanager
    async def borrow_session() -> AsyncIterator[BffSessionRuntime]:
        async with borrow_authentication() as authentication:
            yield authentication.session

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        nonlocal direct_runtime, continuation_runtime, product_worker
        del application
        if selected.mode == "disabled":
            yield
            return
        lifetime = _ReportLifetime()
        stage = "startup"
        try:
            selected.require_enabled()
            assert resources is not None
            if not callable(runtime_factory):
                raise ValueError("Missing BFF report resource factory.")
            async with runtime_factory() as runtime:
                if type(runtime) is not BffReportHistoryRuntime:
                    invalid = RuntimeError("BFF report runtime is unavailable.")
                    lifetime.record(stage, invalid)
                    stage = "cleanup.history_factory"
                    raise invalid
                research_resources = AsyncExitStack()
                try:
                    runtime.require_available()
                    # Only configured composition may derive this one flag from
                    # admitted database state; every static binding stays exact.
                    expected = (
                        replace(
                            selected,
                            password_candidate=runtime.config.password_candidate,
                        )
                        if password_policy_from_database
                        else selected
                    )
                    if runtime.config != expected or resources.runtime is not None:
                        raise RuntimeError("BFF report ownership is invalid.")
                    if research_runtime_factory is not None:
                        if not callable(research_runtime_factory):
                            raise ValueError("Missing BFF research resource factory.")
                        direct = await research_resources.enter_async_context(
                            lifetime.child(
                                research_runtime_factory(runtime), "cleanup.research"
                            )
                        )
                        if (
                            type(direct) is not BffDirectResearchRuntime
                            or direct.history is not runtime
                        ):
                            raise RuntimeError("BFF research ownership is invalid.")
                        direct.require_available()
                        direct_runtime = direct
                        if continuation_runtime_factory is not None:
                            if not callable(continuation_runtime_factory):
                                raise ValueError(
                                    "Missing continuation resource factory."
                                )
                            continuation = await research_resources.enter_async_context(
                                lifetime.child(
                                    continuation_runtime_factory(direct),
                                    "cleanup.continuation_factory",
                                )
                            )
                            if (
                                type(continuation) is not BffReportContinuationRuntime
                                or continuation.direct is not direct
                            ):
                                raise RuntimeError(
                                    "Continuation resource ownership is invalid."
                                )
                            continuation.require_available()
                            continuation_runtime = continuation
                        if product_worker_factory is not None:
                            worker = await research_resources.enter_async_context(
                                lifetime.child(
                                    product_worker_factory(direct),
                                    "cleanup.worker_factory",
                                )
                            )
                            if type(worker) is not BffProductJobWorker:
                                raise RuntimeError("Product worker is unavailable.")
                            product_worker = worker
                    resources.runtime = runtime
                    stage = "running"
                    yield
                except BaseException as error:
                    lifetime.record(stage, error)
                    raise
                finally:
                    # Refuse new HTTP borrows immediately, before waiting on SQL.
                    resources.runtime = None
                    stage = "cleanup.history_factory"
                    if product_worker is not None:
                        with lifetime.release("shutdown.worker"):
                            await await_owned(
                                product_worker.quiesce, check_cancelled=False
                            )
                    with lifetime.release("shutdown.http"):
                        await resources.quiesce()
                    if product_worker is not None:
                        with lifetime.release("cleanup.worker"):
                            await await_owned(
                                product_worker.aclose, check_cancelled=False
                            )
                    if continuation_runtime is not None:
                        with lifetime.release("cleanup.continuation"):
                            await await_owned(
                                continuation_runtime.aclose, check_cancelled=False
                            )
                    product_worker = None
                    continuation_runtime = None
                    direct_runtime = None
                    with lifetime.release("cleanup.research_stack"):
                        await await_owned(
                            research_resources.aclose, check_cancelled=False
                        )
                    with lifetime.release("cleanup.history"):
                        await await_owned(runtime.aclose, check_cancelled=False)
        except BaseException as error:
            # An unchanged exception from the history factory is not a new fault.
            if error is not lifetime.first:
                lifetime.record(stage, error)
        lifetime.finish()

    app = FastAPI(
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )

    def product_worker_running() -> bool:
        return product_worker is not None and product_worker.running()

    app.state.gmi_product_worker_running = product_worker_running
    if selected.mode != "disabled":
        app.add_middleware(BusinessAuthorizationScope)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> Response:
        unavailable_research_path = (
            research_runtime_factory is not None
            and request.url.path
            in {
                "/api/v1/reports/publish",
                "/api/v1/reports/import",
                "/api/v1/reports/upload",
                "/api/v1/reports/seed",
            }
        )
        if error.status_code == 404 or unavailable_research_path:
            return safe_report_error(404, "not_found")
        if error.status_code == 405:
            return safe_report_error(405, "method_not_allowed")
        return safe_report_error(400, "invalid_request")

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, error: RequestValidationError
    ) -> Response:
        del request, error
        return safe_report_error(400, "invalid_request")

    if resources is not None and selected.expected_origin is not None:
        app.include_router(
            build_bff_authentication_router(
                expected_origin=selected.expected_origin,
                borrow_runtime=borrow_authentication,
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
        app.include_router(
            build_report_history_router(
                expected_origin=selected.expected_origin,
                borrow_runtime=resources.borrow,
            )
        )
        if research_runtime_factory is not None:
            app.include_router(
                build_direct_research_router(
                    expected_origin=selected.expected_origin,
                    borrow_runtime=borrow_research,
                )
            )
            if continuation_runtime_factory is not None:
                app.include_router(
                    build_report_continuation_router(
                        expected_origin=selected.expected_origin,
                        borrow_runtime=borrow_continuation,
                    )
                )
    return app
