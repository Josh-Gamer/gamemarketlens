"""Deterministic Markdown renderer for automatic research reports."""

from datetime import datetime
from typing import Literal

from game_market_intel.research_reports.models import (
    ClaimEvidenceAuditRow,
    ReportClaim,
    ReportSection,
    ResearchObject,
    ResearchReportProviderMetadata,
    SourceRecord,
    StructuredFact,
)


def _escape_markdown(value: str) -> str:
    escaped = value.replace("\\", "\\\\")
    for character in (
        "`",
        "*",
        "_",
        "{",
        "}",
        "[",
        "]",
        "(",
        ")",
        "<",
        ">",
        "#",
        "|",
    ):
        escaped = escaped.replace(character, f"\\{character}")
    return escaped


def _single_line(value: str) -> str:
    return _escape_markdown(
        value.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    )


def _display_optional(value: object | None) -> str:
    return "Not supplied" if value is None else _single_line(str(value))


def render_automatic_research_report(
    *,
    report_id: str,
    research_object: ResearchObject,
    source_records: tuple[SourceRecord, ...],
    facts: tuple[StructuredFact, ...],
    claims: tuple[ReportClaim, ...],
    sections: tuple[ReportSection, ...],
    top_finding_claim_ids: tuple[str, ...],
    claim_evidence_audit: tuple[ClaimEvidenceAuditRow, ...],
    provider_metadata: ResearchReportProviderMetadata,
    generated_at: datetime,
    presentation_policy: Literal[
        "default",
        "limited_igdb_steam_store",
        "limited_igdb_steam_store_player_feedback",
        "g11c_igdb_wikidata",
    ] = "default",
) -> str:
    """Render one already-validated report without raw source bodies."""

    claim_by_id = {claim.claim_id: claim for claim in claims}
    lines = [
        f"# {_escape_markdown(research_object.title)} automatic research report",
        "",
        "## Report foundation disclosure",
        "",
    ]
    if presentation_policy == "limited_igdb_steam_store_player_feedback":
        source_types = {source.source_type for source in source_records}
        english = (
            "collected"
            if "steam_user_reviews_recent_english_positive" in source_types
            and "steam_user_reviews_recent_english_negative" in source_types
            else "source unavailable"
        )
        schinese = (
            "collected"
            if "steam_user_reviews_recent_simplified_chinese_positive" in source_types
            and "steam_user_reviews_recent_simplified_chinese_negative" in source_types
            else "source unavailable"
        )
        lines.extend(
            (
                "> **Limited bilingual player-feedback research report**",
                "> Collected: exact IGDB identity/profile metadata, one Steam "
                "official product description, and fixed recent bounded review "
                "samples when available.",
                f"> English review pair: {english}. Simplified Chinese review "
                f"pair: {schinese}.",
                "> Review samples are non-representative and support no prevalence, "
                "sentiment percentage, nationality, residence, region, or market "
                "inference. Language is not a market proxy.",
                "> Public review findings are aggregate paraphrases. Raw reviews "
                "and reviewer identity are not retained. This report is current-"
                "response-only with no history or persistence.",
                "> Not collected: competitor context, recent official developments, "
                "or commercial/market context. Independent triangulation is false.",
            )
        )
    elif presentation_policy == "limited_igdb_steam_store":
        lines.extend(
            (
                "> **Limited multi-source research report**",
                "> Collected: IGDB identity/profile metadata and Steam official "
                "product description.",
                "> Not collected: player feedback, competitor context, recent "
                "official developments, or commercial/market context.",
                "> The Steam Store page is Valve-hosted, but its copy is "
                "developer/publisher-controlled marketing material—not independent "
                "verification, player sentiment, or market-performance evidence.",
                "> Automation/reuse terms remain unresolved; technical availability "
                "is not Valve permission. This is a current-response-only report "
                "with no history or persistence.",
            )
        )
    elif presentation_policy == "g11c_igdb_wikidata":
        source_types = {source.source_type for source in source_records}
        has_igdb = "igdb_game_profile" in source_types
        has_wikidata = "wikidata_game_profile" in source_types
        if has_igdb and has_wikidata:
            coverage = (
                "Collected: one exact-ID IGDB profile and one exact-QID Wikidata "
                "profile as separate Source Records."
            )
        elif has_igdb:
            coverage = (
                "Collected: the exact-ID IGDB profile. The selected exact-QID "
                "Wikidata profile was unavailable and remains explicit in outer "
                "source coverage."
            )
        else:
            coverage = (
                "Collected: the exact-QID Wikidata profile. The selected exact-ID "
                "IGDB profile was unavailable and remains explicit in outer source "
                "coverage."
            )
        lines.extend(
            (
                "> **G11C selected-profile research report**",
                f"> {coverage}",
                "> Outer source coverage and fresh relation status are authoritative; "
                "the sources remain source-local and unresolved differences do not "
                "select a truth winner.",
                "> Neither source is a fallback or independent triangulation. Two "
                "bounded OpenAI calls ran only after collected source validation.",
            )
        )
    elif provider_metadata.provider == "mock":
        lines.extend(
            (
                "> This is synthetic checked-in G1 foundation output: not live "
                "research. No live source acquisition and no live model call occurred.",
                "> It is not representative market evidence and does not provide "
                "final GTM strategy.",
            )
        )
    elif any(source.source_type == "igdb_game_profile" for source in source_records):
        lines.extend(
            (
                "> This report used one live, exact-ID IGDB game-profile source and "
                "two bounded OpenAI calls. No second source or fallback was used.",
                "> IGDB is a third-party game database, not an official developer or "
                "publisher statement. The output passed deterministic source/fact/"
                "claim validation and is not final GTM strategy.",
            )
        )
    else:
        lines.extend(
            (
                "> The LLM processed only one checked-in bounded source packet. "
                "No live source acquisition occurred.",
                "> The output passed deterministic source/fact/claim relationship "
                "validation. It is not representative market evidence or final "
                "GTM strategy.",
            )
        )
    lines.extend(
        (
            "",
            "## Report trace",
            "",
            f"- Report ID: `{report_id}`",
            f"- Research object: `{research_object.research_object_id}` revision "
            f"`{research_object.revision}`",
            f"- Generated: `{generated_at.isoformat()}`",
            f"- Provider: `{provider_metadata.provider}` (`{provider_metadata.mode}`)",
            f"- Extractor: `{_escape_markdown(provider_metadata.extractor_model)}` / "
            f"`{_escape_markdown(provider_metadata.extractor_prompt_version)}`",
            "- Synthesizer: "
            f"`{_escape_markdown(provider_metadata.synthesizer_model)}` / "
            f"`{_escape_markdown(provider_metadata.synthesizer_prompt_version)}`",
            f"- Provider calls: `{provider_metadata.provider_call_count}`",
            "",
            "## Top findings",
            "",
        )
    )
    for claim_id in top_finding_claim_ids:
        claim = claim_by_id[claim_id]
        lines.append(
            f"- **{_escape_markdown(claim.title)}** (`{claim.claim_id}`): "
            f"{_escape_markdown(claim.statement)} Supporting facts: "
            + ", ".join(f"`{fact_id}`" for fact_id in claim.fact_ids)
        )

    for section in sections:
        lines.extend(("", f"## {_escape_markdown(section.title)}", ""))
        lines.append(f"- Section status: `{section.status}`")
        if section.summary is not None:
            lines.extend(("", _escape_markdown(section.summary)))
        if section.limitation is not None:
            lines.extend(("", f"- Limitation: {_escape_markdown(section.limitation)}"))
        for claim_id in section.claim_ids:
            claim = claim_by_id[claim_id]
            lines.extend(
                (
                    "",
                    f"### {_escape_markdown(claim.title)}",
                    "",
                    f"- Claim ID: `{claim.claim_id}`",
                    f"- Classification: `{claim.classification}`",
                    f"- Importance: `{claim.importance}`",
                    "- Supporting facts: "
                    + ", ".join(f"`{fact_id}`" for fact_id in claim.fact_ids),
                    f"- Statement: {_escape_markdown(claim.statement)}",
                )
            )

    lines.extend(("", "## Claim-to-fact citation audit", ""))
    lines.extend(
        (
            "| Claim | Section | Resolved facts | Resolved sources |",
            "| --- | --- | --- | --- |",
        )
    )
    for row in claim_evidence_audit:
        lines.append(
            f"| `{row.claim_id}` | `{row.section_id}` | "
            f"{', '.join(f'`{value}`' for value in row.resolved_fact_ids)} | "
            f"{', '.join(f'`{value}`' for value in row.resolved_source_ids)} |"
        )

    lines.extend(("", "## Structured fact register", ""))
    for fact in facts:
        lines.extend(
            (
                f"### `{fact.fact_id}` — {_escape_markdown(fact.subject)}",
                "",
                f"- Type: `{fact.fact_type}`",
                f"- Classification: `{fact.classification}`",
                f"- Statement: {_escape_markdown(fact.statement)}",
                "- Sources: "
                + ", ".join(
                    f"`{reference.source_id}` ({_escape_markdown(reference.locator)})"
                    for reference in fact.source_references
                ),
                f"- Conflict group: {_display_optional(fact.conflict_group)}",
                f"- Limitation: {_display_optional(fact.limitation)}",
                "",
            )
        )

    lines.extend(("## Source register", ""))
    for source in source_records:
        lines.extend(
            (
                f"### `{source.source_id}` — {_escape_markdown(source.source_label)}",
                "",
                f"- Family / type: `{source.source_family}` / "
                f"`{_escape_markdown(source.source_type)}`",
                f"- Canonical URL: {_escape_markdown(str(source.canonical_url))}",
                "- Provider source ID: "
                f"`{_escape_markdown(source.provider_source_id)}`",
                f"- Retrieved: `{source.retrieved_at.isoformat()}`",
                f"- Published: {_display_optional(source.published_at)}",
                "- Language / platform / region: "
                f"{_display_optional(source.language)} / "
                f"{_display_optional(source.platform)} / "
                f"{_display_optional(source.region)}",
                f"- Time scope: {_display_optional(source.time_scope)}",
                f"- Attribution: {_escape_markdown(source.attribution)}",
                f"- Reuse note: {_escape_markdown(source.reuse_note)}",
                f"- Content SHA-256: `{source.content_sha256}`",
                f"- Safe excerpt: {_single_line(source.safe_excerpt)}",
                f"- Validation outcome: `{source.validation_outcome}`",
                "",
            )
        )
    return "\n".join(lines).rstrip("\n") + "\n"
