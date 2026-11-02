"""Two bounded Responses stages over source-permitted evidence, no agent tools."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from importlib.resources import files
from typing import Literal, overload
from uuid import UUID

from game_market_intel.research_reports.competition_artifact import (
    CompetitionArtifact,
    SavedCompetition,
    histories,
)
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    _parse,
)
from game_market_intel.research_reports.strategy_capacity import (
    LEGACY_REVIEW_BYTES,
    LEGACY_SYNTHESIS_BYTES,
)
from game_market_intel.research_reports.strategy_contract import (
    StrategyArtifact,
    StrategyBundle,
    StrategyReviewContent,
    StrategyRoleReceipt,
    StrategySynthesisContent,
    fingerprint,
)
from game_market_intel.research_reports.strategy_figures import (
    SavedStrategy,
    figures,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
    SemanticArtifact,
    SemanticRoleReceipt,
    review_draft,
    semantic_histories,
    semantic_input,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
    prepare_review,
    prepare_synthesis,
)


def _prompt(name: str, version: Literal["v1", "v2"] = "v1") -> str:
    return (
        files("game_market_intel.research_reports.providers")
        .joinpath("prompts", name + "_" + version + ".txt")
        .read_text(encoding="utf-8")
    )


@overload
def generate_strategy(
    bundle: StrategyBundle,
    *,
    client: OpenAIClient,
    model: str,
    run_id: UUID,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    semantic: Literal[False] = False,
    plan: StrategyPlan | None = None,
) -> SavedStrategy: ...


@overload
def generate_strategy(
    bundle: CompetitionBundle,
    *,
    client: OpenAIClient,
    model: str,
    run_id: UUID,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    semantic: Literal[False] = False,
    plan: StrategyPlan | None = None,
) -> SavedCompetition: ...


@overload
def generate_strategy(
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    *,
    client: OpenAIClient,
    model: str,
    run_id: UUID,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    semantic: Literal[True],
    plan: StrategyPlan | None = None,
) -> SavedSemanticResearch: ...


@overload
def generate_strategy(
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    *,
    client: OpenAIClient,
    model: str,
    run_id: UUID,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    semantic: bool,
    plan: StrategyPlan | None = None,
) -> SavedStrategy | SavedCompetition | SavedSemanticResearch: ...


def generate_strategy(
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    *,
    client: OpenAIClient,
    model: str,
    run_id: UUID,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    semantic: bool = False,
    plan: StrategyPlan | None = None,
) -> SavedStrategy | SavedCompetition | SavedSemanticResearch:
    """Admission/settlement wraps client; check fences each dependency and release.

    Exactly one synthesis and one independent review. No semantic correction,
    retry, browsing, recursive research, tracing or executable chart output.
    """
    authority_check = check

    def current() -> None:
        authority_check()
        if plan is not None:
            plan.require_current(plan.owner_user_id, clock())
            if plan.cost.model != model or plan.semantic != semantic:
                raise ValueError("Strategic generation differs from its plan.")
            if plan.version == "strategic-plan-v4" and (
                not isinstance(bundle, NewsStrategyBundle) or bundle.commercial is None
            ):
                raise ValueError("Expanded strategy requires commercial evidence.")
        if isinstance(bundle, (CompetitionBundle, NewsStrategyBundle)):
            bundle.require_retained(clock())

    check = current
    check()
    eligible = tuple(row for row in bundle.evidence if row.model_allowed)
    if not eligible:
        raise ValueError("No model-permitted evidence supports strategic analysis.")
    if semantic:
        return _generate_semantic(
            bundle,
            client=client,
            model=model,
            run_id=run_id,
            clock=clock,
            check=check,
            plan=plan,
        )
    if isinstance(bundle, NewsStrategyBundle):
        raise ValueError("News evidence requires semantic generation.")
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
    review_text = json.dumps(review_input, ensure_ascii=False, separators=(",", ":"))
    if len(review_text.encode()) > 524288:
        raise ValueError("Strategic review input exceeds the bounded plan.")
    check()
    review = _parse(
        client,
        model=model,
        instructions=_prompt("strategy_review"),
        input_text=review_text,
        text_format=StrategyReviewContent,
        expected_type=StrategyReviewContent,
        stage="independent evidence review",
    )
    check()
    evidence_ids = tuple(row.evidence_id for row in eligible)
    roles = (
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
    )
    if isinstance(bundle, CompetitionBundle):
        competitive = CompetitionArtifact(
            analysis_id="strategy-" + run_id.hex,
            generated_at=clock(),
            bundle=bundle,
            synthesis=synthesis,
            review=review,
            roles=roles,
        )
        return SavedCompetition(
            artifact=competitive,
            figures=figures(bundle),
            history_figures=histories(competitive),
            analysis_sha256=fingerprint(competitive.model_dump(mode="json")),
        )
    artifact = StrategyArtifact(
        analysis_id="strategy-" + run_id.hex,
        generated_at=clock(),
        bundle=bundle,
        synthesis=synthesis,
        review=review,
        roles=roles,
    )
    return SavedStrategy(
        artifact=artifact,
        figures=figures(bundle),
        analysis_sha256=fingerprint(artifact.model_dump(mode="json")),
    )


def _generate_semantic(
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    *,
    client: OpenAIClient,
    model: str,
    run_id: UUID,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    plan: StrategyPlan | None,
) -> SavedSemanticResearch:
    """The versioned two-role path; invalid units never cause correction calls."""
    visible = semantic_input(bundle, now=clock())
    text = json.dumps(visible, ensure_ascii=False, separators=(",", ":"))
    synthesis_limit = plan.synthesis_input_bytes if plan else LEGACY_SYNTHESIS_BYTES
    if len(text.encode()) > synthesis_limit:
        raise ValueError("Strategic model input exceeds the bounded plan.")
    check()
    proposed = _parse(
        client,
        model=model,
        instructions=_prompt("strategy_synthesis", "v2"),
        input_text=text,
        text_format=DraftSynthesis,
        expected_type=DraftSynthesis,
        stage="strategy synthesis",
    )
    check()
    synthesis = prepare_synthesis(proposed, bundle, now=clock())
    if not synthesis.findings:
        # Transport has already settled this role. The owning service closes
        # the request as partial and releases the unneeded review reservation.
        raise ValueError("No validated strategic findings remain for review.")
    review_input = {**visible, "draft": review_draft(synthesis)}
    review_text = json.dumps(review_input, ensure_ascii=False, separators=(",", ":"))
    review_limit = plan.review_input_bytes if plan else LEGACY_REVIEW_BYTES
    if len(review_text.encode()) > review_limit:
        raise ValueError("Strategic review input exceeds the bounded plan.")
    check()
    proposed_review = _parse(
        client,
        model=model,
        instructions=_prompt("strategy_review", "v2"),
        input_text=review_text,
        text_format=DraftReview,
        expected_type=DraftReview,
        stage="independent evidence review",
    )
    check()
    review = prepare_review(proposed_review, synthesis, bundle, now=clock())
    evidence_ids = tuple(
        row.evidence_id for row in bundle.evidence if row.model_allowed
    )
    artifact = SemanticArtifact(
        schema_version="strategic_research_v6"
        if isinstance(bundle, NewsStrategyBundle) and bundle.news_view.mixed
        else "strategic_research_v5"
        if isinstance(bundle, NewsStrategyBundle) and bundle.commercial is not None
        else "strategic_research_v4"
        if isinstance(bundle, NewsStrategyBundle)
        else "strategic_research_v3",
        analysis_id="strategy-" + run_id.hex,
        generated_at=clock(),
        bundle=bundle,
        synthesis=synthesis,
        review=review,
        roles=(
            SemanticRoleReceipt(
                role="strategy_synthesizer",
                input_sha256=fingerprint(visible),
                provider_output_sha256=synthesis.provider_output_sha256,
                prepared_output_sha256=fingerprint(synthesis.model_dump(mode="json")),
                evidence_ids=evidence_ids,
            ),
            SemanticRoleReceipt(
                role="evidence_reviewer",
                input_sha256=fingerprint(review_input),
                provider_output_sha256=review.provider_output_sha256,
                prepared_output_sha256=fingerprint(review.model_dump(mode="json")),
                evidence_ids=evidence_ids,
            ),
        ),
    )
    check()
    return SavedSemanticResearch(
        schema_version="saved_strategic_research_v6"
        if isinstance(bundle, NewsStrategyBundle) and bundle.news_view.mixed
        else "saved_strategic_research_v5"
        if isinstance(bundle, NewsStrategyBundle) and bundle.commercial is not None
        else "saved_strategic_research_v4"
        if isinstance(bundle, NewsStrategyBundle)
        else "saved_strategic_research_v3",
        language_version="strategy-presentation-v6"
        if isinstance(bundle, NewsStrategyBundle) and bundle.news_view.mixed
        else "strategy-presentation-v5"
        if isinstance(bundle, NewsStrategyBundle) and bundle.commercial is not None
        else "strategy-presentation-v4"
        if isinstance(bundle, NewsStrategyBundle)
        else "strategy-presentation-v3",
        artifact=artifact,
        figures=figures(bundle),
        history_figures=semantic_histories(artifact),
        analysis_sha256=fingerprint(artifact.model_dump(mode="json")),
    )
