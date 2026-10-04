"""Finite selectors, truthful coverage, and saved-language PDF projections."""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pypdf import PdfReader

from game_market_intel.api.bff_http_common import RejectedRequest
from game_market_intel.api.bff_report_languages import (
    language_response,
    parse_mode,
    parse_selection,
)
from game_market_intel.api.bff_report_translation_runtime import (
    BffReportTranslationRuntime,
)
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.publication.translation import translation_label
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.translation_attempt import TranslationAttempt
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
    TranslationView,
)
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.publication_fixtures import NOW, canonical

if TYPE_CHECKING:
    from test_joint_source_matrix import run_fixture
    from test_report_language_versions import ATTEMPT, OWNER, artifact
else:
    from tests.unit.test_joint_source_matrix import run_fixture
    from tests.unit.test_report_language_versions import ATTEMPT, OWNER, artifact


@pytest.fixture(scope="module")
def original_bytes() -> bytes:
    return canonical("bilingual-no-image")


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_canonical_language_revision_and_history_queries(
    language: ReportLanguage,
) -> None:
    base = f"language={language}".encode()
    assert parse_selection(base, history=False).language == language
    assert (
        parse_selection(base + f"&revision={ATTEMPT}".encode(), history=False).revision
        == ATTEMPT
    )
    assert (
        parse_selection(base + f"&before={ATTEMPT}".encode(), history=True).before
        == ATTEMPT
    )
    with pytest.raises(RejectedRequest):
        parse_selection(base + f"&before={ATTEMPT}".encode(), history=False)


@pytest.mark.parametrize(
    "query",
    [
        b"",
        b"language=fr",
        b"language=zh-cn",
        b"language=%65n",
        b"language=en&language=en",
        b"language=en&revision=",
        b"revision=11111111-1111-4111-8111-111111111111&language=en",
        b"language=en&revision=00000000-0000-0000-0000-000000000000",
        b"language=en&revision=ABCDEFAB-1111-4111-8111-111111111111",
        b"language=en&revision=11111111111141118111111111111111",
        b"language=en&before=11111111-1111-4111-8111-111111111111&mode=add",
        b"language=\xff",
    ],
)
def test_noncanonical_selector_is_rejected(query: bytes) -> None:
    with pytest.raises(RejectedRequest):
        parse_selection(query, history=True)


@pytest.mark.parametrize("mode", [None, "", "refresh", "ADD"])
def test_unknown_translation_action_is_rejected(mode: str | None) -> None:
    with pytest.raises(RejectedRequest):
        parse_mode(mode)


def test_failure_does_not_hide_old_complete_version(original_bytes: bytes) -> None:
    saved = artifact(original_bytes, "zh-CN")
    failed = TranslationAttempt(
        attempt_id=UUID(int=77),
        binding=saved.binding,
        created_at=NOW,
        updated_at=NOW,
        progress="failed_after_settlement",
        dispatched_at=NOW,
        settled_usd_nano=7,
    )
    view = TranslationView(
        original_bytes, saved.reader_view(OWNER, original_bytes), failed, saved
    )
    result = language_response(view, "zh-CN", view, ())
    data = json.loads(bytes(result.body))["data"]
    assert data["availability"] == "complete"
    assert data["state"] == "failed_after_settlement"
    assert data["current_revision"] == data["selected_revision"] == str(ATTEMPT)
    assert data["attempt_id"] == str(failed.attempt_id)
    assert data["retry_allowed"] and not data["retranslate_allowed"]
    assert data["report"]["presentation"] == saved.presentation.model_dump(mode="json")
    assert result.headers["cache-control"] == "no-store"


