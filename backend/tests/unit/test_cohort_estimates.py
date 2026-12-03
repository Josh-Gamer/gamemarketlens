"""Review each saved Gamalytic metric on its own evidence in the successor cohort."""

from __future__ import annotations

import json
from collections.abc import Generator
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import cohort_trial
from game_market_intel.research_reports.quality_pair.cohort_estimates import (
    exact_estimate_text,
    split_estimates,
)
from game_market_intel.research_reports.quality_pair.cohort_manifest import VALLEY
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import review_packet
from game_market_intel.research_reports.quality_pair.graph import LANGUAGES
from game_market_intel.research_reports.quality_pair.saved_estimate import FINDING
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_contract import StrategyEvidence
from tools.verification.publication_fixtures import canonical

if TYPE_CHECKING:
    from test_gamalytic_presentation import saved
    from test_gamalytic_semantic_material import material
else:
    from tests.unit.test_gamalytic_presentation import saved
    from tests.unit.test_gamalytic_semantic_material import material

COPIES = "f-estimated-steam-copies"
PLAYTIME = "f-estimated-steam-playtime"
COMBINED = {
    "en": "Gamalytic estimates 12 Steam copies sold and 1.247 hours played on average.",
    "zh-CN": "Gamalytic 估算 Steam 销量为 12 份，平均游玩时长为 1.247 小时。",
    "zh-TW": "Gamalytic 估算 Steam 銷量為 12 份，平均遊玩時長為 1.247 小時。",
}


def baseline_wording(lang: str) -> Row:
    rationale, limitations = {
        "en": ("Sales and playtime measure different things.", "Region unknown."),
        "zh-CN": ("销量与时长是不同指标。", "地区未知。"),
        "zh-TW": ("銷量與時長是不同指標。", "地區未知。"),
    }[lang]
    return {"text": COMBINED[lang], "rationale": rationale, "limitations": limitations}


@pytest.fixture
def estimates() -> tuple[Row, Row, dict[str, str]]:
    # Reproject a saved synthetic record through the normal model-purpose boundary.
    projection = material(saved(fields={"copiesSold": 12, "avgPlaytime": 1.247}))
    selected = {
        "estimated_copies_sold": COPIES,
        "estimated_average_playtime": PLAYTIME,
    }
    refs = {
        selected[f.meaning]: f.evidence_id
        for f in projection.catalog.facts
        if f.meaning in selected
    }
    evidence = {
        e.evidence_id: e.model_dump(mode="json")
        for e in projection.evidence
        if e.evidence_id in refs.values()
    }
    unit = dict(
        unit_id=FINDING,
        section="opportunities_and_risks",
        classification="analysis_judgement",
        draft=baseline_wording("en"),
        subject_ids=["subject-0"],
        confidence="limited",
        support=[refs[PLAYTIME], refs[COPIES]],
        contrary=[],
        source_credits={},
    )
    return unit, evidence, refs


@pytest.mark.parametrize(
    ("language", "copies", "hours", "limit"),
    [
        ("en", "12 copies", "1.247 hours", "no data cutoff or geographic coverage"),
        ("zh-CN", "12 份", "1.247 小时", "未提供统计截止日期和地域范围"),
        ("zh-TW", "12 份", "1.247 小時", "未提供統計截止日期及地理範圍"),
    ],
)
def test_original_metric_evidence_has_exact_amount_unit_and_saved_field(
    estimates: tuple[Row, Row, dict[str, str]],
    language: ReportLanguage,
    copies: str,
    hours: str,
    limit: str,
) -> None:
    _, evidence, refs = estimates
    for key, original_amount, locator, other in (
        (COPIES, copies, "/copiesSold", "/avgPlaytime"),
        (PLAYTIME, hours, "/avgPlaytime", "/copiesSold"),
    ):
        source = StrategyEvidence.model_validate_json(json.dumps(evidence[refs[key]]))
        text = exact_estimate_text(source, language)
        assert all(
            s in text for s in ("Gamalytic", "Steam", original_amount, locator, limit)
        )
        assert other not in text and "1.25" not in text
        with pytest.raises(ValueError, match="does not match"):
            exact_estimate_text(source.model_copy(update={"locator": other}), language)


@pytest.mark.parametrize(
    "issue",
    [
        "model_allowed",
        "web_allowed",
        "pdf_allowed",
        "subject_id",
        "original_sha256",
        "evidence_id",
        "unit",
        "provider_as_of",
        "geographic_coverage",
    ],
)
def test_estimate_split_rejects_mixed_authority_or_metric(
    estimates: tuple[Row, Row, dict[str, str]], issue: str
) -> None:
    unit, evidence, refs = estimates
    row = evidence[refs[COPIES]]
    if issue.endswith("_allowed"):
        row[issue] = False
    elif issue in {"unit", "provider_as_of", "geographic_coverage"}:
        replacements = {
            "unit": "hours",
            "provider_as_of": "2026-11-01",
            "geographic_coverage": "US",
        }
        payload = {**json.loads(row["statement"]), issue: replacements[issue]}
        row["statement"] = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        row["content_sha256"] = sha256(row["statement"].encode()).hexdigest()
    else:
        row[issue] = {
            "subject_id": "subject-1",
            "original_sha256": "7" * 64,
            "evidence_id": refs[PLAYTIME],
        }[issue]
    with pytest.raises(ValueError):
        split_estimates({FINDING: unit}, {FINDING: COMBINED.copy()}, evidence)


