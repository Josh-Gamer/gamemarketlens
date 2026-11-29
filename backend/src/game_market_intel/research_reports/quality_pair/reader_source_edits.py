"""Reader-only corrections bound to the original evidence and recorded decisions."""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Literal

from game_market_intel.publication.igdb_metadata import metadata_items
from game_market_intel.research_reports.joint_report import JointReportExport

from .content import Row
from .saved_game_credit import credit

type Correction = Literal[
    "individual_scope", "lost_negative_copy", "platform_selection"
]


def accepted_release_date(
    original: JointReportExport,
    summary: str,
    profile: str,
    final: Row,
    reviewed_readings: Row,
) -> str:
    """Locate an independently accepted, equally qualified date in the game profile."""
    claims = {c.claim_id: c for c in original.report.report_claims}
    copy, target = claims[summary], claims[profile]
    if (
        copy.section_id != "executive_summary"
        or target.section_id != "game_profile"
        or copy.classification != "observation"
        or target.classification != "observation"
        or len(copy.fact_ids) != 1
        or copy.fact_ids != target.fact_ids
        or copy.statement != target.statement
        or original.igdb_projection is None
        or original.igdb_projection.first_release_date is None
    ):
        raise ValueError(
            "The two dates do not share the original game's release field."
        )
    ref = target.fact_ids[0]
    facts = {f.fact_id: f for f in original.report.structured_facts}
    fact = facts[ref]
    day = datetime.fromtimestamp(
        original.igdb_projection.first_release_date, UTC
    ).date()
    if (
        not fact.model_eligible
        or fact.stream != "igdb"
        or fact.kind != "metadata"
        or fact.locator != "json:igdb_game_profile_source_v1#/first_release_date"
        or fact.statement
        != f"IGDB reports the first release date as {day.isoformat()} UTC."
        or fact.statement != target.statement
    ):
        raise ValueError("The date, UTC qualification or IGDB citation differs.")
    if (
        final["decisions"].get(profile, {}).get("action") != "accept"
        or final["decisions"][profile]["reason"] != "supported"
        or final["decisions"][profile]["evidence_ids"] != [ref]
        or profile in final["invalid"]
        or final["invalid"].get(summary) != "Disposition and reason differ."
        or summary in final["decisions"]
    ):
        raise ValueError("A returned date cannot be the retained destination.")
    date_label = f"{day.year} 年 {day.month} 月 {day.day} 日"
    expected = f"据 IGDB 记录，本作首次发行于 {date_label}（UTC）。"
    for key in (summary, profile):
        row = reviewed_readings[key]
        if row["draft"] != expected or row["support"] != [ref] or row["contrary"]:
            raise ValueError("The reviewed date has different wording or references.")
    return expected


def checked_english_readings(
    original: JointReportExport,
    baseline: Row,
    first: Row,
    final: Row,
    edits: Mapping[str, Correction],
) -> Row:
    """Return corrected locations without changing the model's votes or source text."""
    claims = {claim.claim_id: claim for claim in original.report.report_claims}
    facts = {fact.fact_id: fact for fact in original.report.structured_facts}
    rows = {row["unit_id"]: row for row in baseline["units"]}
    if baseline["language"] != "en" or len(rows) != len(baseline["units"]):
        raise ValueError("A distinct English reading is required for every item.")

    changed: Row = {}
    for key, correction in edits.items():
        claim = claims[key]
        row = rows[key]
        if len(claim.fact_ids) != 1 or row["fact_ids"] != list(claim.fact_ids):
            raise ValueError("The correction requires its original single source.")
        ref = claim.fact_ids[0]
        fact = facts[ref]
        if not fact.model_eligible or claim.statement != fact.statement:
            raise ValueError(
                "Only eligible, directly sourced observations can be moved."
            )
        first_vote = first["decisions"].get(key, {})
        final_vote = final["decisions"].get(key, {})
        if correction != "lost_negative_copy" and not (
            first_vote.get("action") == "accept"
            and first_vote.get("evidence_ids") == [ref]
            and final_vote.get("action") == "revise"
            and final_vote.get("reason") == "missing_qualification"
            and final_vote.get("evidence_ids") == [ref]
        ):
            raise ValueError(
                "The returned scope does not match the editorial correction."
            )

        if correction == "platform_selection":
            if (
                claim.classification != "observation"
                or claim.section_id != "game_profile"
                or fact.locator != "json:igdb_game_profile_source_v1#/platforms"
                or not original.igdb_projection
            ):
                raise ValueError("The game profile needs its own IGDB platform field.")
            qualified = metadata_items(
                original, fact, language="en", describe_platform_selection=True
            )
            previous = metadata_items(original, fact, language="en")
            if (
                not qualified
                or qualified == previous
                or row["original"] != row["reading"]
                or row["reading"] not in (previous, fact.statement)
            ):
                raise ValueError("No verified platform selection matches the reading.")
            changed[key] = {
                **row,
                "reading": qualified,
                "section": "game_profile",
                "reader_visible_source_credit": "IGDB catalogue",
            }
            continue

        if (
            claim.classification != "quotation"
            or fact.stream != "steam_reviews"
            or fact.kind != "player_text"
            or fact.language != "english"
            or fact.polarity not in ("positive", "negative")
            or not fact.locator.startswith(f"/english/{fact.polarity}/")
            or not row["reading"] == row["original"] == fact.statement
        ):
            raise ValueError("A player comment needs the exact saved English original.")
        label = credit(
            {
                "unit_id": key,
                "classification": "quotation",
                "support": [ref],
                "contrary": [],
            },
            {ref: {"stream": fact.stream, "language": fact.language}},
            "en",
            row,
        )
        if (
            label != row.get("reader_visible_source_credit")
            or not label
            or not label.endswith(" · original wording")
        ):
            raise ValueError(
                "The source language and individual attribution must agree."
            )
        section = "player_feedback_themes"
        if correction == "lost_negative_copy":
            copies = [
                c
                for c in claims.values()
                if c.fact_ids == (ref,)
                and c.classification == "quotation"
                and c.statement == fact.statement
                and c.claim_id in rows
            ]
            if (
                fact.polarity != "negative"
                or claim.section_id != "weaknesses_and_player_pain_points"
                or len(copies) != 2
                or {c.section_id for c in copies} != {claim.section_id, section}
                or any(
                    first["errors"].get(c.claim_id) != "No retained matching duplicate."
                    or c.claim_id in first["decisions"]
                    or c.claim_id in final["decisions"]
                    or c.claim_id in final["invalid"]
                    or c.claim_id in edits
                    and c.claim_id != key
                    or rows[c.claim_id]["reading"] != fact.statement
                    or rows[c.claim_id]["fact_ids"] != [ref]
                    or rows[c.claim_id].get("reader_visible_source_credit") != label
                    for c in copies
                )
            ):
                raise ValueError(
                    "Both absent copies must lead back to the same negative review."
                )
            section = claim.section_id
        elif correction != "individual_scope":
            raise ValueError("Unrecognized reader correction.")
        changed[key] = {
            **row,
            "section": section,
            "reader_visible_source_credit": label,
        }
    return changed
