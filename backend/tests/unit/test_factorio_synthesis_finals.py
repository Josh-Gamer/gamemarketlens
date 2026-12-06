"""The two findings use the saved revision and their individual evidence roles."""

import json
from copy import deepcopy
from hashlib import sha256

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    factorio_comparison as comparison,
)
from game_market_intel.research_reports.quality_pair import (
    factorio_synthesis_finals as scope,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Answer, Packet, encoded
from game_market_intel.research_reports.quality_pair.graph import LANGUAGES
from game_market_intel.research_reports.quality_pair.localized_quote_review import (
    ScopedFindingRevisions,
)
from game_market_intel.research_reports.report_language import ReportLanguage


def fixture(monkeypatch: pytest.MonkeyPatch) -> tuple[Packet, Answer]:
    units, edits, evidence = [], [], {}
    for key, (section, refs) in scope.TARGETS.items():
        original = {
            lang: dict(text=key + lang, rationale="old", limitations="scope " + lang)
            for lang in LANGUAGES
        }
        rationale = {lang: "new " + lang for lang in LANGUAGES}
        unit = dict(
            unit_id=key,
            section=section,
            subject_ids=["subject-0"],
            confidence="low",
            classification="analysis_judgement",
            draft=original["en"],
            prior=original,
            support=list(refs[:-1]),
            contrary=[refs[-1]],
            source_credits={},
            decision={
                "returned_fields": [lang + "/rationale" for lang in LANGUAGES],
                "returned_languages": list(LANGUAGES),
            },
        )
        units.append(unit)
        edits.append(
            dict(unit_id=key, edits=[dict(field="rationale", readings=rationale)])
        )
        evidence.update({ref: {"statement": ref} for ref in refs})
        for lang in LANGUAGES:
            values = [
                original[lang]["text"],
                rationale[lang],
                original[lang]["limitations"],
            ]
            monkeypatch.setitem(
                scope.WORDING[lang], key, sha256(encoded(values).encode()).hexdigest()
            )
    material = dict(
        subject=scope.SAMPLE.title,
        edition_sha256="b" * 64,
        units=units,
        evidence=evidence,
    )
    packet = Packet({"input": encoded(material)}, ScopedFindingRevisions)
    data = dict(edition_sha256=material["edition_sha256"], items=edits)
    answer = Answer(packet.fingerprint, "resp_test", data)
    monkeypatch.setitem(
        scope.RECEIPTS, 158, (packet.fingerprint, "c" * 64, canonical_sha256(data))
    )
    return packet, answer


@pytest.mark.parametrize(
    "ordinal,language", [(176, "en"), (177, "zh-CN"), (178, "zh-TW")]
)
def test_one_language_final(
    monkeypatch: pytest.MonkeyPatch, ordinal: int, language: ReportLanguage
) -> None:
    packet, answer = fixture(monkeypatch)
    flow = scope.ballot(scope.FINALS[ordinal], packet, answer)
    step = next(flow)
    query = json.loads(step.packet.wire["input"])
    assert step.ordinal == ordinal and step.packet.wire["max_output_tokens"] == 16384
    assert scope.MAXIMUM_NANO_USD == 728_364_000
    decisions: Row = {}
    for unit in query["units"]:
        key = unit["unit_id"]
        assert unit["draft"]["rationale"] == "new " + language
        assert unit["draft"]["limitations"] == "scope " + language
        refs = list(scope.TARGETS[key][1])
        assert unit["support"] == refs[:-1] and unit["contrary"] == refs[-1:]
        assert set(unit["evidence"]) == set(refs)
        decisions[key] = dict(verdict="accept_supported", e=refs, x="matches")
    receipt = dict(edition_sha256=query["edition_sha256"], decisions=decisions)
    with pytest.raises(StopIteration) as completed:
        flow.send(Answer(step.packet.fingerprint, "resp_final", receipt))
    assert completed.value.value[1]["retained"].keys() == scope.TARGETS.keys()
    bad = deepcopy(receipt)
    next(iter(bad["decisions"].values()))["e"].pop()
    flow = scope.ballot(scope.FINALS[ordinal], packet, answer)
    again = next(flow)
    with pytest.raises(ValueError):
        flow.send(Answer(again.packet.fingerprint, "resp_bad", bad))


@pytest.mark.parametrize("ordinal,language", [(185, "zh-CN"), (186, "zh-TW")])
def test_comparison_only_changes_one_bound_rationale(
    monkeypatch: pytest.MonkeyPatch, ordinal: int, language: ReportLanguage
) -> None:
    packet, answer = fixture(monkeypatch)
    original, _ = scope.select(language, packet, answer)
    key = comparison.CONTRAST
    edited = "corrected experience " + language
    draft = {**original[key]["draft"], "rationale": edited}
    digest = sha256(
        encoded([draft[k] for k in ("text", "rationale", "limitations")]).encode()
    ).hexdigest()
    monkeypatch.setitem(
        comparison.WORDING, language, (sha256(edited.encode()).hexdigest(), digest)
    )
    final = comparison.FINALS[ordinal]
    selected, evidence = comparison.select(final, packet, answer, edited)
    assert selected[comparison.CORE] == original[comparison.CORE]
    assert selected[key] == {**original[key], "draft": draft}
    with pytest.raises(ValueError):
        comparison.select(final, packet, answer, edited + "!")
    flow = comparison.ballot(final, selected, evidence)
    step = next(flow)
    query = json.loads(step.packet.wire["input"])
    assert step.ordinal == ordinal and comparison.MAXIMUM_NANO_USD == 485_576_000
    (unit,) = query["units"]
    refs = list(scope.TARGETS[key][1])
    assert unit["unit_id"] == key and unit["draft"] == draft
    assert set(unit["evidence"]) == set(refs)
    votes = {key: {"verdict": "accept_supported", "e": refs, "x": "supported"}}
    response = {"edition_sha256": query["edition_sha256"], "decisions": votes}
    with pytest.raises(StopIteration) as completed:
        flow.send(Answer(step.packet.fingerprint, "resp_test", response))
    assert completed.value.value[1]["retained"].keys() == {key}
    flow = comparison.ballot(final, selected, evidence)
    step = next(flow)
    votes[key]["e"] = refs[:-1]
    with pytest.raises(ValueError):
        flow.send(Answer(step.packet.fingerprint, "resp_bad", response))


def test_reject_changed_revision_and_wording(monkeypatch: pytest.MonkeyPatch) -> None:
    packet, answer = fixture(monkeypatch)
    changed = deepcopy(answer.value)
    changed["items"][0]["edits"][0]["readings"]["zh-CN"] = "different"
    with pytest.raises(ValueError, match="settled"):
        scope.select(
            "zh-CN", packet, Answer(packet.fingerprint, answer.response_id, changed)
        )
    with pytest.raises(ValueError, match="wording"):
        scope._select("zh-CN", json.loads(packet.wire["input"]), changed)
