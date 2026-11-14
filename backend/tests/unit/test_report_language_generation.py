"""Chosen report language is saved before independent translation."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_available_report import AvailableReportRequest
from game_market_intel.api.bff_direct_research_runtime import PreparedDirectReport
from game_market_intel.api.bff_joint_runtime import BffJointResearch
from game_market_intel.api.bff_report_continuation_models import (
    BffRegenerationRunRequest,
)
from game_market_intel.research_reports.joint_configuration import JointConfiguration
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.regeneration_descriptors import (
    regeneration_scope_sha256,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.joint_game_evidence import JointGameEvidenceService
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from tools.verification.publication_fixtures import canonical


def runtime(
    original: JointReportExport, *, private: bool = True
) -> tuple[BffJointResearch, AsyncMock]:
    selected = original.descriptor.scope
    generate = AsyncMock(return_value=original)
    # Structural doubles isolate the publication adapter, not source/DB admission.
    configuration = cast(
        JointConfiguration,
        SimpleNamespace(
            manifest_id=UUID(int=171),
            scope=selected,
            one_root=None,
            trial_window=SimpleNamespace(private_access=private),
        ),
    )
    admission = cast(
        JointSourceAdmission,
        SimpleNamespace(
            registry=lambda *_: SimpleNamespace(
                manifest=SimpleNamespace(scope=selected), grants={}
            )
        ),
    )
    return BffJointResearch(
        configuration,
        admission,
        cast(JointGameEvidenceService, SimpleNamespace(generate=generate)),
    ), generate


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW", None])
def test_requested_language_is_saved_with_original_before_translation(
    language: ReportLanguage | None,
) -> None:
    original = JointReportExport.model_validate_json(canonical("bilingual-no-image"))
    before = original.model_dump_json()
    adapter, generate = runtime(original)
    operation = cast(
        ResearchCostOperation,
        SimpleNamespace(
            owner=UUID(int=800), operation_id=UUID(int=173), root_window=None
        ),
    )
    prepared = asyncio.run(
        adapter.prepare(
            operation,
            cast(OpenAIClient, object()),
            "synthetic-model",
            report_language=language,
        )
    )
    assert isinstance(prepared, PreparedDirectReport)
    value = prepared.result.json_export
    assert isinstance(value, JointReportExport)
    assert value.descriptor.report_language == language
    assert value.presentation is None
    assert value.report == original.report and value.markdown == original.markdown
    assert original.model_dump_json() == before
    assert prepared.save_request.regeneration_descriptor == value.descriptor
    publication = prepare_automatic_report_publication(prepared.save_request)
    assert publication.scope_sha256 == regeneration_scope_sha256(value.descriptor)
    generate.assert_awaited_once()
    if language is None:
        assert value.model_dump_json() == before
    else:
        assert publication.scope_sha256 != regeneration_scope_sha256(
            original.descriptor
        )


def test_historical_execution_rejects_language_before_research() -> None:
    original = JointReportExport.model_validate_json(canonical("bilingual-no-image"))
    adapter, generate = runtime(original, private=False)
    operation = cast(
        ResearchCostOperation,
        SimpleNamespace(
            owner=UUID(int=800), operation_id=UUID(int=173), root_window=None
        ),
    )
    with pytest.raises(JointStop, match="identity_admission"):
        asyncio.run(
            adapter.prepare(
                operation,
                cast(OpenAIClient, object()),
                "synthetic-model",
                report_language="zh-CN",
            )
        )
    generate.assert_not_awaited()


@pytest.mark.parametrize("bad", ["zh", "fr", "EN", "", 1, True, {}, ["en"]])
def test_request_language_is_closed_and_not_a_search_language(bad: object) -> None:
    original = JointReportExport.model_validate_json(canonical("bilingual-no-image"))
    selection = selection_for_scope(original.descriptor.scope)
    with pytest.raises(ValidationError):
        AvailableReportRequest.model_validate_json(
            AvailableReportRequest(selection=selection).model_dump_json()[:-1]
            + ', "report_language": '
            + json.dumps(bad)
            + "}"
        )


def test_same_scope_request_cannot_override_saved_language() -> None:
    with pytest.raises(ValidationError):
        BffRegenerationRunRequest.model_validate(
            {"regeneration_intent_id": "A" * 43, "report_language": "zh-TW"}
        )
