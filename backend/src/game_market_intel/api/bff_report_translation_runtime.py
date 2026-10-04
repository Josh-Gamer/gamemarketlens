"""Request-owned model client for an independently saved report translation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from game_market_intel.api.request_diagnostics import diagnostic_provider_response
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.translation_revision import TranslationMode
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
    TranslationView,
)


@dataclass(frozen=True, slots=True, repr=False)
class BffReportTranslationRuntime:
    service: OwnedReportTranslationService
    client_factory: Callable[[], OpenAIClient]
    language_versions: bool = False

    def read(
        self,
        owner: UUID,
        report_id: str,
        *,
        language: ReportLanguage | None = None,
        revision: UUID | None = None,
    ) -> TranslationView:
        if language is not None:
            if not self.language_versions:
                raise RuntimeError("Language versions are unavailable.")
            return self.service.read_language(
                owner, report_id, language, revision=revision
            )
        return (
            self.service.read_initial(owner, report_id)
            if self.language_versions
            else self.service.read(owner, report_id)
        )

    def execute(
        self,
        owner: UUID,
        report_id: str,
        *,
        prior_attempt: UUID | None,
        cancelled: Callable[[], bool],
        language: ReportLanguage | None = None,
        mode: TranslationMode | None = None,
    ) -> TranslationView:
        if cancelled():
            raise RuntimeError("Translation request was cancelled.")
        if self.language_versions:
            initial = self.read(owner, report_id, language=language)
            if initial.blocking_attempt is not None:
                raise RuntimeError("A report translation is already pending.")
            if language is None:
                language = initial.report.descriptor.report_language or "en"
                mode = "retry" if prior_attempt is not None else "add"
            if (
                mode == "add"
                and prior_attempt is None
                and initial.attempt is None
                and original_has_language(initial.report, language)
            ):
                return initial
        elif language is not None or mode is not None:
            raise RuntimeError("Language versions are unavailable.")
        client = self.client_factory()
        close = getattr(client, "close", None)
        if not callable(close):
            raise RuntimeError("Translation model cleanup is unavailable.")
        try:
            return self.service.execute(
                owner,
                report_id,
                client=client,
                prior_attempt=prior_attempt,
                cancelled=cancelled,
                on_response=diagnostic_provider_response,
                language=language,
                mode=mode,
            )
        finally:
            close()
