"""Explicit play-query custody keeps old grants and independent evidence intact."""

from __future__ import annotations

import copy
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionError
from game_market_intel.sources.igdb_language_profile import (
    LANGUAGE_FIELDS,
    PLAY_STRUCTURE_FIELDS,
    IgdbLanguageProfileAdapter,
    LanguageProfileUse,
    LanguageProfileVersion,
    RetainedLanguageProfile,
)

if TYPE_CHECKING:
    from test_igdb_competitive_profile import NOW, TARGET, profile
    from test_igdb_language_support import retained, row
    from test_igdb_news_identity import edge, use
else:
    from tests.unit.test_igdb_competitive_profile import NOW, TARGET, profile
    from tests.unit.test_igdb_language_support import retained, row
    from tests.unit.test_igdb_news_identity import edge, use

V2: LanguageProfileVersion = "igdb-language-profile-request-v2"


def payload() -> dict[str, Any]:
    return {
        **profile(),
        "external_games": [edge()],
        "language_supports": [row()],
        "multiplayer_modes": [
            {
                "id": 71,
                "game": TARGET,
                "platform": {"id": 6, "name": "PC"},
                "offlinecoop": True,
                "offlinecoopmax": 2,
                "offlinemax": 2,
            }
        ],
    }


def save(
    source: dict[str, Any] | None = None,
    grant: CompetitiveProfileUse | None = None,
) -> RetainedLanguageProfile:
    projected = IgdbLanguageProfileAdapter(V2).project(
        [source if source is not None else payload()], TARGET, retrieved_at=NOW
    )
    return RetainedLanguageProfile.retain(
        projected,
        LanguageProfileUse(
            request_sha256=projected.language_request.sha256,
            profile_use=grant or use(),
        ),
    )


def test_exact_query_and_v1_serialization_remain_independently_bound() -> None:
    previous, current = retained(), save()
    assert previous.request.query == (
        f"where id = {TARGET};\nfields {LANGUAGE_FIELDS};\nlimit 1;"
    )
    assert current.request.query == (
        f"where id = {TARGET};\nfields {PLAY_STRUCTURE_FIELDS};\nlimit 1;"
    )
    assert PLAY_STRUCTURE_FIELDS.startswith(LANGUAGE_FIELDS + ",multiplayer_modes.")
    fields = PLAY_STRUCTURE_FIELDS.split(",")
    assert len(fields) == len(set(fields))
    assert "*" not in fields and "game_time_to_beats" not in PLAY_STRUCTURE_FIELDS
    assert previous.request.sha256 != current.request.sha256
    assert previous.identity.model_dump_json() == current.identity.model_dump_json()
    assert previous.coverage.model_dump_json() == current.coverage.model_dump_json()
    assert previous.multiplayer is None and current.multiplayer is not None
    assert "multiplayer" not in previous.model_dump(mode="json")
    old_content = {
        "request_sha256": previous.request.sha256,
        "identity_sha256": previous.identity.sha256,
        "coverage": previous.coverage.model_dump(mode="json"),
    }
    assert previous.content_sha256 == fingerprint(old_content)
    assert set(previous.model_dump()) == {
        "version",
        "request",
        "identity",
        "coverage",
        "use",
        "content_sha256",
    }
    for saved in (previous, current):
        original = saved.model_dump_json()
        assert (
            RetainedLanguageProfile.model_validate_json(original).model_dump_json()
            == original
        )
    assert current.multiplayer.rows[0].locator == "/multiplayer_modes/0"


def test_projection_does_not_modify_source_and_requires_explicit_v2() -> None:
    source = payload()
    before = copy.deepcopy(source)
    current = save(source)
    assert source == before
    assert current.multiplayer is not None
    assert "multiplayer_modes" not in IgdbLanguageProfileAdapter().build_query(TARGET)
    # A v1 request never asked for this field; the legacy whitelist rejects it.
    with pytest.raises(IgdbGameProfileProjectionError):
        IgdbLanguageProfileAdapter().project([source], TARGET, retrieved_at=NOW)


