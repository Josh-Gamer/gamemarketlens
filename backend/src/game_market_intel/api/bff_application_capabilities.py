"""Composition capabilities after exact database admission, not admission itself."""

from __future__ import annotations

from types import MappingProxyType
from typing import Literal

ApplicationCapability = Literal[
    "itad",
    "password_policy",
    "opencritic",
    "joint",
    "password_revalidation",
    "trial",
    "discovery_alias",
    "translation",
    "language_versions",
    "strategy",
    "model_recovery",
    "model_execution",
    "model_queue",
    "automatic_recovery",
    "daily_product",
    "source_schedule",
    "administration",
    "notifications",
    "competition_product",
    "automatic_research",
    "product_queue",
    "durable_artwork",
    # Granted only after the exact named catalog admission.
    "news_product",
    "commercial_product",
    # Not granted to any predecessor; the mixed-event catalog must admit it.
    "official_web_product",
    "model_followup",
    "official_web_accounting_wait",
    "saved_event_review",
    "device_sessions",
    "interrupted_event_review",
    "request_site_refresh",
    "market_versions",
    "quality_study",
    "paired_report",
    "price_refresh",
    "eligible_price_refresh",
    "paired_followup",
    "closed_web_fees",
    "saved_quality_study",
    "reader_quality_study",
    "reader_row_study",
    "second_game_study",
    "corrected_game_study",
    "factorio_study",
    "hollow_knight_study",
    "language_finals",
    "final_repair",
    "traditional_final",
]

