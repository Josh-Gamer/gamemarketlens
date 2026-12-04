"""Reusing a settled ballot binds both cited Steam accounts and the unchanged votes."""

import json
from dataclasses import replace
from unittest.mock import Mock
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import attribution_finals as scope
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Answer


def test_independent_finals_have_one_fresh_operation_per_language() -> None:
    originals = {n.operation for n in scope.SAMPLE.nodes}
    assert len({f.node.operation for f in scope.FINALS.values()} - originals) == 3
    assert list(scope.PREVIEWS.values()) == list(scope.FINALS)
    for n, f in scope.FINALS.items():
        assert (f.node.output_cap, f.node.reserve) == (16384, 242788000)
        assert scope.targets(n)[scope.FINDING] == scope.FINDING_REFS
        assert len(scope.targets(n)) == (3 if f.node.language == "zh-TW" else 1)
        assert (f.request, f.observation, f.parsed) == scope.PARENTS[f.previous]
        with pytest.raises(ValueError):
            scope.approved_wording(n, "A different proposed correction")
        with pytest.raises(ValidationError):
            ReadingCommand.model_validate(
                dict(
                    ordinal=str(n),
                    confirmation=str(UUID("172ba3be-cce5-427f-bd53-2375fcb20a0d")),
                    view="reading",
                    arm="baseline",
                    language=f.node.language,
                )
            )


@pytest.mark.parametrize("wrong_source", [False, True])
def test_correction_binds_each_original_and_preserves_unaffected_votes(
    monkeypatch: pytest.MonkeyPatch, wrong_source: bool
) -> None:
    final = scope.FINALS[148]
    ids = [scope.FINDING, *(f"unchanged-{n}" for n in range(26))]
    wording = {"rationale": "One player describes a local authority's decision."}
    monkeypatch.setitem(scope.WORDING_DIGESTS, "en", canonical_sha256(wording))
    votes = {key: {"verdict": "accept_supported", "e": [], "x": key} for key in ids}
    result = {"edition_sha256": "b" * 64, "decisions": votes}
    final = replace(final, parsed=canonical_sha256(result))
    monkeypatch.setitem(scope.FINALS, 148, final)
    facts = []
    sources = []
    records: Row = {}
    for index, ref in enumerate(scope.FINDING_REFS):
        fact = Mock(
            fact_id=ref.removeprefix("e-0-"),
            source_id=f"source-{index}",
            stream="steam_reviews",
            kind="player_text",
            statement=f"A distinct account from player {index}.",
            model_eligible=True,
        )
        source = Mock(source_id=fact.source_id, canonical_url=f"https://steam/{index}")
        facts.append(fact)
        sources.append(source)
        records[ref] = dict(
            statement=fact.statement,
            evidence_id=ref,
            original_fact_id=fact.fact_id,
            source_url=source.canonical_url,
            original_sha256=final.sample.original,
            model_allowed=True,
            web_allowed=True,
            pdf_allowed=True,
        )
    if wrong_source:
        records[scope.FINDING_REFS[1]]["source_url"] = sources[0].canonical_url
    draft = {"headline": "A limited observation", "rationale": "Earlier rationale"}
    rows = [
        {
            "unit_id": scope.FINDING,
            "support": list(scope.FINDING_REFS),
            "contrary": [],
            "evidence": records,
            "draft": draft,
        },
        *({"unit_id": key} for key in ids[1:]),
    ]
    packet = Mock(
        fingerprint=final.request,
        wire={
            "input": json.dumps(
                dict(units=rows, edition_sha256="b" * 64, subject=final.sample.title)
            )
        },
    )
    packet.validate.return_value.model_dump.return_value = result
    original = Mock()
    original.report.structured_facts = facts
    original.report.source_records = sources
    original.report.report_claims = ()
    answer = Answer(final.request, "fixture-response", result)
    if wrong_source:
        with pytest.raises(ValueError, match="Different strategic evidence"):
            scope.prepare(final, original, packet, answer, wording)
        return
    selected, evidence, reuse = scope.prepare(final, original, packet, answer, wording)
    assert list(selected) == [scope.FINDING]
    assert selected[scope.FINDING]["draft"] == {**draft, **wording}
    assert selected[scope.FINDING]["original_wording_sha256"] == canonical_sha256(draft)
    assert evidence == records
    assert reuse["untouched_count"] == 26
    assert reuse["untouched_sha256"] == canonical_sha256({k: votes[k] for k in ids[1:]})
    with pytest.raises(ValueError, match="predecessor"):
        scope.prepare(final, original, packet, replace(answer, value={}), wording)
