"""Queue refusal stays distinct through actual search, collection and BFF errors."""

from __future__ import annotations

import asyncio
import json
from contextlib import AbstractAsyncContextManager
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Literal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.identity.wikidata import WikidataIdentityServiceError
from game_market_intel.publication.source_copy import reason_label
from game_market_intel.research_reports.joint_contract import (
    JointStop,
    SourceOutcome,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.joint_game_evidence import ordinary_source_failure
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import (
    SourceProvider,
    SourceScheduler,
    SourceWaitReason,
    SourceWaitRejected,
    SourceWork,
)
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_neutral_trial_entry as neutral
    import test_research_trial_policy as fixtures
    from test_private_search_cancellation import REQUEST, DiscoveryAdmission, runtime
    from test_scheduled_identity_sources import ObservedIdentity
    from test_scheduled_joint_sources import SlowSteam, generate
    from test_scheduled_preparation_entry import direct, preparation
else:
    from tests.unit import test_neutral_trial_entry as neutral
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_private_search_cancellation import (
        REQUEST,
        DiscoveryAdmission,
        runtime,
    )
    from tests.unit.test_scheduled_identity_sources import ObservedIdentity
    from tests.unit.test_scheduled_joint_sources import SlowSteam, generate
    from tests.unit.test_scheduled_preparation_entry import direct, preparation


class InsufficientBudget(SourceScheduler):
    """Inject a remaining-budget boundary, keeping the real admission algorithm."""

    def __init__(self, provider: SourceProvider) -> None:
        super().__init__()
        self.provider = provider

    def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
        if work.provider == self.provider:
            work = replace(work, deadline=asyncio.get_running_loop().time() + 0.5)
        return super().turn(work)


@pytest.mark.parametrize("provider", ["igdb", "wikidata"])
def test_real_search_reports_unstarted_provider_and_keeps_other_matches(
    provider: SourceProvider,
) -> None:
    async def run() -> None:
        scheduler = InsufficientBudget(provider)
        raw, admission = ObservedIdentity(), DiscoveryAdmission()
        raw.release.set()
        service = replace(
            runtime(admission, raw),
            source_gate=SourceAcquisitionGate(scheduler=scheduler),
        )
        result = await service.search(fixtures.OWNER, REQUEST)
        assert result.matches.matches
        rejected = next(
            item
            for item in result.matches.provider_statuses
            if item.provider == provider
        )
        assert rejected.status == "failed"
        assert rejected.error_category == "identity_source_wait_expired"
        assert rejected.message is not None
        assert "No request was sent for this step." in rejected.message
        other = next(
            item
            for item in result.matches.provider_statuses
            if item.provider != provider
        )
        assert other.status == "completed"
        if provider == "igdb":
            assert not raw.calls
        assert admission.calls[-1] == ("close", {"failed": False})
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("provider", ["opencritic", "itad"])
def test_preparation_keeps_canonical_source_when_optional_queue_refuses(
    provider: SourceProvider,
) -> None:
    async def run() -> None:
        scheduler = InsufficientBudget(provider)
        service, admission, raw = preparation(scheduler)
        async with direct(service) as facade:
            result = await facade.prepare_trial(
                fixtures.OWNER, neutral.selection("Steam")
            )
        assert isinstance(result, JointIdentityData)
        rejected = [row for row in result.binding_exclusions if row.stream == provider]
        assert len(rejected) == 1 and rejected[0].reason == "source_wait_expired"
        assert result.bound_streams == ("steam_store", "steam_reviews")
        assert result.report_generated is False and len(admission.scopes) == 1
        assert not raw.calls
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("provider", ["steam", "itad"])
def test_report_preserves_unstarted_source_reason_without_fabricating_attempts(
    provider: SourceProvider,
) -> None:
    async def run() -> None:
        scheduler = InsufficientBudget(provider)
        delay = SlowSteam(scheduler)
        delay.release.set()
        fixture = JointFixtures()
        report, admission, _ = await generate(
            uuid4(), fixture, delay, SourceAcquisitionGate(scheduler=scheduler)
        )
        streams = {"steam_store", "steam_reviews"} if provider == "steam" else {"itad"}
        assert admission.excluded == dict.fromkeys(streams, "source_wait_expired")
        assert all(stream not in streams for stream, _, _ in fixture.requests)
        for outcome in report.outcomes:
            if outcome.stream not in streams:
                continue
            assert outcome.reason == "source_wait_expired"
            assert outcome.disposition == "excluded"
            assert outcome.attempt_at is outcome.started_at is outcome.ended_at is None
            assert outcome.attempt_count == outcome.authorized_dispatch_count == 0
            assert outcome.observed_response_count == 0
            assert outcome.use_grant_reference is None
            languages: tuple[ReportLanguage, ...] = ("en", "zh-CN", "zh-TW")
            for language in languages:
                assert reason_label(language, outcome.reason) != outcome.reason
            # Neither saved/reopened data nor export can claim a sent request.
            forged = outcome.model_dump(mode="json")
            forged.update(attempt_count=1, authorized_dispatch_count=1)
            with pytest.raises(ValidationError, match="cannot imply a dispatch"):
                SourceOutcome.model_validate_json(json.dumps(forged))
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize(
    ("reason", "code"),
    [
        ("source_wait_expired", "source_wait_expired"),
        ("source_budget_insufficient", "source_wait_expired"),
        ("source_queue_full", "source_queue_busy"),
        ("source_owner_queue_full", "source_queue_busy"),
        ("source_queue_duplicate", "source_queue_busy"),
    ],
)
def test_bff_explains_pre_dispatch_waiting_without_generic_provider_failure(
    reason: SourceWaitReason,
    code: str,
) -> None:
    response = _service_failure(SourceWaitRejected(reason))
    body: Any = json.loads(bytes(response.body))
    assert response.status_code == 503
    assert body["errors"][0]["code"] == code
    assert "This step sent no request." in body["errors"][0]["message"]
    assert ordinary_source_failure(SourceWaitRejected(reason)) == code


@pytest.mark.parametrize(
    "error_type", [IdentityServiceError, WikidataIdentityServiceError]
)
@pytest.mark.parametrize(
    "category", ["identity_source_queue_busy", "identity_source_wait_expired"]
)
def test_bff_keeps_identity_queue_semantics(
    error_type: type[IdentityServiceError] | type[WikidataIdentityServiceError],
    category: Literal["identity_source_queue_busy", "identity_source_wait_expired"],
) -> None:
    response = _service_failure(error_type(category, "PRIVATE_INPUT", 503))
    body: Any = json.loads(bytes(response.body))
    assert body["errors"][0]["code"] == category.removeprefix("identity_")
    assert "PRIVATE_INPUT" not in str(body)


@pytest.mark.parametrize(
    "reason", ["source_turn_inactive", "source_nested_acquisition"]
)
def test_broken_dispatch_fence_is_not_projected_as_normal_congestion(
    reason: SourceWaitReason,
) -> None:
    with pytest.raises(JointStop) as caught:
        ordinary_source_failure(SourceWaitRejected(reason))
    assert caught.value.reason == "internal_contract"
    response = _service_failure(SourceWaitRejected(reason))
    assert (
        json.loads(bytes(response.body))["errors"][0]["code"] == "service_unavailable"
    )


def test_session_protection_still_requires_authentication() -> None:
    response = _service_failure(SessionAuthorizationRequired())
    assert response.status_code == 401
    assert (
        json.loads(bytes(response.body))["errors"][0]["code"]
        == "authentication_required"
    )
