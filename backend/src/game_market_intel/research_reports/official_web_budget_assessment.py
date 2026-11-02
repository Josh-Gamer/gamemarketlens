"""Prepare a full-reservation assessment from independently matched usage.

No table write, call, slot release, invoice inference or historical conversion.
The caller must commit the assessment and all budget projections atomically.
"""

from __future__ import annotations

from datetime import datetime

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_budget import WebBudgetAssessment
from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
    WebRequestLogReceipt,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import WebResponseObservation


def prepare_web_budget_assessment(
    journal: OfficialWebCollectionRecord,
    verified: WebCreditVerification,
    *,
    now: datetime,
) -> WebBudgetAssessment:
    checked = OfficialWebCollectionRecord.model_validate_json(journal.model_dump_json())
    receipt = WebRequestLogReceipt.model_validate_json(
        verified.receipt.model_dump_json()
    )
    quote = checked.binding.supplier_quote
    observation = checked.observation
    if (
        checked.version != "official-web-collection-record-v2"
        or quote.budget_accounting != "matched-log-full-reservation-v1"
        or checked.state != "finished"
        or checked.dispatched_at is None
        or checked.completed_at is None
        or checked.credits is None
        or checked.credits != verified.evidence
        or checked.credits.charged_credits > quote.maximum_credits
        or receipt.sha256 != checked.credits.evidence_sha256
        or receipt.binding_sha256 != checked.binding.sha256
        or receipt.account_sha256 != quote.account_sha256
        or receipt.charged_credits != checked.credits.charged_credits
        or not checked.dispatched_at
        <= checked.completed_at
        <= checked.credits.verified_at
        or not checked.dispatched_at <= receipt.logged_at <= checked.credits.verified_at
        or utc(now) < max(checked.updated_at, checked.credits.verified_at)
        or not isinstance(observation, WebResponseObservation)
        or observation.receipt.request_id_status != "reported"
        or receipt.supplier_request_id != observation.receipt.request_id
        or receipt.source_response_sha256 != observation.receipt.response_sha256
        or receipt.endpoint
        != (
            "search"
            if isinstance(checked.binding.request, OfficialWebSearch)
            else "extract"
        )
    ):
        raise ValueError("Completed, exactly matched web usage is required.")
    if checked.budget_assessment is not None:
        # A new read may have a different envelope/time; preserve the first audit.
        return checked.budget_assessment
    if checked.money is not None:
        raise ValueError("Known actual USD does not need a budget assessment.")
    assessment = WebBudgetAssessment(
        binding_sha256=checked.binding.sha256,
        quote_sha256=fingerprint(quote.model_dump(mode="json")),
        request_log_sha256=receipt.sha256,
        log_response_sha256=verified.log_response_sha256,
        assessed_usd_nano=quote.reserve_usd_nano,
        assessed_at=now,
    )
    checked.assess_budget(assessment, now)
    return assessment
