"""Read-only guidance from saved typed fields, without translating source strings."""

from __future__ import annotations

from datetime import timedelta

from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.guidance_copy import guidance_text
from game_market_intel.publication.source_copy import (
    reason_label,
    scope_label,
    stream_label,
)
from game_market_intel.research_reports.joint_contract import JointSection
from game_market_intel.research_reports.joint_report import JointReportExport


def localized_guidance(
    value: JointReportExport, section: JointSection
) -> tuple[str, ...]:
    language = value.reader_language or (
        value.presentation.language if value.presentation else None
    )
    if language is None:
        return ()
    if language == "en":
        # Only known application guidance is projected from typed fields.
        # Custom/legacy notes retain their own wording in reader_notes.
        note = section.limitation or ""
        edition = value.descriptor.scope.steam_edition
        if edition:
            note = note.removeprefix(
                f"Steam edition: {edition.title}. "
                "Store text, player reviews and prices describe this edition. "
            )
        if not note.startswith(
            (
                "igdb: platform ",
                "wikidata: platform ",
                "steam_store: platform ",
                "itad: platform ",
                "Evidence limits, not game/market conclusions.",
                "Pending checks, not findings;",
            )
        ):
            return ()

    def copy(key: str, **values: str) -> str:
        return guidance_text(language, key, **values)

    sources = {s.stream: s for s in value.report.source_records}
    facts = value.report.structured_facts
    cited = {key for c in value.report.report_claims for key in c.fact_ids}
    outcomes = {o.stream: o for o in value.outcomes}
    key = section.section_id
    notes: list[str] = []
    scope_streams = {
        "game_profile": ("igdb", "wikidata"),
        "product_positioning": ("steam_store",),
        "pricing_and_promotions": ("itad",),
    }
    for stream in scope_streams.get(key, ()):
        source = next((s for s in sources.values() if s.stream == stream), None)
        if source:
            notes.append(
                copy(
                    "scope",
                    stream=stream_label(language, source.stream),
                    platform=scope_label(language, source.platform),
                    region=scope_label(language, source.region),
                    time=reader_timestamp(source.retrieved_at),
                )
            )
    if key == "game_profile" and any(s in sources for s in ("igdb", "wikidata")):
        notes.append(copy("metadata"))
        if value.igdb_projection and value.igdb_projection.projection_limitations:
            notes.append(
                copy(
                    "igdb", count=str(len(value.igdb_projection.projection_limitations))
                )
            )
        if value.wikidata_projection:
            events = value.wikidata_projection.projection_limitations
            if any(
                e.get("code") == "qualifiers_references_not_interpreted" for e in events
            ):
                notes.append(copy("qualifiers"))
            if events:
                notes.append(copy("wikidata", count=str(len(events))))
    elif key == "product_positioning" and "steam_store" in sources:
        rows = tuple(f for f in facts if f.stream == "steam_store")
        notes.extend(
            (
                copy(
                    "store",
                    retained=str(len(rows)),
                    cited=str(sum(f.fact_id in cited for f in rows)),
                ),
                copy(
                    "partial"
                    if outcomes["steam_store"].coverage == "partial"
                    else "complete"
                ),
            )
        )
    elif key == "pricing_and_promotions" and value.pricing:
        notes.append(copy("prices"))
        for offer in value.pricing.offers:
            notes.append(
                copy(
                    "offer",
                    shop=str(offer.shop.id),
                    observed=reader_timestamp(offer.timestamp),
                    days=str(
                        max(0, (value.pricing.retrieved_at - offer.timestamp).days)
                    ),
                    expiry=reader_timestamp(offer.expiry)
                    if offer.expiry
                    else copy("unknown"),
                )
            )
        notes.append(copy("price_limits"))
    elif key == "evidence_and_limitations":
        notes.append(copy("evidence"))
        for outcome in value.outcomes:
            status = copy(outcome.disposition)
            if outcome.coverage:
                status += " / " + copy(outcome.coverage + "_status")
            notes.append(
                copy(
                    "outcome",
                    stream=stream_label(language, outcome.stream),
                    status=status,
                    received=str(outcome.received_count)
                    if outcome.received_count is not None
                    else copy("unknown"),
                    excluded=str(outcome.excluded_count)
                    if outcome.excluded_count is not None
                    else copy("unknown"),
                    retained=str(outcome.retained_count)
                    if outcome.retained_count is not None
                    else copy("unknown"),
                    reason=reason_label(language, outcome.reason, outcome.stream),
                )
            )
        notes.extend(
            (
                copy("counts", facts=str(len(facts)), cited=str(len(cited))),
                copy("time_limits"),
                copy(
                    "times_unknown"
                    if all(
                        o.supplier_observed_at is None and o.supplier_updated_at is None
                        for o in value.outcomes
                    )
                    else "times_known"
                ),
            )
        )
    elif key == "agent_summary_and_next_checks":
        notes.append(copy("pending"))
        gaps = ", ".join(
            stream_label(language, o.stream)
            for o in value.outcomes
            if o.disposition != "acquired"
        )
        partial = ", ".join(
            stream_label(language, o.stream)
            for o in value.outcomes
            if o.coverage == "partial"
        )
        if gaps:
            notes.append(copy("gaps", streams=gaps))
        if partial:
            notes.append(copy("partials", streams=partial))
        if (
            value.wikidata_projection
            and value.wikidata_projection.projection_limitations
        ):
            notes.append(copy("check_wd"))
        if any(f.stream == "steam_reviews" and f.fact_id not in cited for f in facts):
            notes.append(copy("check_reviews"))
        if value.critic_evidence:
            notes.append(copy("check_critic"))
        if "itad" in sources:
            stale = value.pricing and any(
                value.pricing.retrieved_at - o.timestamp > timedelta(days=7)
                for o in value.pricing.offers
            )
            notes.extend((copy("check_price"), copy("stale" if stale else "not_stale")))
        sections = {c.section_id for c in value.report.report_claims}
        if "competitor_comparison" not in sections:
            notes.append(copy("comparison"))
        if "recent_developments" not in sections:
            notes.append(copy("developments"))
    scope = value.descriptor.scope
    edition = scope.steam_edition
    if edition and key in {
        "executive_summary",
        "product_positioning",
        "core_experience_and_differentiation",
        "strengths",
        "weaknesses_and_player_pain_points",
        "pricing_and_promotions",
    }:
        notes.insert(0, copy("edition", title=edition.title))
        if key == "executive_summary":
            notes.insert(0, copy("subject", title=value.report.research_object.title))
    elif key == "executive_summary" and any(
        b.game_type == "single_game_bundle" for b in scope.bindings
    ):
        notes.append(copy("bundle"))
    if not notes:
        unsupported = (
            "No qualifying evidence supports this section. "
            "No outside facts or cross-source substitution were used."
        )
        notes.append(
            copy("unsupported" if section.limitation == unsupported else "untranslated")
        )
    return tuple(notes)
