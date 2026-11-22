"""English reader guidance from saved typed fields; original notes stay intact."""

COPY: dict[str, str] = {
    "scope": "{stream}: platform {platform}, region {region}; retrieved {time}.",
    "metadata": (
        "Game identity links do not make platform or edition observations "
        "equivalent. Metadata describes the game; it is not comparative "
        "performance evidence."
    ),
    "igdb": (
        "IGDB retained {count} projection limitations; exact identifiers apply "
        "only within that source."
    ),
    "wikidata": (
        "Wikidata retained {count} field limitations; missing labels remain unknown."
    ),
    "qualifiers": (
        "Flagged Wikidata qualifiers and references were not interpreted or "
        "retained; missing conditions cannot be inferred."
    ),
    "store": (
        "{retained} store-text facts retained; {cited} cited. First-party "
        "descriptions are marketing, not player testimony or independent "
        "differentiation evidence. Each projected passage is limited to 4000 "
        "characters; longer originals are not reconstructed."
    ),
    "partial": (
        "Store coverage is partial; consult the saved source limitations in the "
        "appendix."
    ),
    "complete": (
        "Complete refers only to this bounded projection, not the whole website."
    ),
    "prices": (
        "Prices use the selected product's US / USD / Windows catalog mapping and "
        "include only shop identifiers 61 / 35."
    ),
    "offer": (
        "Shop {shop}: observed {observed}; {days} complete days before collection; "
        "expiry {expiry}."
    ),
    "price_limits": (
        "Time differences use the saved collection time; reopening does not "
        "refresh them. Unknown expiry does not mean expired. Offers do not "
        "guarantee current checkout prices or equivalent editions across shops. "
        "The amountInt scale is undefined; no currency conversion or sales "
        "inference is made."
    ),
    "evidence": (
        "These are evidence limitations, not game or market conclusions. Received "
        "rows, excluded rows and retained facts are listed separately for each "
        "source; their units differ."
    ),
    "outcome": (
        "{stream}: {status}; received {received}, excluded {excluded}, retained "
        "{retained}. Reason: {reason}."
    ),
    "counts": (
        "{facts} facts retained; {cited} cited. Uncited facts remain in the "
        "evidence appendix. Counts do not establish sentiment or source truth. "
        "Source scope, sampling and time limits are in the corresponding chapters; "
        "no sales, revenue, population or causal market conclusion follows."
    ),
    "time_limits": (
        "Source observation or update times differ from collection time; see media "
        "update and offer observation times."
    ),
    "times_unknown": "Source-outcome observation and update times are unknown.",
    "times_known": (
        "Known source-outcome times remain in the source records in the appendix."
    ),
    "pending": (
        "These are checks to consider, not research findings; further collection "
        "requires authorization."
    ),
    "gaps": (
        "Can missing or excluded sources ({streams}) be recovered within their "
        "saved reasons and use restrictions? Model knowledge cannot substitute for "
        "them."
    ),
    "partials": (
        "Which saved exclusions or unknown fields account for partial coverage of "
        "{streams}?"
    ),
    "check_wd": "Which Wikidata field limitations require checking before comparison?",
    "check_reviews": (
        "Could uncited review groups change the themes? Inspect the retained "
        "samples first."
    ),
    "check_critic": (
        "Before comparing media scores, can unknown metric denominators and "
        "recorded exclusions be checked?"
    ),
    "check_price": (
        "Before purchasing, check the current offer for the same shop and edition."
    ),
    "stale": "Saved offers were more than seven days old when collected.",
    "not_stale": "Collection time is not offer observation time.",
    "comparison": (
        "Which comparable games and metrics are still needed? No competitor "
        "evidence is available."
    ),
    "developments": "Which dated recent developments require independent evidence?",
    "analysis_sources": (
        "The findings above cite their sources. The original report recorded "
        "no separate observations for this chapter."
    ),
    "unsupported": (
        "No qualifying evidence supports this chapter; no outside facts or "
        "cross-source substitute was used."
    ),
    "untranslated": (
        "An additional original limitation remains untranslated; consult its exact "
        "wording in the evidence appendix."
    ),
    "edition": (
        "Steam edition: {title}. Store text, player reviews and prices describe "
        "this edition."
    ),
    "subject": (
        "Research subject: {title}. Available media reviews use the selected "
        "game's own entry."
    ),
    "bundle": (
        "The selected product contains one game and its additional content. Store "
        "reviews and prices describe the whole product; they cannot separately "
        "measure the base game and additional content."
    ),
    "unknown": "Unknown",
    "acquired": "Collected",
    "missing": "Missing",
    "excluded": "Excluded",
    "partial_status": "Partial coverage",
    "complete_status": "Complete projection",
}
