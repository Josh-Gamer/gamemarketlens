"""Saved country estimates preserve country, subject, purpose and exact decimals."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_presentation import CommercialChannel
from game_market_intel.research_reports.strategy_numeric_facts import (
    LANGUAGES,
    NumericCatalog,
    NumericFact,
    NumericTemplate,
    NumericWordingProof,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_comparisons import case
    from test_automatic_gamalytic_target import inputs
    from test_commercial_product_phases import commercial_policy
    from test_gamalytic_presentation import FIELDS, saved, view
    from test_gamalytic_semantic_material import material
else:
    from tests.unit.test_automatic_gamalytic_comparisons import case
    from tests.unit.test_automatic_gamalytic_target import inputs
    from tests.unit.test_commercial_product_phases import commercial_policy
    from tests.unit.test_gamalytic_presentation import FIELDS, saved, view
    from tests.unit.test_gamalytic_semantic_material import material


def country_phase() -> GamalyticPhaseBinding:
    data = commercial_policy().model_dump()
    data["gamalytic"]["detail_contract"] = "gamalytic-detail-v2"
    source = inputs(policy=UniformResearchPolicy.model_validate(data))
    return GamalyticPhaseBinding.bind(source.execution, source.bind())


@pytest.mark.parametrize("channel", ["model", "web", "pdf"])
def test_country_percentage_binding_survives_reopen_and_language_order(
    channel: CommercialChannel,
) -> None:
    result = saved(
        phase_binding=country_phase(),
        fields={**FIELDS, "countryData": {"us": 20.125, "CN": 0, "bad": 3}},
    )
    before = result.model_dump_json()
    content = material(result, channel)
    countries = content.presentation.subjects[0].countries
    assert countries and countries.outcome.state == "partial"
    assert countries.outcome.returned_count == 3
    assert len(content.evidence) == 6 and len(content.catalog.facts) == 6
    us, cn = content.catalog.facts[-2:]
    assert us.country_code == "us" and us.value == Decimal("20.125")
    assert cn.country_code == "CN" and cn.value == Decimal(0)
    assert us.evidence_id == cn.evidence_id == countries.evidence_id
    retained = json.loads(content.evidence[-1].statement)
    assert retained["sample_denominator"] == "not_supplied"
    assert retained["measurement_period"] == "not_supplied"
    assert retained["rows"][0]["percentage"] == "20.125"
    assert "not normalized" in " ".join(content.limitations)
    wording = NumericTemplate(
        en=f"{us.marker}; {cn.marker}.",
        zh_cn=f"{cn.marker}；{us.marker}。",
        zh_tw=f"{us.marker}；{cn.marker}。",
    )
    proof = NumericWordingProof.bind(wording, content.catalog)
    proof.validate_rendered(
        content.catalog,
        {language: wording.render(content.catalog, language) for language in LANGUAGES},
    )
    assert "20.13%" in us.read("en", detailed=False, inline=True)
    assert "us" in us.read("zh-CN", detailed=False, inline=True)
    assert "CN" in cn.read("zh-TW", detailed=False, inline=True)
    assert result.model_dump_json() == before
    assert material(type(result).model_validate_json(before), channel) == content


@pytest.mark.parametrize(
    "field,value",
    [
        ("country_code", "CN"),
        ("value", Decimal("20.124")),
        ("meaning", "recommend_percent"),
        ("unit", "players"),
        ("qualification", "gamalytic_estimate_unknown_coverage"),
        ("country_code", None),
        ("value", Decimal(101)),
    ],
)
def test_country_identity_and_meaning_cannot_be_swapped(
    field: str,
    value: object,
) -> None:
    content = material(
        saved(
            phase_binding=country_phase(),
            fields={"countryData": {"us": 20.125}},
        )
    )
    data = content.catalog.model_dump()
    data["facts"][0][field] = value
    if field in {"country_code", "value"} and value in {"CN", Decimal("20.124")}:
        forged = NumericCatalog.model_validate(data)
        marker = forged.facts[0].marker
        wording = NumericTemplate(en=marker, zh_cn=marker, zh_tw=marker)
        proof = NumericWordingProof.bind(wording, forged)
        with pytest.raises(ValueError, match="catalog"):
            proof.validate_rendered(
                content.catalog,
                {language: wording.render(forged, language) for language in LANGUAGES},
            )
    else:
        with pytest.raises(ValueError):
            NumericCatalog.model_validate(data)


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"countryData": None},
        {"countryData": {}},
        {"countryData": {"us": 70, "cn": 60}},
        {"countryData": {"us": "unknown"}},
    ],
)
def test_country_gaps_keep_independent_metrics(fields: dict[str, object]) -> None:
    content = material(
        saved(
            phase_binding=country_phase(),
            fields={**FIELDS, **fields},
        )
    )
    row = content.presentation.subjects[0]
    assert row.state == "available" and row.countries
    assert row.countries.outcome.state == "unavailable"
    assert len(content.evidence) == 5 and len(content.catalog.facts) == 4


@pytest.mark.parametrize(
    "permission,channel",
    [
        ({"model_metrics": False}, "model"),
        ({"display": False}, "web"),
        ({"export": False}, "pdf"),
    ],
)
def test_country_purpose_does_not_inherit_other_grants(
    permission: dict[str, Any],
    channel: CommercialChannel,
) -> None:
    result = saved(
        phase_binding=country_phase(),
        permission=permission,
        fields={"description": "Retained prose", "countryData": {"us": 20}},
    )
    content = material(result, channel)
    assert content.presentation.subjects[0].countries is None
    assert not content.catalog.facts
    assert all(item.locator != "/countryData" for item in content.evidence)


def test_country_only_is_substantive_but_unavailable_country_is_not() -> None:
    first = material(
        saved(
            phase_binding=country_phase(),
            fields={"countryData": {"us": 0}},
        )
    )
    assert first.presentation.subjects[0].state == "available"
    assert len(first.evidence) == len(first.catalog.facts) == 1
    empty = material(
        saved(
            phase_binding=country_phase(),
            fields={"countryData": {"us": None}},
        )
    )
    assert empty.presentation.subjects[0].state == "no_qualified_material"
    assert not empty.evidence and not empty.catalog.facts


def test_source_failure_keeps_other_country_subjects() -> None:
    comparisons = case(detail_contract="gamalytic-detail-v2")
    phase = GamalyticPhaseBinding.bind(comparisons.source.execution, comparisons.bind())
    content = material(
        saved(
            "comparisons",
            phase_binding=phase,
            fields={"countryData": {"us": 25}},
            states=("failure", "projection", "projection"),
        )
    )
    assert len(content.evidence) == len(content.catalog.facts) == 2
    assert content.presentation.subjects[0].state == "failed"
    assert {fact.subject_id for fact in content.catalog.facts} == {
        row.subject_id for row in content.presentation.subjects[1:]
    }


def test_reading_expiry_and_old_catalog_compatibility() -> None:
    result = saved(phase_binding=country_phase(), fields={"countryData": {"us": 20}})
    deadline = result.records[0].binding.permission.retention_until
    assert deadline
    assert view(result, "web", deadline).subjects[0].countries is None
    assert view(result, "pdf", deadline).subjects[0].countries is None
    fact = material(result).catalog.facts[0]
    for version in ("semantic-numeric-catalog-v1", "semantic-numeric-catalog-v2"):
        with pytest.raises(ValueError, match="versioned"):
            NumericCatalog(version=version, facts=(fact,))
    with pytest.raises(ValueError):
        NumericFact.model_validate(
            {
                **fact.model_dump(),
                "window_start": fact.observed_at - timedelta(days=1),
                "window_end": fact.observed_at,
            }
        )
    old = material(saved())
    assert all("country_code" not in item.model_dump() for item in old.catalog.facts)
    assert "countries" not in old.presentation.subjects[0].model_dump()
