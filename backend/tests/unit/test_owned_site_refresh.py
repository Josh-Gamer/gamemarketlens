"""One reviewed target may spend two durable source claims on the original request."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.official_site_observation import (
    CheckedPage,
    SavedCheckContext,
)
from game_market_intel.research_reports.official_site_verification import (
    RequestSiteCheck,
    RequestSiteReceipt,
)
from game_market_intel.research_reports.uniform_research_policy import (
    OfficialSiteRefresh,
)
from game_market_intel.services.owned_site_refresh import (
    OriginAction,
    OriginState,
    refresh_saved_site,
)
from game_market_intel.sources.official_site_transport import (
    OriginLeg,
    OriginUnavailable,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_automatic_official_web_search import case, prepare
    from test_commercial_product_phases import checkpoint
    from test_official_site_receipt import evidence
    from test_strategy_core import NOW
    from test_verified_official_sites import DECLARED, page_use
else:
    from tests.unit.test_automatic_official_web_search import case, prepare
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_official_site_receipt import evidence
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_verified_official_sites import DECLARED, page_use


class Journal:
    def __init__(self, state: OriginState | None = None) -> None:
        self.current = state
        self.actions: list[OriginAction] = []
        self.saved: RequestSiteReceipt | None = None
        self.decline = False
        self.reason: str | None = None

    async def state(self, binding: RequestSiteCheck) -> OriginState | None:
        return self.current

    async def change(
        self,
        binding: RequestSiteCheck,
        action: OriginAction,
        *,
        receipt: RequestSiteReceipt | None = None,
        reason: str | None = None,
    ) -> bool:
        self.actions.append(action)
        if self.decline:
            return False
        transitions: dict[OriginAction, OriginState] = {
            "claim_robots": "robots_claimed",
            "allow_robots": "robots_allowed",
            "claim_page": "page_claimed",
            "omit": "omitted",
            "verify": "verified",
        }
        self.current = transitions[action]
        self.saved, self.reason = receipt, reason
        return True


class Sample:
    def __init__(self) -> None:
        _, subject, self.page, license_, _ = evidence()
        self.target = OfficialSiteRefresh(
            subject=subject.model_copy(
                update={"identity_stream": "wikidata", "provider_source_id": "Q42"}
            ),
            site_grant=license_,
        )
        captured, quote, news, self.worker = case(
            (DECLARED,),
            page_permission=page_use(),
            origin_verifications=(),
            origin_refresh=(self.target.model_dump(),),
        )
        orig = captured.attempt.original
        assert orig is not None
        attempt = ProductAttempt.model_validate(
            captured.attempt.model_dump() | {"original": None}
        ).bind_original(
            orig.report_id, orig.content_sha256, NOW + timedelta(seconds=12)
        )
        self.state = SavedCheckContext(
            owner_user_id=self.worker.product.owner_user_id,
            attempt_id=self.worker.product.attempt_id,
            request_sha256=self.worker.product.request_sha256,
            plan=captured.execution,
            current_policy=captured.execution.policy,
            quote=quote,
            checkpoint=checkpoint(captured.execution, prefix=1),
            attempt=attempt,
        )
        self.captured = replace(captured, attempt=attempt)
        self.news = news
        self.reads: list[OriginLeg] = []
        self.fail: OriginLeg | None = None

    async def fetch(
        self, binding: RequestSiteCheck, leg: OriginLeg
    ) -> CheckedPage | None:
        self.reads.append(leg)
        if self.fail == leg:
            raise OriginUnavailable("timeout")
        if leg == "robots":
            return None
        return self.page.model_copy(update={"checked_at": NOW + timedelta(seconds=15)})

    def run(self, journal: Journal) -> None:
        asyncio.run(
            refresh_saved_site(
                self.state,
                self.captured.original_bytes,
                self.target,
                journal,
                self.fetch,
                clock=lambda: NOW + timedelta(seconds=16),
                check=lambda: None,
            )
        )


def test_receipt_reopens_the_normal_search_without_reissuing_either_request() -> None:
    sample, journal = Sample(), Journal()
    sample.run(journal)
    assert journal.actions == ["claim_robots", "allow_robots", "claim_page", "verify"]
    receipt = journal.saved
    assert receipt is not None
    value = (
        replace(sample.captured, site_receipt=receipt),
        sample.state.quote,
        sample.news,
        sample.worker,
    )
    planned = prepare(value)
    assert planned.binding is not None
    assert prepare(value, elapsed=90) == planned
    sample.run(journal)
    assert sample.reads == ["robots", "page"] and journal.saved == receipt


@pytest.mark.parametrize("claimed", ["robots_claimed", "page_claimed"])
def test_takeover_closes_an_unconfirmed_leg_without_resending(
    claimed: OriginState,
) -> None:
    sample, journal = Sample(), Journal(claimed)
    sample.run(journal)
    assert (
        journal.current == "omitted" and journal.reason == "prior_dispatch_unconfirmed"
    )
    assert sample.reads == [] and journal.saved is None


def test_takeover_after_confirmed_robots_only_uses_remaining_page_claim() -> None:
    sample, journal = Sample(), Journal("robots_allowed")
    sample.run(journal)
    assert sample.reads == ["page"] and journal.saved is not None


@pytest.mark.parametrize("failed", ["robots", "page"])
def test_transport_failure_is_a_terminal_source_omission(failed: OriginLeg) -> None:
    sample, journal = Sample(), Journal()
    sample.fail = failed
    sample.run(journal)
    sample.run(journal)
    assert journal.current == "omitted" and journal.reason == "timeout"
    assert sample.reads == (["robots"] if failed == "robots" else ["robots", "page"])


@pytest.mark.parametrize(
    "restricted",
    ["model_text", "display", "export", "model_metrics", "retention_until"],
)
def test_policy_rejects_a_site_grant_narrower_than_requested_page_use(
    restricted: str,
) -> None:
    web = Sample().state.plan.policy.official_web
    assert web is not None
    values = web.model_dump()
    page = values["page_permission"]
    page.update(model_metrics=True, retention_until=None)
    grant = values["origin_refresh"][0]["site_grant"]["permission"]
    grant.update(model_metrics=True, retention_until=None)
    grant[restricted] = (
        NOW + timedelta(days=3) if restricted == "retention_until" else False
    )
    with pytest.raises(ValueError, match="current page rights"):
        type(web).model_validate(values)


def test_unacknowledged_claim_does_not_dispatch_or_advance() -> None:
    sample, journal = Sample(), Journal()
    journal.decline = True
    with pytest.raises(PersistenceConflictError):
        sample.run(journal)
    assert sample.reads == [] and journal.saved is None
