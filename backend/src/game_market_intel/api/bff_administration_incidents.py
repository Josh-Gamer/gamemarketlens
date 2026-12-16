"""Protected incident reads, acknowledgements and explicit bounded recovery."""

from __future__ import annotations

from functools import partial
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import ValidationError
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.administration_attention import (
    AttentionAcknowledgementRequest,
    AttentionSummaryQuery,
)
from game_market_intel.administration_incidents import (
    IncidentAcknowledgementRequest,
    IncidentQuery,
    IncidentTimelineQuery,
)
from game_market_intel.administration_operation_state import IncidentStateQuery
from game_market_intel.administration_recovery import (
    ManualRecoveryRequest,
    ManualRecoveryTarget,
)
from game_market_intel.administration_recovery_execution import ManualRecoveryQuery
from game_market_intel.administration_risk import RiskInventoryQuery
from game_market_intel.administration_risk_review import (
    RiskReviewPage,
    RiskReviewQuery,
    RiskReviewReceipt,
    RiskReviewStatus,
)
from game_market_intel.administration_web_accounting import WebAccountingQuery
from game_market_intel.administration_web_money import (
    WebMoneyRecoveryRequest,
    WebMoneyRecoveryStatus,
)
from game_market_intel.administration_web_quote_proposal import (
    WebQuoteDecision,
    WebQuoteProposalResult,
    WebQuoteTarget,
)
from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_administration_allowance import (
    MAX_ALLOWANCE_BODY_BYTES,
    _body,
)
from game_market_intel.api.bff_administration_http import _response
from game_market_intel.api.bff_administration_identity import (
    AdministrationRequestDenied,
)
from game_market_intel.api.bff_administration_notifications import execute_notification
from game_market_intel.api.bff_auth_http import BorrowAuthenticationRuntime, _target
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
    http_origin_matches,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
)

INCIDENT_PATH = "/api/v1/administration/incidents"
type IncidentOperation = Literal[
    "read",
    "timeline",
    "state",
    "admission",
    "attention",
    "summary",
    "provider-health",
    "acknowledge",
    "acknowledge-attention",
    "recovery-preview",
    "recovery-status",
    "recovery-check",
    "risk-inventory",
    "risk-review",
    "risk-review-status",
    "web-accounting",
    "web-money-recover",
    "web-money-status",
    "web-quote-prepare",
    "web-quote-apply",
    "web-quote-status",
    "notifications",
    "notification-state",
    "notification-prepare",
    "notification-status",
    "notification-apply",
]


