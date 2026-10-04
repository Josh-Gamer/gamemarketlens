"""Unlimited product qualification retains actual cost and service safety gates."""

from datetime import datetime

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.product_policy import (
    FEATURE_ACCESS,
    GENERATION_COUNT,
    PRODUCT_USAGE,
    QUALIFICATION_DEADLINE,
    SAVED_REPORT_CAPACITY,
    SUBSCRIPTION_TIER,
    PublicProductRule,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_session_scenarios import rejected

RULES = (
    SAVED_REPORT_CAPACITY,
    GENERATION_COUNT,
    PRODUCT_USAGE,
    QUALIFICATION_DEADLINE,
    FEATURE_ACCESS,
    SUBSCRIPTION_TIER,
    PublicProductRule("future_public_feature.export_tier"),
)


def verify_rules(policy, *, exempt):
    for rule in RULES:
        assert policy.allows(rule, False) is exempt
        assert policy.limit(rule, 0) == (None if exempt else 0)
        assert policy.limit(rule, 5) == (None if exempt else 5)


def verify(resources, proof):
    admin, runtime, *_ = resources
    owner = proof.owner

    def unit(target):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )

    before = snapshot_data(admin)
    with admin.connect() as c:
        trial_id, cutoff = c.execute(
            text("SELECT trial_id,ends_at FROM gmi.research_trials")
        ).one()
        assert c.scalar(text("SELECT clock_timestamp()")) > cutoff
        policy = ResearchCostPolicy.model_validate(
            c.scalar(text("SELECT policy FROM gmi.research_cost_control"))
        )
    costs = ResearchCostAdmission(unit)
    trial = ResearchTrialAdmission(unit, trial_id)
    with authorization_scope(proof):
        window = trial.window(owner)
        assert window.private_access and window.retention_until is None
        assert window.starts_at > cutoff
        for _ in range(6):
            operation = costs.reserve(owner, policy.model)
            # Unlimited product use never removes the existing concurrency gate.
            rejected(
                lambda: costs.reserve(owner, policy.model), (ResearchCostUnavailable,)
            )
            costs.dispatch(operation, "extraction")
            costs.settle(operation, "extraction", 123)
            costs.close(operation)
    after = snapshot_data(admin)
    modified = {
        "research_cost_control",
        "research_cost_owners",
        "research_cost_operations",
        "password_cost_bindings",
    }
    unexpected = {
        table
        for table in before.keys() | after.keys()
        if table not in modified and before.get(table) != after.get(table)
    }
    assert not unexpected, sorted(unexpected)
    for table in ("research_cost_control", "research_cost_owners"):
        key = "singleton" if table == "research_cost_control" else "owner_user_id"
        old = {row[key]: row for row in before[table]}
        new = {row[key]: row for row in after[table]}
        assert old.keys() == new.keys()
        for identity, current in new.items():
            previous = old[identity]
            changed_owner = table == "research_cost_control" or identity == str(owner)
            amount = 738 if changed_owner else 0
            assert current["spent_units"] == previous["spent_units"] + amount
            assert current["held_units"] == previous["held_units"] == 0
            assert current["active_count"] == previous["active_count"] == 0
    new_rows = {}
    for table in ("research_cost_operations", "password_cost_bindings"):
        old = {row["operation_id"]: row for row in before[table]}
        new = {row["operation_id"]: row for row in after[table]}
        assert all(new.get(identity) == row for identity, row in old.items())
        new_rows[table] = {
            identity: row for identity, row in new.items() if identity not in old
        }
        assert len(new_rows[table]) == 6
    assert (
        new_rows["research_cost_operations"].keys()
        == new_rows["password_cost_bindings"].keys()
    )
    for operation in new_rows["research_cost_operations"].values():
        assert operation["owner_user_id"] == str(owner)
        assert operation["closed"] and operation["slot_released"]
        assert operation["extraction_state"] == "settled"
        assert operation["extraction_spent"] == 123
        assert operation["synthesis_state"] == "released"
        assert operation["synthesis_spent"] is None
    for binding in new_rows["password_cost_bindings"].values():
        assert binding["owner_user_id"] == str(owner)
        assert binding["session_id"] == str(proof.session)
        assert binding["credential_digest"] == "\\x" + proof.credential_digest.hex()
        assert binding["policy_version"] == proof.policy_version
        assert datetime.fromisoformat(binding["deadline"]) == proof.deadline
    print(
        "Expired historical cutoff still permits private research; six synthetic "
        "settlements recorded exactly 738 units, concurrency denial and all "
        "source allowances, recovery history and report bytes preserved.",
        flush=True,
    )
