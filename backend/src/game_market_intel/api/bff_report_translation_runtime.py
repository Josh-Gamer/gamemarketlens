"""Request-owned model client for an independently saved report translation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from game_market_intel.api.request_diagnostics import diagnostic_provider_response
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
    TranslationView,
)


@dataclass(frozen=True, slots=True, repr=False)
class BffReportTranslationRuntime:
    service: OwnedReportTranslationService
    client_factory: Callable[[], OpenAIClient]

    def execute(
        self,
        owner: UUID,
        report_id: str,
        *,
        prior_attempt: UUID | None,
        cancelled: Callable[[], bool],
    ) -> TranslationView:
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
            )
        finally:
            close()
