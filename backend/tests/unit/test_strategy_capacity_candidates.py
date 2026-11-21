"""Bounded C byte-envelope measurements; no policy override or model dispatch."""

from __future__ import annotations

import copy
import json
import time
from collections.abc import Iterator
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_contract import JOINT_SECTIONS
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_figures import figures
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
    SemanticArtifact,
    SemanticRoleReceipt,
    review_draft,
    semantic_histories,
    semantic_input,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftSynthesis,
    prepare_review,
    prepare_synthesis,
)
from game_market_intel.research_reports.strategy_versions import parse_saved
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileContent,
    RetainedCompetitiveProfile,
)

if TYPE_CHECKING:
    from test_competition_bundle import retained
    from test_strategy_commercial_bundle import CommercialResponses, commercial_bundle
    from test_strategy_material_headroom import combined_language_material
    from test_strategy_semantic_generation import execute
    from test_strategy_semantic_units import review
else:
    from tests.unit.test_competition_bundle import retained
    from tests.unit.test_strategy_commercial_bundle import (
        CommercialResponses,
        commercial_bundle,
    )
    from tests.unit.test_strategy_material_headroom import combined_language_material
    from tests.unit.test_strategy_semantic_generation import execute
    from tests.unit.test_strategy_semantic_units import review


