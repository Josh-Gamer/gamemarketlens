"""Strategy originals must reopen through the existing report-detail projection."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import UUID

from game_market_intel.api.bff_report_history_http import _response
from game_market_intel.api.bff_report_history_models import (
    MAX_DETAIL_RESPONSE_BYTES,
    report_detail,
)
from game_market_intel.research_reports.joint_publication import (
    joint_run_metadata,
    normalize_joint_publication,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    validate_active_report,
)
from tools.verification.postgresql_foundation import _report_projection
from tools.verification.strategy_fixtures import originals


def test_strategy_originals_reopen_in_standard_history() -> None:
    now = datetime(2026, 10, 5, 23, tzinfo=UTC)
    owner = UUID(int=931)
    for index, raw in enumerate(originals(now)):
        original = JointReportExport.model_validate_json(raw)
        candidate = normalize_joint_publication(
            AutomaticReportHistorySaveRequest(
                operation=original.descriptor.operation,
                rendered_markdown=original.markdown,
                json_export=original,
                run_metadata=joint_run_metadata(original),
                operation_metadata=JointOperationMetadata(
                    run_id=UUID(int=4300 + index),
                    manifest_id=UUID(int=171),
                    scope_sha256=original.descriptor.scope.sha256,
                ),
                regeneration_descriptor=original.descriptor,
            )
        )
        row = _report_projection(candidate, owner, now)
        artifacts = tuple(
            dict(
                owner_user_id=owner,
                report_id=candidate.report_id,
                artifact_kind=kind,
                media_type=media,
                content=content,
                byte_count=len(content),
                sha256=hashlib.sha256(content).hexdigest(),
                created_at=now,
            )
            for kind, media, content in (
                ("json", "application/json", candidate.report_json_bytes),
                (
                    "markdown",
                    "text/markdown; charset=utf-8",
                    candidate.report_markdown_bytes,
                ),
            )
        )
        detail = validate_active_report(row, artifacts, owner)
        projected = report_detail(detail, owner, candidate.report_id)
        response = _response(projected, limit=MAX_DETAIL_RESPONSE_BYTES)
        assert response.status_code == 200
        assert projected.json_export == original