# Every admitted predecessor is explicit. Inheritance describes composition only;
# no numeric comparison, Alembic inference or unknown successor is accepted.
_STEPS: tuple[tuple[str, tuple[ApplicationCapability, ...]], ...] = (
    ("g17aj0013", ()),
    ("g18m0014", ()),
    ("r4ad0015", ()),
    ("r4it0016", ("itad",)),
    ("r5ps0017", ("password_policy",)),
    ("r1lm0018", ()),
    ("r4oc0019", ("opencritic",)),
    ("r4jg0020", ("joint",)),
    ("r5su0021", ()),
    ("r5ir0022", ("password_revalidation",)),
    ("r5pc0023", ()),
    ("r5pt0024", ()),
    ("r5ae0025", ()),
    ("r5ri0026", ()),
    ("r5na0027", ()),
    ("gml-security-v1", ()),
    ("gml-security-v2-trial", ("trial",)),
    ("gml-security-v3-private", ()),
    ("gml-security-v4-native", ()),
    ("gml-security-v5-wikidata", ()),
    ("gml-security-v6-native-visual", ()),
    ("gml-security-v7-discovery-recovery", ()),
    ("gml-security-v8-discovery-alias", ("discovery_alias",)),
    ("gml-security-v9-report-translation", ("translation",)),
    ("gml-security-v10-joint-recovery", ()),
    ("gml-security-v11-language-versions", ("language_versions",)),
    ("gml-security-v12-visual-read", ()),
    ("gml-security-v13-strategic-research", ("strategy",)),
    ("gml-security-v14-model-recovery", ("model_recovery",)),
    ("gml-security-v15-model-execution", ("model_execution",)),
    ("gml-security-v16-model-risk", ()),
    ("gml-security-v17-model-queue", ("model_queue",)),
    ("gml-security-v18-finite-risk", ()),
    ("gml-security-v19-cost-input", ()),
    ("gml-security-v20-auto-recovery", ("automatic_recovery",)),
    ("gml-security-v21-daily-product", ("daily_product",)),
    ("gml-security-v22-queue-budget", ()),
    ("gml-security-v23-source-schedule", ("source_schedule",)),
    ("gml-security-v24-session-intent", ()),
    ("gml-security-v25-session-idle60", ()),
    ("gml-security-v26-administration", ("administration",)),
    ("gml-security-v27-controlled-policy", ()),
    ("gml-security-v28-account-restoration", ()),
    ("gml-security-v29-administration-notifications", ("notifications",)),
    ("gml-security-v30-bound-completion", ()),
    ("gml-security-v31-competition", ()),
    ("gml-security-v32-competition-product", ("competition_product",)),
    ("gml-security-v33-automatic-research", ("automatic_research",)),
    ("gml-security-v34-report-custody", ()),
    ("gml-security-v35-ordinary-research", ()),
    ("gml-security-v36-product-expiry", ()),
    ("gml-security-v37-strategy-timing", ()),
    ("gml-security-v38-semantic-validation", ()),
    ("gml-security-v39-product-queue", ("product_queue",)),
    ("gml-security-v40-model-capacity", ()),
    ("gml-security-v41-historical-risk", ()),
    ("gml-security-v42-durable-artwork", ("durable_artwork",)),
    ("gml-security-v43-news-product", ("news_product",)),
    ("gml-security-v44-administration-freshness", ()),
    ("gml-security-v45-product-outcomes", ()),
    ("gml-security-v46-commercial-product", ("commercial_product",)),
    ("gml-security-v47-official-events", ("official_web_product",)),
    ("gml-security-v48-continuing-web", ()),
    ("gml-security-v49-web-wait", ("official_web_accounting_wait",)),
    ("gml-security-v50-wait-verification", ()),
    ("gml-security-v51-news-recovery", ()),
    ("gml-security-v52-strategic-wait", ()),
    ("gml-security-v53-event-semantics", ()),
    ("gml-security-v54-commercial-regeneration", ()),
    ("gml-security-v55-root-wait", ()),
    ("gml-security-v56-password-probe", ()),
    ("gml-security-v57-saved-read-locks", ()),
    ("gml-security-v58-model-followup", ("model_followup",)),
    ("gml-security-v60-selected-sites", ()),
    ("gml-security-v61-site-accounting", ()),
    ("gml-security-v62-event-funding", ()),
    ("gml-security-v63-event-review-output", ()),
    ("gml-security-v64-saved-event-review", ("saved_event_review",)),
    ("gml-security-v65-saved-review-budget", ()),
    ("gml-security-v66-event-source-isolation", ()),
    ("gml-security-v67-device-sessions", ("device_sessions",)),
    ("gml-security-v68-historical-search", ()),
    ("gml-security-v69-report-stage-recovery", ("interrupted_event_review",)),
    ("gml-security-v70-verified-official-sites", ()),
    ("gml-security-v71-request-site-refresh", ("request_site_refresh",)),
    ("gml-security-v72-market-differences", ("market_versions",)),
    ("gml-security-v73-quality-study", ("quality_study",)),
    ("gml-security-v74-paired-report-trial", ("paired_report",)),
    ("gml-security-v75-price-refresh", ("price_refresh",)),
    ("gml-security-v76-paired-followup", ("paired_followup",)),
    ("gml-security-v77-eligible-price-refresh", ("eligible_price_refresh",)),
    ("gml-security-v78-site-claim-binding", ()),
    ("gml-security-v79-late-usage-wait", ()),
    ("gml-security-v80-closed-source-fees", ("closed_web_fees",)),
    ("gml-security-v81-event-reservation", ()),
    ("gml-security-v82-post-review-study", ()),
    ("gml-security-v83-saved-quality-study", ("saved_quality_study",)),
    ("gml-security-v84-reader-final-study", ("reader_quality_study",)),
    ("gml-security-v85-reader-item-study", ("reader_row_study",)),
    ("gml-security-v86-second-game-study", ("second_game_study",)),
    ("gml-security-v87-corrected-game-study", ("corrected_game_study",)),
    ("gml-security-v88-factorio-study", ("factorio_study",)),
    ("gml-security-v89-hollow-knight-study", ("hollow_knight_study",)),
    ("gml-security-v90-language-finals", ("language_finals",)),
    ("gml-security-v91-final-repair", ("final_repair",)),
    ("gml-security-v92-receipt-binding", ()),
    ("gml-security-v93-traditional-final", ("traditional_final",)),
)


def _registry() -> dict[str, frozenset[ApplicationCapability]]:
    result: dict[str, frozenset[ApplicationCapability]] = {}
    capabilities: frozenset[ApplicationCapability] = frozenset()
    for profile, additions in _STEPS:
        if profile in result:
            raise RuntimeError("Duplicate application capability profile.")
        capabilities = capabilities.union(additions)
        result[profile] = capabilities
    return result


_CAPABILITIES = MappingProxyType(_registry())


def application_capabilities(profile: str) -> frozenset[ApplicationCapability]:
    """Resolve a catalog already admitted by its principal-specific validator."""
    try:
        return _CAPABILITIES[profile]
    except KeyError:
        raise RuntimeError("Application capability profile is unavailable.") from None
