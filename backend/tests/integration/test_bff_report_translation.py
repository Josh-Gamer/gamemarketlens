"""Real HTTP/auth/PDF boundaries with an explicitly fake translation service."""

from __future__ import annotations

import asyncio
import hashlib
import json
import threading
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_report_translation_runtime import (
    BffReportTranslationRuntime,
)
from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.model import Publication
from game_market_intel.research_reports.cost_provider import ProviderResponseMetadata
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
    translation_sources,
)
from game_market_intel.research_reports.report_translation_record import (
    SavedReportTranslation,
    TranslationBinding,
)
from game_market_intel.research_reports.translation_attempt import TranslationAttempt
from game_market_intel.research_reports.translation_revision import TranslationMode
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
    TranslationExecutionFailed,
    TranslationView,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from tools.verification.publication_fixtures import NOW, canonical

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


@pytest.fixture(scope="module")
def declared_report() -> JointReportExport:
    value = JointReportExport.model_validate_json(canonical("bilingual-no-image"))
    return JointReportExport.model_validate_json(
        value.model_copy(
            update={
                "descriptor": value.descriptor.model_copy(
                    update={"report_language": "zh-CN"}
                )
            }
        ).model_dump_json()
    )


class TranslationMemory(ReportMemory):
    def __init__(self) -> None:
        super().__init__()
        self.translation = FakeTranslation(self)
        self.clients = 0
        self.closed = 0
        self.after_execute: Callable[[], None] = lambda: None

    def client(self) -> OpenAIClient:
        self.clients += 1
        memory = self

        class Client:
            def close(self) -> None:
                memory.closed += 1

        return cast(OpenAIClient, Client())

    async def build(
        self, transport: ProtocolTransport, **changes: Any
    ) -> BffReportHistoryRuntime:
        return await super().build(
            transport,
            translation=BffReportTranslationRuntime(self.translation, self.client),
            **changes,
        )


class FakeTranslation(OwnedReportTranslationService):
    def __init__(self, memory: TranslationMemory) -> None:
        self.memory = memory
        self.saved: SavedReportTranslation | None = None
        self.receipt: TranslationAttempt | None = None
        self.calls = 0

    def read(self, owner: UUID, report_id: str) -> TranslationView:
        if (owner, report_id) in self.memory.retired:
            raise PersistenceNotFoundError()
        detail = self.memory.saved.get((owner, report_id))
        if detail is None:
            raise PersistenceNotFoundError()
        raw = detail.report_json_bytes
        report = (
            self.saved.reader_view(owner, raw)
            if self.saved
            else JointReportExport.model_validate_json(raw)
        )
        return TranslationView(raw, report, self.receipt, self.saved)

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
        assert language is None and mode is None
        assert self.memory.active == 0 and not cancelled()
        assert prior_attempt is None
        assert on_response is not None
        on_response(
            ProviderResponseMetadata("translation", "resp_synthetic", None, True, True)
        )
        self.calls += 1
        view = self.read(owner, report_id)
        units = translation_sources(
            view.report.report.structured_facts,
            view.report.report.report_claims,
            view.report.critic_evidence,
        )
        binding = TranslationBinding.for_original(owner, view.original)
        self.saved = SavedReportTranslation(
            binding=binding,
            attempt_id=UUID(int=111),
            completed_at=NOW,
            model="synthetic",
            policy_version="synthetic.translation-v1",
            presentation=JointReportPresentation(
                language="zh-CN",
                translations=tuple(
                    ReportTranslation(
                        unit_id=unit.unit_id,
                        original_sha256=unit.sha256,
                        text="合成译文：" + unit.original,
                    )
                    for unit in units
                    if unit.model_eligible
                ),
                untranslated_unit_ids=tuple(
                    unit.unit_id for unit in units if not unit.model_eligible
                ),
                coverage="partial"
                if any(not unit.model_eligible for unit in units)
                else "complete",
            ),
        )
        payload = self.saved.artifact_bytes(owner=owner, canonical=view.original)
        self.receipt = TranslationAttempt(
            attempt_id=self.saved.attempt_id,
            binding=binding,
            created_at=NOW,
            updated_at=NOW,
            progress="completed",
            dispatched_at=NOW,
            settled_usd_nano=7,
            artifact_sha256=hashlib.sha256(payload).hexdigest(),
        )
        completed = self.read(owner, report_id)
        self.memory.after_execute()
        return completed


