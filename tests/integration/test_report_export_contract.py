import json
import re
from collections.abc import Iterable, Mapping
from typing import Any

import pytest
from pytest import MonkeyPatch

from game_market_intel.config import load_settings
from game_market_intel.examples import (
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.models import AnalysisResult

_EVIDENCE_ID_PATTERN = re.compile(r"(cmp|fb)-[0-9a-f]{12}")
_SECRET_KEY_MARKERS = (
    "api_key",
    "apikey",
    "token",
    "secret",
    "credential",
    "password",
    "raw_provider",
    "raw_response",
    "provider_payload",
)
_SECRET_VALUE_PATTERNS = (
    re.compile(r"(?<![A-Za-z])sk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"\.env", re.IGNORECASE),
)


def _run_example_contract(
    cli_id: str,
    monkeypatch: MonkeyPatch,
) -> tuple[AnalysisResult, dict[str, Any]]:
    monkeypatch.delenv("GMI_PROVIDER", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    result = run_example_pack_analysis(
        get_example_pack_by_cli_id(cli_id),
        settings=load_settings(env_file=None),
    )
    return result, json.loads(result.json_export)


def _assert_ordered(markdown: str, headings: Iterable[str]) -> None:
    positions = [markdown.index(heading) for heading in headings]
    assert positions == sorted(positions)


def _available_evidence_ids(payload: Mapping[str, Any]) -> set[str]:
    normalized_inputs = payload["normalized_inputs"]
    return {item["evidence_id"] for item in normalized_inputs["competitors"]} | {
        item["evidence_id"] for item in normalized_inputs["player_feedback"]
    }


def _assert_resolved_evidence_ids(
    evidence_ids: Iterable[str],
    available_ids: set[str],
) -> None:
    evidence_ids = tuple(evidence_ids)
    assert evidence_ids
    assert set(evidence_ids) <= available_ids
    assert all(
        _EVIDENCE_ID_PATTERN.fullmatch(evidence_id) for evidence_id in evidence_ids
    )


def _walk_keys(value: Any) -> Iterable[str]:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            yield str(key)
            yield from _walk_keys(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _walk_keys(nested)


def _assert_no_secret_bearing_fields(payload: Mapping[str, Any]) -> None:
    keys = {key.lower() for key in _walk_keys(payload)}
    for marker in _SECRET_KEY_MARKERS:
        assert not any(marker in key for key in keys)

    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    for pattern in _SECRET_VALUE_PATTERNS:
        assert pattern.search(serialized) is None


def _assert_markdown_report_contract(markdown: str, expected_title: str) -> None:
    assert markdown.startswith(f"# {expected_title} market intelligence brief\n")
    _assert_ordered(
        markdown,
        (
            "## Analysis trace",
            "## Project context (user-supplied)",
            "## Scope and limitations",
            "## Executive snapshot (analysis/inference)",
            "## Competitor comparison matrix",
            "## Mock cited competitor summary",
            "## Player feedback themes (analysis/inference)",
            "## Opportunities and risks (analysis/inference)",
            "## Recommendation candidates (analysis/inference)",
            "## Evidence audit / citation coverage map",
            "## Source register",
            "## Evidence register",
        ),
    )

    assert "Generated fully offline; no live research" in markdown
    assert "no live research or external API call was performed" in markdown
    assert "supplied project context for scoping the analysis" in markdown
    assert "not observed market facts or external research" in markdown
    assert (
        "deterministically derived from already validated analysis outputs and "
        "supporting evidence"
    ) in markdown
    assert (
        "not GTM strategy, localization advice, market sizing, or a guaranteed "
        "business recommendation"
    ) in markdown
    assert "deterministic analysis/inference from supplied evidence" in markdown
    assert (
        "not GTM strategy, localization advice, market sizing, or guaranteed "
        "business recommendations"
    ) in markdown
    assert "derived from already validated analysis outputs" in markdown
    assert "adds no new claims" in markdown
    assert "This register is derived from supplied source metadata" in markdown
    assert "not source credibility scoring" in markdown

    trace_section = markdown[
        markdown.index("## Analysis trace") : markdown.index(
            "## Project context (user-supplied)"
        )
    ]
    assert "- Generated:" in trace_section
    assert "- Provider: `mock`" in trace_section
    assert "- Model: `deterministic-mock-v1`" in trace_section
    assert "- Prompt contract: `mock-competitor-summary-v1`" in trace_section


def _assert_json_trace_contract(payload: Mapping[str, Any]) -> None:
    trace = payload["analysis_trace"]
    assert set(trace) == {
        "generated_at",
        "provider",
        "model",
        "prompt_version",
        "feedback_analyzer_version",
        "opportunity_risk_analyzer_version",
        "recommendation_candidate_analyzer_version",
        "executive_snapshot_analyzer_version",
    }
    assert trace["generated_at"] == payload["generated_at"]
    assert trace["provider"] == "mock"
    assert trace["model"] == "deterministic-mock-v1"
    assert trace["prompt_version"] == "mock-competitor-summary-v1"
    assert trace["feedback_analyzer_version"] == "deterministic-keyword-rules-v1"
    assert (
        trace["opportunity_risk_analyzer_version"]
        == "deterministic-opportunity-risk-rules-v1"
    )
    assert (
        trace["recommendation_candidate_analyzer_version"]
        == "deterministic-recommendation-candidate-rules-v1"
    )
    assert (
        trace["executive_snapshot_analyzer_version"]
        == "deterministic-executive-snapshot-v1"
    )


def _assert_json_evidence_boundaries(payload: Mapping[str, Any]) -> None:
    available_ids = _available_evidence_ids(payload)
    audit_rows = payload["evidence_audit"]

    assert audit_rows
    assert "Analysis trace" not in {row["analysis_output"] for row in audit_rows}
    assert "Source register" not in {row["analysis_output"] for row in audit_rows}
    for row in audit_rows:
        assert set(row) == {
            "analysis_output",
            "item",
            "evidence_scope",
            "resolved_evidence_ids",
        }
        assert (
            "analysis trace"
            not in " ".join(
                str(row[field])
                for field in ("analysis_output", "item", "evidence_scope")
            ).lower()
        )
        _assert_resolved_evidence_ids(row["resolved_evidence_ids"], available_ids)

    snapshot = payload["executive_snapshot"]
    assert snapshot["classification"] == "analysis/inference"
    assert snapshot["items"]
    for item in snapshot["items"]:
        _assert_resolved_evidence_ids(item["evidence_ids"], available_ids)

    recommendation_candidates = payload["recommendation_candidates"]
    assert recommendation_candidates
    for candidate in recommendation_candidates:
        assert candidate["classification"] == "analysis/inference"
        assert candidate["recommendation_type"].endswith("_candidate")
        _assert_resolved_evidence_ids(
            candidate["supporting_evidence_ids"],
            available_ids,
        )


def _assert_json_source_register_contract(
    result: AnalysisResult,
    payload: Mapping[str, Any],
) -> None:
    available_ids = _available_evidence_ids(payload)
    rows = payload["source_register"]

    assert rows == [row.model_dump(mode="json") for row in result.source_register]
    assert rows
    for row in rows:
        assert set(row) == {
            "source_label",
            "source_type",
            "source_url",
            "evidence_scope",
            "evidence_ids",
        }
        assert row["source_label"]
        assert row["evidence_scope"] in {
            "competitor evidence",
            "player-feedback evidence",
            "competitor + player-feedback evidence",
        }
        _assert_resolved_evidence_ids(row["evidence_ids"], available_ids)


def _assert_json_export_contract(
    result: AnalysisResult,
    payload: Mapping[str, Any],
) -> None:
    assert set(payload) == {
        "schema_version",
        "normalized_inputs",
        "competitor_summary",
        "player_feedback_themes",
        "opportunities_and_risks",
        "recommendation_candidates",
        "executive_snapshot",
        "evidence_audit",
        "source_register",
        "analysis_trace",
        "provider_metadata",
        "generated_at",
        "markdown",
    }
    assert payload["schema_version"] == "3c.2"
    assert payload["normalized_inputs"] == result.project.model_dump(mode="json")
    assert payload["normalized_inputs"]["competitors"]
    assert payload["normalized_inputs"]["player_feedback"]
    assert payload["markdown"] == result.markdown
    assert payload["provider_metadata"] == {
        "provider": "mock",
        "model": "deterministic-mock-v1",
        "prompt_version": "mock-competitor-summary-v1",
        "mode": "offline",
    }

    _assert_json_trace_contract(payload)
    _assert_json_evidence_boundaries(payload)
    _assert_json_source_register_contract(result, payload)
    _assert_no_secret_bearing_fields(payload)


@pytest.mark.parametrize(
    ("cli_id", "expected_title"),
    (
        ("hades", "Hades"),
        ("trails-first-chapter", "Trails in the Sky 1st Chapter"),
    ),
)
def test_example_pack_markdown_report_contract(
    cli_id: str,
    expected_title: str,
    monkeypatch: MonkeyPatch,
) -> None:
    result, _ = _run_example_contract(cli_id, monkeypatch)

    _assert_markdown_report_contract(result.markdown, expected_title)


@pytest.mark.parametrize("cli_id", ("hades", "trails-first-chapter"))
def test_example_pack_json_export_contract(
    cli_id: str,
    monkeypatch: MonkeyPatch,
) -> None:
    result, payload = _run_example_contract(cli_id, monkeypatch)

    _assert_json_export_contract(result, payload)
