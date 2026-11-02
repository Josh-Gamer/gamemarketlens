"""Inactive official-web and mixed-event function inventory for SC46 successors.

Installation has no policy activation. Existing public entry points retain their
owners and ACLs; new private functions receive only explicit runtime wrappers.
"""

from game_market_intel.storage.postgresql import (
    administration_web_accounting_schema as accounting,
)
from game_market_intel.storage.postgresql import (
    administration_web_money_schema as recovery_admin,
)
from game_market_intel.storage.postgresql import (
    administration_web_quote_proposal_schema as proposal,
)
from game_market_intel.storage.postgresql import (
    administration_web_quote_schema as review,
)
from game_market_intel.storage.postgresql import event_absence_publication as absence
from game_market_intel.storage.postgresql import event_model_completion as completion
from game_market_intel.storage.postgresql import event_model_records as records
from game_market_intel.storage.postgresql import event_model_steam as steam
from game_market_intel.storage.postgresql import event_reviewed_publication as reviewed
from game_market_intel.storage.postgresql import event_runtime_interfaces as runtime
from game_market_intel.storage.postgresql import news_saved_reference
from game_market_intel.storage.postgresql import (
    official_web_allowance_operator as allowance_operator,
)
from game_market_intel.storage.postgresql import (
    official_web_allowance_schema as allowance,
)
from game_market_intel.storage.postgresql import (
    official_web_budget_completion as budget_completion,
)
from game_market_intel.storage.postgresql import (
    official_web_budget_money as budget_money,
)
from game_market_intel.storage.postgresql import (
    official_web_budget_product as budget_product,
)
from game_market_intel.storage.postgresql import official_web_budget_schema as budget
from game_market_intel.storage.postgresql import (
    official_web_collection_owned as owned,
)
from game_market_intel.storage.postgresql import (
    official_web_collection_schema as collection,
)
from game_market_intel.storage.postgresql import (
    official_web_collection_values as values,
)
from game_market_intel.storage.postgresql import (
    official_web_completion_schema as authority,
)
from game_market_intel.storage.postgresql import (
    official_web_identity_values as identity,
)
from game_market_intel.storage.postgresql import (
    official_web_model_records as web_records,
)
from game_market_intel.storage.postgresql import official_web_money as money
from game_market_intel.storage.postgresql import official_web_money_recovery as recovery
from game_market_intel.storage.postgresql import official_web_plan_values as plans
from game_market_intel.storage.postgresql import official_web_product as product
from game_market_intel.storage.postgresql import official_web_product_guard as guard
from game_market_intel.storage.postgresql import (
    official_web_registration as registration,
)
from game_market_intel.storage.postgresql import official_web_resume as resume
from game_market_intel.storage.postgresql import (
    official_web_source_schedule as schedule,
)
from game_market_intel.storage.postgresql import official_web_unsent_recovery as unsent

