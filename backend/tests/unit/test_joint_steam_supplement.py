"""C17 synthetic browser inputs: no provider access or paid waiting task."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.research_reports.joint_contract import JointDescriptor
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.regeneration_descriptors import (
    regeneration_scope_sha256,
)
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    JointSupplementAction,
    JointSupplementPairing,
    PreparedSteamSupplement,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffBeginRequest,
    SteamBrowserHandoffError,
    SteamBrowserHandoffSubmitRequest,
)
from game_market_intel.sources.steam_store_browser_capsule import SteamBrowserPageError
from game_market_intel.sources.steam_store_html import SteamStoreHtmlProjectionError
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )
else:
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )

PAGE = (
    '<!DOCTYPE html><html lang="en"><head>'
    '<link rel="canonical" href="https://store.steampowered.com/app/123456/">'
    '<meta property="og:url" content="https://store.steampowered.com/app/123456/">'
    '</head><body><div class="apphub_AppName">Clockwork Orchard</div>'
    '<div class="game_description_snippet">Explore a synthetic orchard.</div>'
    '<div id="game_area_description"><h2>About This Game</h2>'
    "<p>Build an invented clockwork garden and solve mechanical puzzles.</p>"
    "</div></body></html>"
)


def begin() -> JointSupplementAction:
    return JointSupplementAction(
        handoff=SteamBrowserHandoffBeginRequest(
            handoff_stage="begin",
            igdb_id=1950,
            selected_title="Clockwork Orchard",
            steam_app_id=123456,
            steam_expected_title="Clockwork Orchard",
            research_object_revision=1,
        ),
        previous_report_id="report-000000000001",
    )


def submit(pair: JointSupplementPairing, page: str = PAGE) -> JointSupplementAction:
    return JointSupplementAction(
        handoff=SteamBrowserHandoffSubmitRequest.model_validate(
            {
                **pair.research_object.model_dump(),
                "handoff_stage": "submit",
                "pairing_id": pair.pairing_id,
                "pairing_token": pair.pairing_token,
                "bridge_nonce": pair.bridge_nonce,
                "capture_method": "webextension_active_tab",
                "capture_protocol": pair.capture_protocol,
                "page_url": "https://store.steampowered.com/app/123456/",
                "page_html": page,
            }
        ),
        previous_report_id="report-000000000001",
    )


def test_explicit_pairing_waits_without_collection_and_is_one_shot() -> None:
    selected = scope(("steam_store",))
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    with authorization_scope(proof()):
        pair = registry.act(selected, begin())
        assert isinstance(pair, JointSupplementPairing)
        assert pair.expires_at == proof().deadline
        prepared = registry.act(selected, submit(pair))
        assert isinstance(prepared, PreparedSteamSupplement)
        assert prepared.projection.short_description == "Explore a synthetic orchard."
        assert prepared.provenance.relationship == "new_input_scope_root"
        assert prepared.provenance.previous_report_id == "report-000000000001"
        serialized = prepared.provenance.model_dump_json()
        for forbidden in ("page_html", "pairing_token", pair.pairing_token, "<html"):
            assert forbidden not in serialized
        with pytest.raises(SteamBrowserHandoffError):
            registry.act(selected, submit(pair))


@pytest.mark.parametrize("changed", ["session", "credential", "owner", "expired"])
def test_pairing_cannot_move_to_a_new_session_or_outlive_original(changed: str) -> None:
    clock = [NOW]
    selected = scope(("steam_store",))
    registry = JointSteamSupplementRegistry(lambda: clock[0], lambda: 0)
    original = proof()
    with authorization_scope(original):
        pair = registry.act(selected, begin())
    assert isinstance(pair, JointSupplementPairing)
    current = original
    if changed == "session":
        current = replace(original, session=UUID(int=600))
    elif changed == "credential":
        current = replace(original, credential_digest=b"b" * 32)
    elif changed == "owner":
        current = replace(original, owner=UUID(int=600))
    else:
        clock[0] = NOW + timedelta(seconds=301)
    with (
        authorization_scope(current),
        pytest.raises((SteamBrowserHandoffError, SessionAuthorizationRequired)),
    ):
        registry.act(selected, submit(pair))


@pytest.mark.parametrize(
    "page",
    [
        PAGE.replace("app/123456/", "app/123457/"),
        PAGE.replace("Clockwork Orchard", "Another Game"),
        PAGE.replace("<p>Build", '<form><input value="PRIVATE"></form><p>Build'),
        '<html lang="en"><body><div id="agecheck_form">Age check</div></body></html>',
    ],
)
def test_wrong_not_ready_or_private_capsules_fail_without_replay(page: str) -> None:
    selected = scope(("steam_store",))
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    with authorization_scope(proof()):
        pair = registry.act(selected, begin())
        assert isinstance(pair, JointSupplementPairing)
        with pytest.raises((SteamBrowserPageError, SteamStoreHtmlProjectionError)):
            registry.act(selected, submit(pair, page))
        with pytest.raises(SteamBrowserHandoffError):
            registry.act(selected, submit(pair))


def test_registry_is_finite_and_does_not_replace_other_sessions() -> None:
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    selected = scope(("steam_store",))
    for index in range(32):
        with authorization_scope(replace(proof(), session=UUID(int=1000 + index))):
            assert isinstance(registry.act(selected, begin()), JointSupplementPairing)
    with authorization_scope(replace(proof(), session=UUID(int=9999))):
        with pytest.raises(SteamBrowserHandoffError, match="bounded"):
            registry.act(selected, begin())


@pytest.mark.parametrize("alias", [None, "CLOCKWORK ORCHARD Δ"])
def test_supplement_keeps_reviews_independent_and_changes_input_scope(
    alias: str | None,
) -> None:
    selected = scope(("steam_store", "steam_reviews"))
    if alias is not None:
        selected = type(selected).model_validate(
            {
                **selected.model_dump(),
                "bindings": tuple(
                    {**row.model_dump(), "verified_title_aliases": (alias,)}
                    if row.stream == "steam_store"
                    else row.model_dump()
                    for row in selected.bindings
                ),
            }
        )
    page = PAGE if alias is None else PAGE.replace("Clockwork Orchard", alias)
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    admission = SyntheticAdmission(selected)
    model = Model()
    fixtures = JointFixtures()
    service = JointGameEvidenceService(
        admission,
        JointCollectorResources(
            ("steam_store", "steam_reviews"),
            synthetic=True,
            transport_factory=fixtures.transport,
        ),
        clock=lambda: NOW,
    )
    with authorization_scope(proof()):
        pair = registry.act(selected, begin())
        assert isinstance(pair, JointSupplementPairing)
        prepared = registry.act(selected, submit(pair, page))
        assert isinstance(prepared, PreparedSteamSupplement)
        assert prepared.projection.validated_title == (alias or "Clockwork Orchard")
        result = asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                manifest(selected),
                {"steam": GRANT},
                model,
                "synthetic-model",
                supplement=prepared,
            )
        )
    assert isinstance(result, JointReportExport)
    assert len(model.calls) == 2
    store, reviews = result.outcomes[2:4]
    assert store.disposition == reviews.disposition == "acquired"
    assert store.attempt_count == store.authorized_dispatch_count == 0
    assert reviews.observed_response_count == 4
    assert result.descriptor.scope == selected
    assert regeneration_scope_sha256(result.descriptor) != regeneration_scope_sha256(
        JointDescriptor(scope=selected)
    )
    serialized = result.model_dump_json()
    assert "user_supplied_steam_store_capsule" in serialized
    assert "page_html" not in serialized and "pairing_token" not in serialized
    assert JointReportExport.model_validate_json(serialized) == result
    forged = json.loads(serialized)
    forged["descriptor"]["steam_supplement"]["content_sha256"] = "0" * 64
    with pytest.raises(ValidationError):
        JointReportExport.model_validate_json(json.dumps(forged))


@pytest.mark.parametrize("idle_seconds", [120, 1800])
def test_v2_pairing_keeps_initial_idle_and_cap_after_legitimate_activity(
    idle_seconds: int,
) -> None:
    from game_market_intel.authentication.research_session_policy import V2

    clock = [NOW]
    selected = scope(("steam_store",))
    registry = JointSteamSupplementRegistry(lambda: clock[0], lambda: 0)
    original = replace(
        proof(),
        policy_version=V2,
        deadline=NOW + timedelta(hours=4),
        idle_deadline=NOW + timedelta(seconds=idle_seconds),
    )
    with authorization_scope(original):
        pair = registry.act(selected, begin())
    assert isinstance(pair, JointSupplementPairing)
    assert pair.expires_at <= NOW + timedelta(minutes=10)
    assert pair.expires_at <= original.admission_deadline
    advanced = replace(original, idle_deadline=NOW + timedelta(minutes=31))
    clock[0] = NOW + timedelta(seconds=1)
    with authorization_scope(advanced):
        received = registry.act(selected, submit(pair))
    assert isinstance(received, PreparedSteamSupplement)
    with authorization_scope(original):
        second = registry.act(selected, begin())
    assert isinstance(second, JointSupplementPairing)
    clock[0] = second.expires_at
    with authorization_scope(advanced), pytest.raises(SteamBrowserHandoffError):
        registry.act(selected, submit(second))


def test_r4_saved_descriptor_and_export_roundtrip_unchanged() -> None:
    path = Path(__file__).resolve().parents[3] / "frontend/src/test/joint-root.json"
    original = json.loads(path.read_text("utf-8"))
    parsed = JointReportExport.model_validate_json(json.dumps(original))
    assert parsed.model_dump(mode="json") == original
    assert "steam_supplement" not in parsed.descriptor.model_dump(mode="json")
