"""Native record review reads its own source and never generates a report."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import TYPE_CHECKING, Literal, cast

import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.api.bff_native_binding import review_native_binding
from game_market_intel.api.bff_native_binding_models import (
    NativeBindingRequest,
    NativeBindingReview,
)
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.sources.itad_prices import ItadSourceError
from tools.verification.itad_fixtures import ITAD_ID, KEY
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_research_trial_policy as fixtures
    from test_joint_neutral_identity import neutral_scope
    from test_neutral_trial_entry import PreparedAdmission
    from test_neutral_trial_entry import runtime as trial_runtime
else:
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_joint_neutral_identity import neutral_scope
    from tests.unit.test_neutral_trial_entry import PreparedAdmission
    from tests.unit.test_neutral_trial_entry import runtime as trial_runtime


def setup(
    provider: Literal["opencritic", "itad"], *, steam: bool = False
) -> tuple[BffTrialResearch, PreparedAdmission, JointFixtures, NativeBindingRequest]:
    admission = PreparedAdmission()
    admission.scopes.append(neutral_scope("Steam" if steam else "Wikidata"))
    fixture = JointFixtures()
    fixture.itad.info.pop("appid", None)
    fixture.critic.detail.pop("steamId", None)
    runtime = trial_runtime(admission)
    resources = JointCollectorResources(
        configured_streams=runtime.resources.configured_streams,
        critic_key=lambda: SecretStr("synthetic-critic-key"),
        itad_key=lambda: SecretStr(KEY),
        transport_factory=fixture.transport,
        synthetic=True,
    )
    runtime = cast(
        BffTrialResearch, SimpleNamespace(**{**vars(runtime), "resources": resources})
    )
    request = NativeBindingRequest(
        action="review_source",
        stage="inspect",
        selection=selection_for_scope(admission.scopes[-1]),
        provider=provider,
        provider_id="42" if provider == "opencritic" else ITAD_ID,
    )
    return runtime, admission, fixture, request


@pytest.mark.parametrize("provider", ["opencritic", "itad"])
def test_inspect_then_confirm_exact_source_without_other_provider(
    provider: Literal["opencritic", "itad"],
) -> None:
    runtime, admission, fixture, request = setup(provider)
    review = asyncio.run(review_native_binding(runtime, fixtures.OWNER, request))
    assert isinstance(review, NativeBindingReview)
    assert review.conflict is None and len(admission.scopes) == 1
    assert review.record.title == "Clockwork Orchard"
    assert review.record.steam_app_id is None
    confirmed = NativeBindingRequest.model_validate(
        {**request.model_dump(), "stage": "confirm", "record": review.record}
    )
    result = asyncio.run(review_native_binding(runtime, fixtures.OWNER, confirmed))
    assert isinstance(result, JointIdentityData) and result.report_generated is False
    assert result.selection.research_object_revision == 7
    assert result.fresh_source_requests == 1
    binding = admission.scopes[-1].bindings[-1]
    assert binding.provider_id == request.provider_id
    assert binding.method == "author_confirmed_candidate"
    assert binding.evidence_references == (
        f"confirmed:wikidata:Q42/{provider}:{request.provider_id}",
    )
    assert len(fixture.requests) == 2
    assert all(stream == provider for stream, _, _ in fixture.requests)
    assert all(
        "review" not in path and "prices" not in path for _, _, path in fixture.requests
    )


@pytest.mark.parametrize("change", ["title", "id", "type"])
def test_changed_source_is_not_accepted_after_inspection(change: str) -> None:
    runtime, admission, fixture, request = setup("itad")
    review = asyncio.run(review_native_binding(runtime, fixtures.OWNER, request))
    assert isinstance(review, NativeBindingReview)
    fixture.itad.info[change] = {
        "title": "Different game",
        "id": "11111111-1111-4111-8111-111111111111",
        "type": "dlc",
    }[change]
    confirmation = NativeBindingRequest.model_validate(
        {**request.model_dump(), "stage": "confirm", "record": review.record}
    )
    with pytest.raises((JointStop, ItadSourceError)):
        asyncio.run(review_native_binding(runtime, fixtures.OWNER, confirmation))
    assert len(admission.scopes) == 1


@pytest.mark.parametrize("provider", ["opencritic", "itad"])
def test_conflicting_steam_id_is_visible_and_cannot_be_confirmed(
    provider: Literal["opencritic", "itad"],
) -> None:
    runtime, admission, fixture, request = setup(provider, steam=True)
    if provider == "itad":
        fixture.itad.info["appid"] = 999
    else:
        fixture.critic.detail["steamId"] = "999"
    review = asyncio.run(review_native_binding(runtime, fixtures.OWNER, request))
    assert isinstance(review, NativeBindingReview)
    assert review.conflict == "steam_identity_conflict"
    confirmation = NativeBindingRequest.model_validate(
        {**request.model_dump(), "stage": "confirm", "record": review.record}
    )
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(review_native_binding(runtime, fixtures.OWNER, confirmation))
    assert len(admission.scopes) == 1


def test_unrequested_source_cannot_spend_a_permit() -> None:
    runtime, admission, fixture, request = setup("itad")
    current = admission.scopes[-1]
    admission.scopes[-1] = type(current).model_validate(
        {
            **current.model_dump(),
            "requested_streams": tuple(
                stream for stream in current.requested_streams if stream != "itad"
            ),
        }
    )
    with pytest.raises(JointStop, match="source_permission"):
        asyncio.run(review_native_binding(runtime, fixtures.OWNER, request))
    assert not fixture.requests and len(admission.scopes) == 1


def test_source_permissions_precede_any_external_read() -> None:
    runtime, admission, fixture, request = setup("itad")
    admission.provider = "igdb"
    with pytest.raises(JointStop, match="source_permission"):
        asyncio.run(review_native_binding(runtime, fixtures.OWNER, request))
    assert not fixture.requests
