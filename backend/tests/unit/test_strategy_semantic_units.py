"""Content failures are local; identity and authority failures stay global."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.strategy_contract import (
    StrategyBundle,
    fingerprint,
)
from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
    PreparedReview,
    PreparedSynthesis,
    prepare_review,
    prepare_synthesis,
)

if TYPE_CHECKING:
    from test_strategy_core import NOW, bundle
else:
    from tests.unit.test_strategy_core import NOW, bundle


def word(value: str) -> dict[str, str]:
    return {"en": value, "zh_cn": value, "zh_tw": value}


def draft() -> DraftSynthesis:
    source = bundle()
    facts = [
        row
        for row in build_numeric_catalog(source, now=NOW).facts
        if row.meaning == "price"
    ]
    findings = []
    for index, fact in enumerate(facts):
        findings.append(
            {
                "finding_id": f"finding-{index}",
                "section": "pricing_and_promotions",
                "kind": "analysis_judgement",
                "text": word(fact.marker),
                "rationale": word(
                    "A retained snapshot supports this limited comparison."
                ),
                "subject_ids": (fact.subject_id,),
                "supports": (fact.evidence_id,),
                "counterevidence": (),
                "confidence": "limited",
                "limitations": word("No inference of continuous availability."),
                "condition": None,
                "validation_metric": None,
                "stop_condition": None,
                "priority": None,
            }
        )
    return DraftSynthesis.model_validate(
        {
            "findings": tuple(findings),
            "executive_finding_ids": ("finding-0", "finding-1"),
        }
    )


def review(synthesis: PreparedSynthesis) -> DraftReview:
    return DraftReview.model_validate(
        {
            "decisions": tuple(
                {
                    "finding_id": row.finding_id,
                    "status": "limited",
                    "reason": word("The source supports only this snapshot."),
                    "checked_evidence_ids": (*row.supports, *row.counterevidence),
                }
                for row in synthesis.findings
            ),
            "limitations": word("This is not continuous coverage."),
        }
    )


@pytest.mark.parametrize(
    "field",
    [
        "text",
        "rationale",
        "limitations",
        "condition",
        "validation_metric",
        "stop_condition",
    ],
)
def test_invalid_wording_isolates_one_finding_and_its_summary(field: str) -> None:
    data = draft().model_dump()
    data["findings"][0][field] = word("Invented 999")
    proposed = DraftSynthesis.model_validate(data)
    before = proposed.model_dump_json()
    prepared = prepare_synthesis(proposed, bundle(), now=NOW)
    assert prepared.partial
    assert [row.finding_id for row in prepared.findings] == ["finding-1"]
    assert prepared.executive_finding_ids == ("finding-1",)
    assert prepared.excluded[0].unit_id == "finding-0"
    assert prepared.excluded[0].reason == "numeric_wording_invalid"
    assert prepared.provider_output_sha256 == fingerprint(
        proposed.model_dump(mode="json")
    )
    assert prepared.excluded[0].input_sha256 == fingerprint(
        proposed.findings[0].model_dump(mode="json")
    )
    assert proposed.model_dump_json() == before
    assert PreparedSynthesis.model_validate_json(prepared.model_dump_json()) == prepared
    approved = prepare_review(review(prepared), prepared, bundle(), now=NOW)
    assert [row.finding_id for row in approved.decisions] == ["finding-1"]
    assert approved.partial  # Upstream loss is not erased by a successful review.
    assert approved.synthesis_output_sha256 == fingerprint(
        prepared.model_dump(mode="json")
    )


def test_broken_recommendation_is_local_without_relaxing_release_contract() -> None:
    data = draft().model_dump()
    data["findings"][0]["kind"] = "recommendation"
    proposed = DraftSynthesis.model_validate(data)
    prepared = prepare_synthesis(proposed, bundle(), now=NOW)
    assert [row.finding_id for row in prepared.findings] == ["finding-1"]
    assert prepared.excluded[0].reason == "finding_content_invalid"
    assert prepared.executive_finding_ids == ("finding-1",)


@pytest.mark.parametrize(
    "change", ["unknown_source", "foreign_subject", "duplicate_id", "duplicate_summary"]
)
def test_global_graph_failure_is_not_downgraded_to_partial(change: str) -> None:
    data = draft().model_dump()
    # A dangling summary cannot mask an independent authority/identity failure.
    data["executive_finding_ids"] = ("unknown",)
    if change == "unknown_source":
        data["findings"][0]["supports"] = ("e-unknown",)
    elif change == "foreign_subject":
        data["findings"][0]["subject_ids"] = ("subject-1",)
    elif change == "duplicate_id":
        data["findings"][1]["finding_id"] = "finding-0"
    else:
        data["executive_finding_ids"] = ("finding-0", "finding-0")
    with pytest.raises(ValueError, match="identity|permission|reference"):
        prepare_synthesis(DraftSynthesis.model_validate(data), bundle(), now=NOW)


@pytest.mark.parametrize("only_missing", [False, True])
def test_dangling_summary_is_isolated_without_inventing_a_replacement(
    only_missing: bool,
) -> None:
    data = draft().model_dump()
    data["executive_finding_ids"] = (
        ("missing-feedback",)
        if only_missing
        else ("finding-0", "missing-feedback", "finding-1")
    )
    proposed = DraftSynthesis.model_validate(data)
    original = proposed.model_dump_json()
    prepared = prepare_synthesis(proposed, bundle(), now=NOW)
    assert [row.finding_id for row in prepared.findings] == ["finding-0", "finding-1"]
    assert prepared.executive_finding_ids == (
        () if only_missing else ("finding-0", "finding-1")
    )
    assert len(prepared.excluded) == 1
    excluded = prepared.excluded[0]
    assert excluded.unit_id == "missing-feedback"
    assert excluded.reason == "summary_reference_invalid"
    assert excluded.input_sha256 == fingerprint(
        {"executive_finding_id": "missing-feedback"}
    )
    assert prepared.provider_output_sha256 == fingerprint(
        proposed.model_dump(mode="json")
    )
    assert proposed.model_dump_json() == original
    assert PreparedSynthesis.model_validate_json(prepared.model_dump_json()) == prepared
    approved = prepare_review(review(prepared), prepared, bundle(), now=NOW)
    assert len(approved.decisions) == 2
    assert prepared.partial and approved.partial
    assert approved.executive_finding_ids == prepared.executive_finding_ids


@pytest.mark.parametrize("bad_findings", [False, True])
def test_summary_exclusions_do_not_consume_the_sixteen_finding_bound(
    bad_findings: bool,
) -> None:
    data = draft().model_dump()
    template = data["findings"][0]
    data["findings"] = tuple(
        {**template, "finding_id": f"finding-{index}"} for index in range(16)
    )
    if bad_findings:
        for row in data["findings"]:
            row["text"] = word("Invented 999")
    data["executive_finding_ids"] = ("missing-a", "missing-b", "missing-c")
    prepared = prepare_synthesis(DraftSynthesis.model_validate(data), bundle(), now=NOW)
    assert len(prepared.findings) == (0 if bad_findings else 16)
    assert len(prepared.excluded) == (19 if bad_findings else 3)
    assert not prepared.executive_finding_ids and prepared.partial
    assert PreparedSynthesis.model_validate_json(prepared.model_dump_json()) == prepared


def test_denied_source_remains_global_even_beside_bad_wording() -> None:
    data = bundle().model_dump()
    for row in data["evidence"]:
        if row["evidence_id"] == "e-0-price":
            row["model_allowed"] = False
    source = StrategyBundle.model_validate(data)
    proposed = draft().model_dump()
    proposed["findings"][0]["text"] = word("Wrong 999")
    with pytest.raises(ValueError, match="permission"):
        prepare_synthesis(DraftSynthesis.model_validate(proposed), source, now=NOW)


def test_known_numeric_fact_cannot_move_to_another_findings_subject() -> None:
    data = draft().model_dump()
    data["findings"][0]["text"] = data["findings"][1]["text"]
    with pytest.raises(ValueError, match="authority"):
        prepare_synthesis(DraftSynthesis.model_validate(data), bundle(), now=NOW)


@pytest.mark.parametrize(
    "change", ["invalid_wording", "missing", "incomplete", "rejected"]
)
def test_one_review_failure_preserves_other_findings(change: str) -> None:
    synthesis = prepare_synthesis(draft(), bundle(), now=NOW)
    data = review(synthesis).model_dump()
    if change == "invalid_wording":
        data["decisions"][0]["reason"] = word("Unsupported 999")
    elif change == "missing":
        data["decisions"] = data["decisions"][1:]
    elif change == "incomplete":
        data["decisions"][0]["checked_evidence_ids"] = ("e-0-positioning",)
    else:
        data["decisions"][0]["status"] = "reject"
    proposed = DraftReview.model_validate(data)
    accepted = prepare_review(proposed, synthesis, bundle(), now=NOW)
    assert accepted.partial
    assert [row.finding_id for row in accepted.decisions] == ["finding-1"]
    assert accepted.executive_finding_ids == ("finding-1",)
    assert accepted.excluded[0].unit_id == "finding-0"
    assert accepted.provider_output_sha256 == fingerprint(
        proposed.model_dump(mode="json")
    )
    assert PreparedReview.model_validate_json(accepted.model_dump_json()) == accepted


def test_invalid_global_review_note_does_not_discard_valid_independent_units() -> None:
    synthesis = prepare_synthesis(draft(), bundle(), now=NOW)
    data = review(synthesis).model_dump()
    data["limitations"] = word("Wrong 999")
    accepted = prepare_review(
        DraftReview.model_validate(data), synthesis, bundle(), now=NOW
    )
    assert accepted.partial and accepted.limitations is None
    assert len(accepted.decisions) == 2
    assert accepted.excluded[0].unit_id is None
    assert accepted.excluded[0].reason == "review_limitations_invalid"


@pytest.mark.parametrize(
    "change", ["unknown_finding", "unknown_source", "duplicate", "foreign_number"]
)
def test_review_identity_and_source_authority_remain_global(change: str) -> None:
    synthesis = prepare_synthesis(draft(), bundle(), now=NOW)
    data = review(synthesis).model_dump()
    if change == "unknown_finding":
        data["decisions"][0]["finding_id"] = "foreign"
    elif change == "unknown_source":
        data["decisions"][0]["checked_evidence_ids"] = ("foreign",)
    elif change == "duplicate":
        data["decisions"][1]["finding_id"] = "finding-0"
    else:
        data["decisions"][0]["reason"] = draft().findings[1].text.model_dump()
    with pytest.raises(ValueError, match="identity|permission|authority"):
        prepare_review(DraftReview.model_validate(data), synthesis, bundle(), now=NOW)


def test_all_failed_units_yield_no_publishable_analysis_or_summary() -> None:
    data = draft().model_dump()
    for row in data["findings"]:
        row["text"] = word("Invalid 999")
    prepared = prepare_synthesis(DraftSynthesis.model_validate(data), bundle(), now=NOW)
    assert prepared.partial
    assert not prepared.findings and not prepared.executive_finding_ids
    assert len(prepared.excluded) == 2


def test_forged_prepared_render_is_rejected_before_review_release() -> None:
    synthesis = prepare_synthesis(draft(), bundle(), now=NOW)
    forged = synthesis.model_copy(
        update={
            "findings": (
                synthesis.findings[0].model_copy(
                    update={
                        "text": synthesis.findings[0].text.model_copy(
                            update={"en": "Wrong"}
                        )
                    }
                ),
                synthesis.findings[1],
            )
        }
    )
    with pytest.raises(ValueError, match="bound semantic fact"):
        prepare_review(review(synthesis), forged, bundle(), now=NOW)


def test_new_protocol_preserves_valid_findings_and_bounded_transport() -> None:
    proposed = draft()
    schema = DraftSynthesis.model_json_schema()
    assert schema["additionalProperties"] is False
    assert schema["properties"]["findings"]["maxItems"] == 16
    assert schema["$defs"]["DraftFinding"]["additionalProperties"] is False
    prepared = prepare_synthesis(proposed, bundle(), now=NOW)
    assert not prepared.partial
    assert len(prepared.findings) == 2
    assert (
        prepare_review(review(prepared), prepared, bundle(), now=NOW).partial is False
    )


@pytest.mark.parametrize("field", ["text", "rationale", "limitations"])
@pytest.mark.parametrize("empty", ["", "   "])
def test_empty_wording_does_not_discard_independent_analysis(
    field: str, empty: str
) -> None:
    proposed = draft().model_dump()
    proposed["findings"][0][field]["zh_cn"] = empty
    prepared = prepare_synthesis(
        DraftSynthesis.model_validate(proposed), bundle(), now=NOW
    )
    assert [row.finding_id for row in prepared.findings] == ["finding-1"]
    assert prepared.partial
    assert prepared.excluded[0].reason == "numeric_wording_invalid"


def test_missing_support_is_local_but_cannot_publish_unsupported_analysis() -> None:
    proposed = draft().model_dump()
    proposed["findings"][0]["supports"] = ()
    proposed["findings"][0]["text"] = word("A claim without cited support.")
    prepared = prepare_synthesis(
        DraftSynthesis.model_validate(proposed), bundle(), now=NOW
    )
    assert [row.finding_id for row in prepared.findings] == ["finding-1"]
    assert prepared.excluded[0].reason == "finding_content_invalid"
    assert prepared.partial


@pytest.mark.parametrize("empty_reason", [True, False])
def test_empty_review_content_is_local_with_explicit_partial_status(
    empty_reason: bool,
) -> None:
    synthesis = prepare_synthesis(draft(), bundle(), now=NOW)
    proposed = review(synthesis).model_dump()
    if empty_reason:
        proposed["decisions"][0]["reason"] = word("")
    else:
        proposed["decisions"][0]["checked_evidence_ids"] = ()
    prepared = prepare_review(
        DraftReview.model_validate(proposed), synthesis, bundle(), now=NOW
    )
    assert [row.finding_id for row in prepared.decisions] == ["finding-1"]
    assert prepared.executive_finding_ids == ("finding-1",)
    assert prepared.partial
    assert prepared.excluded[0].reason == (
        "review_wording_invalid" if empty_reason else "review_incomplete"
    )


def test_verified_name_reference_survives_unit_and_review_preparation() -> None:
    source = bundle()
    names = build_numeric_catalog(source, now=NOW).subject_names
    proposed = draft().model_dump()
    proposed["findings"][0]["rationale"] = word(names[0].marker)
    synthesis = prepare_synthesis(
        DraftSynthesis.model_validate(proposed), source, now=NOW
    )
    assert not synthesis.partial
    assert synthesis.findings[0].rationale.en == names[0].title
    assert synthesis.findings[0].rationale.numeric_facts.subject_names == (names[0],)
    result = prepare_review(review(synthesis), synthesis, source, now=NOW)
    assert not result.partial


@pytest.mark.parametrize("stage", ["synthesis", "review", "prepared"])
def test_subject_name_reference_cannot_cross_finding_subjects(stage: str) -> None:
    from game_market_intel.research_reports.strategy_numeric_facts import (
        NumericTemplate,
    )
    from game_market_intel.research_reports.strategy_semantic_units import bind_wording

    source = bundle()
    catalog = build_numeric_catalog(source, now=NOW)
    other = catalog.subject_names[1]
    synthesis = prepare_synthesis(draft(), source, now=NOW)
    if stage == "synthesis":
        proposed = draft().model_dump()
        proposed["findings"][0]["rationale"] = word(other.marker)
        with pytest.raises(ValueError, match="outside"):
            prepare_synthesis(DraftSynthesis.model_validate(proposed), source, now=NOW)
    elif stage == "review":
        proposed_review = review(synthesis).model_dump()
        proposed_review["decisions"][0]["reason"] = word(other.marker)
        with pytest.raises(ValueError, match="outside"):
            prepare_review(
                DraftReview.model_validate(proposed_review), synthesis, source, now=NOW
            )
    else:
        prepared = synthesis.model_dump()
        prepared["findings"][0]["rationale"] = bind_wording(
            NumericTemplate.model_validate(word(other.marker)), catalog
        ).model_dump()
        forged = PreparedSynthesis.model_validate(prepared)
        with pytest.raises(ValueError, match="source authority"):
            prepare_review(review(forged), forged, source, now=NOW)
