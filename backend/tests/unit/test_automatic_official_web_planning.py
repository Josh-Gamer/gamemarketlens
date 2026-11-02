"""Automatic web risk stays with one request; no provider or SQL admission."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote, usage_with_pending
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.research_reports.official_web_binding import (
    WebSupplierQuote as LegacyQuote,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.official_web_quote import WebSupplierQuote
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformOfficialWebPolicy,
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_planning import gamalytic_policy
    from test_automatic_research_planning import compile, context
    from test_continuing_research_policy import compile_at
    from test_official_web_binding import binding
    from test_official_web_projection import discovery
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_planning import gamalytic_policy
    from tests.unit.test_automatic_research_planning import compile, context
    from tests.unit.test_continuing_research_policy import compile_at
    from tests.unit.test_official_web_binding import binding
    from tests.unit.test_official_web_projection import discovery
    from tests.unit.test_strategy_core import NOW


def web_policy(
    *, comparisons: int = 3, ongoing: bool = False, included: bool = False
) -> UniformResearchPolicy:
    data = gamalytic_policy(comparisons=comparisons, ongoing=ongoing).model_dump()
    quote = WebSupplierQuote(
        account_sha256="4" * 64,
        allowance_sha256="5" * 64,
        pricing_evidence_sha256="6" * 64,
        reserve_usd_nano=0 if included else 100,
        charge_basis=(
            "verified-included-charge" if included else "bounded-incremental-charge"
        ),
        synthetic=True,
    )
    data.update(
        version="uniform-research-policy-v9",
        official_web={
            "provider_permission": {
                **data["profile_permission"],
                "authorization_reference": "synthetic-provider-only",
                "model_text": False,
                "model_metrics": False,
                "display": False,
                "export": False,
            },
            "search_quote": quote.model_dump(),
            "extract_quote": {
                **quote.model_dump(),
                "reserve_usd_nano": 0 if included else 200,
                "pricing_evidence_sha256": "7" * 64,
            },
        },
    )
    return UniformResearchPolicy.model_validate(data)


def product(plan: AutomaticResearchPlan) -> ProductAttempt:
    return ProductAttempt(
        owner_user_id=plan.owner_user_id,
        attempt_id=plan.attempt_id,
        request_sha256=plan.request_sha256,
        policy_version="synthetic-web-plan",
        kind="report",
        window=DailyWindow.containing(plan.created_at),
        created_at=plan.created_at,
        stages=plan.stages,
        execution_budget=plan.budget,
        source_charges=plan.source_charges,
    )


@pytest.mark.parametrize("comparisons", [0, 3, 5])
@pytest.mark.parametrize("translate", [False, True])
def test_plan_quote_day_and_phase_include_source_risk_without_extra_model_attempts(
    comparisons: int, translate: bool
) -> None:
    old = compile(gamalytic_policy(comparisons=comparisons), translate=translate)
    plan = compile(web_policy(comparisons=comparisons), translate=translate)
    quote = ProductJobQuote.automatic(plan)
    phases = ProductJobPhaseInventory.automatic(plan)
    previous_phases = ProductJobPhaseInventory.automatic(old)
    value = product(plan)
    assert (plan.version, plan.policy.version, plan.budget.version) == (
        "automatic-research-plan-v7",
        "uniform-research-policy-v9",
        "automatic-product-v6",
    )
    assert quote.version == "product-job-quote-v4"
    assert phases.version == "product-phase-inventory-v3"
    assert plan.model_calls == old.model_calls == (7 if translate else 6)
    assert plan.stages == old.stages
    assert plan.policy.maximum_source_calls == old.policy.maximum_source_calls + 2
    assert plan.reserved_usd_nano == old.reserved_usd_nano + 300
    assert quote.risk_units == value.held_units == plan.reserved_usd_nano
    assert quote.source_reservations == plan.budget.source_reservations
    assert tuple(row.source for row in quote.source_reservations) == (
        "official_web_search",
        "official_web_extract",
    )
    assert plan.deadline_seconds == old.deadline_seconds + 270
    assert phases.execution_seconds == plan.deadline_seconds
    assert phases.protected_headroom_seconds == (
        previous_phases.protected_headroom_seconds
    )
    assert tuple(row.phase for row in phases.phases) == tuple(
        row.phase for row in previous_phases.phases
    )
    for new, previous in zip(phases.phases, previous_phases.phases, strict=True):
        assert new.seconds == previous.seconds + (270 if new.phase == "news" else 0)
    assert plan.budget.strategy_model_seconds == old.budget.strategy_model_seconds
    empty = DailyUsage.from_attempts(value.owner_user_id, value.window, ())
    queued = usage_with_pending(empty, (quote.pending_hold(),))
    admitted = DailyUsage.from_attempts(value.owner_user_id, value.window, (value,))
    assert queued.held_units == admitted.held_units == quote.risk_units
    assert queued.reserved_attempts == admitted.reserved_attempts == 1
    assert queued.paid_attempts == admitted.paid_attempts == 0
    assert queued.successful_reports == admitted.successful_reports == 0
    assert queued.spent_units == admitted.spent_units == 0
    assert AutomaticResearchPlan.model_validate_json(plan.model_dump_json()) == plan
    assert ProductJobQuote.model_validate_json(quote.model_dump_json()) == quote
    with pytest.raises(ValidationError, match="Source charges"):
        ProductAttempt.model_validate({**value.model_dump(), "source_charges": ()})


@pytest.mark.parametrize("owner,game", [(1, 0), (2, 1), (100000, 0)])
def test_standing_policy_is_automatic_but_request_and_fee_bindings_remain_exact(
    owner: int, game: int
) -> None:
    policy = web_policy(ongoing=True)
    encoded = policy.model_dump_json()
    first = compile_at(policy, NOW, owner, game)
    later = compile_at(policy, NOW + timedelta(days=30), owner, game)
    for plan in (first, later):
        assert plan.owner_user_id == UUID(int=owner)
        assert plan.attempt_id == context(owner).attempt_id
        permission = plan.collection_permission("official_web_provider")
        assert permission is not None
        assert permission.expires_at == plan.deadline_at
        assert permission.retention_until is None
        assert not permission.model_text and not permission.display
        plan.require_bound(context(owner), policy, plan.created_at)
        with pytest.raises(ValueError):
            plan.require_bound(context(owner + 1), policy, plan.created_at)
    assert first.sha256 != later.sha256
    assert first.policy.acceptance_owners == ()
    assert first.source_charges == later.source_charges
    assert policy.model_dump_json() == encoded
    assert policy.expires_at is None


@pytest.mark.parametrize("field", ["account_sha256", "allowance_sha256", "synthetic"])
def test_quote_mismatch_is_not_silently_treated_as_an_included_source(
    field: str,
) -> None:
    data = web_policy().model_dump()
    data["official_web"]["extract_quote"][field] = (
        False if field == "synthetic" else "f" * 64
    )
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


@pytest.mark.parametrize(
    "field",
    ["provider_permission", "search_quote", "extract_quote"],
)
def test_missing_policy_fields_are_not_free_or_inferred(field: str) -> None:
    policy = web_policy()
    assert policy.official_web is not None
    data = policy.official_web.model_dump()
    data.pop(field)
    with pytest.raises(ValidationError):
        UniformOfficialWebPolicy.model_validate(data)


@pytest.mark.parametrize(
    "field", ["reserve_usd_nano", "charge_basis", "pricing_evidence_sha256"]
)
def test_missing_quote_fields_are_not_zero(field: str) -> None:
    policy = web_policy()
    assert policy.official_web is not None
    data = policy.official_web.search_quote.model_dump()
    data.pop(field)
    with pytest.raises(ValidationError):
        WebSupplierQuote.model_validate(data)


@pytest.mark.parametrize(
    "version", ["uniform-research-policy-v7", "uniform-research-policy-v8"]
)
def test_web_requires_explicit_successor_and_cannot_be_injected_into_old_policy(
    version: str,
) -> None:
    data = web_policy().model_dump()
    data["version"] = version
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)
    data["version"] = "uniform-research-policy-v9"
    data.pop("official_web")
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


def test_actual_included_quote_still_retains_both_credit_and_money_records() -> None:
    plan = compile(web_policy(included=True))
    assert plan.policy.official_web is not None
    old = compile(gamalytic_policy())
    assert plan.reserved_usd_nano == old.reserved_usd_nano
    assert len(plan.source_charges) == 2
    assert all(
        charge.held_units == 0 and not charge.resolved for charge in plan.source_charges
    )
    assert plan.policy.official_web.search_quote.maximum_credits == 1
    assert plan.policy.official_web.extract_quote.maximum_credits == 1
    assert ProductJobQuote.automatic(plan).source_reservations == (
        plan.budget.source_reservations
    )


@pytest.mark.parametrize("ongoing", [False, True])
def test_finite_external_permission_is_not_extended_by_new_plan(ongoing: bool) -> None:
    data = web_policy(ongoing=ongoing).model_dump()
    expiry = NOW + timedelta(seconds=30)
    data["official_web"]["provider_permission"]["expires_at"] = expiry
    policy = UniformResearchPolicy.model_validate(data)
    with pytest.raises(ValidationError):
        compile(policy)
    assert policy.official_web is not None
    assert policy.official_web.provider_permission.expires_at == expiry


def test_phase_bound_session_and_total_money_limits_still_apply() -> None:
    policy = web_policy()
    compile(policy, session_seconds=150)
    with pytest.raises(SessionAuthorizationRequired):
        compile(policy, session_seconds=149)
    data = policy.model_dump()
    data["official_web"]["search_quote"]["reserve_usd_nano"] = MAX_MONEY
    with pytest.raises(ValidationError, match="risk exceeds"):
        compile(UniformResearchPolicy.model_validate(data))


@pytest.mark.parametrize("case", ["missing", "reordered", "duplicated", "legacy"])
def test_quote_cannot_omit_source_holds_or_downgrade_inventory(case: str) -> None:
    quote = ProductJobQuote.automatic(compile(web_policy()))
    data = quote.model_dump()
    rows = data["source_reservations"]
    if case == "legacy":
        data["version"] = "product-job-quote-v3"
    else:
        data["source_reservations"] = {
            "missing": (),
            "reordered": tuple(reversed(rows)),
            "duplicated": (rows[0], rows[0]),
        }[case]
    with pytest.raises(ValidationError):
        ProductJobQuote.model_validate(data)


@pytest.mark.parametrize("field", ["quote_sha256", "reserved_units"])
def test_requote_rejects_changed_source_quote_or_risk(field: str) -> None:
    quote = ProductJobQuote.automatic(compile(web_policy()))
    data = quote.model_dump()
    data["source_reservations"][0][field] = "f" * 64 if field == "quote_sha256" else 101
    changed = ProductJobQuote.model_validate(data)
    with pytest.raises(ValueError, match="differs from its admission quote"):
        quote.require_same_plan(changed)


def test_journal_projection_uses_automatically_derived_quote_and_attempt() -> None:
    plan = compile(web_policy(ongoing=True))
    web = plan.policy.official_web
    assert web is not None
    call = OfficialWebCollectionBinding.model_validate(
        {
            **binding().model_dump(),
            "owner_user_id": plan.owner_user_id,
            "attempt_id": plan.attempt_id,
            "request_sha256": plan.request_sha256,
            "parent_execution_sha256": plan.sha256,
            "policy_sha256": plan.policy.sha256,
            "supplier_quote": web.search_quote,
            "provider_permission": plan.collection_permission("official_web_provider"),
            "created_at": plan.created_at,
            "deadline_at": plan.deadline_at,
        }
    )
    journal = OfficialWebCollectionRecord(
        binding=call, revision=1, state="reserved", updated_at=plan.created_at
    )
    value = apply_official_web_journal(
        product(plan), journal, policy_sha256=plan.policy.sha256, now=plan.created_at
    )
    assert value.held_units == plan.reserved_usd_nano
    assert value.source_charges[0].receipt is not None
    assert not value.dispatched and not value.successful_report
    journal = journal.dispatch(plan.created_at)
    value = apply_official_web_journal(
        value, journal, policy_sha256=plan.policy.sha256, now=plan.created_at
    )
    daily = DailyUsage.from_attempts(value.owner_user_id, value.window, (value,))
    assert daily.paid_attempts == 1 and daily.successful_reports == 0
    assert daily.held_units == plan.reserved_usd_nano
    assert daily.spent_units == 0
    assert value.source_charges[0].reservation.quote_sha256 == fingerprint(
        web.search_quote.model_dump(mode="json")
    )


def test_supplier_permission_cannot_replace_extracted_page_permission() -> None:
    plan = compile(web_policy(ongoing=True))
    data = binding(discovery().extraction((0,))).model_dump()
    data["provider_permission"] = plan.collection_permission("official_web_provider")
    data["page_permissions"] = ()
    with pytest.raises(ValidationError, match="exactly the selected URLs"):
        OfficialWebCollectionBinding.model_validate(data)


def test_quote_extraction_preserves_legacy_import_and_serialized_contract() -> None:
    assert LegacyQuote is WebSupplierQuote
    data: dict[str, Any] = binding().supplier_quote.model_dump(mode="json")
    assert set(data) == {
        "supplier",
        "account_sha256",
        "allowance_sha256",
        "pricing_evidence_sha256",
        "maximum_requests",
        "maximum_credits",
        "currency",
        "unit",
        "reserve_usd_nano",
        "charge_basis",
        "synthetic",
    }
    parsed = LegacyQuote.model_validate_json(binding().supplier_quote.model_dump_json())
    assert parsed.model_dump(mode="json") == data


def test_predecessor_serialization_omits_all_new_optional_fields() -> None:
    policy = gamalytic_policy()
    plan = compile(policy)
    quote = ProductJobQuote.automatic(plan)
    assert "official_web" not in policy.model_dump()
    assert "source_reservations" not in quote.model_dump()
    assert "source_reservations" not in plan.budget.model_dump()
    assert plan.source_charges == ()
    assert quote.version == "product-job-quote-v3"
    assert quote.phase_inventory is not None
    assert quote.phase_inventory.version == "product-phase-inventory-v2"
    assert quote.risk_units == plan.reserved_usd_nano