def test_explicit_translation_reopen_pdf_and_original_downloads(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    declared_report: JointReportExport,
) -> None:
    async def run() -> None:
        memory = TranslationMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner, saved_joint(owner, declared_report))
            path = f"{BASE}/{detail.report.report_id}"
            pending = await client.get(path + "/translation", headers=SAME_ORIGIN)
            assert (
                pending.status_code == 200
                and pending.json()["data"]["state"] == "pending"
            )
            assert memory.clients == memory.translation.calls == 0
            denied = await client.post(
                path + "/translation", headers=SAME_ORIGIN, json={}
            )
            assert denied.status_code == 403 and memory.clients == 0
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            translated = await client.post(
                path + "/translation", headers=headers, json={}
            )
            assert translated.status_code == 200, translated.text[:100]
            secure(translated)
            data = translated.json()["data"]
            assert data["state"] == "completed" and not data["retry_allowed"]
            assert data["language"] == "zh-CN"
            assert "owner_user_id" not in data and "policy" not in data
            assert data["report"]["presentation"]["translations"]
            assert memory.clients == memory.closed == memory.translation.calls == 1
            reopened = await client.get(path + "/translation", headers=SAME_ORIGIN)
            assert reopened.content == translated.content
            assert memory.clients == 1

            def render(
                self: PdfEngine,
                publication: Publication,
                cancelled: threading.Event,
                *,
                owner_user_id: UUID,
            ) -> bytes:
                assert owner_user_id == owner and not cancelled.is_set()
                assert (
                    publication.canonical_sha256
                    == hashlib.sha256(detail.report_json_bytes).hexdigest()
                )
                assert publication.report_language == "zh-CN"
                assert any(
                    block.original_reference
                    for section in publication.sections
                    for block in section.blocks
                )
                return b"%PDF-synthetic-projection"

            monkeypatch.setattr(PdfEngine, "render", render)
            pdf = await client.post(path + "/pdf", headers=headers, json={})
            assert pdf.status_code == 200
            assert (
                "%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87"
                in pdf.headers["Content-Disposition"]
            )
            assert memory.clients == 1
            for kind, expected in (
                ("json", detail.report_json_bytes),
                ("markdown", detail.report_markdown_bytes),
            ):
                original = await client.get(
                    path + "/artifacts/" + kind, headers=SAME_ORIGIN
                )
                assert original.content == expected
            await signed_in(client, provider, "synthetic-b")
            denied = await client.get(path + "/translation", headers=SAME_ORIGIN)
            assert denied.status_code == 404 and memory.clients == 1

    asyncio.run(run())


def test_failed_translation_emits_safe_reason_without_replay(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    declared_report: JointReportExport,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class DiagnosedMemory(TranslationMemory):
        def app_for(self, transport: ProtocolTransport) -> FastAPI:
            app = super().app_for(transport)
            app.add_middleware(RequestDiagnostics)
            return app

    async def run() -> None:
        memory = DiagnosedMemory()
        provider = ProtocolTransport(key, memory)

        def fail(
            owner: UUID,
            report_id: str,
            **kwargs: Any,
        ) -> TranslationView:
            memory.translation.calls += 1
            view = memory.translation.read(owner, report_id)
            memory.translation.receipt = TranslationAttempt(
                attempt_id=UUID(int=111),
                binding=TranslationBinding.for_original(owner, view.original),
                created_at=NOW,
                updated_at=NOW,
                progress="failed_after_settlement",
                dispatched_at=NOW,
                settled_usd_nano=7,
            )
            try:
                raise ValueError("Translation changed a numeric source anchor.")
            except ValueError:
                raise TranslationExecutionFailed(memory.translation.receipt) from None

        monkeypatch.setattr(memory.translation, "execute", fail)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner, saved_joint(owner, declared_report))
            path = f"{BASE}/{detail.report.report_id}"
            failed = await client.post(
                path + "/translation",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                json={},
            )
            assert failed.status_code == 200
            secure(failed)
            data = failed.json()["data"]
            assert data["state"] == "failed_after_settlement"
            assert data["retry_allowed"] is True and data["report"] is None
            reopened = await client.get(path + "/translation", headers=SAME_ORIGIN)
            assert reopened.content == failed.content
            original = await client.get(path + "/artifacts/json", headers=SAME_ORIGIN)
            assert original.content == detail.report_json_bytes
            assert memory.clients == memory.closed == memory.translation.calls == 1
            assert memory.translation.saved is None

    asyncio.run(run())
    events = [
        json.loads(line)
        for line in capsys.readouterr().err.splitlines()
        if line.startswith("{")
    ]
    failures = [row for row in events if row.get("event") == "translation_failed"]
    assert len(failures) == 1
    assert failures[0]["reason"] == "numeric_anchor"
    assert failures[0]["progress"] == "failed_after_settlement"
    assert failures[0]["operation"] == "report_translation"
    assert all(
        key not in failures[0]
        for key in ("message", "traceback", "report_id", "owner_user_id", "input")
    )


@pytest.mark.parametrize("action", ["revoke", "delete", "credential"])
def test_translation_is_not_released_after_access_changes(
    key: rsa.RSAPrivateKey, action: str, declared_report: JointReportExport
) -> None:
    async def run() -> None:
        memory = TranslationMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner, saved_joint(owner, declared_report))

            def invalidate() -> None:
                if action == "delete":
                    memory.retired.add((owner, detail.report.report_id))
                else:
                    for record in memory.rows.values():
                        if action == "revoke":
                            record.projection = replace(
                                record.projection, revoked_at=memory.now
                            )
                        else:
                            record.digest = b"n" * 32

            memory.after_execute = invalidate
            response = await client.post(
                f"{BASE}/{detail.report.report_id}/translation",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                json={},
            )
            assert response.status_code in (401, 404)
            assert response.json()["data"] is None
            assert memory.clients == memory.closed == memory.translation.calls == 1

    asyncio.run(run())


@pytest.mark.parametrize(
    "body",
    [
        '{"owner_id":"injected"}',
        '{"prior_attempt":"bad"}',
        '{"prior_attempt":"00000000-0000-0000-0000-00000000000A"}',
        '{"prior_attempt":null,"prior_attempt":null}',
        "[]",
    ],
)
def test_bad_translation_input_cannot_create_model_client(
    key: rsa.RSAPrivateKey, body: str, declared_report: JointReportExport
) -> None:
    async def run() -> None:
        memory = TranslationMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner, saved_joint(owner, declared_report))
            response = await client.post(
                f"{BASE}/{detail.report.report_id}/translation",
                headers={
                    **SAME_ORIGIN,
                    "X-GMI-CSRF": csrf,
                    "Content-Type": "application/json",
                },
                content=body,
            )
            assert response.status_code == 400
            assert memory.clients == memory.translation.calls == 0

    asyncio.run(run())
