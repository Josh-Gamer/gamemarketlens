"""Native C17 identity, session, expiry and single-use acceptance."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    JointSupplementAction,
    JointSupplementCancelled,
    JointSupplementPairing,
    PreparedSteamSupplement,
)
from game_market_intel.services.steam_browser_handoff import SteamBrowserHandoffError
from game_market_intel.sources.steam_store_browser_capsule import SteamBrowserPageError

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW, proof, scope
    from test_joint_steam_supplement import PAGE
else:
    from tests.unit.test_joint_game_evidence import NOW, proof, scope
    from tests.unit.test_joint_steam_supplement import PAGE


def native_scope(source: Literal["Wikidata", "Steam"]) -> JointScope:
    base = scope(("wikidata", "steam_store", "steam_reviews"))
    original = ResearchObjectInput.model_validate(
        {
            "title": "发条果园" if source == "Wikidata" else "Clockwork Orchard",
            "canonical_source": source,
            "canonical_source_id": "Q42" if source == "Wikidata" else "123456",
            "canonical_url": "https://www.wikidata.org/wiki/Q42"
            if source == "Wikidata"
            else "https://store.steampowered.com/app/123456/",
            "revision": 1,
        }
    )
    selected = ResearchObject(
        **original.model_dump(), research_object_id=create_research_object_id(original)
    )
    canonical = "wikidata" if source == "Wikidata" else "steam_store"
    bindings = tuple(
        row.model_copy(
            update={
                "method": "canonical_wikidata"
                if canonical == "wikidata"
                else "canonical_steam",
                "selected_title": selected.title,
            }
        )
        if row.stream == canonical
        else row.model_copy(update={"selected_title": "Clockwork Orchard"})
        for row in base.bindings
        if row.stream != "igdb"
    )
    return JointScope.model_validate(
        base.model_copy(
            update={
                "research_object": selected,
                "bindings": bindings,
            }
        ).model_dump()
    )


def begin(selected: JointScope) -> JointSupplementAction:
    game = selected.research_object
    return JointSupplementAction.model_validate(
        {
            "handoff": {
                "handoff_stage": "begin",
                "canonical_source": game.canonical_source,
                "canonical_source_id": game.canonical_source_id,
                "selected_title": game.title,
                "research_object_revision": game.revision,
                "steam_app_id": 123456,
                "steam_expected_title": "Clockwork Orchard",
            }
        }
    )


def submission(
    pair: JointSupplementPairing, **changes: object
) -> JointSupplementAction:
    return JointSupplementAction.model_validate(
        {
            "handoff": {
                **pair.research_object.model_dump(),
                "handoff_stage": "submit",
                "pairing_id": pair.pairing_id,
                "pairing_token": pair.pairing_token,
                "bridge_nonce": pair.bridge_nonce,
                "capture_method": "webextension_active_tab",
                "capture_protocol": pair.capture_protocol,
                "page_url": "https://store.steampowered.com/app/123456/",
                "page_html": PAGE,
                **changes,
            }
        }
    )


@pytest.mark.parametrize("source", ["Wikidata", "Steam"])
def test_native_pairing_preserves_real_identity_and_cannot_replay(
    source: Literal["Wikidata", "Steam"],
) -> None:
    selected = native_scope(source)
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    with authorization_scope(proof()):
        pair = registry.act(selected, begin(selected))
        assert isinstance(pair, JointSupplementPairing)
        assert "igdb_id" not in pair.research_object.model_dump()
        assert pair.research_object.model_dump()["canonical_source"] == source
        result = registry.act(selected, submission(pair))
        assert isinstance(result, PreparedSteamSupplement)
        assert result.projection.short_description == "Explore a synthetic orchard."
        assert "pairing_token" not in result.provenance.model_dump()
        with pytest.raises(SteamBrowserHandoffError, match="already used"):
            registry.act(selected, submission(pair))


@pytest.mark.parametrize(
    "field,value",
    [
        ("canonical_source_id", "Q43"),
        ("selected_title", "Different title"),
        ("research_object_revision", 2),
        ("steam_app_id", 123457),
        ("steam_expected_title", "Wrong Steam title"),
        ("pairing_id", "I" * 22),
        ("pairing_token", "T" * 43),
        ("bridge_nonce", "N" * 22),
    ],
)
def test_forged_native_binding_does_not_consume_valid_pair(
    field: str, value: object
) -> None:
    selected = native_scope("Wikidata")
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    with authorization_scope(proof()):
        pair = registry.act(selected, begin(selected))
        assert isinstance(pair, JointSupplementPairing)
        with pytest.raises(SteamBrowserHandoffError):
            registry.act(selected, submission(pair, **{field: value}))
        assert isinstance(
            registry.act(selected, submission(pair)), PreparedSteamSupplement
        )


@pytest.mark.parametrize("field", ["owner", "session", "credential_digest"])
def test_native_pairing_rejects_other_authorization(field: str) -> None:
    selected = native_scope("Steam")
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    original = proof()
    with authorization_scope(original):
        pair = registry.act(selected, begin(selected))
    assert isinstance(pair, JointSupplementPairing)
    changed = (
        replace(original, owner=UUID(int=777))
        if field == "owner"
        else replace(original, session=UUID(int=777))
        if field == "session"
        else replace(original, credential_digest=b"x" * 32)
    )
    with authorization_scope(changed):
        with pytest.raises(SteamBrowserHandoffError):
            registry.act(selected, submission(pair))


@pytest.mark.parametrize("advance_wall", [False, True])
def test_native_expiry_uses_original_wall_and_monotonic_deadlines(
    advance_wall: bool,
) -> None:
    now, elapsed = [NOW], [0.0]
    selected = native_scope("Steam")
    registry = JointSteamSupplementRegistry(lambda: now[0], lambda: elapsed[0])
    original = replace(proof(), deadline=NOW + timedelta(hours=1))
    with authorization_scope(original):
        pair = registry.act(selected, begin(selected))
        assert isinstance(pair, JointSupplementPairing)
        assert pair.expires_at == NOW + timedelta(minutes=10)
        now[0] += timedelta(seconds=601 if advance_wall else -600)
        elapsed[0] = 0 if advance_wall else 601
        with pytest.raises(SteamBrowserHandoffError):
            registry.act(selected, submission(pair))


@pytest.mark.parametrize("end", ["cancel", "invalid_page", "replace", "clear"])
def test_native_pairing_is_never_reused_after_terminal_input(end: str) -> None:
    selected = native_scope("Wikidata")
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    with authorization_scope(proof()):
        pair = registry.act(selected, begin(selected))
        assert isinstance(pair, JointSupplementPairing)
        if end == "cancel":
            data = submission(pair).handoff.model_dump(
                exclude={"capture_method", "capture_protocol", "page_url", "page_html"}
            )
            data.update(handoff_stage="cancel", cancel_reason="user_cancelled")
            result = registry.act(
                selected, JointSupplementAction.model_validate({"handoff": data})
            )
            assert isinstance(result, JointSupplementCancelled)
        elif end == "invalid_page":
            with pytest.raises(SteamBrowserPageError):
                registry.act(
                    selected, submission(pair, page_html="<form>private</form>")
                )
        elif end == "replace":
            assert isinstance(
                registry.act(selected, begin(selected)), JointSupplementPairing
            )
        else:
            registry.clear()
        with pytest.raises(SteamBrowserHandoffError):
            registry.act(selected, submission(pair))


@pytest.mark.parametrize(
    "field,value",
    [
        ("igdb_id", 1950),
        ("canonical_source_id", "Q0"),
        ("steam_app_id", True),
        ("page_html", "界" * 32769),
        ("page_url", "x" * 2049),
        ("capture_protocol", "unknown"),
    ],
    ids=[
        "mixed-identity",
        "invalid-id",
        "boolean-appid",
        "oversize-html",
        "oversize-url",
        "unknown-protocol",
    ],
)
def test_closed_native_wire_rejects_mixed_identity_and_oversize(
    field: str,
    value: object,
) -> None:
    selected = native_scope("Steam")
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    with authorization_scope(proof()):
        pair = registry.act(selected, begin(selected))
    assert isinstance(pair, JointSupplementPairing)
    with pytest.raises(ValidationError):
        submission(pair, **{field: value})
