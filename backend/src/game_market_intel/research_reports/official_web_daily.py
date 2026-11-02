"""Project committed web accounting into the same product-day risk inventory.

Not a route or a SQL adapter. The owning transaction must compare the persisted
journal/plan, run this transition and save day counters atomically. No dispatch,
credit settlement or current-lease grant is implied by a late accounting update.
"""

from datetime import datetime

from game_market_intel.daily_product_source import (
    ProductSource,
    ProductSourceMoney,
    ProductSourceReceipt,
)
from game_market_intel.daily_product_usage import ProductAttempt, require_utc
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.official_web_request import OfficialWebSearch


def apply_official_web_journal(
    attempt: ProductAttempt,
    journal: OfficialWebCollectionRecord,
    *,
    policy_sha256: Hash,
    now: datetime,
) -> ProductAttempt:
    require_utc(now)
    binding = journal.binding
    budget = attempt.execution_budget
    if (
        not isinstance(budget, AutomaticProductBudget)
        or budget.version != "automatic-product-v6"
        or binding.owner_user_id != attempt.owner_user_id
        or binding.attempt_id != attempt.attempt_id
        or binding.request_sha256 != attempt.request_sha256
        or binding.parent_execution_sha256 != budget.plan_sha256
        or binding.policy_sha256 != policy_sha256
        or binding.deadline_at > attempt.expires_at
        or journal.updated_at > now
        or now < attempt.created_at
    ):
        raise ValueError("Web journal does not belong to this frozen product.")
    source: ProductSource = (
        "official_web_search"
        if isinstance(binding.request, OfficialWebSearch)
        else "official_web_extract"
    )
    selected = next(s for s in attempt.source_charges if s.reservation.source == source)
    if (
        selected.reservation.quote_sha256
        != fingerprint(binding.supplier_quote.model_dump(mode="json"))
        or selected.reservation.reserved_units
        != binding.supplier_quote.reserve_usd_nano
    ):
        raise ValueError("Web charge differs from the admitted source quote.")
    if selected.receipt is None:
        if attempt.closed_at is not None:
            raise ValueError("Closed product cannot register source work.")
        attempt.require_live(now)
    money = journal.money
    projected = ProductSourceReceipt(
        operation_id=binding.operation_id,
        binding_sha256=binding.sha256,
        journal_sha256=fingerprint(journal.model_dump(mode="json")),
        revision=journal.revision,
        state=journal.state,
        created_at=binding.created_at,
        updated_at=journal.updated_at,
        dispatched_at=journal.dispatched_at,
        completed_at=journal.completed_at,
        money=ProductSourceMoney(
            actual_units=money.actual_usd_nano,
            evidence_sha256=money.evidence_sha256,
            verified_at=money.verified_at,
        )
        if money is not None
        else None,
        budget_assessment=journal.budget_assessment,
    )
    after = selected.observe(projected)
    if after == selected:
        return attempt
    return attempt.model_validate(
        {
            **attempt.model_dump(),
            "source_charges": tuple(
                after if s.reservation.source == source else s
                for s in attempt.source_charges
            ),
        }
    )
