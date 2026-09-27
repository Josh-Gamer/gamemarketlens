"""Private presentation release after independent session and original rechecks."""

from __future__ import annotations

import hashlib

from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_models import report_detail
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import bind_session
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail


def private_presentation(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    context: SafeAuthenticatedSessionContext,
    detail: OwnedAutomaticReportDetail,
    report: JointReportExport,
) -> Response:
    from game_market_intel.api.bff_report_history_http import (
        _failure,
        safe_report_error,
    )

    presentation = runtime.web_presentation
    if presentation is None:
        return safe_report_error(404, "report_not_found")
    game_id = int(report.report.research_object.canonical_source_id)
    digest = hashlib.sha256(detail.report_json_bytes).hexdigest()
    image = presentation.select(game_id, digest, runtime.pdf_clock(), context.user_id)
    if image is None:
        return safe_report_error(404, "report_not_found")
    release = runtime.authentication.session.current_session.resolve(
        metadata.session_cookie,
        correlation_id=metadata.correlation_id,
        business_activity=False,
    )
    if type(release) is not CurrentSessionResolution:
        raise ValueError("Presentation authorization is unavailable.")
    if release.outcome != "authenticated":
        return _failure(release.outcome, release.cookie_disposition)
    current = release.context
    if type(current) is not SafeAuthenticatedSessionContext or (
        current.user_id != context.user_id
        or current.session_id != context.session_id
        or current.credential_digest != context.credential_digest
        or current.policy_version != context.policy_version
    ):
        return safe_report_error(401, "authentication_required", clear=True)
    bind_session(current)
    final = runtime.reports.read(current.user_id, detail.report.report_id)
    report_detail(final, current.user_id, detail.report.report_id)
    if (
        final.report_json_bytes != detail.report_json_bytes
        or final.report_markdown_bytes != detail.report_markdown_bytes
        or not presentation.permits(
            game_id, digest, runtime.pdf_clock(), current.user_id
        )
    ):
        return safe_report_error(404, "report_not_found")
    headers = dict(common.SECURITY_HEADERS)
    headers.update(
        {
            "Content-Type": "image/jpeg",
            "Content-Length": str(len(image.data)),
            "X-GML-Image-Kind": image.kind,
            "X-GML-Image-Synthetic": "true" if image.synthetic else "false",
        }
    )
    return Response(image.data, headers=headers)
