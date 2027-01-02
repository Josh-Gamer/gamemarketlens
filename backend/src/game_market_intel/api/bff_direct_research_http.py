"""Six bounded authenticated POSTs with completion checks and owned capture."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from functools import partial
from typing import Literal, TypedDict, cast, overload

from fastapi import APIRouter, Request
from pydantic import ValidationError
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_available_report import (
    AvailableReportRequest,
    available_report_target,
)
from game_market_intel.api.bff_delivery_models import ConfirmDelivery
from game_market_intel.api.bff_direct_research_models import (
    MAX_GENERATION_RESPONSE_BYTES,
    DirectFamily,
    JointInsufficientData,
    ResearchEnvelope,
    ResearchWarning,
    encode_envelope,
)
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    DirectRequest,
)
from game_market_intel.api.bff_initial_report_language import (
    publish_with_initial_language,
)
from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.api.bff_joint_supplement import prepare_supplement
from game_market_intel.api.bff_native_binding_models import NativeBindingRequest
from game_market_intel.api.bff_product_job_report import accept_report_job
from game_market_intel.api.bff_product_runtime import (
    ProductPreparation,
    product_request_context,
)
from game_market_intel.api.bff_profile_models import ProfileRequest
from game_market_intel.api.bff_purchase_models import PurchaseReviewRequest
from game_market_intel.api.bff_research_admission import ResearchAdmissionRejected
from game_market_intel.api.bff_research_http_common import (
    MAX_RESEARCH_BODY_BYTES as MAX_RESEARCH_BODY_BYTES,
)
from game_market_intel.api.bff_research_http_common import (
    _authorization,
    _Input,
    _metadata,
    completion_authorization,
    read_body,
    validate_json_object,
)
from game_market_intel.api.bff_research_http_common import (
    _with_disconnect as _with_disconnect,
)
from game_market_intel.api.bff_research_http_common import (
    safe_research_error as safe_research_error,
)
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.api.bff_standing_requests import Request as StandingRequest
from game_market_intel.api.bff_standing_requests import Requests as StandingRequests
from game_market_intel.api.bff_trial_models import TrialSearchData
from game_market_intel.api.request_diagnostics import (
    diagnostic_research_failure,
    diagnostic_result_failure,
    refusal,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    bind_session,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.identity.discovery_observation import emit_discovery
from game_market_intel.identity.game_match_models import (
    MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES,
    GameIdentityMatchResolveData,
    GameIdentityMatchResolveRequest,
)
from game_market_intel.identity.game_matches import (
    GameIdentityMatchServiceError,
    GameIdentityMatchServiceResult,
)
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.identity.wikidata import WikidataIdentityServiceError
from game_market_intel.research_reports.joint_access import (
    JointSteamAccessRequired,
    SteamAccessDecision,
)
from game_market_intel.research_reports.joint_contract import (
    JointResultInvalid,
    JointStop,
)
from game_market_intel.research_reports.joint_selection import (
    NeutralTrialSelection,
    SelectedNeutralResearchRequest,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.trial_policy import (
    TrialSelection,
    TrialSelectionUnsupported,
)
from game_market_intel.services.joint_steam_supplement import PreparedSteamSupplement
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_report_continuations import (
    ContinuationUnavailable,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportError,
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportError,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportError,
    SelectedIgdbSteamResearchReportRequest,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportError,
    SelectedIgdbWikidataResearchReportRequest,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportError,
    SelectedWikidataResearchReportRequest,
)
from game_market_intel.services.source_scheduler import SourceWaitRejected
from game_market_intel.services.steam_browser_handoff import SteamBrowserHandoffError
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.sources.steam_store_browser_capsule import SteamBrowserPageError
from game_market_intel.sources.steam_store_html import SteamStoreHtmlProjectionError
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
)
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileSourceError,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
)

type ResearchOperation = Literal[
    "prepare_trial",
    "search",
    "igdb",
    "wikidata",
    "combined",
    "steam",
    "feedback",
    "igdb_itad_price_snapshot",
    "igdb_opencritic_critic_evidence",
    "joint_game_evidence",
    "available",
]
type ResearchRequest = (
    GameIdentityMatchResolveRequest
    | TrialSelection
    | NeutralTrialSelection
    | NativeBindingRequest
    | ProfileRequest
    | ConfirmDelivery
    | PurchaseReviewRequest
    | DirectRequest
    | AvailableReportRequest
)
type BorrowRuntime = Callable[[], AbstractAsyncContextManager[BffDirectResearchRuntime]]


class _SupplementOptions(TypedDict, total=False):
    steam_access_decision: SteamAccessDecision
    steam_supplement: PreparedSteamSupplement
    report_language: ReportLanguage


DIRECT_RESEARCH_OPERATIONS = (
    ("POST", "/api/v1/game-identities/matches/resolve"),
    ("POST", "/api/v1/research-reports/igdb-game-profile"),
    ("POST", "/api/v1/research-reports/wikidata-game-profile"),
    ("POST", "/api/v1/research-reports/igdb-wikidata-game-profile"),
    ("POST", "/api/v1/research-reports/igdb-steam-store-profile"),
    ("POST", "/api/v1/research-reports/igdb-steam-store-player-feedback"),
    ("POST", "/api/v1/research-reports/igdb-itad-price-snapshot"),
    ("POST", "/api/v1/research-reports/available-sources"),
    ("POST", "/api/v1/game-identities/trial/prepare"),
)
_OPERATIONS: tuple[ResearchOperation, ...] = (
    "search",
    "igdb",
    "wikidata",
    "combined",
    "steam",
    "feedback",
    "igdb_itad_price_snapshot",
    "available",
    "prepare_trial",
)
_REQUEST_TYPES: dict[ResearchOperation, type[ResearchRequest]] = {
    "search": GameIdentityMatchResolveRequest,
    "prepare_trial": TrialSelection,
    "igdb": SelectedIgdbResearchReportRequest,
    "wikidata": SelectedWikidataResearchReportRequest,
    "combined": SelectedIgdbWikidataResearchReportRequest,
    "steam": SelectedIgdbSteamResearchReportRequest,
    "feedback": SelectedIgdbSteamResearchReportRequest,
    "igdb_itad_price_snapshot": SelectedIgdbResearchReportRequest,
    "igdb_opencritic_critic_evidence": SelectedIgdbResearchReportRequest,
    "joint_game_evidence": SelectedIgdbResearchReportRequest,
    "available": AvailableReportRequest,
}


@overload
def validate_json_body(
    body: bytes, operation: Literal["available"]
) -> AvailableReportRequest: ...


@overload
def validate_json_body(
    body: bytes, operation: Literal["search"] | DirectFamily
) -> GameIdentityMatchResolveRequest | DirectRequest: ...


@overload
def validate_json_body(
    body: bytes, operation: ResearchOperation
) -> ResearchRequest: ...


def validate_json_body(body: bytes, operation: ResearchOperation) -> ResearchRequest:
    document = validate_json_object(
        body, 262_144 if operation == "available" else 65_536
    )
    try:
        model = _REQUEST_TYPES[operation]
        if operation == "prepare_trial" and document.get("action") == "review_source":
            model = NativeBindingRequest
        elif (
            operation == "prepare_trial" and document.get("action") == "review_profile"
        ):
            model = ProfileRequest
        elif (
            operation == "prepare_trial"
            and document.get("action") == "confirm_delivery"
        ):
            model = ConfirmDelivery
        elif (
            operation == "prepare_trial" and document.get("action") == "review_purchase"
        ):
            model = PurchaseReviewRequest
        elif "canonical_source" in document:
            if operation == "prepare_trial":
                model = NeutralTrialSelection
            elif operation == "joint_game_evidence":
                model = SelectedNeutralResearchRequest
        selected = model.model_validate_json(body, strict=True)
        if len(body) > 65_536 and (
            not isinstance(selected, AvailableReportRequest)
            or selected.steam_supplement is None
            or selected.steam_supplement.handoff.handoff_stage != "submit"
        ):
            raise common.RejectedRequest(413)
        return selected
    except (ValueError, TypeError, KeyError):
        raise common.RejectedRequest() from None


async def read_research_body(
    request: Request, length: int | None, operation: ResearchOperation
) -> ResearchRequest:
    return validate_json_body(
        await read_body(
            request, length, 262_144 if operation == "available" else 65_536
        ),
        operation,
    )


async def _operation(
    runtime: BffDirectResearchRuntime,
    value: _Input,
    operation: ResearchOperation,
    request: ResearchRequest,
) -> Response:
    products = runtime.history.products
    control = operation in {"search", "prepare_trial"} or (
        isinstance(request, AvailableReportRequest)
        and request.steam_supplement is not None
        and request.steam_supplement.handoff.handoff_stage != "submit"
    )
    operation_call = partial(
        _submission_operation, runtime, value, operation, request, control=control
    )
    if products is not None and products.jobs is not None and not control:
        return await products.submit_response(operation_call)
    return await operation_call()


async def _receiving(
    runtime: BffDirectResearchRuntime,
    value: _Input,
    operation: ResearchOperation,
    request: ResearchRequest,
    context: SafeAuthenticatedSessionContext,
    original: StandingRequest | None = None,
) -> Response:
    from . import bff_standing_delivery as delivery

    with delivery.receiving(http=True) as reply:
        response = await _authorized_operation(
            runtime, value, operation, request, context
        )
        if reply.challenge is not None and response.status_code == 200:
            try:
                challenge = await common.await_worker(reply.header)
                if not reply.in_time():
                    return safe_research_error(503, "source_unavailable")
                response.headers[delivery.HEADER] = challenge
                # An empty scoped list still has a confirmed unknown state.
                if operation == "search" and (
                    reply.ordered_profile_selection
                    or reply.qualified_selection is False
                ):
                    response.headers["X-GML-Profile-Selection"] = (
                        "ordered-v1"
                        if reply.qualified_selection is None
                        else "ordered-z1"
                        if reply.qualified_selection
                        else "ordered-z1-blocked"
                    )
                    native = reply.native
                    if reply.qualified_selection is not None and native is not None:
                        response.headers["X-GML-Relation-States"] = (
                            native.relation_header(challenge)
                        )
                        response.headers["Cache-Control"] = "no-store"
                if original is not None:
                    try:
                        await original.present(response, reply)
                    finally:
                        progress = original.progress
                        progress.relay.discard_pending(progress.ordinal)
                        reply.finish(returned=True)
                else:
                    reply.finish(returned=True)
            except Exception as error:
                diagnostic_research_failure(error)
                return safe_research_error(503, "source_unavailable")
        elif original is not None and response.status_code == 200:
            await original.present(response, None)
        return response


async def _standing(
    requests: StandingRequests,
    borrow: BorrowRuntime,
    runtime: BffDirectResearchRuntime,
    value: _Input,
    operation: ResearchOperation,
    action: str,
    body: bytes,
) -> Response:
    """Only the bound boot, login and two ordered pairs may use this protocol."""
    from .bff_choice_qualification import title_pin
    from .bff_standing_connection import StandingConnection
    from .bff_standing_handoff import ChoiceRelay

    key = value.product_request_id
    trial = runtime._trial
    serial = None if trial is None else trial.serial_search
    if (
        operation not in ("search", "prepare_trial")
        or action not in ("ready-v1", "submit-v1", "read-v1", "recover-v1")
        or key is None
        or key.version != 4
        or type(serial) is not StandingConnection
        or not serial.intake
        or serial.pending is not None
        or trial is None
        or not trial.source_gate.scheduled
    ):
        raise common.RejectedRequest()
    relay = serial.controller.choice_relay
    if type(relay) is not ChoiceRelay:
        raise common.RejectedRequest()
    reading = action != "submit-v1"
    selected = None
    if action in ("read-v1", "recover-v1"):
        if validate_json_object(body, 65_536) != {"action": "standing_status"}:
            raise common.RejectedRequest()
    elif not reading:
        selected = validate_json_body(body, operation)
        if type(selected) not in (GameIdentityMatchResolveRequest, ProfileRequest):
            raise common.RejectedRequest()
    context = await common.await_worker(
        partial(_authorization, runtime, value.metadata, business_activity=not reading)
    )
    if isinstance(context, Response):
        return context
    owner, session = context.user_id, context.session_id
    if (
        context.user_role != "user"
        or not serial.covers(owner)
        or not relay.supports_readback(owner, session)
    ):
        raise common.RejectedRequest(403)
    if action == "ready-v1":
        from .bff_standing_ready import wait_for_receiver

        async def verify() -> SafeAuthenticatedSessionContext | Response:
            async with borrow() as current:
                current.require_available()
                if (
                    current is not runtime
                    or current._trial is not trial
                    or trial.serial_search is not serial
                    or serial.controller.choice_relay is not relay
                    or not serial.intake
                    or serial.pending is not None
                    or not trial.source_gate.scheduled
                    or not relay.requires_ready(owner, session)
                ):
                    raise common.RejectedRequest(403)
                return await completion_authorization(current, value.metadata, context)

        step = 1 if operation == "search" else 4
        return wait_for_receiver(relay, step, key, context, body, verify)
    bind_session(context)
    if action in ("read-v1", "recover-v1"):
        original = requests.lookup(relay, context, key, name=operation == "search")
        return await original.read(
            partial(completion_authorization, runtime, value.metadata, context),
            recover=action == "recover-v1",
        )

    choice = None
    if type(selected) is GameIdentityMatchResolveRequest and operation == "search":
        if serial.tenth_wait(owner, selected) is not True:
            raise common.RejectedRequest(403)
    elif type(selected) is ProfileRequest and operation == "prepare_trial":
        selection = selected.selection
        if selection is None or selection.qualification is None:
            raise common.RejectedRequest(403)
        choice = (
            selection.challenge,
            selected.igdb_id,
            selection.candidate,
            selection.qualification,
            title_pin(selected.igdb_id, selected.selected_title),
        )
    else:
        raise common.RejectedRequest()
    ordinal = relay.request_slot(owner, session, choice)
    if ordinal in (1, 4) and relay.requires_ready(owner, session):
        await common.await_worker(partial(relay.ready_until, ordinal))
        relay.notices.consume(ordinal, key, context, body)

    async def execute(item: StandingRequest) -> None:
        # Own a separate resource borrow through completion. Disconnect only
        # ends the HTTP wait. All original service and DB checks still run.
        async with borrow() as worker:
            if worker is not runtime or not item.live():
                return
            worker.require_available()
            response = await _receiving(
                worker, value, operation, selected, context, item
            )
            if response.status_code >= 400:
                item.failure = response

    return await requests.start(relay, context, ordinal, key, execute).acknowledge()


async def _submission_operation(
    runtime: BffDirectResearchRuntime,
    value: _Input,
    operation: ResearchOperation,
    request: ResearchRequest,
    *,
    control: bool,
) -> Response:
    products = runtime.history.products
    authorize = partial(_authorization, runtime, value.metadata, business_activity=True)
    # Submission authentication shares the short DB gate. Waiting requests do
    # not occupy worker threads/connections needed by reads and cancellation.
    context = (
        await products.admit(authorize)
        if products is not None and products.jobs is not None and not control
        else await common.await_worker(authorize)
    )
    if isinstance(context, Response):
        return context
    bind_session(context)
    if operation == "search" or type(request) is ProfileRequest:
        from .bff_standing_connection import StandingConnection

        # This route has no standing action. A stale page or a stripped header
        # must not bind the installed pair to a cancellable HTTP request.
        trial = runtime._trial
        serial = None if trial is None else trial.serial_search
        if isinstance(serial, StandingConnection) and serial.intake:
            relay = serial.controller.choice_relay
            if relay is not None and relay.supports_readback(
                context.user_id, context.session_id
            ):
                emit_discovery({"standing_http": "action_required"})
                return safe_research_error(400, "invalid_request")
    if operation == "search" or type(request) in (ProfileRequest, TrialSelection):
        return await _receiving(runtime, value, operation, request, context)
    if products is None or control:
        return await _authorized_operation(runtime, value, operation, request, context)
    if value.product_request_id is None:
        raise common.RejectedRequest()
    family = operation
    selection = request
    language = None
    if isinstance(request, AvailableReportRequest):
        family, selection = available_report_target(
            request,
            runtime.controlled_research.config if runtime.controlled_research else None,
        )
        language = request.report_language
    strategy_enabled = (
        family == "joint_game_evidence" and runtime.history.strategy is not None
    )

    async def prepare_joint() -> ProductPreparation:
        # Replay is resolved before this lookup. A new plan uses the existing
        # owner-bound manifest, never a ResearchObject assembled from client hints.
        trial = runtime._trial
        if trial is None or not isinstance(
            selection,
            (SelectedIgdbResearchReportRequest, SelectedNeutralResearchRequest),
        ):
            raise JointStop("identity_admission")
        controlled = await common.await_worker(
            partial(trial.controlled_for_selection, context.user_id, selection)
        )
        controlled.select(context.user_id, "joint_game_evidence", selection)
        joint = controlled.config.joint
        if joint is None:
            raise JointStop("identity_admission")
        return ProductPreparation(
            language, strategy_enabled, joint.scope.research_object
        )

    product_context = product_request_context(
        context.user_id, value.product_request_id, operation, request
    )
    if products.jobs is not None:
        if family != "joint_game_evidence" or not isinstance(
            selection,
            (SelectedIgdbResearchReportRequest, SelectedNeutralResearchRequest),
        ):
            return safe_research_error(503, "service_unavailable")
        return await accept_report_job(
            runtime,
            value,
            context,
            product_context,
            selection,
            request if isinstance(request, AvailableReportRequest) else None,
        )
    response = await products.execute(
        product_context,
        language=language,
        strategy_enabled=strategy_enabled,
        prepare=(
            prepare_joint
            if family == "joint_game_evidence" and runtime._trial is not None
            else None
        ),
        operation=partial(
            _authorized_operation, runtime, value, operation, request, context
        ),
    )
    current = await completion_authorization(runtime, value.metadata, context)
    return current if isinstance(current, Response) else response


async def _authorized_operation(
    runtime: BffDirectResearchRuntime,
    value: _Input,
    operation: ResearchOperation,
    request: ResearchRequest,
    context: SafeAuthenticatedSessionContext,
    product: ProductStart | None = None,
) -> Response:
    using_available = operation == "available"
    supplement_action = None
    steam_access_decision = None
    report_language = None
    if using_available:
        assert type(request) is AvailableReportRequest
        supplement_action = request.steam_supplement
        steam_access_decision = request.steam_access_decision
        report_language = request.report_language
        operation, request = available_report_target(
            request,
            runtime.controlled_research.config if runtime.controlled_research else None,
        )
        if report_language is not None and (
            operation != "joint_game_evidence"
            or (
                supplement_action is not None
                and supplement_action.handoff.handoff_stage != "submit"
            )
        ):
            raise common.RejectedRequest()
        if steam_access_decision is not None and (
            operation != "joint_game_evidence" or supplement_action is not None
        ):
            raise common.RejectedRequest()
    confirming = operation == "prepare_trial" and type(request) is ConfirmDelivery
    flow: Literal["control", "search", "generation"] = (
        "control"
        if confirming
        or (
            supplement_action is not None
            and supplement_action.handoff.handoff_stage != "submit"
        )
        else "search"
        if operation in {"search", "prepare_trial"}
        else "generation"
    )
    async with runtime.admission.admit_request(flow, context.user_id):
        try:
            if flow == "search" or confirming:
                # Queueing must not extend or replace the original authorization.
                refreshed = await completion_authorization(
                    runtime, value.metadata, context
                )
                if isinstance(refreshed, Response):
                    return refreshed
                bind_session(refreshed)
            await asyncio.sleep(0)
            supplement = None
            if supplement_action is not None:
                if operation != "joint_game_evidence" or not isinstance(
                    request,
                    (SelectedIgdbResearchReportRequest, SelectedNeutralResearchRequest),
                ):
                    raise common.RejectedRequest()
                action_result = await prepare_supplement(
                    runtime, context.user_id, request, supplement_action
                )
                if not isinstance(action_result, PreparedSteamSupplement):
                    completed = await completion_authorization(
                        runtime, value.metadata, context
                    )
                    if isinstance(completed, Response):
                        return completed
                    return Response(
                        encode_envelope(ResearchEnvelope(data=action_result), 16_384),
                        media_type="application/json",
                        headers=dict(common.SECURITY_HEADERS),
                    )
                supplement = action_result
            response_headers = dict(common.SECURITY_HEADERS)
            if operation == "prepare_trial" and type(request) is ConfirmDelivery:
                from .bff_client_confirmation import confirm

                receipt = await common.await_worker(
                    partial(
                        confirm,
                        runtime._trial,
                        context.user_id,
                        request,
                        headers=response_headers,
                    )
                )
                body = encode_envelope(ResearchEnvelope(data=receipt), 512)
                prepared = None
            elif operation == "prepare_trial":
                assert isinstance(
                    request,
                    (
                        TrialSelection,
                        NeutralTrialSelection,
                        NativeBindingRequest,
                        ProfileRequest,
                        PurchaseReviewRequest,
                    ),
                )
                identity = await runtime.prepare_trial(context.user_id, request)
                body = encode_envelope(
                    ResearchEnvelope(data=identity),
                    MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES,
                )
                prepared = None
            elif operation == "search":
                assert type(request) is GameIdentityMatchResolveRequest
                found = await runtime.search(context.user_id, request)
                if isinstance(found, TrialSearchData):
                    if value.standing_action == "submit-v1":
                        independent, igdb = found.matches.provider_statuses
                        if (
                            independent.status == "completed"
                            and igdb.status == "failed"
                            and igdb.record_count == 0
                        ):
                            response_headers["X-GML-Standing-Partial"] = "wikidata-v1"
                    envelope = ResearchEnvelope(
                        data=TrialSearchData.model_validate_json(
                            found.model_dump_json(), strict=True
                        )
                    )
                elif isinstance(found, JointIdentityData):
                    envelope = ResearchEnvelope(
                        data=JointIdentityData.model_validate_json(
                            found.model_dump_json(),
                            strict=True,
                        ),
                    )
                else:
                    if type(found) is not GameIdentityMatchServiceResult:
                        raise ValueError
                    data = GameIdentityMatchResolveData.model_validate_json(
                        found.data.model_dump_json(), strict=True
                    )
                    envelope = ResearchEnvelope(
                        data=data,
                        warnings=tuple(
                            ResearchWarning(code=w.category, message=w.message)
                            for w in found.warnings
                        ),
                    )
                body = encode_envelope(envelope, MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES)
                prepared = None
            else:
                assert operation != "available"
                registry = runtime.continuations
                handoff = (
                    registry.new_handoff()
                    if (
                        registry is not None
                        and operation in ("steam", "feedback")
                        and (
                            runtime.controlled_research is None
                            or (
                                f"{operation}_browser"
                                in runtime.controlled_research.config.families
                            )
                        )
                    )
                    else None
                )
                try:
                    supplement_options: _SupplementOptions = {}
                    if report_language is not None:
                        supplement_options["report_language"] = report_language
                    if supplement is not None:
                        supplement_options["steam_supplement"] = supplement
                    if steam_access_decision is not None:
                        supplement_options["steam_access_decision"] = (
                            steam_access_decision
                        )
                    generated = await runtime.generate(
                        operation,
                        cast(DirectRequest, request),
                        owner=context.user_id,
                        handoff_coordinator=handoff,
                        **supplement_options,
                    )
                    if isinstance(
                        generated, (JointInsufficientData, JointSteamAccessRequired)
                    ):
                        body = encode_envelope(
                            ResearchEnvelope(data=generated),
                            MAX_GENERATION_RESPONSE_BYTES,
                        )
                        prepared = None
                    else:
                        prepared = generated
                except SteamStoreProductPageError as error:
                    if (
                        error.category != "source_age_gate_required"
                        or registry is None
                        or handoff is None
                        or type(request) is not SelectedIgdbSteamResearchReportRequest
                    ):
                        raise
                    completed = await completion_authorization(
                        runtime, value.metadata, context
                    )
                    if isinstance(completed, Response):
                        return completed
                    from game_market_intel.services.steam_browser_handoff import (
                        SteamBrowserResearchComposite,
                    )

                    registry.retain_initial_eligibility(
                        context.user_id,
                        context.session_id,
                        "steam_store_profile"
                        if operation == "steam"
                        else "player_feedback",
                        SteamBrowserResearchComposite(
                            request.igdb_id,
                            request.selected_title,
                            request.steam_app_id,
                            request.steam_expected_title,
                            request.research_object_revision,
                        ),
                        handoff,
                    )
                    return safe_research_error(
                        409, "source_age_gate_required", continuation_available=True
                    )
            # This is a second real authorization, after all source/model work and
            # its UoWs have closed. A different session cannot take over the result.
            completed = await completion_authorization(runtime, value.metadata, context)
            if isinstance(completed, Response):
                return completed
            if prepared is None:
                return Response(
                    body,
                    media_type="application/json",
                    headers=response_headers,
                )
            return await publish_with_initial_language(
                runtime, value.metadata, context, prepared, product=product
            )
        except Exception as error:
            return _service_failure(error, operation=operation)


def _service_failure(
    error: Exception, *, operation: ResearchOperation | None = None
) -> Response:
    diagnostic_research_failure(error)
    from game_market_intel.research_reports.cost_policy import (
        ResearchCostUnavailable,
        ResearchCostUncertain,
    )
    from game_market_intel.services.owned_strategy import StrategyExecutionFailed
    from game_market_intel.sources.itad_prices import ItadSourceError
    from game_market_intel.sources.opencritic_critic import OpenCriticSourceError

    if isinstance(error, SourceWaitRejected):
        source_reason = error.outcome_reason
        if source_reason is not None:
            return safe_research_error(503, source_reason)
    if isinstance(error, (IdentityServiceError, IgdbGameProfileSourceError)):
        if error.category == "identity_authentication":
            return refusal(
                safe_research_error(503, "source_unavailable"),
                "provider_authentication",
            )
    if isinstance(error, (IdentityServiceError, WikidataIdentityServiceError)):
        if error.category == "identity_source_queue_busy":
            return safe_research_error(503, "source_queue_busy")
        if error.category == "identity_source_wait_expired":
            return safe_research_error(503, "source_wait_expired")
    if isinstance(error, TrialSelectionUnsupported):
        return safe_research_error(409, "selection_not_supported")
    if isinstance(error, JointResultInvalid):
        return safe_research_error(503, "report_result_unavailable")
    if isinstance(error, StrategyExecutionFailed):
        known_failure = (
            error.receipt is not None
            and error.receipt.state == "failed"
            and error.receipt.slot_released
        )
        return safe_research_error(
            503,
            "report_result_unavailable"
            if known_failure
            else "research_attempt_uncertain",
        )
    if isinstance(error, JointStop):
        if error.reason == "identity_conflict":
            return safe_research_error(409, "source_identity_mismatch")
        if operation == "search" and error.reason == "dispatch_unknown":
            return safe_research_error(503, "search_recovery_required")
    if isinstance(error, common.RejectedRequest):
        return safe_research_error(error.status, "invalid_request")
    if isinstance(error, SteamBrowserHandoffError):
        return safe_research_error(
            409,
            "source_identity_mismatch"
            if error.category == "source_identity_mismatch"
            else "continuation_unavailable",
        )
    if isinstance(error, (SteamStoreHtmlProjectionError, SteamBrowserPageError)):
        return safe_research_error(
            409,
            "source_identity_mismatch"
            if error.category == "source_identity_mismatch"
            else "source_unavailable",
        )
    if isinstance(error, OpenCriticSourceError):
        return safe_research_error(
            409
            if error.category == "opencritic_identity_mismatch"
            else 504
            if error.category == "opencritic_timeout"
            else 503,
            error.category,
        )
    if isinstance(error, ItadSourceError):
        return safe_research_error(
            409
            if error.category == "itad_identity_mismatch"
            else 504
            if error.category == "itad_timeout"
            else 503,
            "itad_unavailable"
            if error.category == "itad_request_rejected"
            else error.category,
        )
    if isinstance(error, SessionAuthorizationRequired):
        return safe_research_error(401, "authentication_required", clear=True)
    from game_market_intel.research_reports.model_queue import ModelQueueUnavailable

    if isinstance(error, ModelQueueUnavailable):
        if error.reason == "queue_full":
            return safe_research_error(409, "research_queue_full")
        if error.reason == "queue_duplicate":
            return safe_research_error(409, "research_queue_duplicate")
        return safe_research_error(409, "research_queue_expired")
    if isinstance(error, ResearchCostUnavailable):
        # Risk state is independent from queue admission.
        if error.reason == "owner_risk_cooldown":
            return safe_research_error(429, "research_owner_risk_cooldown")
        if error.reason == "owner_risk_rate_limit":
            return safe_research_error(429, "research_owner_risk_rate_limit")
        if error.reason == "risk_cooldown":
            return safe_research_error(429, "research_risk_cooldown")
        if error.reason == "risk_budget":
            return safe_research_error(409, "research_risk_budget")
        if error.reason == "owner_risk_pending":
            return safe_research_error(409, "research_owner_risk_pending")
        if error.reason == "risk_capacity":
            return safe_research_error(409, "research_risk_capacity")
        if error.reason == "recovery_required":
            return safe_research_error(409, "research_cost_recovery_required")
        if error.reason == "busy":
            return safe_research_error(409, "research_execution_busy")
        if error.reason == "disabled":
            return safe_research_error(503, "research_execution_paused")
        return safe_research_error(503, "research_cost_unavailable")
    if isinstance(error, AutomaticReportCapacityFullError):
        return safe_research_error(409, "report_capacity_full")
    if isinstance(error, ResearchCostUncertain):
        return safe_research_error(503, "research_attempt_uncertain")
    if isinstance(error, ContinuationUnavailable):
        return safe_research_error(
            error.status,
            "research_rate_limited" if error.status == 429 else "service_unavailable",
        )
    if isinstance(
        error,
        (
            GameIdentityMatchServiceError,
            SelectedIgdbResearchReportError,
            SelectedWikidataResearchReportError,
            SelectedIgdbWikidataResearchReportError,
            SelectedIgdbSteamResearchReportError,
            SelectedIgdbSteamPlayerFeedbackResearchReportError,
            IgdbGameProfileSourceError,
            WikidataGameProfileSourceError,
            SteamStoreProductPageError,
        ),
    ):
        category = error.category
        if category == "source_age_gate_required":
            return safe_research_error(409, "source_age_gate_required")
        if category in ("source_identity_mismatch", "research_report_input"):
            return safe_research_error(409, "source_identity_mismatch")
        if category in ("identity_busy", "research_report_busy"):
            return safe_research_error(409, "research_busy")
        if category == "source_timeout":
            return safe_research_error(504, "source_timeout")
        if category == "source_rate_limited":
            return safe_research_error(503, "source_rate_limited")
        return safe_research_error(503, "source_unavailable")
    if isinstance(
        error,
        (
            ResearchReportPipelineError,
            ValidationError,
            PersistenceValidationError,
            ValueError,
        ),
    ):
        diagnostic_result_failure(error)
        return safe_research_error(503, "report_result_unavailable")
    return safe_research_error(503, "service_unavailable")


def build_direct_research_router(
    *, expected_origin: str, borrow_runtime: BorrowRuntime
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("BFF direct research router configuration is invalid.")
    router = APIRouter(redirect_slashes=False)
    standing = StandingRequests()

    def endpoint(
        operation: ResearchOperation, path: str
    ) -> Callable[[Request], Awaitable[Response]]:
        async def handle(request: Request) -> Response:
            try:
                async with borrow_runtime() as runtime:
                    if (
                        type(runtime) is not BffDirectResearchRuntime
                        or runtime.history.config.expected_origin != expected_origin
                    ):
                        return safe_research_error(503, "service_unavailable")
                    runtime.require_available()
                    value = _metadata(
                        request,
                        runtime,
                        path,
                        262_144 if operation == "available" else 65_536,
                    )
                    if value.standing_action is not None:
                        raw = await read_body(request, value.content_length, 65_536)
                        return await _with_disconnect(
                            request,
                            partial(
                                _standing,
                                standing,
                                borrow_runtime,
                                runtime,
                                value,
                                operation,
                                value.standing_action,
                                raw,
                            ),
                        )
                    selected = await read_research_body(
                        request, value.content_length, operation
                    )

                    return await _with_disconnect(
                        request,
                        partial(_operation, runtime, value, operation, selected),
                    )
            except common.RejectedRequest as error:
                if operation == "search" and error.status == 400:
                    emit_discovery({"search_http": "request_rejected"})
                return safe_research_error(
                    error.status,
                    "forbidden" if error.status == 403 else "invalid_request",
                )
            except ClientDisconnect:
                if operation == "search":
                    emit_discovery({"search_http": "client_disconnect"})
                return safe_research_error(400, "invalid_request")
            except ResearchAdmissionRejected as error:
                return safe_research_error(error.status, error.reason)
            except Exception as error:
                return _service_failure(error, operation=operation)

        return handle

    for (method, path), operation in zip(
        DIRECT_RESEARCH_OPERATIONS, _OPERATIONS, strict=True
    ):
        router.add_api_route(
            path,
            endpoint(operation, path),
            methods=[method],
            name="direct_research_" + operation,
            response_model=None,
        )
    from game_market_intel.api.bff_preparation_presentation import (
        build_preparation_presentation_router,
    )

    router.include_router(
        build_preparation_presentation_router(
            expected_origin=expected_origin,
            borrow_runtime=borrow_runtime,
        )
    )
    from game_market_intel.api.bff_product_job_http import build_product_job_router

    router.include_router(
        build_product_job_router(
            expected_origin=expected_origin, borrow_runtime=borrow_runtime
        )
    )
    from game_market_intel.api.bff_product_status import (
        PRODUCT_STATUS_PATH,
        read_status,
    )
    from game_market_intel.api.bff_product_status import (
        metadata as product_metadata,
    )
    from game_market_intel.storage.persistence_errors import PersistenceNotFoundError

    @router.get(PRODUCT_STATUS_PATH, response_model=None)
    async def product_status(request: Request) -> Response:
        try:
            async with borrow_runtime() as runtime:
                if (
                    type(runtime) is not BffDirectResearchRuntime
                    or runtime.history.config.expected_origin != expected_origin
                ):
                    return safe_research_error(503, "service_unavailable")
                runtime.require_available()
                value = product_metadata(request, runtime)
                return await common.await_worker(partial(read_status, runtime, value))
        except common.RejectedRequest as error:
            return safe_research_error(
                error.status, "forbidden" if error.status == 403 else "invalid_request"
            )
        except PersistenceNotFoundError:
            return safe_research_error(404, "research_product_unavailable")
        except Exception as error:
            return _service_failure(error)

    return router
