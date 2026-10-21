"""Six explicit owner/session-bound control and execution POST operations."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from functools import partial

from fastapi import APIRouter, Request
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.api.bff_direct_research_models import (
    MAX_GENERATION_RESPONSE_BYTES,
    JointInsufficientData,
    ResearchEnvelope,
    ResearchErrorCode,
    encode_envelope,
)
from game_market_intel.api.bff_initial_report_language import (
    publish_with_initial_language,
)
from game_market_intel.api.bff_product_job_regeneration import accept_regeneration_job
from game_market_intel.api.bff_product_runtime import (
    ProductPreparation,
    product_request_context,
)
from game_market_intel.api.bff_report_continuation_models import (
    MAX_CONTROL_BYTES,
    MAX_SUBMIT_BYTES,
    BffRegenerationRunRequest,
    ContinuationRequest,
    ContinuationRoute,
    continuation_request,
    control_response,
)
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
)
from game_market_intel.api.bff_research_admission import ResearchAdmissionRejected
from game_market_intel.api.bff_research_http_common import (
    _authorization,
    _Input,
    _metadata,
    _with_disconnect,
    completion_authorization,
    read_body,
    safe_research_error,
)
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.api.igdb_steam_player_feedback_user_page import (
    player_feedback_browser_cancel_data,
    player_feedback_browser_pairing_data,
)
from game_market_intel.api.igdb_steam_store_user_page import (
    steam_browser_cancel_data,
    steam_browser_pairing_data,
)
from game_market_intel.api.report_history import is_valid_report_id
from game_market_intel.api.report_regeneration import (
    RegenerationBrowserBeginRequest,
    RegenerationIntentRunRequest,
    regeneration_browser_cancel_data,
    regeneration_browser_pairing_data,
    regeneration_intent_data,
)
from game_market_intel.authentication.business_session import bind_session
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.research_reports.joint_access import JointSteamAccessRequired
from game_market_intel.research_reports.joint_contract import JointDescriptor
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_report_continuations import (
    ContinuationUnavailable,
)
from game_market_intel.services.report_regeneration_intents import (
    RegenerationBrowserCapability,
    RegenerationIntentBinding,
)
from game_market_intel.services.report_regeneration_requests import (
    request_from_regeneration_descriptor,
)
from game_market_intel.services.selected_igdb_steam_browser_research_report import (
    SelectedIgdbSteamBrowserResearchReportError,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffBeginRequest,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserHandoffError,
    SteamBrowserHandoffSubmitRequest,
    SteamBrowserResearchComposite,
    SteamBrowserSubmission,
)
from game_market_intel.sources.steam_store_browser_capsule import SteamBrowserPageError
from game_market_intel.sources.steam_store_html import SteamStoreHtmlProjectionError

CONTINUATION_OPERATIONS = (
    ("POST", "/api/v1/research-reports/igdb-steam-store-profile/user-page"),
    ("POST", "/api/v1/research-reports/igdb-steam-store-player-feedback/user-page"),
    ("POST", "/api/v1/reports/{report_id}/regeneration-intents"),
    ("POST", "/api/v1/research-reports/regeneration-intents/run"),
    (
        "POST",
        "/api/v1/research-reports/regeneration-intents/igdb-steam-store-profile/user-page",
    ),
    (
        "POST",
        "/api/v1/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page",
    ),
)
_ROUTES: tuple[tuple[ContinuationRoute, RegenerationBrowserCapability | None], ...] = (
    ("initial", "steam_store_profile"),
    ("initial", "player_feedback"),
    ("create", None),
    ("run", None),
    ("regeneration", "steam_store_profile"),
    ("regeneration", "player_feedback"),
)
type BorrowContinuation = Callable[
    [], AbstractAsyncContextManager[BffReportContinuationRuntime]
]


async def _execute(
    runtime: BffReportContinuationRuntime,
    value: _Input,
    route: ContinuationRoute,
    capability: RegenerationBrowserCapability | None,
    selected: ContinuationRequest,
    parent_id: str | None,
) -> Response:
    # Translate original frozen service exceptions before resource context exits.
    try:
        operation = partial(
            _execute_owned, runtime, value, route, capability, selected, parent_id
        )
        products = runtime.direct.history.products
        generation = isinstance(
            selected, (RegenerationIntentRunRequest, SteamBrowserHandoffSubmitRequest)
        )
        if products is not None and products.jobs is not None and generation:
            return await products.submit_response(operation)
        return await operation()
    except common.RejectedRequest as error:
        return safe_research_error(
            error.status, "forbidden" if error.status == 403 else "invalid_request"
        )
    except ResearchAdmissionRejected as error:
        return safe_research_error(error.status, error.reason)
    except ContinuationUnavailable as error:
        code: ResearchErrorCode = (
            "continuation_unavailable"
            if error.status == 409
            else "research_rate_limited"
            if error.status == 429
            else "service_unavailable"
        )
        return safe_research_error(error.status, code)
    except (
        SteamBrowserHandoffError,
        SteamBrowserPageError,
        SteamStoreHtmlProjectionError,
        SelectedIgdbSteamBrowserResearchReportError,
    ):
        return safe_research_error(409, "continuation_unavailable")
    except Exception as error:
        return _service_failure(error)


async def _execute_owned(
    runtime: BffReportContinuationRuntime,
    value: _Input,
    route: ContinuationRoute,
    capability: RegenerationBrowserCapability | None,
    selected: ContinuationRequest,
    parent_id: str | None,
) -> Response:
    direct = runtime.direct
    context = await common.await_worker(
        partial(_authorization, direct, value.metadata, business_activity=True)
    )
    if isinstance(context, Response):
        return context
    bind_session(context)
    products = direct.history.products
    generation = isinstance(
        selected, (RegenerationIntentRunRequest, SteamBrowserHandoffSubmitRequest)
    )
    if products is None or not generation:
        return await _execute_authorized(
            runtime, value, route, capability, selected, parent_id, context
        )
    if value.product_request_id is None:
        raise common.RejectedRequest()
    product_context = product_request_context(
        context.user_id,
        value.product_request_id,
        f"continuation:{route}:{capability or 'direct'}",
        selected,
    )

    if products.jobs is not None:
        if not isinstance(selected, RegenerationIntentRunRequest) or route != "run":
            # These legacy browser families are already unavailable in joint mode.
            # They must not fall through to synchronous paid execution.
            return safe_research_error(503, "service_unavailable")
        return await accept_regeneration_job(
            runtime, value, context, product_context, selected
        )

    async def prepare() -> ProductPreparation:
        binding: RegenerationIntentBinding | None
        if isinstance(selected, RegenerationIntentRunRequest):
            binding = runtime.registry.describe_direct_intent(
                context.user_id, context.session_id, selected.regeneration_intent_id
            )
        else:
            assert isinstance(selected, SteamBrowserHandoffSubmitRequest)
            assert route in ("initial", "regeneration") and capability is not None
            binding = runtime.registry.describe_browser_submission(
                context.user_id,
                context.session_id,
                route,
                capability,
                SteamBrowserSubmission.from_request(selected),
            )
        descriptor = binding.regeneration_descriptor if binding else None
        joint = isinstance(descriptor, JointDescriptor)
        language = (
            descriptor.report_language
            if isinstance(descriptor, JointDescriptor)
            else None
        )
        return ProductPreparation(
            language,
            joint and direct.history.strategy is not None,
            descriptor.scope.research_object
            if isinstance(descriptor, JointDescriptor)
            else None,
        )

    response = await products.execute(
        product_context,
        language=None,
        strategy_enabled=False,
        prepare=prepare,
        operation=partial(
            _execute_authorized,
            runtime,
            value,
            route,
            capability,
            selected,
            parent_id,
            context,
        ),
    )
    completed = await completion_authorization(direct, value.metadata, context)
    return completed if isinstance(completed, Response) else response


async def _execute_authorized(
    runtime: BffReportContinuationRuntime,
    value: _Input,
    route: ContinuationRoute,
    capability: RegenerationBrowserCapability | None,
    selected: ContinuationRequest,
    parent_id: str | None,
    context: SafeAuthenticatedSessionContext,
    product: ProductStart | None = None,
) -> Response:
    direct, registry = runtime.direct, runtime.registry
    binding: RegenerationIntentBinding | None
    gate = direct.controlled_research
    browser_family = {
        "steam_store_profile": "steam_browser",
        "player_feedback": "feedback_browser",
    }.get(capability or "")
    if gate is not None:
        browser_allowed = browser_family in gate.config.families and route in (
            "initial",
            "regeneration",
        )
        if route not in ("create", "run") and not browser_allowed:
            return safe_research_error(503, "service_unavailable")
        # Cancellation only cleans the original owner/session/purpose flow.
        if not isinstance(selected, SteamBrowserHandoffCancelRequest):
            if direct._trial is not None:
                await common.await_worker(
                    partial(direct._trial.admission.window, context.user_id)
                )
            else:
                gate.check_window(context.user_id, paid=True)
    generation = isinstance(
        selected, (RegenerationIntentRunRequest, SteamBrowserHandoffSubmitRequest)
    )
    with direct.admission.admit(
        "generation" if generation else "control", owner=context.user_id
    ):
        owner, session = context.user_id, context.session_id
        if route == "create":
            assert parent_id is not None
            created_binding, _ = await common.await_worker(
                partial(runtime.read_parent, owner, parent_id)
            )
            await common.await_worker(
                partial(runtime.check_parent_access, owner, session, created_binding)
            )
            await common.await_worker(
                partial(direct.history.reports.require_capacity, owner)
            )
            completed = await completion_authorization(direct, value.metadata, context)
            if isinstance(completed, Response):
                return completed
            # Capacity/auth reads may have crossed the controlled window boundary.
            await common.await_worker(
                partial(runtime.check_parent_access, owner, session, created_binding)
            )
            intent = registry.create_intent(owner, session, created_binding)
            return control_response(regeneration_intent_data(intent))
        if isinstance(selected, SteamBrowserHandoffBeginRequest):
            assert route == "initial" and capability is not None
            if gate is not None:
                assert browser_family is not None
                gate.select(
                    owner,
                    browser_family,
                    SteamBrowserResearchComposite.from_request(selected),
                )
            await common.await_worker(
                partial(direct.history.reports.require_capacity, owner)
            )
            issue = registry.begin_initial(
                owner,
                session,
                capability,
                SteamBrowserResearchComposite.from_request(selected),
            )
            projection = (
                steam_browser_pairing_data
                if capability == "steam_store_profile"
                else player_feedback_browser_pairing_data
            )
            return control_response(projection(issue))
        if isinstance(selected, RegenerationBrowserBeginRequest):
            assert route == "regeneration" and capability is not None
            flow = registry.claim_intent(
                owner,
                session,
                selected.regeneration_intent_id,
                "browser_assisted",
                capability,
            )
            try:
                binding = flow.binding
                if binding is None:
                    raise ContinuationUnavailable()
                await common.await_worker(partial(runtime.check_parent, owner, binding))
                composite = request_from_regeneration_descriptor(
                    binding.regeneration_descriptor
                )
                if not isinstance(composite, SteamBrowserResearchComposite):
                    raise ContinuationUnavailable()
                completed = await completion_authorization(
                    direct, value.metadata, context
                )
                if isinstance(completed, Response):
                    return completed
                await common.await_worker(
                    partial(direct.history.reports.require_capacity, owner)
                )
                issue = registry.begin_regeneration(flow, composite)
                return control_response(
                    regeneration_browser_pairing_data(issue, capability)
                )
            finally:
                registry.finish(flow)
        if isinstance(selected, SteamBrowserHandoffCancelRequest):
            assert route in ("initial", "regeneration") and capability is not None
            registry.cancel(owner, session, route, capability, selected)
            if route == "regeneration":
                return control_response(
                    regeneration_browser_cancel_data(selected, capability)
                )
            cancel_projection = (
                steam_browser_cancel_data
                if capability == "steam_store_profile"
                else player_feedback_browser_cancel_data
            )
            return control_response(cancel_projection(selected))
        if isinstance(selected, RegenerationIntentRunRequest):
            flow = registry.claim_intent(
                owner, session, selected.regeneration_intent_id, "direct"
            )
            submission = None
        elif isinstance(selected, SteamBrowserHandoffSubmitRequest):
            assert route in ("initial", "regeneration") and capability is not None
            submission = SteamBrowserSubmission.from_request(selected)
            flow = registry.claim_submission(
                owner, session, route, capability, submission
            )
        else:
            raise common.RejectedRequest()
        try:
            binding = flow.binding
            if binding is not None:
                await common.await_worker(partial(runtime.check_parent, owner, binding))
            if submission is None:
                if (
                    isinstance(selected, BffRegenerationRunRequest)
                    and selected.steam_access_decision is not None
                ):
                    prepared = await runtime.generate_direct(
                        flow, steam_access_decision=selected.steam_access_decision
                    )
                else:
                    prepared = await runtime.generate_direct(flow)
            else:
                assert isinstance(selected, SteamBrowserHandoffSubmitRequest)
                prepared = await runtime.generate_browser(
                    flow, submission, selected.page_html
                )
            completed = await completion_authorization(direct, value.metadata, context)
            if isinstance(completed, Response):
                return completed
            if isinstance(prepared, (JointInsufficientData, JointSteamAccessRequired)):
                return Response(
                    encode_envelope(
                        ResearchEnvelope(data=prepared),
                        MAX_GENERATION_RESPONSE_BYTES,
                    ),
                    media_type="application/json",
                    headers=dict(common.SECURITY_HEADERS),
                )
            parent = (
                None
                if binding is None
                else await common.await_worker(
                    partial(runtime.check_parent, owner, binding)
                )
            )
            return await publish_with_initial_language(
                direct, value.metadata, context, prepared, parent, product=product
            )
        finally:
            # A consumed/claimed flow never becomes available after any failure,
            # cancellation, commit ambiguity or response failure.
            registry.finish(flow)


def build_report_continuation_router(
    *,
    expected_origin: str,
    borrow_runtime: BorrowContinuation,
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("Invalid continuation router configuration.")
    router = APIRouter(redirect_slashes=False)

    def endpoint(
        route: ContinuationRoute,
        capability: RegenerationBrowserCapability | None,
        template: str,
    ) -> Callable[[Request], Awaitable[Response]]:
        async def handle(request: Request) -> Response:
            try:
                async with borrow_runtime() as runtime:
                    if (
                        type(runtime) is not BffReportContinuationRuntime
                        or runtime.direct.history.config.expected_origin
                        != expected_origin
                    ):
                        raise ContinuationUnavailable(503)
                    runtime.require_available()
                    parent_id = (
                        request.path_params.get("report_id")
                        if route == "create"
                        else None
                    )
                    if route == "create" and (
                        not isinstance(parent_id, str)
                        or not is_valid_report_id(parent_id)
                    ):
                        raise common.RejectedRequest()
                    path = (
                        template.replace("{report_id}", parent_id)
                        if parent_id is not None
                        else template
                    )
                    limit = (
                        MAX_SUBMIT_BYTES
                        if route in ("initial", "regeneration")
                        else MAX_CONTROL_BYTES
                    )
                    metadata = _metadata(request, runtime.direct, path, limit)
                    body = await read_body(request, metadata.content_length, limit)
                    selected = continuation_request(body, route)
                    del body
                    return await _with_disconnect(
                        request,
                        partial(
                            _execute,
                            runtime,
                            metadata,
                            route,
                            capability,
                            selected,
                            parent_id,
                        ),
                    )
            except common.RejectedRequest as error:
                return safe_research_error(
                    error.status,
                    "forbidden" if error.status == 403 else "invalid_request",
                )
            except ClientDisconnect:
                return safe_research_error(400, "invalid_request")
            except ResearchAdmissionRejected as error:
                return safe_research_error(error.status, error.reason)
            except ContinuationUnavailable as error:
                code: ResearchErrorCode = (
                    "continuation_unavailable"
                    if error.status == 409
                    else "research_rate_limited"
                    if error.status == 429
                    else "service_unavailable"
                )
                return safe_research_error(error.status, code)
            except (
                SteamBrowserHandoffError,
                SteamBrowserPageError,
                SteamStoreHtmlProjectionError,
                SelectedIgdbSteamBrowserResearchReportError,
            ):
                return safe_research_error(409, "continuation_unavailable")
            except Exception as error:
                return _service_failure(error)

        return handle

    for (method, path), (route, capability) in zip(
        CONTINUATION_OPERATIONS, _ROUTES, strict=True
    ):
        router.add_api_route(
            path,
            endpoint(route, capability, path),
            methods=[method],
            response_model=None,
        )
    return router
