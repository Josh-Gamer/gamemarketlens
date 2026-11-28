"""Remote termination requires exact identity, never a timeout or inferred usage."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.storage.postgresql import model_execution as repository


def binding() -> ModelRequestBinding:
    return ModelRequestBinding(
        operation_id=UUID(int=37),
        stage="extraction",
        model="synthetic-model",
        request_sha256="a" * 64,
    )


def response(status: str) -> dict[str, Any]:
    request = binding()
    return {
        "id": "resp_synthetic_execution",
        "model": request.model,
        "status": status,
        "metadata": {
            "gml_operation_id": str(request.operation_id),
            "gml_stage": request.stage,
            "gml_request_sha256": request.request_sha256,
        },
        "usage": None,
        "output": "PRIVATE SYNTHETIC RESULT",
    }


@pytest.mark.parametrize(
    ("status", "terminal"),
    [
        ("queued", False),
        ("in_progress", False),
        ("completed", True),
        ("failed", True),
        ("incomplete", True),
        ("cancelled", True),
    ],
)
def test_remote_status_is_independent_of_usage(status: str, terminal: bool) -> None:
    raw = response(status)
    result = bound_observation(binding(), raw)
    assert result is not None and result.terminal is terminal
    assert result.response_sha256 == canonical_sha256(raw)
    assert result.binding == binding()
    assert "PRIVATE" not in result.model_dump_json()
    assert "usage" not in result.model_dump()
    assert "output" not in result.model_dump()


@pytest.mark.parametrize(
    "fault",
    ["none", "timeout", "id", "status", "model", "operation", "stage", "hash", "extra"],
)
def test_unbound_or_unknown_response_is_not_terminal_evidence(fault: str) -> None:
    raw: Any = response("completed")
    if fault == "none":
        raw = None
    elif fault == "timeout":
        raw = TimeoutError("Synthetic timeout")
    elif fault in {"id", "status", "model"}:
        raw[fault] = "unknown"
    elif fault == "operation":
        raw["metadata"]["gml_operation_id"] = str(UUID(int=38))
    elif fault == "stage":
        raw["metadata"]["gml_stage"] = "translation"
    elif fault == "hash":
        raw["metadata"]["gml_request_sha256"] = "b" * 64
    else:
        raw["metadata"]["unreviewed"] = "synthetic"
    assert bound_observation(binding(), raw) is None


@pytest.mark.parametrize(
    ("catalog", "stores_interruption"),
    [
        ("gml-security-v68-historical-search", False),
        ("gml-security-v69-report-stage-recovery", True),
        ("gml-security-v70-verified-official-sites", True),
        ("gml-security-v71-request-site-refresh", True),
        ("gml-security-v72-market-differences", True),
        ("gml-security-v74-paired-report-trial", True),
        ("gml-security-v75-price-refresh", True),
        ("gml-security-v76-paired-followup", True),
        ("gml-security-v77-eligible-price-refresh", True),
        ("gml-security-v78-site-claim-binding", True),
        ("gml-security-v79-late-usage-wait", True),
        ("gml-security-v80-closed-source-fees", True),
        ("gml-security-v81-event-reservation", True),
        ("gml-security-v82-post-review-study", True),
        ("gml-security-v83-saved-quality-study", True),
        ("gml-security-v84-reader-final-study", True),
        ("gml-security-v73-quality-study", True),
    ],
)
def test_truncated_event_receipt_matches_admitted_schema(
    catalog: str, stores_interruption: bool
) -> None:
    request = binding().model_copy(update={"stage": "synthesis"})
    wire = response("incomplete")
    wire["metadata"]["gml_stage"] = "synthesis"
    wire["incomplete_details"] = {"reason": "max_output_tokens"}
    receipt = bound_observation(request, wire, event_review=True)
    assert receipt is not None and receipt.review_interruption == "max_output_tokens"
    session = Mock(spec=Session)
    session.execute.return_value.scalar_one.return_value = True
    store = repository.PostgresqlModelExecutionRepository(session, UUID(int=1), Mock())
    with patch.object(repository, "admit_product_transaction", return_value=catalog):
        store.record("news", request, receipt)
    stored = json.loads(session.execute.call_args.args[1]["observation"])
    if stores_interruption:
        assert stored.pop("review_interruption") == "max_output_tokens"
    assert stored == receipt.model_dump(mode="json", exclude={"review_interruption"})


def test_known_response_id_cannot_be_substituted() -> None:
    assert (
        bound_observation(
            binding(), response("completed"), response_id="resp_other_operation"
        )
        is None
    )
