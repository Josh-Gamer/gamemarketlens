"""Saved semantic units retain partial closure and exact source bindings."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_figures import figures
from game_market_intel.research_reports.strategy_numeric_facts import (
    NumericCatalog,
    NumericFact,
)
from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
)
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
    PreparedSynthesis,
    bind_wording,
    prepare_review,
    prepare_synthesis,
)
from game_market_intel.research_reports.strategy_versions import parse_saved

if TYPE_CHECKING:
    from test_competition_bundle import bundle as competitive
    from test_competition_bundle import reader_v3_bundle
    from test_strategy_core import NOW, bundle
    from test_strategy_semantic_units import draft, review, word
else:
    from tests.unit.test_competition_bundle import bundle as competitive
    from tests.unit.test_competition_bundle import reader_v3_bundle
    from tests.unit.test_strategy_core import NOW, bundle
    from tests.unit.test_strategy_semantic_units import draft, review, word


def saved(
    *,
    bad_synthesis: bool = False,
    bad_review: bool = False,
    competition: bool = False,
    bad_summary: bool = False,
    reader_v3: bool = False,
) -> SavedSemanticResearch:
    comparison = reader_v3_bundle if reader_v3 else competitive
    source = comparison() if competition else bundle()
    proposed = draft().model_dump()
    if competition:
        fact = next(
            row
            for row in build_numeric_catalog(source, now=NOW).facts
            if row.meaning == "observations"
        )
        finding = proposed["findings"][0]
        finding["supports"] = (fact.evidence_id,)
        finding["subject_ids"] = (fact.subject_id,)
        finding["text"] = word(fact.marker)
        proposed["findings"] = (finding,)
        proposed["executive_finding_ids"] = (finding["finding_id"],)
    if bad_synthesis:
        proposed["findings"][0]["text"] = word("Invalid 999")
    if bad_summary:
        proposed["executive_finding_ids"] = (
            *proposed["executive_finding_ids"],
            "missing-feedback",
        )
    synthesis = prepare_synthesis(
        DraftSynthesis.model_validate(proposed), source, now=NOW
    )
    proposed_review = review(synthesis).model_dump()
    if bad_review:
        proposed_review["decisions"][0]["status"] = "reject"
    approved = prepare_review(
        DraftReview.model_validate(proposed_review), synthesis, source, now=NOW
    )
    visible = semantic_input(source, now=NOW)
    evidence = tuple(row.evidence_id for row in source.evidence if row.model_allowed)
    artifact = SemanticArtifact(
        analysis_id="strategy-semantic-test",
        generated_at=NOW,
        bundle=source,
        synthesis=synthesis,
        review=approved,
        roles=(
            SemanticRoleReceipt(
                role="strategy_synthesizer",
                input_sha256=fingerprint(visible),
                provider_output_sha256=synthesis.provider_output_sha256,
                prepared_output_sha256=fingerprint(synthesis.model_dump(mode="json")),
                evidence_ids=evidence,
            ),
            SemanticRoleReceipt(
                role="evidence_reviewer",
                input_sha256=fingerprint({**visible, "draft": review_draft(synthesis)}),
                provider_output_sha256=approved.provider_output_sha256,
                prepared_output_sha256=fingerprint(approved.model_dump(mode="json")),
                evidence_ids=evidence,
            ),
        ),
    )
    return SavedSemanticResearch(
        artifact=artifact,
        figures=figures(source),
        history_figures=semantic_histories(artifact),
        analysis_sha256=fingerprint(artifact.model_dump(mode="json")),
    )


def rehash(data: dict[str, Any]) -> None:
    """Even consistent public hashes must not authorize forged source semantics."""
    artifact = data["artifact"]
    synthesis = PreparedSynthesis.model_validate_json(json.dumps(artifact["synthesis"]))
    artifact["review"]["synthesis_output_sha256"] = fingerprint(artifact["synthesis"])
    artifact["roles"][0]["prepared_output_sha256"] = fingerprint(artifact["synthesis"])
    artifact["roles"][1]["prepared_output_sha256"] = fingerprint(artifact["review"])
    source = saved().artifact.bundle
    artifact["roles"][1]["input_sha256"] = fingerprint(
        {**semantic_input(source, now=NOW), "draft": review_draft(synthesis)}
    )
    data["analysis_sha256"] = fingerprint(artifact)


@pytest.mark.parametrize(
    "bad_synthesis,bad_review",
    [(False, False), (True, False), (False, True), (True, True)],
)
def test_saved_round_trip_keeps_only_independently_accepted_units(
    bad_synthesis: bool, bad_review: bool
) -> None:
    value = saved(bad_synthesis=bad_synthesis, bad_review=bad_review)
    restored = SavedSemanticResearch.model_validate_json(value.model_dump_json())
    restored.require_readable(NOW + timedelta(days=10))
    artifact = restored.artifact
    assert artifact.partial == (bad_synthesis or bad_review)
    expected = (
        []
        if bad_synthesis and bad_review
        else (
            ["finding-1"] if bad_synthesis or bad_review else ["finding-0", "finding-1"]
        )
    )
    assert [row.finding_id for row in artifact.accepted] == expected
    assert [row.finding_id for row in artifact.executive] == expected
    assert value.model_dump_json() == restored.model_dump_json()
    assert parse_saved(value.model_dump_json().encode()) == restored
    unknown = value.model_dump(mode="json")
    unknown["schema_version"] = "saved_strategic_research_v4"
    with pytest.raises(ValueError, match="version"):
        parse_saved(json.dumps(unknown).encode())


def test_review_input_omits_rejected_text_and_repeated_proofs() -> None:
    artifact = saved(bad_synthesis=True).artifact
    visible = json.dumps(review_draft(artifact.synthesis))
    assert "Invalid 999" not in visible
    assert "numeric_facts" not in visible and "rendered_sha256" not in visible
    assert "finding-0" in visible and "finding-1" in visible
    assert artifact.roles[0].provider_output_sha256 != (
        artifact.roles[0].prepared_output_sha256
    )


@pytest.mark.parametrize(
    "field", ["input_sha256", "provider_output_sha256", "prepared_output_sha256"]
)
@pytest.mark.parametrize("role", [0, 1])
def test_role_hashes_cannot_substitute_for_each_other(field: str, role: int) -> None:
    data = saved().model_dump(mode="json")
    data["artifact"]["roles"][role][field] = "e" * 64
    data["analysis_sha256"] = fingerprint(data["artifact"])
    with pytest.raises(ValueError, match="Semantic role"):
        SavedSemanticResearch.model_validate_json(json.dumps(data))


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_decision",
        "wrong_evidence",
        "upstream_partial",
        "summary",
        "wrong_synthesis_hash",
        "duplicate_decision",
    ],
)
def test_saved_review_closure_is_not_trusted_from_serialized_flags(
    mutation: str,
) -> None:
    data = saved().model_dump(mode="json")
    approved = data["artifact"]["review"]
    if mutation == "missing_decision":
        approved["decisions"].pop()
        approved["executive_finding_ids"].pop()
    elif mutation == "wrong_evidence":
        approved["decisions"][0]["checked_evidence_ids"] = ["e-0-positioning"]
    elif mutation == "upstream_partial":
        approved["upstream_partial"] = True
    elif mutation == "summary":
        approved["executive_finding_ids"] = []
    elif mutation == "wrong_synthesis_hash":
        approved["synthesis_output_sha256"] = "d" * 64
    else:
        approved["decisions"].append(approved["decisions"][0])
    data["artifact"]["roles"][1]["prepared_output_sha256"] = fingerprint(approved)
    data["analysis_sha256"] = fingerprint(data["artifact"])
    with pytest.raises(ValueError, match="partition|synthesis|closure"):
        SavedSemanticResearch.model_validate_json(json.dumps(data))


def test_self_consistent_forged_number_cannot_survive_saved_reopen() -> None:
    value = saved()
    original = value.artifact.synthesis.findings[0].text
    fact = original.numeric_facts.facts[0]
    forged_fact = NumericFact.model_validate(
        {**fact.model_dump(), "value": Decimal(999)}
    )
    template = original.proof.template.model_dump()
    for key in template:
        template[key] = template[key].replace(fact.marker, forged_fact.marker)
    forged = bind_wording(
        type(original.proof.template).model_validate(template),
        NumericCatalog(facts=(forged_fact,)),
    )
    data = value.model_dump(mode="json")
    data["artifact"]["synthesis"]["findings"][0]["text"] = forged.model_dump(
        mode="json"
    )
    rehash(data)
    with pytest.raises(ValueError, match="numeric authority"):
        SavedSemanticResearch.model_validate_json(json.dumps(data))


def test_current_retained_custody_is_separate_from_saved_generation_validity() -> None:
    value = saved(competition=True)
    restored = SavedSemanticResearch.model_validate_json(value.model_dump_json())
    restored.require_readable(NOW)
    assert restored.history_figures
    with pytest.raises(ValueError, match="retention"):
        restored.require_readable(NOW + timedelta(days=1))
    with pytest.raises(ValueError, match="future"):
        restored.require_readable(NOW - timedelta(seconds=1))


def test_figures_and_outer_hash_still_match_exact_saved_sources() -> None:
    data = saved().model_dump(mode="json")
    data["figures"] = []
    with pytest.raises(ValueError, match="figure fingerprint"):
        SavedSemanticResearch.model_validate_json(json.dumps(data))
    data = saved().model_dump(mode="json")
    data["analysis_sha256"] = "f" * 64
    with pytest.raises(ValueError, match="figure fingerprint"):
        SavedSemanticResearch.model_validate_json(json.dumps(data))
