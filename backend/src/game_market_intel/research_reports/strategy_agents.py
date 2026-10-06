"""Two bounded Responses stages over source-permitted evidence, no agent tools."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from importlib.resources import files
from uuid import UUID

from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    _parse,
)
from game_market_intel.research_reports.strategy_contract import (
    StrategyArtifact,
    StrategyBundle,
    StrategyReviewContent,
    StrategyRoleReceipt,
    StrategySynthesisContent,
    fingerprint,
)
from game_market_intel.research_reports.strategy_figures import SavedStrategy, figures


def _prompt(name: str) -> str:
    return (
        files("game_market_intel.research_reports.providers")
        .joinpath("prompts", name + "_v1.txt")
        .read_text(encoding="utf-8")
    )


def generate_strategy(
    bundle: StrategyBundle,
    *,
    client: OpenAIClient,
    model: str,
    run_id: UUID,
    clock: Callable[[], datetime],
    check: Callable[[], None],
) -> SavedStrategy:
    """Admission/settlement wraps client; check fences each dependency and release.

    Exactly one synthesis and one independent review. No semantic correction,
    retry, browsing, recursive research, tracing or executable chart output.
    """
    eligible = tuple(row for row in bundle.evidence if row.model_allowed)
    if not eligible:
        raise ValueError("No model-permitted evidence supports strategic analysis.")
    allowed = {row.evidence_id for row in eligible}
    # Permission closure applies before constructing any model input. The model
    # receives neither forbidden facts nor metrics derived from forbidden facts.
    visible = bundle.model_input()
    input_text = json.dumps(visible, ensure_ascii=False, separators=(",", ":"))
    if len(input_text.encode()) > 262144:
        raise ValueError("Strategic model input exceeds the bounded plan.")
    check()
    synthesis = _parse(
        client,
        model=model,
        instructions=_prompt("strategy_synthesis"),
        input_text=input_text,
        text_format=StrategySynthesisContent,
        expected_type=StrategySynthesisContent,
        stage="strategy synthesis",
    )
    # Structural support is checked before passing the draft to the reviewer.
    subjects = {row.subject_id for row in bundle.scope.subjects}
    if len({row.finding_id for row in synthesis.findings}) != len(
        synthesis.findings
    ) or not set(synthesis.executive_finding_ids) <= {
        row.finding_id for row in synthesis.findings
    }:
        raise ValueError("Invalid synthesis identifiers.")
    for row in synthesis.findings:
        if (
            not set((*row.supports, *row.counterevidence)) <= allowed
            or not set(row.subject_ids) <= subjects
        ):
            raise ValueError("Synthesis contains unsupported evidence or subjects.")
    review_input = {**visible, "draft": synthesis.model_dump(mode="json")}
    check()
    review = _parse(
        client,
        model=model,
        instructions=_prompt("strategy_review"),
        input_text=json.dumps(review_input, ensure_ascii=False, separators=(",", ":")),
        text_format=StrategyReviewContent,
        expected_type=StrategyReviewContent,
        stage="independent evidence review",
    )
    check()
    evidence_ids = tuple(row.evidence_id for row in eligible)
    artifact = StrategyArtifact(
        analysis_id="strategy-" + run_id.hex,
        generated_at=clock(),
        bundle=bundle,
        synthesis=synthesis,
        review=review,
        roles=(
            StrategyRoleReceipt(
                role="strategy_synthesizer",
                input_sha256=fingerprint(visible),
                output_sha256=fingerprint(synthesis.model_dump(mode="json")),
                evidence_ids=evidence_ids,
            ),
            StrategyRoleReceipt(
                role="evidence_reviewer",
                input_sha256=fingerprint(review_input),
                output_sha256=fingerprint(review.model_dump(mode="json")),
                evidence_ids=evidence_ids,
            ),
        ),
    )
    return SavedStrategy(
        artifact=artifact,
        figures=figures(bundle),
        analysis_sha256=fingerprint(artifact.model_dump(mode="json")),
    )