def test_other_language_unknown_blocks_actions_but_preserves_reader(
    original_bytes: bytes,
) -> None:
    saved = artifact(original_bytes, "zh-CN")
    other = artifact(original_bytes, "zh-TW")
    blocker = TranslationAttempt(
        attempt_id=UUID(int=78),
        binding=other.binding,
        created_at=NOW,
        updated_at=NOW,
        progress="uncertain",
        dispatched_at=NOW,
    )
    view = TranslationView(
        original_bytes,
        saved.reader_view(OWNER, original_bytes),
        None,
        saved,
        blocking_attempt=blocker,
    )
    data = json.loads(bytes(language_response(view, "zh-CN", view, ()).body))["data"]
    assert data["availability"] == "complete" and data["report"] is not None
    assert not any(
        data[key] for key in ("add_allowed", "retry_allowed", "retranslate_allowed")
    )
    assert data["blocked_by"] == {
        "language": "zh-TW",
        "state": "uncertain",
        "attempt_id": str(blocker.attempt_id),
    }


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_pdf_uses_target_without_changing_original(
    original_bytes: bytes, language: ReportLanguage, tmp_path: Path
) -> None:
    saved = artifact(original_bytes, language)
    publication = from_joint(
        original_bytes,
        exported_at=NOW,
        presentation=saved.presentation,
        reader_language=language,
    )
    assert publication.report_language == language
    assert publication.canonical_sha256 == hashlib.sha256(original_bytes).hexdigest()
    assert any(
        block.original_reference
        for section in publication.sections
        for block in section.blocks
    )
    data = render_pdf(publication)
    path = tmp_path / f"selected-{language}.pdf"
    path.write_bytes(data)
    reader = PdfReader(io.BytesIO(path.read_bytes()))
    text = "".join("".join(page.extract_text().split()) for page in reader.pages)
    for key in ("original", "return", "notice"):
        assert "".join(translation_label(language, key).split()) in text
    for section in publication.sections:
        assert "".join(section.title.split()) in text
    for fact in publication.facts:
        assert "".join(fact.text.split()) in text
    page_ids = {
        page.indirect_reference.idnum
        for page in reader.pages
        if page.indirect_reference is not None
    }
    destinations = [
        annotation.get_object()["/Dest"]
        for page in reader.pages
        for annotation in page.get("/Annots", [])
        if "/Dest" in annotation.get_object()
    ]
    assert destinations
    assert all(destination[0].idnum in page_ids for destination in destinations)
    with pytest.raises(ValueError, match="differs"):
        from_joint(
            original_bytes,
            exported_at=NOW,
            presentation=saved.presentation,
            reader_language="en" if language != "en" else "zh-CN",
        )


def test_original_reuse_has_no_model_client_or_attempt() -> None:
    value, _, _ = run_fixture(JointFixtures(), ("itad",))
    assert isinstance(value, JointReportExport)
    confirmed: JointReportExport = value
    raw = value.model_dump_json().encode()
    view = TranslationView(raw, value, None, None)

    class ReadOnlyService(OwnedReportTranslationService):
        def __init__(self) -> None:
            pass

        def read_language(
            self,
            owner: UUID,
            report_id: str,
            language: ReportLanguage,
            *,
            revision: UUID | None = None,
        ) -> TranslationView:
            assert owner == OWNER and report_id == confirmed.report.report_id
            assert revision is None and original_has_language(confirmed, language)
            return view

    def prohibited_client() -> OpenAIClient:
        raise AssertionError("Reusing saved text cannot construct a model client.")

    runtime = BffReportTranslationRuntime(
        ReadOnlyService(), prohibited_client, language_versions=True
    )
    for language in ("en", "zh-CN", "zh-TW"):
        selected = parse_selection(f"language={language}".encode(), history=False)
        assert (
            runtime.execute(
                OWNER,
                value.report.report_id,
                prior_attempt=None,
                cancelled=lambda: False,
                language=selected.language,
                mode="add",
            )
            == view
        )
    with pytest.raises(RuntimeError, match="cancelled"):
        runtime.execute(
            OWNER,
            value.report.report_id,
            prior_attempt=None,
            cancelled=lambda: True,
            language="en",
            mode="add",
        )


def test_unknown_or_mixed_original_is_not_complete(original_bytes: bytes) -> None:
    value = JointReportExport.model_validate_json(original_bytes)
    languages: tuple[ReportLanguage, ...] = ("en", "zh-CN", "zh-TW")
    assert all(not original_has_language(value, language) for language in languages)
    view = TranslationView(original_bytes, value, None, None)
    data = json.loads(bytes(language_response(view, "en", view, ()).body))["data"]
    assert data["availability"] == "not_generated" and data["report"] is None
    assert data["add_allowed"] and data["source"] is None
    saved = artifact(original_bytes, "zh-TW")
    with pytest.raises(ValueError, match="saved revision"):
        language_response(replace(view, saved=saved), "en", view, ())
