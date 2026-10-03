"""Readable IGDB field labels bound to the exact retained deterministic fact."""

from __future__ import annotations

from game_market_intel.publication.evidence_copy import evidence_text
from game_market_intel.research_reports.joint_contract import JointFact
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage

_LIST_FIELDS = ("platforms", "themes", "game_modes", "player_perspectives")


def _component(value: str) -> str:
    return value if len(value) <= 80 else value[:79] + "…"


def _listed(values: tuple[str, ...], budget: int = 600) -> str:
    represented: list[str] = []
    for value in values[:8]:
        shown = _component(value)
        if len(", ".join((*represented, shown))) > budget:
            break
        represented.append(shown)
    return ", ".join(represented)


def metadata_items(
    value: JointReportExport,
    fact: JointFact,
    *,
    language: ReportLanguage | None = None,
) -> str | None:
    if fact.stream != "igdb" or fact.kind != "metadata":
        return None
    base = fact.locator.startswith("/edition_base/")
    projection = value.edition_base_projection if base else value.igdb_projection
    if projection is None:
        return None
    prefix = f"Base game — {projection.canonical_title}: " if base else ""
    locator = fact.locator.removeprefix("/edition_base/") if base else fact.locator
    fields = {
        "platforms": projection.platforms,
        "themes": projection.themes,
        "game_modes": projection.game_modes,
        "player_perspectives": projection.player_perspectives,
    }
    originals: list[str] = []
    rows: list[tuple[str, str]] = []
    if locator == "json:igdb_game_profile_source_v1#/genres" and projection.genres:
        genres = _listed(projection.genres, 260)
        originals.append(f"IGDB lists genres: {genres}.")
        rows.append(("genres", genres))
        for key, item in (
            ("game_type", projection.game_type),
            ("game_status", projection.game_status),
        ):
            if item is not None:
                shown = _component(item)
                originals.append(f"IGDB reports {key}: {shown}.")
                rows.append((key, shown))
    else:
        for key in _LIST_FIELDS:
            if locator == f"json:igdb_game_profile_source_v1#/{key}" and fields[key]:
                shown = _listed(fields[key])
                originals.append(f"IGDB lists {key}: {shown}.")
                rows.append((key, shown))
                break
    if not originals or fact.statement != prefix + " ".join(originals):
        return None
    rendered = "\n".join(
        evidence_text(language, key) + ": " + shown for key, shown in rows
    )
    if base:
        rendered = (
            evidence_text(language, "base_metadata", title=projection.canonical_title)
            + "\n"
            + rendered
        )
    return rendered + "\n" + evidence_text(language, "igdb_metadata_note")
