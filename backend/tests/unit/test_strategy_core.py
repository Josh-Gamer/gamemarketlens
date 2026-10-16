"""Original synthetic cases with independent numeric and rejection expectations."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import (
    StrategyBundle,
    StrategyReviewContent,
    StrategySynthesisContent,
    Wording,
)
from game_market_intel.research_reports.strategy_figures import SavedStrategy, figures

NOW = datetime(2026, 10, 5, 18, tzinfo=UTC)


def wording(en: str, cn: str, tw: str) -> dict[str, str]:
    return {"en": en, "zh_cn": cn, "zh_tw": tw}


def bundle(*, prices: bool = True) -> StrategyBundle:
    evidence: list[dict[str, Any]] = []
    metrics: list[dict[str, Any]] = []
    subjects = []
    descriptions = (
        "A cooperative orchard puzzle with short sessions.",
        "A cooperative factory puzzle with longer sessions.",
        "A competitive orchard strategy with longer sessions.",
    )
    for i, title in enumerate(("Orchard Relay", "Brass Conveyor", "Harvest Rival")):
        subject_id, identity = f"subject-{i}", f"IGDB:{100 + i}"
        original_hash = str(i) * 64
        subjects.append(
            {
                "subject_id": subject_id,
                "title": title,
                "role": "target" if i == 0 else "direct_competitor",
                "original_sha256": original_hash,
                "original_report_id": "report-" + str(i) * 12,
                "identity": identity,
                "selection_reason": "Selected by the user for the puzzle audience.",
            }
        )
        for kind in ("positioning", "price"):
            if kind == "price" and (not prices or i == 2):
                continue
            eid = f"e-{i}-{kind}"
            if kind == "positioning":
                statement = descriptions[i]
            else:
                price = ("20.00", "30.00")[i]
                statement = json.dumps(
                    {
                        "country": "US",
                        "shop": {"id": 61, "name": "Steam"},
                        "price": {
                            "amount": price,
                            "amountInt": int(Decimal(price) * 100),
                            "currency": "USD",
                        },
                        "regular": {
                            "amount": price,
                            "amountInt": int(Decimal(price) * 100),
                            "currency": "USD",
                        },
                        "cut": 0,
                        "voucher": None,
                        "platforms": [{"id": 1, "name": "Windows"}],
                        "drm": [],
                        "timestamp": NOW.isoformat(),
                        "expiry": None,
                        "url": f"https://example.com/offer/{i}",
                    }
                )
                metrics.append(
                    {
                        "metric_id": f"m-{i}",
                        "subject_id": subject_id,
                        "evidence_id": eid,
                        "name": "dated_price",
                        "value": price,
                        "currency": "USD",
                        "region": "US",
                        "platform": "Windows",
                        "product": identity,
                        "shop": "itad-shop-61",
                        "observed_at": NOW.isoformat(),
                        "nature": "observed",
                    }
                )
            evidence.append(
                {
                    "evidence_id": eid,
                    "subject_id": subject_id,
                    "source_id": f"s-{i}-{kind}",
                    "source_url": f"https://example.com/game/{i}/{kind}",
                    "attribution": "Original synthetic material",
                    "original_fact_id": f"fact-{i}-{kind}",
                    "locator": f"/{kind}",
                    "section": "product_positioning"
                    if kind == "positioning"
                    else "pricing_and_promotions",
                    "statement": statement,
                    "observed_at": NOW.isoformat(),
                    "retrieved_at": NOW.isoformat(),
                    "time_basis": "source_observation"
                    if kind == "price"
                    else "retrieved_snapshot",
                    "original_sha256": original_hash,
                    "content_sha256": hashlib.sha256(statement.encode()).hexdigest(),
                    "nature": "source_fact",
                    "reading_extent": "retained_fact",
                    "model_allowed": True,
                    "web_allowed": True,
                    "pdf_allowed": True,
                }
            )
    return StrategyBundle.model_validate_json(
        json.dumps(
            {
                "scope": {
                    "purpose": "Evaluate positioning for a publisher discussion",
                    "platform": "Windows",
                    "region": "US",
                    "as_of": NOW.isoformat(),
                    "subjects": subjects,
                },
                "evidence": evidence,
                "metrics": metrics,
                "limitations": ["Original synthetic cases; no population inference."],
                "synthetic": True,
            }
        )
    )


def synthesis() -> StrategySynthesisContent:
    finding = {
        "finding_id": "finding-position",
        "section": "product_positioning",
        "kind": "analysis_judgement",
        "text": wording(
            "Short cooperative sessions are a positioning hypothesis.",
            "短时合作体验是一项定位假设。",
            "短時合作體驗是一項定位假設。",
        ),
        "rationale": wording(
            "The selected descriptions distinguish session length and cooperation.",
            "所选描述在时长与合作方式上存在差异。",
            "所選描述在時長與合作方式上存在差異。",
        ),
        "subject_ids": ["subject-0", "subject-1", "subject-2"],
        "supports": ["e-0-positioning", "e-1-positioning"],
        "counterevidence": ["e-2-positioning"],
        "confidence": "limited",
        "limitations": wording(
            "Descriptions do not establish demand.",
            "产品描述不能证明需求。",
            "產品描述不能證明需求。",
        ),
        "condition": None,
        "validation_metric": None,
        "stop_condition": None,
        "priority": None,
    }
    rejected = {
        **finding,
        "finding_id": "finding-rejected",
        "text": wording(
            "This game will dominate the market.",
            "该游戏将主导市场。",
            "該遊戲將主導市場。",
        ),
    }
    return StrategySynthesisContent.model_validate_json(
        json.dumps(
            {
                "findings": [finding, rejected],
                "executive_finding_ids": ["finding-position", "finding-rejected"],
            }
        )
    )


class FakeResponses:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def parse(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        if kwargs["text_format"] is StrategySynthesisContent:
            return SimpleNamespace(output_parsed=synthesis())
        assert kwargs["text_format"] is StrategyReviewContent
        draft = json.loads(kwargs["input"])["draft"]
        return SimpleNamespace(
            output_parsed=StrategyReviewContent.model_validate_json(
                json.dumps(
                    {
                        "decisions": [
                            {
                                "finding_id": row["finding_id"],
                                "status": "reject"
                                if row["finding_id"] == "finding-rejected"
                                else "limited",
                                "reason": wording(
                                    "Descriptions support comparison, "
                                    "not market demand.",
                                    "描述支持比较，但不能证明市场需求。",
                                    "描述支持比較，但不能證明市場需求。",
                                ),
                                "checked_evidence_ids": [
                                    *row["supports"],
                                    *row["counterevidence"],
                                ],
                            }
                            for row in draft["findings"]
                        ],
                        "limitations": wording(
                            "Only the selected descriptions were available.",
                            "仅有所选产品描述。",
                            "僅有所選產品描述。",
                        ),
                    }
                )
            )
        )


def saved() -> tuple[SavedStrategy, FakeResponses]:
    fake = FakeResponses()
    result = generate_strategy(
        bundle(),
        client=cast(OpenAIClient, SimpleNamespace(responses=fake)),
        model="synthetic-model",
        run_id=UUID(int=51),
        clock=lambda: NOW,
        check=lambda: None,
    )
    return result, fake


def test_two_roles_and_rejection_closes_summary() -> None:
    result, fake = saved()
    assert len(fake.calls) == 2
    assert [f.finding_id for f in result.artifact.accepted] == ["finding-position"]
    assert result.artifact.executive == result.artifact.accepted
    assert "draft" not in json.loads(fake.calls[0]["input"])
    assert json.loads(fake.calls[1]["input"])["draft"]["findings"][1]["finding_id"] == (
        "finding-rejected"
    )
    assert SavedStrategy.model_validate_json(result.model_dump_json()) == result


def test_independent_price_geometry_and_missing_row() -> None:
    matrix, price = figures(bundle())
    assert matrix.kind == "positioning_matrix"
    assert price.kind == "price_bars"
    assert price.axis_max == Decimal("30")
    assert [r.extent for r in price.rows] == [667, 1000, None]
    assert [r.relative_to_target_percent for r in price.rows] == [
        Decimal("0"),
        Decimal("50"),
        None,
    ]
    assert price.rows[2].value is None
    assert price.rows[2].missing_reason == "not_comparable"
    assert price.rows[0].evidence_ids == ("e-0-price",)


@pytest.mark.parametrize(
    ("peer", "axis", "extent", "relative"),
    [
        ("0.000000000002", "2E-12", 500, "100.00"),
        ("1000000000", "1000000000", 0, "99999999999999999999900.00"),
    ],
)
def test_retained_price_extremes_have_bounded_decimal_reader_wire(
    peer: str, axis: str, extent: int, relative: str
) -> None:
    data = bundle().model_dump(mode="json")
    for metric, amount in zip(data["metrics"], ("0.000000000001", peer), strict=True):
        metric["value"] = amount
        fact = next(
            row
            for row in data["evidence"]
            if row["evidence_id"] == metric["evidence_id"]
        )
        offer = json.loads(fact["statement"])
        for field in ("price", "regular"):
            offer[field]["amount"] = amount
            offer[field]["amountInt"] = int(Decimal(amount) * 100)
        fact["statement"] = json.dumps(offer)
        fact["content_sha256"] = hashlib.sha256(fact["statement"].encode()).hexdigest()
    # Validate the retained source/metric binding, not only a hand-written figure.
    validated = StrategyBundle.model_validate_json(json.dumps(data))
    chart = next(item for item in figures(validated) if item.kind == "price_bars")
    wire = chart.model_dump(mode="json")
    assert wire["axis_max"] == axis
    assert wire["rows"][0]["value"] == "1E-12"
    assert wire["rows"][0]["extent"] == extent
    assert wire["rows"][1]["relative_to_target_percent"] == relative
    assert wire["rows"][2]["value"] is None


def test_missing_prices_do_not_force_price_figure() -> None:
    result = figures(bundle(prices=False))
    assert [f.kind for f in result] == ["positioning_matrix"]


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("value", "200"),
        ("currency", "EUR"),
        ("region", "GB"),
        ("platform", "PlayStation"),
        ("product", "IGDB:999"),
        ("shop", "itad-shop-35"),
        ("subject_id", "subject-1"),
        ("evidence_id", "unknown"),
        ("observed_at", "2026-10-04T18:00:00Z"),
        ("nature", "estimated"),
    ],
)
def test_metric_source_mismatch_rejected(key: str, value: str) -> None:
    data = bundle().model_dump(mode="json")
    data["metrics"][0][key] = value
    with pytest.raises(ValidationError):
        StrategyBundle.model_validate_json(json.dumps(data))


def test_no_model_permission_propagates_to_metrics() -> None:
    data = bundle().model_dump(mode="json")
    data["evidence"][1]["model_allowed"] = False
    selected = StrategyBundle.model_validate_json(json.dumps(data))
    visible = selected.model_input()
    assert "e-0-price" not in json.dumps(visible)
    assert len(figures(selected)) == 2  # Display permission is independently retained.


def test_no_export_permission_excludes_dependent_figure_value() -> None:
    data = bundle().model_dump(mode="json")
    data["evidence"][1]["pdf_allowed"] = False
    selected = StrategyBundle.model_validate_json(json.dumps(data))
    assert [f.kind for f in figures(selected)] == ["positioning_matrix"]


def test_tampered_geometry_and_manifest_rejected() -> None:
    result, _ = saved()
    data = result.model_dump(mode="json")
    data["figures"][1]["rows"][0]["extent"] = 900
    with pytest.raises(ValidationError):
        SavedStrategy.model_validate_json(json.dumps(data))
    data = result.model_dump(mode="json")
    data["artifact"]["roles"][1]["input_sha256"] = "0" * 64
    with pytest.raises(ValidationError):
        SavedStrategy.model_validate_json(json.dumps(data))


@pytest.mark.parametrize(
    "month, number",
    [
        ("January", 1),
        ("February", 2),
        ("March", 3),
        ("April", 4),
        ("May", 5),
        ("June", 6),
        ("July", 7),
        ("August", 8),
        ("September", 9),
        ("October", 10),
        ("November", 11),
        ("December", 12),
    ],
)
def test_equivalent_calendar_months_preserve_wording(month: str, number: int) -> None:
    text = {
        "en": f"2 observations in {month}: USD 4.99, previously USD 19.99.",
        "zh_cn": f"2 个观测值，{number} 月：USD 4.99，原价 USD 19.99。",
        "zh_tw": f"2 個觀測值，{number:02d}月：USD 4.99，原價 USD 19.99。",
    }
    assert Wording(**text).model_dump() == text


@pytest.mark.parametrize("language", ["zh_cn", "zh_tw"])
@pytest.mark.parametrize(
    "changed",
    [
        "2 个观测值，8 月：USD 4.99。",
        "观测值，7 月：USD 4.99。",
        "2 个观测值，7：USD 4.99。",
        "2 个观测值，7 个月：USD 4.99。",
        "2 个观测值，7 月，7 月：USD 4.99。",
        "7 月，2 个观测值：USD 4.99。",
        "2 个观测值，7 月：USD 5.99。",
        "2 个观测值，7 月：USD 4.990。",
        "2 个观测值，17 月：USD 4.99。",
        "2 个观测值，1.7 月：USD 4.99。",
    ],
)
def test_calendar_equivalence_does_not_remove_numeric_guards(
    language: str, changed: str
) -> None:
    text = {
        "en": "2 observations in July: USD 4.99.",
        "zh_cn": "2 个观测值，7 月：USD 4.99。",
        "zh_tw": "2 個觀測值，7 月：USD 4.99。",
    }
    text[language] = changed
    with pytest.raises(ValidationError, match="changed numeric anchors"):
        Wording(**text)


def test_calendar_months_do_not_turn_modal_or_action_words_into_numbers() -> None:
    Wording(
        en="May cost USD 5 in July; march forward with 2 observations.",
        zh_cn="可能花费 USD 5，7 月；利用 2 个观测值继续。",
        zh_tw="可能花費 USD 5，7 月；利用 2 個觀測值繼續。",
    )
    Wording(en="May change.", zh_cn="可能变化。", zh_tw="可能變化。")
    Wording(en="2030-7", zh_cn="2030年7月", zh_tw="2030年7月")
    # Previously accepted text remains readable; this is not a semantic validator.
    Wording(en="The July observation.", zh_cn="七月的观察。", zh_tw="七月的觀察。")


def observation_window_wording() -> dict[str, str]:
    return wording(
        "On 2030-10-10: USD 4.99, previously USD 19.99, 75% off; "
        "expiry 2030-10-24. The log records 22 observations from "
        "2029-10-16 to 2030-10-16, ranging from USD 4.99 to USD 19.99.",
        "2030-10-10：USD 4.99，原价 USD 19.99，优惠 75%；"
        "到期 2030-10-24。记录在 2029-10-16 至 2030-10-16 的期间记录 "
        "22 次观察，价格范围为 USD 4.99 至 USD 19.99。",
        "2030-10-10：USD 4.99，原價 USD 19.99，優惠 75%；"
        "到期 2030-10-24。記錄在 2029-10-16 至 2030-10-16 的期間記錄 "
        "22 次觀察，價格範圍為 USD 4.99 至 USD 19.99。",
    )


def test_bound_observation_window_allows_natural_chinese_word_order() -> None:
    text = observation_window_wording()
    validated = Wording(**text)
    assert validated.model_dump() == text
    assert Wording.model_validate_json(validated.model_dump_json()) == validated


@pytest.mark.parametrize("language", ["zh_cn", "zh_tw"])
@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("22", "23"),
        ("22", "022"),
        ("22", ""),
        ("2029-10-16", "2029-10-17"),
        ("2030-10-16", "2030-10-17"),
        ("2029-10-16 至 2030-10-16", "2030-10-16 至 2029-10-16"),
        ("2029-10-16", "2029-02-30"),
        ("4.99", "5.99"),
        ("19.99", "19.990"),
        ("75%", "70%"),
        ("USD 4.99 至 USD 19.99", "USD 19.99 至 USD 4.99"),
    ],
)
def test_observation_window_preserves_count_dates_and_surrounding_values(
    language: str, old: str, new: str
) -> None:
    text = observation_window_wording()
    text[language] = text[language].replace(old, new)
    with pytest.raises(ValidationError, match="changed numeric anchors"):
        Wording(**text)


@pytest.mark.parametrize(
    "translated",
    [
        "2029-10-16 至 2030-10-16。22 次观察。",
        "2029-10-16 至 2030-10-16 的期间记录 22 次观察。22 次观察。",
        "2029-10-16 至 2030-10-16 的期间记录 22 次观察。USD 4.99。",
        "2030-02-30 至 2030-03-16 的期间记录 22 次观察。",
    ],
)
def test_observation_window_does_not_sort_unbound_or_extra_numbers(
    translated: str,
) -> None:
    with pytest.raises(ValidationError, match="changed numeric anchors"):
        Wording(
            en="22 observations from 2029-10-16 to 2030-10-16.",
            zh_cn=translated,
            zh_tw="2029-10-16 至 2030-10-16 的期間記錄 22 次觀察。",
        )


def test_multiple_observation_windows_cannot_exchange_counts_or_positions() -> None:
    english = (
        "22 observations from 2029-10-16 to 2030-10-16; "
        "3 observations from 2029-01-01 to 2030-01-01."
    )
    first = "2029-10-16 至 2030-10-16 的期间记录 22 次观察"
    second = "2029-01-01 至 2030-01-01 的期间记录 3 次观察"
    Wording(en=english, zh_cn=first + second, zh_tw=first + second)
    for changed in (
        second + first,
        first.replace("22", "3") + second.replace("3 次", "22 次"),
    ):
        with pytest.raises(ValidationError, match="changed numeric anchors"):
            Wording(en=english, zh_cn=changed, zh_tw=first + second)


def test_language_numeric_change_rejected() -> None:
    with pytest.raises(ValidationError):
        Wording(en="Price 20", zh_cn="价格 30", zh_tw="價格 20")
    with pytest.raises(ValidationError):
        Wording(
            en="April 9, 2030: 4.99 / 19.99",
            zh_cn="2030年4月9日：4.99 / 19.99",
            zh_tw="2030年4月9日：4.99 / 19.99",
        )
    wording = Wording(
        en="2030-04-09: USD 4.99, previously USD 19.99, 75% off.",
        zh_cn="2030-04-09：USD 4.99，原价 USD 19.99，优惠 75%。",
        zh_tw="2030-04-09：USD 4.99，原價 USD 19.99，優惠 75%。",
    )
    assert wording.zh_cn.startswith("2030-04-09")
