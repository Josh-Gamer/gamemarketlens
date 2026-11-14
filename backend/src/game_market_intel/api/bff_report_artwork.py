"""Owned artwork status and one unused allowance; no report/model regeneration."""

from __future__ import annotations

import hashlib
from threading import Event

from pydantic import BaseModel, ConfigDict
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_models import report_detail
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import bind_session
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
)
from game_market_intel.publication.artwork_status import ArtworkStatus
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.publication.visual_configuration import VisualUse
from game_market_intel.publication.visual_diagnostics import visual_event, visual_step
from game_market_intel.publication.visual_identity import bound_visual_game_id
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail


class ArtworkData(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    enabled: bool
    web: ArtworkStatus
    pdf: ArtworkStatus


class ArtworkEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    data: ArtworkData
    warnings: tuple[()] = ()
    errors: tuple[()] = ()


def artwork_response(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    context: SafeAuthenticatedSessionContext,
    original: OwnedAutomaticReportDetail,
    report: JointReportExport,
    prepare: VisualUse | None,
) -> Response:
    from game_market_intel.api.bff_report_history_http import (
        _failure,
        safe_report_error,
    )

    delivery = runtime.saved_visual
    enabled = (
        isinstance(delivery, PrivateSavedVisualDelivery) and delivery.durable_artwork
    )
    game = bound_visual_game_id(report)
    digest = hashlib.sha256(original.report_json_bytes).hexdigest()
    report_id = original.report.report_id

    def read() -> ArtworkData:
        if not enabled or game is None:
            unavailable = ArtworkStatus(state="unavailable", can_prepare=False)
            return ArtworkData(enabled=enabled, web=unavailable, pdf=unavailable)
        assert isinstance(delivery, PrivateSavedVisualDelivery)
        with visual_step("artwork_web_status"):
            web = delivery.admission.artwork_status(
                context.user_id, report_id, digest, game, "web"
            )
        with visual_step("artwork_pdf_status"):
            pdf = delivery.admission.artwork_status(
                context.user_id, report_id, digest, game, "pdf"
            )
        return ArtworkData(enabled=True, web=web, pdf=pdf)

    state = read()
    if prepare is not None:
        if not enabled or not getattr(state, prepare).can_prepare or game is None:
            return safe_report_error(409, "image_denied")
        assert isinstance(delivery, PrivateSavedVisualDelivery)
        # The request owns and drains this bounded worker even after HTTP loss.
        # SQL rechecks the original/session/revocation and consumes only once.
        # Shutdown closes delivery; no detached task or automatic retry is created.
        try:
            with delivery.lease(
                prepare, report_id, digest, game, context.user_id, Event()
            ) as lease:
                lease.prepare()
        except Exception as error:
            visual_event("preparation", "failed", error=error)
        authorization = runtime.authentication.session.mutation_guard.authorize(
            metadata, business_activity=False
        )
        if type(authorization) is not SessionMutationAuthorizationResult:
            raise ValueError("Artwork authorization unavailable.")
        if authorization.outcome != "authorized":
            return _failure(authorization.outcome, authorization.cookie_disposition)
        current = authorization.context
        if type(current) is not SafeAuthenticatedSessionContext or (
            current.user_id != context.user_id
            or current.session_id != context.session_id
            or current.credential_digest != context.credential_digest
            or current.policy_version != context.policy_version
        ):
            return safe_report_error(401, "authentication_required", clear=True)
        bind_session(current)
        final = runtime.reports.read(current.user_id, report_id)
        report_detail(final, current.user_id, report_id)
        if final.report_json_bytes != original.report_json_bytes:
            return safe_report_error(409, "image_changed")
        state = read()
    body = ArtworkEnvelope(data=state).model_dump_json().encode("utf-8")
    if len(body) > 1024:
        raise ValueError("Artwork status response unavailable.")
    return Response(
        body, media_type="application/json", headers=common.SECURITY_HEADERS
    )
