"""Readable evidence notes preserve original ownership, counts and unknowns."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from game_market_intel.publication.dates import reader_note_timestamps
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.notes import reader_notes
from game_market_intel.research_reports.joint_report import JointReportExport

NOW = datetime(2026, 9, 27, 7, tzinfo=UTC)


def _original() -> bytes:
    return (
        Path(__file__).parents[3] / "frontend/src/test/joint-root.json"
    ).read_bytes()


def test_reader_notes_preserve_original_and_do_not_call_evidence_verified() -> None:
    raw = _original()
    saved = JointReportExport.model_validate_json(raw, strict=True)
    section = next(
        s for s in saved.report.sections if s.section_id == "player_feedback_themes"
    ).model_copy(update={"limitation": "Exact stored player note."})
    notes = reader_notes(saved, section)
    assert "not an overall approval rate" in notes[0]
    assert any("Missing groups do not mean" in row for row in notes)
    assert any("nationality or market" in row for row in notes)
    cited = {key for claim in saved.report.report_claims for key in claim.fact_ids}
    facts = tuple(
        fact
        for fact in saved.report.structured_facts
        if fact.stream == "steam_reviews"
        and fact.language == "english"
        and fact.polarity == "positive"
    )
    assert (
        f"English positive: {len(facts)} retained, "
        f"{sum(f.fact_id in cited for f in facts)} cited."
    ) in notes
    publication = from_joint(raw, exported_at=NOW)
    assert publication.canonical_sha256 == hashlib.sha256(raw).hexdigest()
    assert tuple(s.limitation for s in publication.sections) == tuple(
        s.limitation for s in saved.report.sections
    )
    assert _original() == raw


def test_critic_notes_disclose_limits_and_unknown_denominators() -> None:
    saved = JointReportExport.model_validate_json(_original(), strict=True)
    section = next(
        s
        for s in saved.report.sections
        if s.section_id == "professional_critic_evaluation"
    ).model_copy(update={"limitation": "Exact stored critic note."})
    notes = reader_notes(saved, section)
    assert saved.critic_evidence
    projection = saved.critic_evidence.projection
    assert f"{len(projection.reviews)} retained" in notes[0]
    assert any("denominators are unknown" in row for row in notes)
    assert any("not positive and negative" in row for row in notes)
    assert reader_notes(saved, saved.report.sections[1]) == ()
    assert reader_notes(saved, section.model_copy(update={"limitation": None})) == ()


def test_english_timestamp_display_preserves_unknowns_and_original_note() -> None:
    note = (
        "Retrieved 2026-10-04T15:42:03.405977+00:00; "
        "offer 2026-07-09T09:34:06+02:00; "
        "updated 2026-10-04T15:42:03Z. "
        "Date 2026-10-04; no zone 2026-10-04T15:42:03; "
        "invalid 2026-99-04T15:42:03Z; 14.99 USD; expiry unknown."
    )
    expected = (
        "Retrieved 2026-10-04 15:42 UTC; "
        "offer 2026-07-09 07:34 UTC; "
        "updated 2026-10-04 15:42 UTC. "
        "Date 2026-10-04; no zone 2026-10-04T15:42:03; "
        "invalid 2026-99-04T15:42:03Z; 14.99 USD; expiry unknown."
    )
    saved = JointReportExport.model_validate_json(_original(), strict=True)
    section = saved.report.sections[1].model_copy(update={"limitation": note})
    assert reader_notes(saved, section) == (expected,)
    assert section.limitation == note
    url = "https://example.invalid/2026-10-04T15:42:03Z/data"
    assert reader_note_timestamps(url) == url


def test_edition_attribution_survives_readable_player_notes() -> None:
    raw = (
        Path(__file__).parents[3] / "frontend/src/test/steam-edition-root.json"
    ).read_bytes()
    saved = JointReportExport.model_validate_json(raw, strict=True)
    publication = from_joint(raw, exported_at=NOW)
    player = next(s for s in publication.sections if s.key == "player_feedback_themes")
    assert player.reader_notes[0] == (
        "Research subject: Clockwork Orchard. "
        "Steam edition: Clockwork Orchard Complete Edition. Store information, "
        "player reviews and prices describe this edition; available media reviews "
        "describe the selected game."
    )
    assert any("not an overall approval rate" in note for note in player.reader_notes)
    assert player.limitation == next(
        s.limitation
        for s in saved.report.sections
        if s.section_id == "player_feedback_themes"
    )
    assert publication.canonical_sha256 == hashlib.sha256(raw).hexdigest()
