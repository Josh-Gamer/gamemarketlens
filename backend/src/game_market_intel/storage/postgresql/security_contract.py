"""Independent, frozen security profiles; Alembic remains the physical revision."""

from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
)

SECURITY_CONTRACT = "gml-security-v1"
SECURITY_FUNCTION = "security_contract_version"
SECURITY_CATALOG_SHA256 = (
    "95ae87e2b713ba8a48d891b3a12be3204e2815f24c76af22f714077dc5a84b2d"
)
SECURITY_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(32, 306, 522, 81, 96, 59)._asdict()
)
MARKER_PRESENT_SQL = (
    "SELECT to_regprocedure('gmi.security_contract_version()') IS NOT NULL"
)
MARKER_BODY_SQL = (
    "SELECT (SELECT prosrc FROM pg_proc WHERE oid="
    "to_regprocedure('gmi.security_contract_version()'))"
)
SECURITY_PROFILES = frozenset(
    {
        SECURITY_CONTRACT,
        "gml-security-v2-trial",
        "gml-security-v3-private",
        "gml-security-v4-native",
        "gml-security-v5-wikidata",
        "gml-security-v6-native-visual",
        "gml-security-v7-discovery-recovery",
        "gml-security-v8-discovery-alias",
        "gml-security-v9-report-translation",
        "gml-security-v10-joint-recovery",
        "gml-security-v11-language-versions",
        "gml-security-v12-visual-read",
        "gml-security-v13-strategic-research",
        "gml-security-v14-model-recovery",
        "gml-security-v16-model-risk",
        "gml-security-v17-model-queue",
        "gml-security-v18-finite-risk",
        "gml-security-v19-cost-input",
        "gml-security-v20-auto-recovery",
        "gml-security-v21-daily-product",
        "gml-security-v22-queue-budget",
        "gml-security-v23-source-schedule",
        "gml-security-v24-session-intent",
        "gml-security-v25-session-idle60",
        "gml-security-v27-controlled-policy",
        "gml-security-v28-account-restoration",
        "gml-security-v29-administration-notifications",
        "gml-security-v31-competition",
        "gml-security-v32-competition-product",
        "gml-security-v33-automatic-research",
        "gml-security-v35-ordinary-research",
        "gml-security-v36-product-expiry",
        "gml-security-v37-strategy-timing",
        "gml-security-v38-semantic-validation",
        "gml-security-v39-product-queue",
        "gml-security-v40-model-capacity",
        "gml-security-v41-historical-risk",
        "gml-security-v42-durable-artwork",
        "gml-security-v43-news-product",
        "gml-security-v44-administration-freshness",
        "gml-security-v45-product-outcomes",
        "gml-security-v46-commercial-product",
        "gml-security-v47-official-events",
        "gml-security-v48-continuing-web",
        "gml-security-v49-web-wait",
        "gml-security-v50-wait-verification",
        "gml-security-v51-news-recovery",
        "gml-security-v52-strategic-wait",
        "gml-security-v53-event-semantics",
        "gml-security-v54-commercial-regeneration",
        "gml-security-v55-root-wait",
        "gml-security-v56-password-probe",
        "gml-security-v57-saved-read-locks",
        "gml-security-v58-model-followup",
        "gml-security-v60-selected-sites",
        "gml-security-v61-site-accounting",
        "gml-security-v62-event-funding",
        "gml-security-v63-event-review-output",
        "gml-security-v64-saved-event-review",
        "gml-security-v65-saved-review-budget",
        "gml-security-v66-event-source-isolation",
        "gml-security-v67-device-sessions",
        "gml-security-v68-historical-search",
        "gml-security-v69-report-stage-recovery",
        "gml-security-v70-verified-official-sites",
        "gml-security-v71-request-site-refresh",
        "gml-security-v72-market-differences",
        "gml-security-v73-quality-study",
        "gml-security-v74-paired-report-trial",
        "gml-security-v75-price-refresh",
        "gml-security-v76-paired-followup",
        "gml-security-v77-eligible-price-refresh",
        "gml-security-v78-site-claim-binding",
        "gml-security-v79-late-usage-wait",
        "gml-security-v80-closed-source-fees",
        "gml-security-v81-event-reservation",
        "gml-security-v82-post-review-study",
        "gml-security-v83-saved-quality-study",
        "gml-security-v84-reader-final-study",
        "gml-security-v85-reader-item-study",
        "gml-security-v86-second-game-study",
        "gml-security-v87-corrected-game-study",
        "gml-security-v88-factorio-study",
        "gml-security-v89-hollow-knight-study",
        "gml-security-v90-language-finals",
        "gml-security-v91-final-repair",
        "gml-security-v92-receipt-binding",
        "gml-security-v93-traditional-final",
        "gml-security-v94-simplified-repair",
        "gml-security-v95-traditional-repair",
        "gml-security-v96-reviewed-reading",
        "gml-security-v97-cohort-study",
        "gml-security-v98-valley-review",
        "gml-security-v99-valley-redelivery",
        "gml-security-v100-valley-pdf-delivery",
        "gml-security-v101-valley-quote-review",
        "gml-security-v102-returned-steam-readings",
        "gml-security-v103-scoped-language-finals",
        "gml-security-v104-scoped-reading",
        "gml-security-v105-remaining-language-finals",
        "gml-security-v106-first-editions",
        "gml-security-v107-attribution-finals",
        "gml-security-v108-save-feedback-final",
        "gml-security-v109-remaining-editions",
        "gml-security-v110-valley-passage-repair",
        "gml-security-v111-factorio-synthesis",
        "gml-security-v112-factorio-comparison",
        "gml-security-v113-qualified-feedback",
        "gml-security-v114-literal-feedback",
        "gml-security-v115-blind-editions",
        "gml-security-v116-after-final",
        "gml-security-v117-edition-scope",
        "gml-security-v118-first-delivery",
        "gml-security-v119-reading-history",
        "gml-security-v120-closed-edition-reading",
        "gml-security-v121-saved-reading-amendment",
        "gml-security-v122-reading-continuation",
        "gml-security-v123-verified-reading",
        "gml-security-v124-reading-recovery",
        "gml-security-v125-coverage-editions",
        "gml-security-v126-controlled-pairs",
        "gml-security-v127-source-checkpoints",
        "gml-security-v128-application-lookup",
        "gml-security-v129-provider-turns",
        "gml-security-v130-search-observation",
        "gml-security-v131-product-observation",
        "gml-security-v132-provider-intervals",
        "gml-security-v133-provider-disposition",
        "gml-security-v134-provider-intake",
        "gml-security-v135-study-continuation",
        "gml-security-v136-cited-custody",
        "gml-security-v137-source-review",
        "gml-security-v138-study-transfer",
        "gml-security-v139-acquisition-lease",
        "gml-security-v140-retained-draft",
        "gml-security-v141-draft-recheck",
        "gml-security-v142-review-resume",
        "gml-security-v143-review-revisit",
        "gml-security-v144-inventory-transfer",
        "gml-security-v145-review-transfer",
        "gml-security-v146-key-order",
        "gml-security-v147-scoped-review",
        "gml-security-v148-client-delivery",
        "gml-security-v149-sealed-pair",
        "gml-security-v150-lookup-retry",
        "gml-security-v151-source-lease",
        "gml-security-v152-observer-retry",
        "gml-security-v153-comparison-resume",
        "gml-security-v154-citation-recovery",
        "gml-security-v155-dispatch-recovery",
        "gml-security-v156-registered-recovery",
        "gml-security-v157-standing-extension",
        "gml-security-v158-operator-recovery",
        "gml-security-v159-seal-recovery",
        "gml-security-v160-third-recovery",
        "gml-security-v161-frozen-segments",
        "gml-security-v162-independent-panel",
        "gml-security-v163-combined-panel",
        "gml-security-v164-ordered-panel",
        "gml-security-v165-citation-panel",
        "gml-security-v166-replacement-panel",
        "gml-security-v167-choice-panel",
        "gml-security-v168-panel-execution",
        "gml-security-v169-panel-recovery",
        "gml-security-v170-panel-inline",
        "gml-security-v171-panel-blocks",
        "gml-security-v172-panel-renewal",
        "gml-security-v173-panel-assessment",
        "gml-security-v174-standing-followon",
        "gml-security-v175-review-preparation",
        "gml-security-v176-observation-validity",
        "gml-security-v177-standing-final",
        "gml-security-v178-standing-continuation",
        "gml-security-v179-standing-successor",
        "gml-security-v180-standing-resume",
        "gml-security-v181-standing-reentry",
        "gml-security-v182-standing-return",
        "gml-security-v183-position-zero",
        "gml-security-v184-standing-tenth",
        "gml-security-v185-standing-eleventh",
        "gml-security-v186-standing-twelfth",
        "gml-security-v187-standing-successions",
        "gml-security-v188-standing-expired",
        "gml-security-v189-standing-replacement",
        "gml-security-v34-report-custody",
        "gml-security-v30-bound-completion",
        "gml-security-v26-administration",
        "gml-security-v15-model-execution",
    }
)
LEGACY_PROFILES = frozenset(
    {
        "g17aj0013",
        "g18m0014",
        "r4ad0015",
        "r4it0016",
        "r5ps0017",
        "r1lm0018",
        "r4oc0019",
        "r4jg0020",
        "r5su0021",
        "r5ir0022",
        "r5pc0023",
        "r5pt0024",
        "r5ae0025",
        "r5ri0026",
        "r5na0027",
    }
)


def security_profile(connection: Connection, revision: object) -> str:
    """Select a candidate only; callers must enforce its complete fingerprint."""
    if isinstance(revision, str) and revision in LEGACY_PROFILES:
        return revision
    if (
        not isinstance(revision, str)
        or re.fullmatch(r"[a-zA-Z0-9_]{1,32}", revision) is None
    ):
        raise ValueError("Security contract is unavailable.")
    return marker_profile(connection.execute(text(MARKER_BODY_SQL)).scalar_one())


def latest_security_profile(connection: Connection) -> str:
    """Receiver/checker metadata selection, without granting version execution."""
    body = connection.execute(text(MARKER_BODY_SQL)).scalar_one()
    return "r5na0027" if body is None else marker_profile(body)


def marker_profile(body: object) -> str:
    if isinstance(body, str):
        for profile in SECURITY_PROFILES:
            if body.strip() == f"SELECT '{profile}'::text":
                return profile
    raise ValueError("Security contract metadata unavailable.")
