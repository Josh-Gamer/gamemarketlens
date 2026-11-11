"""Language and revision selections through real auth, HTTP and PDF boundaries."""

from __future__ import annotations

import asyncio
import hashlib
import threading
from collections.abc import Callable
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_report_translation_runtime import (
    BffReportTranslationRuntime,
)
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.model import Publication, from_joint
from game_market_intel.research_reports.cost_provider import ProviderResponseMetadata
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.report_translation_record import (
    SavedReportTranslation,
    TranslationBinding,
)
from game_market_intel.research_reports.translation_attempt import TranslationAttempt
from game_market_intel.research_reports.translation_revision import (
    TranslationMode,
    TranslationRevision,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
    TranslationExecutionFailed,
    TranslationView,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from tools.verification.publication_fixtures import NOW

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import key as key
    from test_bff_report_pdf import saved_joint
    from test_bff_report_translation import TranslationMemory
    from test_bff_report_translation import declared_report as declared_report
    from test_report_language_versions import artifact
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.integration.test_bff_report_pdf import saved_joint
    from tests.integration.test_bff_report_translation import TranslationMemory
    from tests.integration.test_bff_report_translation import (
        declared_report as declared_report,
    )
    from tests.unit.test_report_language_versions import artifact


class LanguageMemory(TranslationMemory):
    def __init__(self) -> None:
        super().__init__()
        self.languages = LanguageService(self)

    async def build(
        self, transport: ProtocolTransport, **changes: Any
    ) -> BffReportHistoryRuntime:
        return await ReportMemory.build(
            self,
            transport,
            translation=BffReportTranslationRuntime(
                self.languages, self.client, language_versions=True
            ),
            **changes,
        )


class LanguageService(OwnedReportTranslationService):
    def __init__(self, memory: LanguageMemory) -> None:
        self.memory = memory
        self.versions: dict[ReportLanguage, list[SavedReportTranslation]] = {}
        self.attempts: dict[ReportLanguage, TranslationAttempt] = {}
        self.calls: list[tuple[ReportLanguage, TranslationMode, UUID | None]] = []
        self.fail = False

    def _original(self, owner: UUID, report_id: str) -> bytes:
        detail = self.memory.saved.get((owner, report_id))
        if detail is None or (owner, report_id) in self.memory.retired:
            raise PersistenceNotFoundError()
        return detail.report_json_bytes

    def read_language(
        self,
        owner: UUID,
        report_id: str,
        language: ReportLanguage,
        *,
        revision: UUID | None = None,
    ) -> TranslationView:
        raw = self._original(owner, report_id)
        rows = self.versions.get(language, [])
        saved = next(
            (row for row in reversed(rows) if revision in (None, row.attempt_id)), None
        )
        if revision is not None and saved is None:
            raise ValueError("Revision unavailable.")
        report = (
            saved.reader_view(owner, raw)
            if saved
            else JointReportExport.model_validate_json(raw)
        )
        attempt = self.attempts.get(language)
        return TranslationView(
            raw,
            report,
            attempt,
            saved,
            latest_complete=True
            if attempt and attempt.progress == "completed"
            else None,
        )

    def revisions(
        self,
        owner: UUID,
        report_id: str,
        language: ReportLanguage,
        *,
        before: UUID | None = None,
    ) -> tuple[TranslationRevision, ...]:
        self._original(owner, report_id)
        assert before is None
        return tuple(
            TranslationRevision(
                revision_id=row.attempt_id,
                created_at=NOW,
                completed_at=NOW,
                coverage=row.presentation.coverage,
                version=row.presentation.version,
            )
            for row in reversed(self.versions.get(language, []))
        )

    def execute(
        self,
        owner: UUID,
        report_id: str,
        *,
        client: OpenAIClient,
        prior_attempt: UUID | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        language: ReportLanguage | None = None,
        mode: TranslationMode | None = None,
    ) -> TranslationView:
        assert language is not None and mode is not None and not cancelled()
        view = self.read_language(owner, report_id, language)
        assert prior_attempt == (view.attempt.attempt_id if view.attempt else None)
        self.calls.append((language, mode, prior_attempt))
        attempt_id = UUID(int=100 + len(self.calls))
        saved = artifact(view.original, language).model_copy(
            update={
                "binding": TranslationBinding.for_original(
                    owner, view.original, language=language
                ),
                "attempt_id": attempt_id,
            }
        )
        payload = saved.artifact_bytes(owner=owner, canonical=view.original)
        receipt = TranslationAttempt(
            attempt_id=attempt_id,
            binding=saved.binding,
            created_at=NOW,
            updated_at=NOW,
            dispatched_at=NOW,
            settled_usd_nano=7,
            progress="failed_after_settlement" if self.fail else "completed",
            artifact_sha256=None if self.fail else hashlib.sha256(payload).hexdigest(),
        )
        self.attempts[language] = receipt
        if self.fail:
            raise TranslationExecutionFailed(receipt)
        self.versions.setdefault(language, []).append(saved)
        return self.read_language(owner, report_id, language)


@pytest.mark.parametrize("has_translation", [False, True])
def test_explicit_original_pdf_preserves_untranslated_saved_content(
    key: rsa.RSAPrivateKey,
    declared_report: JointReportExport,
    monkeypatch: pytest.MonkeyPatch,
    has_translation: bool,
) -> None:
    async def run() -> None:
        memory = LanguageMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner, saved_joint(owner, declared_report))
            path = f"{BASE}/{detail.report.report_id}"
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            if has_translation:
                saved = artifact(detail.report_json_bytes, "zh-CN")
                saved = saved.model_copy(
                    update={
                        "binding": TranslationBinding.for_original(
                            owner, detail.report_json_bytes, language="zh-CN"
                        )
                    }
                )
                memory.languages.versions["zh-CN"] = [saved]
            rendered: list[Publication] = []

            def render(
                self: PdfEngine,
                publication: Publication,
                cancelled: threading.Event,
                *,
                owner_user_id: UUID,
            ) -> bytes:
                assert owner_user_id == owner and not cancelled.is_set()
                rendered.append(publication)
                return b"%PDF-synthetic-original-selection"

            monkeypatch.setattr(PdfEngine, "render", render)
            denied = await client.post(
                path + "/pdf?view=original", headers=SAME_ORIGIN, json={}
            )
            assert denied.status_code == 403 and not rendered
            for query in (
                "view=original&language=zh-CN",
                "view=original&view=original",
                "view=%6Friginal",
            ):
                invalid = await client.post(
                    path + "/pdf?" + query, headers=headers, json={}
                )
                assert invalid.status_code == 400 and not rendered
            invalid_language = await client.get(
                path + "/translation?view=original", headers=SAME_ORIGIN
            )
            assert invalid_language.status_code == 400
            response = await client.post(
                path + "/pdf?view=original", headers=headers, json={}
            )
            assert response.status_code == 200 and len(rendered) == 1
            secure(response)
            expected = from_joint(detail.report_json_bytes, exported_at=NOW)
            assert rendered[0].canonical_sha256 == expected.canonical_sha256
            assert rendered[0].report_language is None
            assert rendered[0].sections == expected.sections
            assert (
                rendered[0].saved_evidence_url
                == f"https://app.example.test/reports/{detail.report.report_id}#evidence"
            )
            assert "-Original-" in response.headers["content-disposition"]
            reopened = await client.get(path, headers=SAME_ORIGIN)
            assert reopened.status_code == 200
            assert memory.saved[(owner, detail.report.report_id)] == detail
            assert memory.clients == memory.closed == len(memory.languages.calls) == 0
            _, other_csrf = await signed_in(client, provider, "synthetic-other-owner")
            isolated = await client.post(
                path + "/pdf?view=original",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": other_csrf},
                json={},
            )
            assert isolated.status_code == 404 and len(rendered) == 1
            assert memory.clients == 0

    asyncio.run(run())