@pytest.mark.parametrize("reverse", [False, True])
def test_grants_cannot_cross_query_versions(reverse: bool) -> None:
    old_payload = payload()
    old_payload.pop("multiplayer_modes")
    old = IgdbLanguageProfileAdapter().project([old_payload], TARGET, retrieved_at=NOW)
    new = IgdbLanguageProfileAdapter(V2).project([payload()], TARGET, retrieved_at=NOW)
    projected, foreign = (old, new) if reverse else (new, old)
    with pytest.raises(ValueError):
        RetainedLanguageProfile.retain(
            projected,
            LanguageProfileUse(
                request_sha256=foreign.language_request.sha256,
                profile_use=use(),
            ),
        )


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("missing", "not_returned"),
        (None, "null"),
        ([], "empty"),
        ("invalid", "invalid_shape"),
        ([False], "no_valid_rows"),
        ([{}] * 65, "too_many_relations"),
    ],
)
def test_optional_play_failure_keeps_identity_and_language(
    change: Any, reason: str
) -> None:
    source = payload()
    if change == "missing":
        source.pop("multiplayer_modes")
    else:
        source["multiplayer_modes"] = change
    saved = save(source)
    assert saved.identity == retained().identity
    assert saved.coverage.state == "available"
    assert saved.multiplayer is not None
    assert saved.multiplayer.reason == reason
    assert saved.multiplayer.absence == "unknown_not_unsupported"


def test_language_failure_keeps_substantive_profile_and_play() -> None:
    source = payload()
    source["language_supports"] = [False]
    saved = save(source)
    assert saved.coverage.reason == "no_valid_rows"
    assert saved.identity.profile.content.profile.summary == profile()["summary"]
    assert saved.multiplayer is not None and saved.multiplayer.state == "available"


@pytest.mark.parametrize("kind", ["root", "external_identity"])
def test_hard_identity_protection_is_not_downgraded_to_optional_gap(kind: str) -> None:
    source = payload()
    if kind == "root":
        source["id"] = TARGET + 1
    else:
        source["external_games"][0]["game"] = TARGET + 1
    with pytest.raises((ValueError, IgdbGameProfileProjectionError)):
        save(source)


@pytest.mark.parametrize(
    "change",
    ["version", "query", "missing", "game", "time", "value", "grant", "purpose"],
)
def test_saved_play_tampering_cannot_cross_custody(change: str) -> None:
    data = save().model_dump(mode="json")
    if change == "version":
        data["version"] = "retained-igdb-language-profile-v1"
    elif change == "query":
        data["request"]["version"] = "igdb-language-profile-request-v1"
    elif change == "missing":
        data.pop("multiplayer")
    elif change == "game":
        data["multiplayer"]["igdb_id"] = TARGET + 1
        data["multiplayer"]["rows"][0]["game"] = TARGET + 1
    elif change == "time":
        data["multiplayer"]["retrieved_at"] = (NOW + timedelta(seconds=1)).isoformat()
    elif change == "value":
        data["multiplayer"]["rows"][0]["features"]["offlinecoopmax"] = 1
    elif change == "grant":
        data["use"]["request_sha256"] = retained().request.sha256
    else:
        data["use"]["profile_use"]["export"] = False
    if change in {"game", "time"}:
        # A self-consistent content hash cannot replace exact subject/time binding.
        data["content_sha256"] = fingerprint(
            {
                "request_sha256": save().request.sha256,
                "identity_sha256": save().identity.sha256,
                "coverage": data["coverage"],
                "multiplayer": data["multiplayer"],
            }
        )
    with pytest.raises(ValidationError):
        RetainedLanguageProfile.model_validate_json(json.dumps(data))


def test_v1_cannot_smuggle_play_even_with_rehashed_content() -> None:
    data = retained().model_dump(mode="json")
    data["multiplayer"] = save().model_dump(mode="json")["multiplayer"]
    data["content_sha256"] = fingerprint(
        {
            "request_sha256": retained().request.sha256,
            "identity_sha256": retained().identity.sha256,
            "coverage": data["coverage"],
            "multiplayer": data["multiplayer"],
        }
    )
    with pytest.raises(ValidationError):
        RetainedLanguageProfile.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("report_bound", [False, True])
def test_retention_does_not_extend_collection_or_purpose(report_bound: bool) -> None:
    data = use().model_dump(mode="json")
    data.update(model_text=False, display=False, export=False)
    if report_bound:
        data.update(version="strategic-igdb-profile-use-v2", retention_until=None)
    saved = save(grant=CompetitiveProfileUse.model_validate_json(json.dumps(data)))
    saved.require_retained(NOW + timedelta(hours=2))
    if report_bound:
        saved.require_retained(NOW + timedelta(days=365))
    else:
        with pytest.raises(ValueError):
            saved.require_retained(NOW + timedelta(days=1))
    assert not saved.use.profile_use.model_text
    assert not saved.use.profile_use.display and not saved.use.profile_use.export
    with pytest.raises(ValueError):
        saved.use.profile_use.authorize(TARGET, NOW + timedelta(hours=2))


@pytest.mark.parametrize("version", ["bad", None, True])
def test_invalid_selection_has_no_legacy_fallback(version: Any) -> None:
    """Direct callers must supply a recognized request version."""
    with pytest.raises(ValidationError):
        IgdbLanguageProfileAdapter(version)