def build_administration_incident_router(
    *, expected_origin: str, borrow_runtime: BorrowAuthenticationRuntime
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("Administration configuration is invalid.")
    router = APIRouter(redirect_slashes=False)

    async def execute(request: Request, operation: IncidentOperation) -> Response:
        try:
            headers, cookies = _target(
                request, expected_origin, INCIDENT_PATH + "/" + operation
            )
            if request.scope.get("query_string", b"") or (
                headers.get(b"content-type", "").lower() != "application/json"
            ):
                raise common.RejectedRequest()
            if not http_origin_matches(
                expected_origin,
                origin=headers.get(b"origin"),
                referer=headers.get(b"referer"),
                sec_fetch_site=headers.get(b"sec-fetch-site"),
            ):
                raise common.RejectedRequest(403)
            length = common.content_length(headers, maximum=MAX_ALLOWANCE_BODY_BYTES)
            selected = common.cookie_values(
                cookies,
                str(request.scope.get("http_version", "1.1")),
                names=(common.SESSION_COOKIE_NAME,),
            )
            # Same small bounded body and strict parser as the allowance routes.
            raw = await _body(request, length)
            async with borrow_runtime() as runtime:
                runtime.require_available()
                if runtime.config.expected_origin != expected_origin:
                    raise RuntimeError("Administration runtime is unavailable.")
                identity = runtime.administration
                if not runtime.config.administration_enabled or identity is None:
                    return _response(status=404, error="not_found")
                metadata = SessionMutationRequestMetadata(
                    method=request.method,
                    origin=headers.get(b"origin"),
                    referer=headers.get(b"referer"),
                    sec_fetch_site=headers.get(b"sec-fetch-site"),
                    content_type=headers.get(b"content-type"),
                    csrf_token=headers.get(b"x-gmi-csrf"),
                    session_cookie=selected.get(common.SESSION_COOKIE_NAME),
                    correlation_id=runtime.session.correlation_id(),
                )
                if operation.startswith("notification"):
                    if not identity.notifications_enabled:
                        return _response(status=404, error="not_found")
                    return _response(
                        await common.await_worker(
                            partial(
                                execute_notification, identity, metadata, operation, raw
                            )
                        )
                    )
                if operation in {"risk-inventory", "risk-review", "risk-review-status"}:
                    if not identity.risk_inventory_enabled:
                        return _response(status=404, error="not_found")
                    if operation == "risk-inventory":
                        inventory = await common.await_worker(
                            partial(
                                identity.read_risk_inventory,
                                metadata,
                                RiskInventoryQuery.model_validate_json(raw),
                            )
                        )
                        return _response(inventory)
                    review: RiskReviewReceipt | None
                    if operation == "risk-review":
                        review = await common.await_worker(
                            partial(
                                identity.review_risk_page,
                                metadata,
                                RiskReviewPage.model_validate_json(raw),
                            )
                        )
                    else:
                        review = await common.await_worker(
                            partial(
                                identity.risk_review_status,
                                metadata,
                                RiskReviewQuery.model_validate_json(raw),
                            )
                        )
                    return _response(RiskReviewStatus(receipt=review))
                if operation.startswith("web-"):
                    if not identity.web_accounting_enabled:
                        return _response(status=404, error="not_found")
                    if operation == "web-accounting":
                        return _response(
                            await common.await_worker(
                                partial(
                                    identity.read_web_accounting,
                                    metadata,
                                    WebAccountingQuery.model_validate_json(raw),
                                )
                            )
                        )
                    if operation.startswith("web-quote-"):
                        target = (
                            WebQuoteTarget.model_validate_json(raw)
                            if operation == "web-quote-prepare"
                            else WebQuoteDecision.model_validate_json(raw)
                        )
                        proposal = await common.await_worker(
                            partial(
                                identity.web_quote_proposal,
                                metadata,
                                target,
                                apply=operation == "web-quote-apply",
                            )
                        )
                        return _response(WebQuoteProposalResult(proposal=proposal))
                    money_request = WebMoneyRecoveryRequest.model_validate_json(raw)
                    action = (
                        identity.recover_web_money
                        if operation == "web-money-recover"
                        else identity.read_web_money_recovery
                    )
                    result = await common.await_worker(
                        partial(action, metadata, money_request)
                    )
                    return _response(WebMoneyRecoveryStatus(receipt=result))
                if operation == "recovery-preview":
                    return _response(
                        await common.await_worker(
                            partial(
                                identity.preview_recovery,
                                metadata,
                                ManualRecoveryTarget.model_validate_json(raw),
                            )
                        )
                    )
                if operation == "recovery-status":
                    return _response(
                        await common.await_worker(
                            partial(
                                identity.recovery_status,
                                metadata,
                                ManualRecoveryQuery.model_validate_json(raw),
                            )
                        )
                    )
                if operation == "recovery-check":
                    return _response(
                        await common.await_worker(
                            partial(
                                identity.check_recovery,
                                metadata,
                                ManualRecoveryRequest.model_validate_json(raw),
                            )
                        )
                    )
                if operation == "provider-health":
                    AttentionSummaryQuery.model_validate_json(raw)
                    # Existing clients validate the exact original key set.
                    extended = headers.get(b"x-gml-provider-view") == "disposition-v1"
                    return _response(
                        await common.await_worker(
                            partial(
                                identity.read_provider_health,
                                metadata,
                                include_disposition=extended,
                            )
                        )
                    )
                if operation == "summary":
                    # A passive badge read never submits a recovery request.
                    AttentionSummaryQuery.model_validate_json(raw)
                    return _response(
                        await common.await_worker(
                            partial(identity.read_attention_summary, metadata)
                        )
                    )
                if operation == "read":
                    # Listing is independent of the whole-history unread badge.
                    return _response(
                        await common.await_worker(
                            partial(
                                identity.read_incidents,
                                metadata,
                                IncidentQuery.model_validate_json(raw),
                            )
                        )
                    )
                if operation == "timeline":
                    return _response(
                        await common.await_worker(
                            partial(
                                identity.read_incident,
                                metadata,
                                IncidentTimelineQuery.model_validate_json(raw),
                            )
                        )
                    )
                if operation == "acknowledge-attention":
                    return _response(
                        await common.await_worker(
                            partial(
                                identity.acknowledge_attention,
                                metadata,
                                AttentionAcknowledgementRequest.model_validate_json(
                                    raw
                                ),
                            )
                        )
                    )
                if operation in {"state", "admission", "attention"}:
                    reader = {
                        "state": identity.read_incident_state,
                        "admission": identity.read_incident_admission,
                        "attention": identity.read_incident_attention,
                    }[operation]
                    return _response(
                        await common.await_worker(
                            partial(
                                reader,
                                metadata,
                                IncidentStateQuery.model_validate_json(raw),
                            )
                        )
                    )
                return _response(
                    await common.await_worker(
                        partial(
                            identity.acknowledge_incident,
                            metadata,
                            IncidentAcknowledgementRequest.model_validate_json(raw),
                        )
                    )
                )
        except common.RejectedRequest as error:
            return _response(
                status=error.status,
                error="access_denied" if error.status == 403 else "invalid_request",
            )
        except (ValidationError, PersistenceValidationError):
            return _response(status=400, error="invalid_request")
        except AdministrationRequestDenied as error:
            return _response(
                status={
                    "authentication_required": 401,
                    "access_denied": 403,
                    "service_unavailable": 503,
                }[error.code],
                error=error.code,
                clear_session=error.clear_session,
            )
        except AdministrationAccessDenied:
            return _response(status=403, error="access_denied")
        except SessionAuthorizationRequired:
            return _response(status=401, error="authentication_required")
        except PersistenceConflictError:
            return _response(
                status=409,
                error="recovery_conflict"
                if operation.startswith(("recovery-", "web-", "risk-"))
                else "incident_conflict",
            )
        except ClientDisconnect:
            return _response(status=400, error="invalid_request")
        except Exception:
            return _response(status=503, error="service_unavailable")

    async def read(request: Request) -> Response:
        return await execute(request, "read")

    async def timeline(request: Request) -> Response:
        return await execute(request, "timeline")

    async def state(request: Request) -> Response:
        return await execute(request, "state")

    async def admission(request: Request) -> Response:
        return await execute(request, "admission")

    async def acknowledge(request: Request) -> Response:
        return await execute(request, "acknowledge")

    async def attention(request: Request) -> Response:
        return await execute(request, "attention")

    async def acknowledge_attention(request: Request) -> Response:
        return await execute(request, "acknowledge-attention")

    async def provider_health(request: Request) -> Response:
        return await execute(request, "provider-health")

    async def summary(request: Request) -> Response:
        return await execute(request, "summary")

    async def recovery_preview(request: Request) -> Response:
        return await execute(request, "recovery-preview")

    async def recovery_status(request: Request) -> Response:
        return await execute(request, "recovery-status")

    async def recovery_check(request: Request) -> Response:
        return await execute(request, "recovery-check")

    async def risk_inventory(request: Request) -> Response:
        return await execute(request, "risk-inventory")

    async def risk_review(request: Request) -> Response:
        return await execute(request, "risk-review")

    async def risk_review_status(request: Request) -> Response:
        return await execute(request, "risk-review-status")

    async def web_accounting(request: Request) -> Response:
        return await execute(request, "web-accounting")

    async def web_money_recover(request: Request) -> Response:
        return await execute(request, "web-money-recover")

    async def web_money_status(request: Request) -> Response:
        return await execute(request, "web-money-status")

    async def web_quote_prepare(request: Request) -> Response:
        return await execute(request, "web-quote-prepare")

    async def web_quote_apply(request: Request) -> Response:
        return await execute(request, "web-quote-apply")

    async def web_quote_status(request: Request) -> Response:
        return await execute(request, "web-quote-status")

    async def notifications(request: Request) -> Response:
        return await execute(request, "notifications")

    async def notification_state(request: Request) -> Response:
        return await execute(request, "notification-state")

    async def notification_prepare(request: Request) -> Response:
        return await execute(request, "notification-prepare")

    async def notification_status(request: Request) -> Response:
        return await execute(request, "notification-status")

    async def notification_apply(request: Request) -> Response:
        return await execute(request, "notification-apply")

    for operation, handler in (
        ("risk-inventory", risk_inventory),
        ("risk-review", risk_review),
        ("risk-review-status", risk_review_status),
        ("web-accounting", web_accounting),
        ("web-money-recover", web_money_recover),
        ("web-money-status", web_money_status),
        ("web-quote-prepare", web_quote_prepare),
        ("web-quote-apply", web_quote_apply),
        ("web-quote-status", web_quote_status),
        ("notifications", notifications),
        ("notification-state", notification_state),
        ("notification-prepare", notification_prepare),
        ("notification-status", notification_status),
        ("notification-apply", notification_apply),
        ("summary", summary),
        ("provider-health", provider_health),
        ("read", read),
        ("timeline", timeline),
        ("state", state),
        ("admission", admission),
        ("attention", attention),
        ("acknowledge", acknowledge),
        ("acknowledge-attention", acknowledge_attention),
        ("recovery-preview", recovery_preview),
        ("recovery-status", recovery_status),
        ("recovery-check", recovery_check),
    ):
        router.add_api_route(
            INCIDENT_PATH + "/" + operation,
            handler,
            methods=["POST"],
            response_model=None,
        )
    return router