@pytest.mark.parametrize(
    ("replay_sc97", "retain_parent"), [(True, True), (False, False), (False, True)]
)
def test_independent_metric_review_preserves_original_five_stage_editions(
    estimates: tuple[Row, Row, dict[str, str]],
    replay_sc97: bool,
    retain_parent: bool,
) -> None:
    unit, evidence, refs = estimates
    published = {
        lang: dict(
            unit_id=FINDING,
            original=unit["draft"],
            reading=baseline_wording(lang),
            fact_ids=unit["support"],
        )
        for lang in LANGUAGES
    }
    editions = {
        "baseline": {k: edition(language=k, units=[v]) for k, v in published.items()}
    }
    sample = replace(VALLEY, unit_count=1, shared=())
    previous, _ = review_packet(
        edition(subject=sample.title, units=[unit], evidence=evidence),
        {FINDING: []},
        "Synthetic predecessor",
    )

    def shared() -> Generator[Awaiting, Answer, tuple[Row, Row]]:
        yield Awaiting(sample.previous_review, previous)
        raise AssertionError("Shared phases must not be repeated.")

    original = JointReportExport.model_validate_json(canonical("reader-boundaries"))
    flow = cohort_trial.run(
        sample, shared(), [], original, editions, replay_sc97=replay_sc97
    )
    step = next(flow)
    for offset in (0, 3, 4, 5):
        assert step.ordinal == sample.start + offset
        packet = json.loads(step.packet.wire["input"])
        units = {u["unit_id"]: u for u in packet["units"]}
        expected = {FINDING} if replay_sc97 else {COPIES, PLAYTIME}
        if not replay_sc97 and (offset == 0 or retain_parent):
            expected.add(FINDING)
        assert set(units) == expected
        votes: Row = {}
        for key, row in units.items():
            cites = row["support"]
            if key == FINDING:
                assert cites == unit["support"] and row["evidence"] == evidence
                if not replay_sc97:
                    verdict = (
                        "accept_supported" if retain_parent else "omit_overstatement"
                    )
                    vote = dict(verdict=verdict, x="Checked both claims.", e=cites)
                elif offset == 0:
                    vote = dict(
                        action="accept",
                        reason="supported",
                        evidence_ids=cites,
                        explanation="Both cited records checked.",
                        duplicate_of=None,
                    )
                else:
                    vote = dict(a="accept", r="supported", x="Checked.", e=cites)
            else:
                assert cites == [refs[key]] and row["contrary"] == []
                assert row["evidence"] == {refs[key]: evidence[refs[key]]}
                vote = dict(verdict="accept_supported", x="Checked.", e=cites)
            votes[key] = vote
        response = dict(edition_sha256=packet["edition_sha256"], decisions=votes)
        if not replay_sc97:
            wrong = deepcopy(response)
            wrong["decisions"][COPIES]["e"] = [refs[PLAYTIME]]
            with pytest.raises(ValidationError):
                step.packet.validate(wrong)
        answer = Answer(step.packet.fingerprint, f"synthetic-{offset}", response)
        if offset < 5:
            step = flow.send(answer)
        else:
            with pytest.raises(StopIteration) as done:
                flow.send(answer)
    result, proof = done.value.value
    for lang in LANGUAGES:
        assert result["baseline"][lang]["units"] == [published[lang]]
        candidate = result["candidate"][lang]
        if replay_sc97:
            assert "split_units" not in proof
            assert set(candidate) == {FINDING}
            assert candidate[FINDING]["draft"] == baseline_wording(lang)
            continue
        assert proof["split_units"] == {FINDING: [COPIES, PLAYTIME]}
        assert set(candidate) == (
            {FINDING, COPIES, PLAYTIME} if retain_parent else {COPIES, PLAYTIME}
        )
        if retain_parent:
            assert candidate[FINDING]["draft"] == baseline_wording(lang)
            assert candidate[FINDING]["support"] == unit["support"]
        for key, section, value, other in (
            (COPIES, "opportunities_and_risks", "12", "1.25"),
            (PLAYTIME, "core_experience_and_differentiation", "1.25", "12"),
        ):
            row = candidate[key]
            assert row["section"] == section and row["support"] == [refs[key]]
            assert proof["final"][lang]["decisions"][key]["evidence_ids"] == [refs[key]]
            reading = row["draft"]
            assert value in reading and other not in reading
            assert "Gamalytic" in reading and "Steam" in reading
            qualifications = {
                "en": ("estimates", "no data cutoff", "geographic", "retrieval date"),
                "zh-CN": ("估算", "未提供", "截止日期", "地域范围", "抓取日期"),
                "zh-TW": ("估算", "未提供", "截止日期", "地理範圍", "擷取日期"),
            }
            assert all(q in reading for q in qualifications[lang])
            metric_units = {
                "en": ("copies", "hours"),
                "zh-CN": ("份", "小时"),
                "zh-TW": ("份", "小時"),
            }
            copies, hours = metric_units[lang]
            if key == COPIES:
                assert copies in reading and hours not in reading
                bounds: dict[str, tuple[str, ...]] = {
                    "en": ("unaudited", "sales performance"),
                    "zh-CN": ("未经审计", "销售表现"),
                    "zh-TW": ("未經審計", "銷售表現"),
                }
            else:
                assert hours in reading and copies not in reading
                assert json.loads(evidence[refs[key]]["statement"])["value"] == "1.247"
                bounds = {
                    "en": ("about", "completion time", "content volume", "retention"),
                    "zh-CN": ("约", "通关", "内容量", "留存"),
                    "zh-TW": ("約", "通關", "內容量", "留存"),
                }
            assert all(term in reading for term in bounds[lang])