TABLES = (
    *collection.TABLES,
    "official_web_allowance_policies",
    *recovery.TABLES,
    authority.TABLE,
    recovery_admin.TABLE,
)
SCHEMA_MODULES = (collection, allowance, recovery, authority, recovery_admin)
_SAVED_OUTCOME_DDL = """
ALTER TABLE gmi.saved_news_outcomes
    DROP CONSTRAINT saved_news_outcomes_check3,
    DROP CONSTRAINT saved_news_outcomes_check4,
    DROP CONSTRAINT saved_news_outcomes_check5;
ALTER TABLE gmi.saved_news_outcomes
    ADD CONSTRAINT saved_news_outcomes_check3
        CHECK(CASE WHEN seal->>'version'='event-absence-seal-v1'
            THEN seal#>>'{proof,owner_user_id}' ELSE seal->>'owner_user_id' END
            IS NOT DISTINCT FROM owner_user_id::text),
    ADD CONSTRAINT saved_news_outcomes_check4
        CHECK(CASE WHEN seal->>'version'='event-absence-seal-v1'
            THEN seal#>>'{proof,attempt_id}' ELSE seal->>'attempt_id' END
            IS NOT DISTINCT FROM attempt_id::text),
    ADD CONSTRAINT saved_news_outcomes_check5
        CHECK((CASE WHEN seal->>'version'='event-absence-seal-v1'
            THEN seal#>>'{proof,verified_at}'
            ELSE seal->>'completed_at' END)::timestamptz
            IS NOT DISTINCT FROM completed_at);
"""
_SAVED_OUTCOME_DDL += (
    "ALTER TABLE gmi.saved_news_outcomes "
    "DROP CONSTRAINT saved_news_outcomes_content_check, "
    "ADD CONSTRAINT saved_news_outcomes_content_check " + absence.CONTENT_LIMIT + ";"
)
DDL = (
    *(module.DDL for module in SCHEMA_MODULES),
    budget.DDL,
    product.EVENT_DDL,
    schedule.DDL,
    _SAVED_OUTCOME_DDL,
)
TRIGGERS = (
    money.TRIGGER,
    allowance.TRIGGER,
    recovery.TRIGGERS,
    authority.TRIGGERS,
    recovery_admin.TRIGGER,
)
TRIGGER_FUNCTIONS = (
    money.PROJECT_SIGNATURE,
    allowance.IMMUTABLE_SIGNATURE,
    recovery.GUARD_SIGNATURE,
    recovery.IMMUTABLE_SIGNATURE,
    authority.CAPTURE_SIGNATURE,
)
FUNCTIONS = (
    *plans.FUNCTIONS,
    *identity.FUNCTIONS,
    (values.VALIDATE_SIGNATURE, budget.VALIDATE),
    (collection.READ_SIGNATURE, collection.READ),
    (collection.REGISTER_SIGNATURE, allowance.register(money.REGISTER)),
    (
        collection.COMMAND_SIGNATURE,
        allowance.command(budget.COMMAND, budget_assessment=True),
    ),
    (money.LOCK_SIGNATURE, money.LOCK),
    (money.PROJECT_SIGNATURE, budget_money.PROJECT),
    *allowance.FUNCTIONS,
    (allowance_operator.SIGNATURE, allowance_operator.CONFIGURE),
    *zip(recovery.FUNCTION_SIGNATURES, recovery.FUNCTIONS[:-1], strict=True),
    (product.RECEIPT_SIGNATURE, budget_product.RECEIPT),
    (product.COMMAND_SIGNATURE, authority.product_command(budget_product.COMMAND)),
    *(pair for pair in authority.FUNCTIONS if pair[0] != product.COMMAND_SIGNATURE),
    *budget_completion.FUNCTIONS,
    *owned.FUNCTIONS,
    *registration.FUNCTIONS,
    (guard.SIGNATURE, guard.VALIDATE),
    (unsent.SIGNATURE, unsent.REAP),
    (schedule.REQUIRE_SIGNATURE, schedule.REQUIRE),
    (resume.READY_SIGNATURE, resume.READY),
    (web_records.SIGNATURE, web_records.READ),
    (steam.SIGNATURE, steam.READ),
    (records.SIGNATURE, records.READ),
    (completion.STEAM_SIGNATURE, completion.STEAM),
    (completion.INPUT_SIGNATURE, completion.INPUT),
    *(
        (signature, definition)
        for signature, definition in absence.definitions()
        if signature != news_saved_reference.SIGNATURE
    ),
    *(
        (signature, definition)
        for signature, definition in reviewed.definitions()
        if signature != news_saved_reference.SIGNATURE
    ),
    (runtime.CAPTURE_SIGNATURE, runtime.CAPTURE),
    *zip(recovery_admin.FUNCTION_SIGNATURES, recovery_admin.FUNCTIONS, strict=True),
    *zip(review.FUNCTION_SIGNATURES, review.FUNCTIONS, strict=True),
    *zip(proposal.FUNCTION_SIGNATURES, proposal.FUNCTIONS, strict=True),
    (accounting.SIGNATURE, accounting.READ),
)
OPERATOR_SIGNATURES = (
    allowance_operator.SIGNATURE,
    *recovery_admin.FUNCTION_SIGNATURES,
    *review.FUNCTION_SIGNATURES,
    *proposal.FUNCTION_SIGNATURES,
    accounting.SIGNATURE,
)
RUNTIME_SIGNATURES = (
    owned.COMMAND_SIGNATURE,
    registration.REGISTER_SIGNATURE,
    *authority.PUBLIC_SIGNATURES,
    budget_completion.READ_SIGNATURE,
    budget_completion.POST_SIGNATURE,
    runtime.CAPTURE_SIGNATURE,
)
