"""Saved play reading is exact, purpose-bound and compatible with old reports."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.audience_presentation import (
    AudienceLanguageReading,
    ReaderChannel,
    SubjectPlayReading,
    present_language_profile,
)

if TYPE_CHECKING:
    from test_igdb_competitive_profile import NOW
    from test_igdb_news_identity import use
    from test_igdb_play_profile import payload, save
    from test_language_semantics import retained
else:
    from tests.unit.test_igdb_competitive_profile import NOW
    from tests.unit.test_igdb_news_identity import use
    from tests.unit.test_igdb_play_profile import payload, save
    from tests.unit.test_language_semantics import retained


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_exact_player_fields_survive_saved_reader_roundtrip(
    channel: ReaderChannel,
) -> None:
    raw = payload()
    raw["multiplayer_modes"][0].update(onlinecoopmax=0, onlinemax=None)
    source = save(raw)
    before = source.model_dump_json()
    result = present_language_profile(
        source, "subject-0", channel=channel, now=NOW, check=lambda: None
    )
    assert isinstance(result, SubjectPlayReading)
    assert result.multiplayer == source.multiplayer
    assert result.multiplayer.rows[0].features.onlinecoopmax == 0
    assert result.multiplayer.rows[0].features.onlinemax is None
    reading = AudienceLanguageReading(
        version="audience-language-reader-v2",
        bundle_sha256="a" * 64,
        subjects=(result,),
    )
    assert (
        AudienceLanguageReading.model_validate_json(reading.model_dump_json())
        == reading
    )
    assert '"multiplayer"' in reading.model_dump_json()
    assert source.model_dump_json() == before
    assert "authorization_reference" not in reading.model_dump_json()


@pytest.mark.parametrize(
    ("denied", "channel", "visible"),
    [
        ("display", "web", False),
        ("display", "pdf", True),
        ("export", "pdf", False),
        ("export", "web", True),
        ("model_text", "web", True),
    ],
)
def test_play_uses_exact_read_purpose(
    denied: str, channel: ReaderChannel, visible: bool
) -> None:
    source = save(grant=use().model_copy(update={denied: False}))
    result = present_language_profile(
        source, "subject-0", channel=channel, now=NOW, check=lambda: None
    )
    assert isinstance(result, SubjectPlayReading) is visible
    if not visible:
        assert result.state == "withheld"
        assert result.source is None and result.coverage is None
        assert "multiplayer" not in result.model_dump()


def test_absent_play_keeps_languages_and_old_wire_shape() -> None:
    old = present_language_profile(
        retained({}), "subject-0", channel="web", now=NOW, check=lambda: None
    )
    assert "multiplayer" not in old.model_dump()
    reading = AudienceLanguageReading(bundle_sha256="b" * 64, subjects=(old,))
    assert reading.version == "audience-language-reader-v1"
    raw = payload()
    raw.pop("multiplayer_modes")
    current = present_language_profile(
        save(raw), "subject-0", channel="web", now=NOW, check=lambda: None
    )
    assert isinstance(current, SubjectPlayReading)
    assert current.multiplayer.reason == "not_returned"
    assert current.coverage is not None and current.coverage.rows
    with pytest.raises(ValidationError, match="version"):
        AudienceLanguageReading(bundle_sha256="b" * 64, subjects=(current,))


def test_foreign_or_expired_play_is_not_released() -> None:
    source = save()
    result = present_language_profile(
        source, "subject-0", channel="web", now=NOW, check=lambda: None
    )
    assert isinstance(result, SubjectPlayReading)
    data = result.model_dump(mode="json")
    data["multiplayer"]["igdb_id"] += 1
    with pytest.raises(ValidationError):
        SubjectPlayReading.model_validate(data)
    with pytest.raises(ValueError, match="retention"):
        present_language_profile(
            source,
            "subject-0",
            channel="web",
            now=NOW + timedelta(days=1),
            check=lambda: None,
        )
