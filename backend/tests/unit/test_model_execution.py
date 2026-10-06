"""Remote termination requires exact identity, never a timeout or inferred usage."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import pytest

from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256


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


def test_known_response_id_cannot_be_substituted() -> None:
    assert (
        bound_observation(
            binding(), response("completed"), response_id="resp_other_operation"
        )
        is None
    )