def test_language_history_pdf_and_failure_retention(
    key: rsa.RSAPrivateKey,
    declared_report: JointReportExport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        memory = LanguageMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner, saved_joint(owner, declared_report))
            path = f"{BASE}/{detail.report.report_id}"
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            url = path + "/translation?language=zh-TW"
            unopened = await client.get(url, headers=SAME_ORIGIN)
            assert unopened.status_code == 200
            assert unopened.json()["data"]["availability"] == "not_generated"
            assert memory.clients == 0
            denied = await client.post(url, headers=SAME_ORIGIN, json={"mode": "add"})
            assert denied.status_code == 403 and memory.clients == 0
            added = await client.post(url, headers=headers, json={"mode": "add"})
            assert added.status_code == 200
            secure(added)
            first = added.json()["data"]["current_revision"]
            renewed = await client.post(
                url,
                headers=headers,
                json={"mode": "retranslate", "prior_attempt": first},
            )
            assert renewed.status_code == 200
            second = renewed.json()["data"]["current_revision"]
            assert first != second
            assert renewed.json()["data"]["retranslate_allowed"]
            old = await client.get(url + "&revision=" + first, headers=SAME_ORIGIN)
            assert old.status_code == 200
            assert old.json()["data"]["selected_revision"] == first
            assert old.json()["data"]["current_revision"] == second
            assert len(old.json()["data"]["revisions"]) == 2
            selected = memory.languages.versions["zh-TW"][0]
            rendered: list[Publication] = []

            def render(
                self: PdfEngine,
                publication: Publication,
                cancelled: threading.Event,
                *,
                owner_user_id: UUID,
            ) -> bytes:
                assert owner_user_id == owner and not cancelled.is_set()
                rendered.append(publication)
                return b"%PDF-synthetic-language-selection"

            monkeypatch.setattr(PdfEngine, "render", render)
            pdf = await client.post(
                path + "/pdf?language=zh-TW&revision=" + first,
                headers=headers,
                json={},
            )
            assert pdf.status_code == 200 and len(rendered) == 1
            assert rendered[0].report_language == selected.binding.language
            assert rendered[0].canonical_sha256 == selected.binding.canonical_sha256
            assert rendered[0].saved_evidence_url == (
                f"https://app.example.test/reports/{detail.report.report_id}"
                f"?language=zh-TW&revision={first}#evidence"
            )
            assert (
                "%E7%B9%81%E9%AB%94%E4%B8%AD%E6%96%87"
                in pdf.headers["content-disposition"]
            )
            assert memory.clients == memory.closed == 2
            memory.languages.fail = True
            failed = await client.post(
                url,
                headers=headers,
                json={"mode": "retranslate", "prior_attempt": second},
            )
            assert failed.status_code == 200
            data = failed.json()["data"]
            assert data["state"] == "failed_after_settlement"
            assert data["availability"] == "complete" and data["retry_allowed"]
            assert data["current_revision"] == data["selected_revision"] == second
            assert data["report"]["reader_language"] == "zh-TW"
            reopened = await client.get(url, headers=SAME_ORIGIN)
            assert reopened.content == failed.content
            assert memory.clients == memory.closed == len(memory.languages.calls) == 3
            await signed_in(client, provider, "synthetic-other-owner")
            inaccessible = await client.get(
                url + "&revision=" + first, headers=SAME_ORIGIN
            )
            assert inaccessible.status_code == 404
            assert inaccessible.json()["data"] is None
            assert memory.clients == 3

    asyncio.run(run())
