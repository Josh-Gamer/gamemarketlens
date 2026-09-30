"""Generation-only disclosures in existing section fields; never new evidence."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta

from game_market_intel.research_reports.joint_contract import (
    JointClaim,
    JointScope,
    JointSectionId,
    JointStop,
    SourceOutcome,
)
from game_market_intel.research_reports.joint_projection import JointCollected


def _count(value: int | None) -> str:
    return "unknown" if value is None else str(value)


def _scope(source: JointCollected) -> str:
    row = source.source
    return (
        f"{row.stream}: platform {row.platform or 'unknown'}, "
        f"region {row.region or 'unknown'}; retrieved {row.retrieved_at.isoformat()}."
    )


def build_joint_guidance(
    collected: tuple[JointCollected, ...],
    outcomes: tuple[SourceOutcome, ...],
    claims: tuple[JointClaim, ...],
    scope: JointScope | None = None,
) -> dict[JointSectionId, str]:
    """Use saved provenance only, without changing claims, coverage or admission."""
    sources = {row.source.stream: row for row in collected}
    facts = tuple(fact for row in collected for fact in row.facts)
    cited = {key for claim in claims for key in claim.fact_ids}
    notes: dict[JointSectionId, str] = {}
    rows = "; ".join(
        f"{o.stream} {o.disposition}/{o.coverage or o.reason} "
        f"{_count(o.received_count)}/{_count(o.excluded_count)}/"
        f"{_count(o.retained_count)}"
        for o in outcomes
    )
    notes["evidence_and_limitations"] = (
        "Evidence limits, not game/market conclusions. Streams: "
        "received rows / excluded rows / retained facts (different units): "
        + rows
        + f". {len(facts)} facts retained; {len(cited)} cited in claims. "
        "Unselected facts remain in Evidence. Counts do not measure sentiment "
        "or source truth. Source-specific scope, sampling and time limits are "
        "in Game profile, Product positioning, Player feedback, Criticism and "
        "Pricing sections. No sales, revenue, population or "
        "causal market conclusion follows. Supplier outcome times are separate from "
        "retrieval; see typed critic update and offer observation times. "
        + (
            "Outcome supplier observation/update times are unknown."
            if all(
                o.supplier_observed_at is None and o.supplier_updated_at is None
                for o in outcomes
            )
            else "Known supplier outcome times remain in source outcomes."
        )
    )

    metadata = [sources[s] for s in ("igdb", "wikidata") if s in sources]
    if metadata:
        details = [_scope(row) for row in metadata]
        details.append(
            "Game bindings do not make platform/version observations equivalent. "
            "Metadata is descriptive, not comparative performance evidence."
        )
        igdb = sources.get("igdb")
        if igdb and igdb.igdb and igdb.igdb.projection_limitations:
            details.append(
                f"IGDB saves {len(igdb.igdb.projection_limitations)} projection "
                "limitations in igdb_projection; the exact-ID scope is source-local."
            )
        wd = sources.get("wikidata")
        if wd and wd.wikidata:
            events = wd.wikidata.projection_limitations
            if any(
                e.get("code") == "qualifiers_references_not_interpreted" for e in events
            ):
                details.append(
                    "Wikidata qualifiers/references were not interpreted or retained "
                    "where flagged; do not infer missing qualifications."
                )
            if events:
                details.append(
                    f"Wikidata saves {len(events)} field-level limitation events in "
                    "wikidata_projection; missing labels remain unknown."
                )
        notes["game_profile"] = " ".join(details)

    store = sources.get("steam_store")
    if store:
        store_selected = sum(f.fact_id in cited for f in store.facts)
        notes["product_positioning"] = (
            _scope(store)
            + f" {len(store.facts)} Store text facts retained; {store_selected} cited. "
            "First-party descriptions are marketing, not player testimony or "
            "independent differentiation. Each projected text is bounded to 4000 "
            "characters; longer originals are not reconstructed. "
            + (
                "Saved Store coverage is partial; consult its outcome limitations."
                if store.partial
                else "Complete means this bounded projection, not the whole website."
            )
        )

    reviews = sources.get("steam_reviews")
    if reviews:
        retained: Counter[tuple[str | None, str | None]] = Counter(
            (f.language, f.polarity) for f in reviews.facts
        )
        selected: Counter[tuple[str | None, str | None]] = Counter(
            (f.language, f.polarity) for f in reviews.facts if f.fact_id in cited
        )
        strata = "; ".join(
            f"{language}/{polarity} {retained[language, polarity]}/"
            f"{selected[language, polarity]}"
            for language in ("english", "schinese")
            for polarity in ("positive", "negative")
        )
        notes["player_feedback_themes"] = (
            _scope(reviews)
            + " Retained/cited review facts by stratum: "
            + strata
            + ". First pages only: at most 20 received and 4 retained per stratum. "
            "An absent stratum is not zero population feedback. Selection may omit "
            "retained languages or views. Neither this sample, its polarity split "
            "nor excluded rows establish population sentiment or nationality."
        )

    critic = sources.get("opencritic")
    if critic and critic.critic:
        p = critic.critic
        notes["professional_critic_evaluation"] = (
            _scope(critic)
            + f" Received {p.returned_review_count} review rows; excluded "
            f"{p.excluded_review_count}; retained {len(p.reviews)} entries, "
            f"{len(critic.facts)} total metric/excerpt facts. "
            "Only the first 10 rows of each score-ordered page are inspected, "
            "at most 5 per band/10 outlets retained and up to 3+3 excerpts selected. "
            "High/low is score order, not sentiment. Top Critic Average and all "
            "numeric review average use /100; critics recommend uses percent. "
            "Their denominators are unknown; numReviews is not a substitute. "
            "Mixed-platform media is not player or sales evidence. "
            + (
                "Game type is unknown. "
                if "opencritic_game_type_not_supplied" in (p.limitation or "")
                else ""
            )
            + (
                "Ineligible review links were excluded. "
                if "opencritic_review_links_excluded" in (p.limitation or "")
                else ""
            )
            + f"Supplier update: {p.provider_updated_at or 'unknown'}."
        )

    prices = sources.get("itad")
    stale = False
    if prices and prices.prices:
        price_projection = prices.prices
        observations = []
        for offer in price_projection.offers:
            age = price_projection.retrieved_at - offer.timestamp
            stale = stale or age > timedelta(days=7)
            observations.append(
                f"shop {offer.shop.id}: observed {offer.timestamp.isoformat()}, "
                f"{max(0, age.days)} full days before retrieval, expiry "
                + (offer.expiry.isoformat() if offer.expiry else "unknown")
            )
        notes["pricing_and_promotions"] = (
            _scope(prices)
            + " US/USD/Windows selected-product catalog mapping; shops 61/35 only. "
            + "; ".join(observations)
            + ". Ages are fixed at saved retrieval, not reopening. "
            "Unknown expiry does not mean expired. Supplier observations are not "
            "current checkout guarantees or proof of equivalent shop editions. "
            "amountInt scale is unspecified; no currency conversion or sales inference."
        )

    gaps = ", ".join(o.stream for o in outcomes if o.disposition != "acquired")
    partial = ", ".join(o.stream for o in outcomes if o.coverage == "partial")
    checks = [
        "Pending checks, not findings; further collection requires separate admission."
    ]
    if gaps:
        checks.append(
            f"Can missing/excluded streams ({gaps}) be resolved within their saved "
            "reason/use constraints? Do not substitute model knowledge."
        )
    if partial:
        checks.append(
            f"Which saved exclusions or unknown fields explain partial {partial}?"
        )
    wd = sources.get("wikidata")
    if wd and wd.wikidata and wd.wikidata.projection_limitations:
        checks.append(
            "Wikidata: which saved field limitations need checking before comparison?"
        )
    if reviews and any(f.fact_id not in cited for f in reviews.facts):
        checks.append(
            "Reviews: do uncited strata change themes? Inspect retained samples first."
        )
    if critic and critic.critic:
        checks.append(
            "OpenCritic: can unknown metric denominators and any saved exclusions "
            "be verified before comparing scores?"
        )
    if prices:
        checks.append(
            "ITAD: verify current same-shop/edition quotes before a purchase decision; "
            + (
                "saved quotes exceed seven days at retrieval."
                if stale
                else "retrieval is not offer time."
            )
        )
    sections = {c.section_id for c in claims}
    if "competitor_comparison" not in sections:
        checks.append(
            "Comparison: which same-platform/genre candidates and comparable "
            "measures are needed? No rivals evidenced."
        )
    if "recent_developments" not in sections:
        checks.append(
            "Recent developments: which dated updates need independent evidence?"
        )
    notes["agent_summary_and_next_checks"] = " ".join(checks)
    if scope is not None and scope.steam_edition is not None:
        edition = scope.steam_edition
        note = (
            f"Steam edition: {edition.title}. "
            "Store text, player reviews and prices describe this edition. "
        )
        notes["executive_summary"] = (
            f"Research subject: {scope.research_object.title}. "
            + note
            + "Available criticism uses the selected game's own entry."
        )
        edition_sections: tuple[JointSectionId, ...] = (
            "product_positioning",
            "core_experience_and_differentiation",
            "strengths",
            "weaknesses_and_player_pain_points",
            "player_feedback_themes",
            "pricing_and_promotions",
        )
        for section in edition_sections:
            notes[section] = note + notes.get(section, "")
    elif scope is not None and any(
        b.game_type == "single_game_bundle" for b in scope.bindings
    ):
        notes["executive_summary"] = (
            "The selected product contains one game and its own add-ons. "
            "Store reviews and offers describe that whole product, not separately "
            "measured base-game or add-on performance."
        )
    if any(len(note) > 1000 for note in notes.values()):
        raise JointStop("internal_contract")
    return notes
