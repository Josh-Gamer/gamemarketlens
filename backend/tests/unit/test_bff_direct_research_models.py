"""Closed public fields, capture truthfulness and exact serialization budgets."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import ValidationError

from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.api.bff_direct_research_models import (
    CAPTURE_STATUSES,
    MAX_ERROR_RESPONSE_BYTES,
    MAX_GENERATION_RESPONSE_BYTES,
    DirectFamily,
    HistoryCapture,
    ResearchEnvelope,
    ResearchError,
    ResearchWarning,
    capture_envelope,
    encode_envelope,
    validate_capture_budgets,
    validate_direct_result,
)
from game_market_intel.api.bff_direct_research_runtime import (
    PreparedDirectReport,
    build_direct_research_runtime,
)
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_runtime import (
        FAMILIES,
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
        selected_request,
    )
    from test_bff_report_history_api import ReportMemory
else:
    from tests.unit.test_bff_direct_research_runtime import (
        FAMILIES,
        ProtocolTransport,
        ReportMemory,
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
        selected_request,
    )

FIELDS = {
    "igdb": {
        "operation",
        "research_source",
        "rendered_markdown",
        "json_export",
        "run_metadata",
    },
    "wikidata": {
        "operation",
        "research_source",
        "rendered_markdown",
        "json_export",
        "run_metadata",
    },
    "combined": {"operation", "rendered_markdown", "json_export", "run_metadata"},
    "steam": {
        "operation",
        "research_sources",
        "coverage",
        "rendered_markdown",
        "json_export",
        "run_metadata",
    },
    "feedback": {
        "operation",
        "research_sources",
        "coverage",
        "rendered_markdown",
        "json_export",
        "run_metadata",
    },
}


@pytest.mark.parametrize("family", FAMILIES)
def test_real_public_fields_and_every_capture_envelope(family: DirectFamily) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(
            rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
        )
        history = await memory.build(provider)
        runtime = build_direct_research_runtime(
            history, **research_dependencies(SyntheticSources(), SyntheticModel())
        )
        try:
            request = validate_json_body(
                json.dumps(selected_request(family, language="zh-Hans")).encode(),
                family,
            )
            assert not isinstance(request, GameIdentityMatchResolveRequest)
            prepared = await runtime.generate(family, request, owner=UUID(int=9876))
            assert isinstance(prepared, PreparedDirectReport)
            data = prepared.result.model_dump(mode="json")
            assert set(data) == FIELDS[family]
            validate_capture_budgets(prepared.result, prepared.warnings)
            for status in CAPTURE_STATUSES:
                envelope = capture_envelope(prepared.result, prepared.warnings, status)
                body = encode_envelope(envelope, MAX_GENERATION_RESPONSE_BYTES)
                actual = json.loads(body)
                capture = actual["data"]["history_capture"]
                assert set(capture) == {"status", "report_id", "detail_path"}
                assert (capture["detail_path"] is not None) == (status == "saved")
                assert actual["data"]["result"] == data and actual["errors"] == []
                assert len(body) < MAX_GENERATION_RESPONSE_BYTES
                assert encode_envelope(envelope, len(body)) == body
                with pytest.raises(ValueError):
                    encode_envelope(envelope, len(body) - 1)
            for field in ("owner", "descriptor", "raw_reviews", "credentials"):
                with pytest.raises(ValueError):
                    validate_direct_result({**data, field: "private"}, family)
            # Escaping expands on-wire bytes; the encoder checks those actual bytes.
            for text in ('\\"\x00', "中文\U0001f3ae"):
                escaped_data: dict[str, Any] = {
                    **data,
                    "rendered_markdown": text * 1000,
                }
                result = validate_direct_result(escaped_data, family)
                envelope = capture_envelope(result, (), "commit_uncertain")
                encoded = encode_envelope(envelope, MAX_GENERATION_RESPONSE_BYTES)
                assert (
                    json.loads(encoded)["data"]["result"]["rendered_markdown"]
                    == text * 1000
                )
                assert len(encoded) > len(text.encode()) * 1000
            with pytest.raises(ValueError):
                validate_direct_result(
                    {**data, "rendered_markdown": "x" * 1_048_577}, family
                )
        finally:
            await runtime.aclose()
            await history.aclose()

    asyncio.run(run())


@pytest.mark.parametrize("status", CAPTURE_STATUSES)
def test_capture_detail_path_cannot_overclaim(status: str) -> None:
    identifier = "report-0123456789ab"
    wrong = None if status == "saved" else "/api/v1/reports/" + identifier
    with pytest.raises(ValidationError):
        HistoryCapture.model_validate(
            {"status": status, "report_id": identifier, "detail_path": wrong}
        )


def test_errors_and_warnings_are_closed_and_safe() -> None:
    with pytest.raises(ValidationError):
        ResearchWarning(code="save_unavailable", message="SQL private value")
    with pytest.raises(ValidationError):
        ResearchError.model_validate(
            {"code": "service_unavailable", "message": "private"}
        )
    body = encode_envelope(
        ResearchEnvelope(
            data=None, errors=(ResearchError(code="service_unavailable"),)
        ),
        MAX_ERROR_RESPONSE_BYTES,
    )
    assert len(body) < 16384 and b"private" not in body
