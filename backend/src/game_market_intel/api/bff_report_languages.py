"""Finite language selectors and a response independent of the latest failure."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_models import MAX_DETAIL_RESPONSE_BYTES
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.report_language import (
    ReportLanguage,
    missing_reader_translations,
)
from game_market_intel.research_reports.translation_revision import (
    TranslationMode,
    TranslationRevision,
)
from game_market_intel.services.owned_report_translation import TranslationView


@dataclass(frozen=True, slots=True)
class LanguageSelection:
    language: ReportLanguage
    revision: UUID | None = None
    before: UUID | None = None


def parse_selection(query: bytes, *, history: bool) -> LanguageSelection:
    """Accept one canonical finite selector; reject duplicate/encoded parameters."""
    try:
        if len(query) > 60:
            raise ValueError
        parts = query.decode("ascii").split("&")
        if len(parts) not in (1, 2) or not parts[0].startswith("language="):
            raise ValueError
        language = parts[0][9:]
        if language not in ("en", "zh-CN", "zh-TW"):
            raise ValueError
        revision = before = None
        if len(parts) == 2:
            key, separator, value = parts[1].partition("=")
            if separator != "=" or key not in (
                ("revision", "before") if history else ("revision",)
            ):
                raise ValueError
            identifier = UUID(value)
            if str(identifier) != value or identifier.int == 0:
                raise ValueError
            if key == "revision":
                revision = identifier
            else:
                before = identifier
        return LanguageSelection(cast(ReportLanguage, language), revision, before)
    except (ValueError, UnicodeError):
        raise common.RejectedRequest() from None


def parse_mode(value: str | None) -> TranslationMode:
    if value not in ("add", "retry", "retranslate"):
        raise common.RejectedRequest()
    return cast(TranslationMode, value)


def language_response(
    view: TranslationView,
    language: ReportLanguage,
    current: TranslationView,
    revisions: tuple[TranslationRevision, ...],
) -> Response:
    original = JointReportExport.model_validate_json(view.original)
    if current.original != view.original or len(revisions) > 21:
        raise ValueError("Language response differs from its original.")
    if view.saved is not None and view.saved.binding.language != language:
        raise ValueError("Language response differs from its saved revision.")
    reusable = original_has_language(original, language)
    saved = view.saved
    missing = (
        missing_reader_translations(
            saved.presentation,
            original.report.structured_facts,
            original.report.report_claims,
            original.critic_evidence,
        )
        if saved is not None
        else ()
    )
    availability = (
        ("partial" if missing else "complete")
        if saved is not None or reusable
        else "not_generated"
    )
    attempt = current.attempt
    state = attempt.progress if attempt is not None else "not_requested"
    retry = bool(
        attempt
        and (
            attempt.allows_explicit_retry
            or attempt.progress == "completed"
            and current.latest_complete is False
        )
    )
    blocker = current.blocking_attempt
    data = {
        "report_id": original.report.report_id,
        "language": language,
        "availability": availability,
        "source": "translation" if saved else "original" if reusable else None,
        "state": state,
        "attempt_id": str(attempt.attempt_id) if attempt else None,
        "current_revision": str(current.saved.attempt_id) if current.saved else None,
        "selected_revision": str(saved.attempt_id) if saved else None,
        "add_allowed": blocker is None and attempt is None and not reusable,
        "retry_allowed": blocker is None and retry,
        "retranslate_allowed": bool(
            blocker is None
            and attempt
            and attempt.progress == "completed"
            and not retry
        ),
        "blocked_by": (
            {
                "language": blocker.binding.language,
                "state": blocker.progress,
                "attempt_id": str(blocker.attempt_id),
            }
            if blocker
            else None
        ),
        "report": view.report.model_dump(mode="json") if saved or reusable else None,
        "revisions": [row.model_dump(mode="json") for row in revisions[:20]],
        "next_before": str(revisions[19].revision_id) if len(revisions) == 21 else None,
    }
    body = json.dumps(
        {"data": data, "warnings": [], "errors": []},
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(body) > MAX_DETAIL_RESPONSE_BYTES:
        raise ValueError("Language response is unavailable.")
    return Response(
        body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
    )