def encoded(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def material(monkeypatch: pytest.MonkeyPatch, subjects: int) -> NewsStrategyBundle:
    original = commercial_bundle(monkeypatch, competition=True)
    assert isinstance(original.base, CompetitionBundle)
    assert len(original.base.scope.subjects) == 4
    if subjects == 6:
        data = original.model_dump()
        base = data["base"]
        discovery = base["discovery"]
        assert discovery is not None
        candidates = list(discovery["content"]["candidates"])
        for number in (104, 105):
            source = retained(number)
            candidates.append(
                {
                    **candidates[-1],
                    "igdb_id": number,
                    "title": source.content.profile.canonical_title,
                    "url": source.content.profile.canonical_url,
                    "locator": f"/similar_games/{len(candidates)}",
                }
            )
            base["profiles"] = (*base["profiles"], source.model_dump())
            base["decisions"] = (
                *base["decisions"],
                {
                    "igdb_id": number,
                    "role": "experience_reference",
                    "reason": "Detached capacity fixture; not a collection grant.",
                },
            )
        discovery["content"].update(
            candidates=tuple(candidates),
            similar_received_count=len(candidates),
            similar_omitted_count=0,
        )
        content = CompetitiveProfileContent.model_validate(discovery["content"])
        discovery["content_sha256"] = content.sha256
        RetainedCompetitiveProfile.model_validate(discovery)
        bound = CompetitionBundle.model_validate(base)
        data["commercial"]["phases"][1]["binding"]["preview"]["bundle_sha256"] = (
            bound.sha256
        )
        original = NewsStrategyBundle.model_validate(data)
    with monkeypatch.context() as local:
        local.setattr(
            "tests.unit.test_strategy_material_headroom.commercial_bundle",
            lambda *_args, **_kwargs: original,
        )
        result = combined_language_material(
            local, count=192, label="語" * 70, distinct=True
        )
    assert len(result.scope.subjects) == subjects
    assert isinstance(result.base, CompetitionBundle)
    assert len(result.base.language_materials()) == subjects
    return result


def proposed_draft(visible: dict[str, object], *, mode: str) -> DraftSynthesis:
    response = CommercialResponses().parse(
        input=encoded(visible), text_format=DraftSynthesis
    )
    proposed = response.output_parsed
    assert isinstance(proposed, DraftSynthesis)
    if mode == "brief":
        return proposed
    # Schema saturation is a byte envelope, not proof of output-token reachability.
    # The separate full-chapter case has concise text but is not a quality sample.
    wording = (
        {
            "en": "Evidence " * 177 + "context",
            "zh_cn": "資料" * 800,
            "zh_tw": "資料" * 800,
        }
        if mode == "schema"
        else {
            "en": "A retained observation needs an independent contextual check.",
            "zh_cn": (
                "已保存的观察需要结合具体情境独立核查；尚不能由单项资料推断整体市场。"
            ),
            "zh_tw": (
                "已保存的觀察需要結合具體情境獨立核查；尚不能由單項資料推斷整體市場。"
            ),
        }
    )
    assert all(len(value) <= 1600 for value in wording.values())
    numeric: list[dict[str, Any]] = []
    if mode == "numeric":
        catalog = visible["numeric_catalog"]
        assert isinstance(catalog, dict)
        numeric = [
            fact
            for fact in catalog["facts"]
            if fact["subject_id"] == proposed.findings[0].subject_ids[0]
            and fact["meaning"].startswith("estimated_")
        ][:4]
        assert len(numeric) == 4
        text = "Retained qualified estimates: " + " / ".join(
            fact["marker"] for fact in numeric
        )
        wording = {"en": text, "zh_cn": text, "zh_tw": text}
    findings: list[dict[str, Any]] = []
    for index in range(16):
        row = proposed.findings[0].model_dump()
        row.update(
            finding_id=f"capacity-{index}",
            section=JOINT_SECTIONS[index % len(JOINT_SECTIONS)],
            kind="recommendation",
            priority="medium",
        )
        if numeric:
            row["supports"] = tuple(
                dict.fromkeys(fact["evidence_id"] for fact in numeric)
            )
        for field in (
            "text",
            "rationale",
            "limitations",
            "condition",
            "validation_metric",
            "stop_condition",
        ):
            row[field] = wording
        findings.append(row)
    return DraftSynthesis.model_validate(
        {"findings": tuple(findings), "executive_finding_ids": ("capacity-0",)}
    )


def assembled(
    bundle: NewsStrategyBundle, visible: dict[str, object], proposed: DraftSynthesis
) -> tuple[dict[str, object], SavedSemanticResearch]:
    synthesis = prepare_synthesis(proposed, bundle, now=bundle.scope.as_of)
    assert len(synthesis.findings) == len(proposed.findings) and not synthesis.partial
    checked = prepare_review(
        review(synthesis), synthesis, bundle, now=bundle.scope.as_of
    )
    inputs = (visible, {**visible, "draft": review_draft(synthesis)})
    evidence_ids = tuple(r.evidence_id for r in bundle.evidence if r.model_allowed)
    roles = (
        SemanticRoleReceipt(
            role="strategy_synthesizer",
            input_sha256=fingerprint(inputs[0]),
            provider_output_sha256=synthesis.provider_output_sha256,
            prepared_output_sha256=fingerprint(synthesis.model_dump(mode="json")),
            evidence_ids=evidence_ids,
        ),
        SemanticRoleReceipt(
            role="evidence_reviewer",
            input_sha256=fingerprint(inputs[1]),
            provider_output_sha256=checked.provider_output_sha256,
            prepared_output_sha256=fingerprint(checked.model_dump(mode="json")),
            evidence_ids=evidence_ids,
        ),
    )
    artifact = SemanticArtifact(
        schema_version="strategic_research_v5",
        analysis_id="strategy-capacity-fixture",
        generated_at=bundle.scope.as_of,
        bundle=bundle,
        synthesis=synthesis,
        review=checked,
        roles=roles,
    )
    saved = SavedSemanticResearch(
        schema_version="saved_strategic_research_v5",
        language_version="strategy-presentation-v5",
        artifact=artifact,
        figures=figures(bundle),
        history_figures=semantic_histories(artifact),
        analysis_sha256=fingerprint(artifact.model_dump(mode="json")),
    )
    return inputs[1], saved


type CapacityInput = tuple[int, NewsStrategyBundle, dict[str, object], float]


@pytest.fixture(scope="module")
def prepared_input(request: pytest.FixtureRequest) -> CapacityInput:
    subjects: int = request.param
    started = time.perf_counter()
    with pytest.MonkeyPatch.context() as patch:
        source = material(patch, subjects)
    visible = semantic_input(source, now=source.scope.as_of)
    return subjects, source, visible, time.perf_counter() - started


@pytest.fixture(scope="module")
def captured_templates() -> Iterator[tuple[dict[str, Any], ...]]:
    # Capture the actual SDK envelopes once. Each draft changes only its copy.
    with pytest.MonkeyPatch.context() as patch:
        small = commercial_bundle(patch, competition=True)
    client, transport, ledger, policy = execute()
    transport.fake = CommercialResponses()
    generate_strategy(
        small,
        client=client,
        model=policy.cost.model,
        run_id=UUID(int=559),
        clock=lambda: small.scope.as_of,
        check=lambda: None,
        semantic=True,
    )
    assert len(transport.requests) == 2
    events = tuple(ledger.events)
    yield tuple(transport.requests)
    assert len(transport.requests) == 2 and tuple(ledger.events) == events


@pytest.mark.parametrize(
    ("prepared_input", "mode"),
    [(4, "brief"), (6, "brief"), (6, "reader"), (6, "schema"), (6, "numeric")],
    indirect=["prepared_input"],
    scope="module",
    ids=[
        "automatic-four",
        "contract-six",
        "six-all-chapters",
        "six-schema-envelope",
        "six-numeric-proofs",
    ],
)
def test_versioned_capacity_candidates_are_measured_without_dispatch(
    prepared_input: CapacityInput,
    captured_templates: tuple[dict[str, Any], ...],
    record_property: Any,
    mode: str,
) -> None:
    started = time.perf_counter()
    subjects, source, visible, preparation_seconds = copy.deepcopy(prepared_input)
    draft = proposed_draft(visible, mode=mode)
    review_input, saved = assembled(source, visible, draft)
    inputs = (encoded(visible), encoded(review_input))
    complete_bytes: list[int] = []
    for template, text in zip(captured_templates, inputs, strict=True):
        request = copy.deepcopy(template)
        request["input"] = text
        request["model"] = "gpt-6-luna"
        request["reasoning"] = {"effort": "medium", "mode": "standard"}
        request["max_output_tokens"] = 16384 if not complete_bytes else 8192
        # Same-length hash/operation fields; this is byte accounting, not a
        # valid execution binding or a claim that current policy accepts it.
        complete_bytes.append(
            len(json.dumps(request, ensure_ascii=True, allow_nan=False).encode())
        )
    payload = saved.model_dump_json().encode()
    # The original refusal receipts remain retained. The unpublished v5 reader
    # now has an explicit larger envelope; old schema limits remain independent.
    assert parse_saved(payload) == saved
    reader = "versioned_c_reader_passed"
    measurement = {
        "subjects": subjects,
        "retained_language_rows": subjects * 192,
        "evidence_items": len(source.evidence),
        "bundle_bytes": len(source.model_dump_json().encode()),
        "synthesis_utf8": len(inputs[0].encode()),
        "review_utf8": len(inputs[1].encode()),
        "synthesis_request_ascii_json": complete_bytes[0],
        "review_request_ascii_json": complete_bytes[1],
        "draft_output_utf8": len(draft.model_dump_json().encode()),
        "saved_utf8": len(payload),
        "prepared_synthesis_utf8": len(
            saved.artifact.synthesis.model_dump_json().encode()
        ),
        "prepared_review_utf8": len(saved.artifact.review.model_dump_json().encode()),
        "saved_reader": reader,
        "schema_maximum_not_output_token_reachable_proof": mode == "schema",
        "distinct_finding_sections": len({r.section for r in draft.findings}),
        "input_512k_fits": len(inputs[0].encode()) <= 524288,
        "input_1m_fits": len(inputs[0].encode()) <= 1048576,
        "tokens_cpu_rss_pdf_concurrency": "not_measured_by_this_test",
    }
    draft_seconds = time.perf_counter() - started
    # Keep the original combined phase cost comparable across draft shapes.
    measurement.update(
        shared_input_preparation_seconds=preparation_seconds,
        draft_build_and_validate_seconds=draft_seconds,
        offline_build_and_validate_seconds=preparation_seconds + draft_seconds,
    )
    record_property("capacity_candidate", json.dumps(measurement, sort_keys=True))
    assert len(source.scope.subjects) == subjects
    assert len(inputs[0].encode()) <= 1048576
    if subjects == 6:
        assert len(inputs[0].encode()) > 524288
