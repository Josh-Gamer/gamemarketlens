"""Manual Steam identity review uses exact pages and an explicit second action."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from uuid import UUID

import pytest

from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.api.bff_native_binding import review_native_binding
from game_market_intel.api.bff_native_binding_models import (
    NativeBindingRequest,
    NativeBindingReview,
)
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.joint_native_identity import (
    has_provider_confirmation,
)
from game_market_intel.research_reports.joint_selection import (
    SelectedNeutralResearchRequest,
    selection_for_scope,
)
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
)
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_native_binding_review import setup as native_setup
    from test_neutral_trial_entry import PreparedAdmission
    from test_research_trial_policy import OWNER
    from test_source_binding_diagnostics import DiscoveryFixtures
else:
    from tests.unit.test_native_binding_review import setup as native_setup
    from tests.unit.test_neutral_trial_entry import PreparedAdmission
    from tests.unit.test_research_trial_policy import OWNER
    from tests.unit.test_source_binding_diagnostics import DiscoveryFixtures


def setup(
    *, existing: bool = False
) -> tuple[BffTrialResearch, PreparedAdmission, JointFixtures, NativeBindingRequest]:
    runtime, admission, _, old = native_setup("itad", steam=existing)
    fixture = DiscoveryFixtures()
    runtime = cast(
        BffTrialResearch,
        SimpleNamespace(
            **{
                **vars(runtime),
                "resources": replace(
                    runtime.resources, transport_factory=fixture.transport
                ),
            }
        ),
    )
    request = NativeBindingRequest(
        action="review_source",
        stage="inspect",
        selection=old.selection,
        provider="steam_store",
        provider_id=str(fixture.store.app_id),
    )
    return runtime, admission, fixture, request


def confirm(
    request: NativeBindingRequest, review: NativeBindingReview
) -> NativeBindingRequest:
    return NativeBindingRequest.model_validate(
        {**request.model_dump(), "stage": "confirm", "record": review.record}
    )


def test_missing_steam_inspection_does_not_bind_until_explicit_confirmation() -> None:
    runtime, admission, fixture, request = setup()
    inspected = asyncio.run(review_native_binding(runtime, OWNER, request))
    assert isinstance(inspected, NativeBindingReview)
    assert inspected.conflict is None and len(admission.scopes) == 1
    assert inspected.record.game_type == "unknown"
    assert inspected.record.provider_id == "123456"
    assert inspected.record.title == "Clockwork Orchard"
    assert fixture.requests == [("steam_store", "GET", "/app/123456/")]
    result = asyncio.run(
        review_native_binding(runtime, OWNER, confirm(request, inspected))
    )
    assert isinstance(result, JointIdentityData)
    assert result.report_generated is False and len(admission.scopes) == 2
    assert result.selection.research_object_revision == 7
    assert result.steam_candidate is not None
    assert result.steam_candidate.binding.provider_id == "123456"
    assert result.bound_streams is not None
    assert {"steam_store", "steam_reviews", "opencritic", "itad"} <= set(
        result.bound_streams
    )
    revised = admission.scopes[-1]
    for binding in revised.bindings:
        if binding.stream in {"steam_store", "steam_reviews"}:
            assert binding.method == "author_confirmed_candidate"
            assert has_provider_confirmation(revised, binding)
    assert not any("appreviews" in path for _, _, path in fixture.requests)
    assert result.fresh_source_requests == len(fixture.requests) - 1


def test_known_steam_binding_is_preserved_by_same_id_review() -> None:
    runtime, admission, _, request = setup(existing=True)
    original = admission.scopes[-1].bindings
    inspected = asyncio.run(review_native_binding(runtime, OWNER, request))
    assert isinstance(inspected, NativeBindingReview)
    asyncio.run(review_native_binding(runtime, OWNER, confirm(request, inspected)))
    for binding in original:
        assert binding in admission.scopes[-1].bindings


def test_different_steam_id_is_shown_as_conflict_without_replacing_binding() -> None:
    runtime, admission, fixture, request = setup(existing=True)
    before = admission.scopes[-1]
    fixture.store.html = fixture.store.html.replace("123456", "999")
    fixture.store.app_id = 999
    request = request.model_copy(update={"provider_id": "999"})
    inspected = asyncio.run(review_native_binding(runtime, OWNER, request))
    assert isinstance(inspected, NativeBindingReview)
    assert inspected.conflict == "steam_identity_conflict"
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(review_native_binding(runtime, OWNER, confirm(request, inspected)))
    assert admission.scopes == [before]


def test_changed_steam_title_between_inspect_and_confirm_is_rejected() -> None:
    runtime, admission, fixture, request = setup()
    inspected = asyncio.run(review_native_binding(runtime, OWNER, request))
    assert isinstance(inspected, NativeBindingReview)
    fixture.store.html = fixture.store.html.replace("Clockwork Orchard", "Other Game")
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(review_native_binding(runtime, OWNER, confirm(request, inspected)))
    assert len(admission.scopes) == 1


def test_steam_age_gate_remains_access_required_without_binding_or_bypass() -> None:
    runtime, admission, fixture, request = setup()
    fixture.store.case = "age"
    with pytest.raises(SteamStoreProductPageError) as error:
        asyncio.run(review_native_binding(runtime, OWNER, request))
    assert error.value.category == "source_age_gate_required"
    assert fixture.requests == [("steam_store", "GET", "/app/123456/")]
    assert len(admission.scopes) == 1


def test_unrequested_downstream_sources_are_not_discovered() -> None:
    runtime, admission, fixture, request = setup()
    current = admission.scopes[-1]
    admission.scopes[-1] = JointScope.model_validate(
        {**current.model_dump(), "requested_streams": ("wikidata", "steam_store")}
    )
    request = request.model_copy(
        update={"selection": selection_for_scope(admission.scopes[-1])}
    )
    inspected = asyncio.run(review_native_binding(runtime, OWNER, request))
    assert isinstance(inspected, NativeBindingReview)
    result = asyncio.run(
        review_native_binding(runtime, OWNER, confirm(request, inspected))
    )
    assert isinstance(result, JointIdentityData)
    assert result.bound_streams == ("wikidata", "steam_store")
    assert fixture.requests == [("steam_store", "GET", "/app/123456/")] * 2


def test_lost_permission_precedes_steam_inspection() -> None:
    runtime, admission, fixture, request = setup()
    admission.provider = "igdb"
    with pytest.raises(JointStop, match="source_permission"):
        asyncio.run(review_native_binding(runtime, OWNER, request))
    assert not fixture.requests and len(admission.scopes) == 1


def test_stale_selection_after_discovery_does_not_persist() -> None:
    runtime, admission, _, request = setup()
    inspected = asyncio.run(review_native_binding(runtime, OWNER, request))
    assert isinstance(inspected, NativeBindingReview)
    original = admission.manifest_selection
    count = 0

    def check(
        owner: UUID, selected: SelectedNeutralResearchRequest
    ) -> JointIdentityManifest:
        nonlocal count
        count += 1
        if count == 3:
            raise JointStop("identity_conflict")
        return original(owner, selected)

    proxy = SimpleNamespace(**vars(admission), manifest_selection=check)
    # Keep inherited methods bound to the original admission fixture.
    for name in ("window", "permissions", "revision", "prepare", "discovery"):
        setattr(proxy, name, getattr(admission, name))
    changed = cast(
        BffTrialResearch,
        SimpleNamespace(**{**vars(runtime), "admission": proxy}),
    )
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(review_native_binding(changed, OWNER, confirm(request, inspected)))
    assert count == 3 and len(admission.scopes) == 1
