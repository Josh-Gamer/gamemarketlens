"""Compact adjacent empty leaf chapters without changing saved coverage."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.publication.model import Publication, PublicationSection
from game_market_intel.publication.reading_notes import label as words

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout

LEAVES = frozenset(
    {
        "product_positioning",
        "strengths",
        "weaknesses_and_player_pain_points",
        "player_feedback_themes",
        "opportunities_and_risks",
    }
)


def groups(value: Publication) -> dict[str, tuple[PublicationSection, ...]]:
    retained = (
        {row.finding.section for row in value.strategy.findings}
        | {row.section for row in value.strategy.figures}
        if value.strategy is not None
        else set()
    )
    result: dict[str, tuple[PublicationSection, ...]] = {}
    run: list[PublicationSection] = []

    def flush() -> None:
        if len(run) > 1:
            group = tuple(run)
            result.update((section.key, group) for section in group)
        run.clear()

    for section in value.sections:
        if (
            section.key not in LEAVES
            or section.status == "available"
            or section.blocks
            or not section.limitation
            or section.key in retained
        ):
            flush()
            continue
        if run and (
            section.status != run[0].status
            or section.limitation != run[0].limitation
            or section.reader_notes != run[0].reader_notes
        ):
            flush()
        run.append(section)
    flush()
    return result


def draw(layout: _Layout, sections: tuple[PublicationSection, ...], first: int) -> None:
    from game_market_intel.publication.renderer import WIDTH, _lines

    representative = sections[0]
    layout.heading(
        words(
            layout.p.report_language,
            "Topics without report findings",
            "尚无报告结论的主题",
            "尚無報告結論的主題",
        ),
        key="coverage-" + representative.key,
        keep_after=95,
    )
    for section in sections:
        layout.anchor(section.key, section.title)
        layout.anchor("note-reading-" + section.key)
    layout.paragraph(
        layout.copy("Status: ")
        + (
            representative.status.replace("_", " ")
            if layout.p.report_language in (None, "en")
            else layout.copy(representative.status)
        ),
        size=9,
        color="#536A79",
    )
    for note in representative.reader_notes or (representative.limitation or "",):
        layout.paragraph(note, size=10, color="#536A79", keep_after=25)
    for number, section in enumerate(sections, first):
        title = f"{number:02d}  {section.title}"
        layout.ensure(len(_lines(title, WIDTH, 11)) * 11 * 1.46 + 9)
        layout.paragraph(title, size=11, after=9)
    if representative.reader_notes:
        layout.paragraph(
            layout.copy("Original saved note: see Sources & evidence."),
            size=9,
            color=layout.accent,
            destination="note-original-" + representative.key,
            after=16,
        )
