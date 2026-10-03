"""Readable IGDB release rows with exact saved-statement ownership."""

from __future__ import annotations

from datetime import UTC, datetime

from game_market_intel.publication.copy import publication_text
from game_market_intel.research_reports.joint_contract import JointFact
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage

NOTE = (
    "Only release fields retained in this observation are shown. "
    "Source wording is preserved; these dates were not independently verified. "
    "Exact saved wording remains in the evidence appendix."
)


def release_dates(
    value: JointReportExport, fact: JointFact, *, language: ReportLanguage | None = None
) -> str | None:
    projection = value.igdb_projection
    if (
        fact.stream != "igdb"
        or fact.kind != "metadata"
        or fact.locator != "json:igdb_game_profile_source_v1#/release_dates"
        or projection is None
        or not projection.release_dates
    ):
        return None
    # Match the original projector's two-row / component / row-display bounds.
    rows = projection.release_dates[:2]
    budget = 640 if len(rows) == 1 else 320
    canonical: list[str] = []
    readable: list[str] = []
    for index, row in enumerate(rows, 1):
        components: list[tuple[str, str]] = []
        if row[0] is not None:
            date = datetime.fromtimestamp(row[0], UTC).date().isoformat() + " UTC"
            components.append((f"row {index} date {date}", date))
        for label, display_label, text in zip(
            ("label", "platform", "region", "status"),
            ("Source date label", "Platform", "Region", "Release status"),
            row[1:],
            strict=True,
        ):
            if text is not None:
                shown = text if len(text) <= 80 else text[:79] + "…"
                components.append(
                    (
                        f"row {index} {label} {shown}",
                        f"{publication_text(language, display_label)}: {shown}",
                    )
                )
        if not components:
            components.append(
                (
                    f"row {index} has no populated bounded release fields",
                    publication_text(
                        language, "Release date and conditions were not retained."
                    ),
                )
            )
        represented: list[str] = []
        display: list[str] = []
        for original, shown in components:
            if len("; ".join((*represented, original))) > budget:
                break
            represented.append(original)
            display.append(shown)
        canonical.extend(represented)
        readable.append(" · ".join(display))
    expected = "IGDB reports release context: " + "; ".join(canonical) + "."
    if fact.statement != expected:
        return None
    return "\n".join(
        (
            publication_text(language, "Release dates recorded by IGDB"),
            *readable,
            publication_text(language, NOTE),
        )
    )
