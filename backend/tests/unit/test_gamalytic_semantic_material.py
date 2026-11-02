"""Commercial numeric bindings over real typed saved fixtures, without live I/O."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.gamalytic_presentation import CommercialChannel
from game_market_intel.research_reports.gamalytic_semantic_material import (
    GamalyticSemanticMaterial,
    project_gamalytic_semantics,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_numeric_facts import (
    LANGUAGES,
    NumericCatalog,
    NumericFact,
    NumericTemplate,
    NumericWordingProof,
    SubjectName,
)

if TYPE_CHECKING:
    from test_gamalytic_presentation import saved
else:
    from tests.unit.test_gamalytic_presentation import saved


def context(value: GamalyticPhaseResult) -> ProductExecutionContext:
    binding = value.binding
    return ProductExecutionContext(
        binding.owner_user_id, binding.attempt_id, binding.request_sha256
    )


def names(value: GamalyticPhaseResult) -> tuple[SubjectName, ...]:
    return tuple(
        SubjectName(
            subject_id=call.request.subject_id,
            title="Verified title " + call.request.subject_id,
        )
        for call in value.binding.calls
    )


def material(
    value: GamalyticPhaseResult, channel: CommercialChannel = "model"
) -> GamalyticSemanticMaterial:
    return project_gamalytic_semantics(
        value,
        context(value),
        execution_sha256=value.binding.execution_sha256,
        subjects=names(value),
        channel=channel,
        now=value.completed_at,
        check=lambda: None,
    )


@pytest.mark.parametrize("channel", ["model", "web", "pdf"])
def test_saved_values_evidence_and_meaning_rebind_in_every_channel(
    channel: CommercialChannel,
) -> None:
    value = saved()
    before = value.model_dump_json()
    result = material(value, channel)
    assert len(result.evidence) == 5 and len(result.catalog.facts) == 4
    assert result.catalog.version == "semantic-numeric-catalog-v3"
    assert [(fact.meaning, fact.value, fact.unit) for fact in result.catalog.facts] == [
        ("estimated_copies_sold", Decimal(12), "copies"),
        ("estimated_players", Decimal(15), "players"),
        ("estimated_owners", Decimal(0), "owners"),
        ("estimated_average_playtime", Decimal("1.25"), "hours"),
    ]
    rows = {row.evidence_id: row for row in result.evidence}
    for fact in result.catalog.facts:
        row = rows[fact.evidence_id]
        assert row.nature == "supplier_estimate"
        assert row.time_basis == "retrieved_snapshot"
        assert row.observed_at == fact.observed_at == row.retrieved_at
        assert (
            fact.evidence_sha256 == hashlib.sha256(row.statement.encode()).hexdigest()
        )
        assert json.loads(row.statement)["value"] == str(fact.value)
        assert fact.subject_title.startswith("Verified title")
        assert fact.evidence_id in {
            item.evidence_id for item in result.presentation.subjects[0].metrics
        }
    assert result.evidence[0].nature == "source_fact"
    assert result.evidence[0].reading_extent == "bounded_excerpt"
    assert result.evidence[0].locator == "/description"
    assert "full store text" in result.limitations[4]
    assert value.model_dump_json() == before
    reopened = GamalyticPhaseResult.model_validate_json(before)
    assert material(reopened, channel) == result
    assert (
        NumericCatalog.model_validate_json(result.catalog.model_dump_json())
        == result.catalog
    )
    assert not any(
        row.locator in {"/revenue", "/totalRevenue"} for row in result.evidence
    )


def test_semantic_reordering_and_inline_units_keep_estimates_explicit() -> None:
    catalog = material(saved()).catalog
    copies, players, owners, hours = catalog.facts
    wording = NumericTemplate(
        en=(
            f"{copies.marker}; players {players.marker}; "
            f"owners {owners.marker}; time {hours.marker}."
        ),
        zh_cn=(
            f"时长{hours.marker}，拥有者{owners.marker}，"
            f"玩家{players.marker}，销量{copies.marker}。"
        ),
        zh_tw=(
            f"玩家{players.marker}，銷量{copies.marker}，"
            f"時長{hours.marker}，擁有者{owners.marker}。"
        ),
    )
    proof = NumericWordingProof.bind(wording, catalog)
    rendered = {locale: wording.render(catalog, locale) for locale in LANGUAGES}
    proof.validate_rendered(catalog, rendered)
    assert "12 copies (estimated)" in wording.render(catalog, "en", detailed=False)
    assert "0 位拥有者（估计）" in wording.render(catalog, "zh-CN", detailed=False)
    assert "1.25 小時（估計）" in wording.render(catalog, "zh-TW", detailed=False)
    assert "供应商基准时间及地域范围未知" in rendered["zh-CN"]


@pytest.mark.parametrize("change", ["value", "unit", "meaning", "subject", "evidence"])
def test_forged_numeric_proof_cannot_survive_saved_source_reprojection(
    change: str,
) -> None:
    value = saved()
    correct = material(value).catalog
    data = correct.model_dump()
    fact = data["facts"][0]
    if change == "value":
        fact["value"] = Decimal(13)
    elif change == "unit":
        fact["unit"] = "owners"
    elif change == "meaning":
        fact.update(meaning="estimated_players", unit="players")
    elif change == "subject":
        fact["subject_id"] = "another-subject"
    else:
        fact["evidence_id"] = "another-evidence"
    if change == "unit":
        with pytest.raises(ValueError, match="unit"):
            NumericCatalog.model_validate(data)
        return
    forged = NumericCatalog.model_validate(data)
    marker = forged.facts[0].marker
    wording = NumericTemplate(en=marker, zh_cn=marker, zh_tw=marker)
    proof = NumericWordingProof.bind(wording, forged)
    forged_rendered = {locale: wording.render(forged, locale) for locale in LANGUAGES}
    with pytest.raises(ValueError, match="catalog"):
        proof.validate_rendered(material(value).catalog, forged_rendered)


@pytest.mark.parametrize("state", ["failure", "transport", "denied", "queue"])
@pytest.mark.parametrize("survivors", [0, 1, 2])
def test_ordinary_gaps_preserve_each_independent_valid_subject(
    state: str, survivors: int
) -> None:
    states = ("projection",) * survivors + (state,) * (3 - survivors)
    value = saved("comparisons", states=states)
    before = value.model_dump_json()
    result = material(value)
    assert len(result.catalog.facts) == survivors * 4
    assert len(result.evidence) == survivors * 5
    assert (
        sum(row.state == "available" for row in result.presentation.subjects)
        == survivors
    )
    assert all(row.reason for row in result.presentation.subjects[survivors:])
    assert value.model_dump_json() == before
    assert "complete_success" not in result.catalog.model_dump()


@pytest.mark.parametrize("fields", [{}, {"revenue": 99}, {"players": None}])
def test_identity_or_unqualified_money_cannot_supply_substantive_evidence(
    fields: dict[str, object],
) -> None:
    result = material(saved(fields=fields))
    assert result.presentation.subjects[0].state == "no_qualified_material"
    assert (
        not result.evidence
        and not result.catalog.facts
        and not result.catalog.subject_names
    )


@pytest.mark.parametrize(
    "permission,channel,count",
    [
        ({"model_text": False}, "model", 4),
        ({"model_metrics": False}, "model", 1),
        ({"model_text": False, "model_metrics": False}, "model", 0),
        ({"display": False}, "web", 0),
        ({"export": False}, "pdf", 0),
    ],
)
def test_channel_permission_cannot_be_inherited_from_another_purpose(
    permission: dict[str, Any], channel: CommercialChannel, count: int
) -> None:
    result = material(saved(permission=permission), channel)
    assert len(result.evidence) == count
    if permission.get("model_text") is False:
        assert all(row.locator != "/description" for row in result.evidence)
        source = result.presentation.subjects[0].source
        assert source is None or source.name is None


@pytest.mark.parametrize(
    "change", ["owner", "attempt", "request", "execution", "names"]
)
def test_request_and_verified_subject_boundary_is_not_only_owner_matching(
    change: str,
) -> None:
    value = saved()
    ctx = context(value)
    execution = value.binding.execution_sha256
    subject_names = names(value)
    if change == "owner":
        ctx = replace(ctx, owner_user_id=UUID(int=9))
    elif change == "attempt":
        ctx = replace(ctx, attempt_id=UUID(int=9))
    elif change == "request":
        ctx = replace(ctx, request_sha256="0" * 64)
    elif change == "execution":
        execution = "0" * 64
    else:
        subject_names = ()
    with pytest.raises(ValueError):
        project_gamalytic_semantics(
            value,
            ctx,
            execution_sha256=execution,
            subjects=subject_names,
            channel="model",
            now=value.completed_at,
            check=lambda: None,
        )


@pytest.mark.parametrize("channel", ["web", "pdf", "model"])
def test_execution_expiry_is_distinct_from_saved_reading(
    channel: CommercialChannel,
) -> None:
    value = saved(permission={"retention_until": None})
    expiry = value.records[0].binding.permission.expires_at
    assert expiry
    arguments: dict[str, Any] = {
        "execution_sha256": value.binding.execution_sha256,
        "subjects": names(value),
        "channel": channel,
        "now": expiry + timedelta(days=10),
        "check": lambda: None,
    }
    if channel == "model":
        with pytest.raises(ValueError, match="model-use"):
            project_gamalytic_semantics(value, context(value), **arguments)
    else:
        assert project_gamalytic_semantics(
            value, context(value), **arguments
        ) == material(value, channel)


@pytest.mark.parametrize(
    "version", ["semantic-numeric-catalog-v1", "semantic-numeric-catalog-v2"]
)
def test_new_semantics_do_not_silently_enter_old_catalogs(version: str) -> None:
    data = material(saved()).catalog.model_dump()
    data["version"] = version
    with pytest.raises(ValueError, match="versioned"):
        NumericCatalog.model_validate(data)


@pytest.mark.parametrize("field", ["qualification", "window_start", "unit"])
def test_estimate_cannot_be_relabelled_or_given_an_invented_period(field: str) -> None:
    fact = material(saved()).catalog.facts[0]
    data = fact.model_dump()
    if field == "window_start":
        data.update(
            window_start=fact.observed_at - timedelta(days=1),
            window_end=fact.observed_at,
        )
    else:
        data[field] = "sample_not_population" if field == "qualification" else "count"
    with pytest.raises(ValueError, match="Commercial"):
        NumericFact.model_validate(data)


def test_estimated_counts_keep_source_decimals_and_finite_bound() -> None:
    value = saved(fields={"copiesSold": 1000000000000000, "owners": 1.25})
    first, second = material(value).catalog.facts
    assert first.value == Decimal("1e15")
    assert second.value == Decimal("1.25")
    assert "1.25" in second.read("en")
    with pytest.raises(ValueError, match="nonnegative"):
        NumericFact.model_validate({**first.model_dump(), "value": Decimal("1e15") + 1})


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_external_retention_still_withholds_semantic_material(
    channel: CommercialChannel,
) -> None:
    value = saved()
    deadline = value.records[0].binding.permission.retention_until
    assert deadline
    result = project_gamalytic_semantics(
        value,
        context(value),
        execution_sha256=value.binding.execution_sha256,
        subjects=names(value),
        channel=channel,
        now=deadline,
        check=lambda: None,
    )
    assert result.presentation.subjects[0].reason == "retention_expired"
    assert not result.evidence and not result.catalog.facts


@pytest.mark.parametrize("revoke_at", [1, 4, 6])
def test_current_access_revocation_prevents_returning_private_material(
    revoke_at: int,
) -> None:
    value = saved()
    calls = 0

    def check() -> None:
        nonlocal calls
        calls += 1
        if calls == revoke_at:
            raise PermissionError("Synthetic revoked")

    with pytest.raises(PermissionError, match="revoked"):
        project_gamalytic_semantics(
            value,
            context(value),
            execution_sha256=value.binding.execution_sha256,
            subjects=names(value),
            channel="model",
            now=value.completed_at,
            check=check,
        )
    assert calls == revoke_at


@pytest.mark.parametrize("bad", ["duplicate", "unsafe"])
def test_subject_name_input_is_revalidated(bad: str) -> None:
    value = saved()
    subjects = names(value)
    subjects = (
        (*subjects, *subjects)
        if bad == "duplicate"
        else (subjects[0].model_copy(update={"title": "[[unsafe]]"}),)
    )
    with pytest.raises(ValueError):
        project_gamalytic_semantics(
            value,
            context(value),
            execution_sha256=value.binding.execution_sha256,
            subjects=subjects,
            channel="model",
            now=value.completed_at,
            check=lambda: None,
        )
