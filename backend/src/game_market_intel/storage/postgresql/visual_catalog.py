"""Independent additive visual catalog; no research/security catalog changes."""

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

VISUAL_TABLE = "saved_report_visual_admissions"
VISUAL_FUNCTIONS = frozenset(
    {
        "configure_saved_report_visual",
        "saved_report_visual_command",
        "saved_report_visual_cache",
        "expire_saved_report_visual_cache",
        "delete_saved_report_visual_cache",
    }
)
VISUAL_AUTHENTICATED_FUNCTIONS = VISUAL_FUNCTIONS - {"configure_saved_report_visual"}
LEGACY_VISUAL_CATALOG_SHA256 = (
    "45f82d311e2368f57d24967f83efcf27eb47eb3bd085254c7f5b20bef66076f7"
)
VISUAL_CATALOG_SHA256 = (
    "948ad132b9032f7c4331e00ce453171f11de7599cddf8507dd9053c9d2369c22"
)
DURABLE_VISUAL_CATALOG_SHA256 = (
    "2354ec8e95c6ed3525e588d64dfb87a19698657d95e52826ea72c7d44e83f664"
)
REPORT_BOUND_VISUAL_CATALOG_SHA256 = (
    "c569cccdca25254592252e4052c3f736c004cf40ef3f7bbeae9526605927885b"
)
VISUAL_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(2, 12, 28, 3, 2, 6)._asdict())
ARTWORK_FUNCTIONS = VISUAL_FUNCTIONS | {
    "require_saved_artwork_original",
    "read_saved_artwork_status",
    "record_saved_artwork_outcome",
}
ARTWORK_AUTHENTICATED_FUNCTIONS = VISUAL_AUTHENTICATED_FUNCTIONS | {
    "read_saved_artwork_status",
    "record_saved_artwork_outcome",
}
ARTWORK_CATALOG_SHA256 = (
    "36f361807dfe5ddbea28e53cd01ff688ff2643d715deb6c2a3fb6609d441b4b3"
)
SAVED_READ_ARTWORK_SHA256 = (
    "46712eb8aff36bffa9c2a866bb6d5b1ece00dc293ef34b83384bfca82102e706"
)
ARTWORK_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(2, 14, 22, 3, 2, 9)._asdict())


def visual_catalog_snapshot(connection: Connection) -> object:
    return connection.execute(
        text(VISUAL_SQL),
        {
            "tables": [VISUAL_TABLE],
            "functions": sorted(VISUAL_FUNCTIONS),
        },
    ).scalar_one()


def admit_visual_catalog(
    connection: Connection,
    *,
    application_inventory: bool = False,
    durable: bool = False,
) -> None:
    # Catalog-only migration principals need no USAGE/EXECUTE on gmi objects.
    marker = connection.execute(
        text(
            "SELECT p.prosrc FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid=p.pronamespace "
            "WHERE n.nspname='gmi' AND p.proname='security_contract_version' "
            "AND p.pronargs=0"
        )
    ).scalar_one_or_none()
    if marker is not None and marker.strip() in {
        "SELECT 'gml-security-v42-durable-artwork'::text",
        "SELECT 'gml-security-v43-news-product'::text",
        "SELECT 'gml-security-v44-administration-freshness'::text",
        "SELECT 'gml-security-v45-product-outcomes'::text",
        "SELECT 'gml-security-v46-commercial-product'::text",
        "SELECT 'gml-security-v47-official-events'::text",
        "SELECT 'gml-security-v48-continuing-web'::text",
        "SELECT 'gml-security-v49-web-wait'::text",
        "SELECT 'gml-security-v50-wait-verification'::text",
        "SELECT 'gml-security-v51-news-recovery'::text",
        "SELECT 'gml-security-v52-strategic-wait'::text",
        "SELECT 'gml-security-v53-event-semantics'::text",
        "SELECT 'gml-security-v54-commercial-regeneration'::text",
        "SELECT 'gml-security-v55-root-wait'::text",
        "SELECT 'gml-security-v56-password-probe'::text",
        "SELECT 'gml-security-v57-saved-read-locks'::text",
        "SELECT 'gml-security-v58-model-followup'::text",
        "SELECT 'gml-security-v60-selected-sites'::text",
        "SELECT 'gml-security-v61-site-accounting'::text",
        "SELECT 'gml-security-v62-event-funding'::text",
        "SELECT 'gml-security-v63-event-review-output'::text",
        "SELECT 'gml-security-v64-saved-event-review'::text",
        "SELECT 'gml-security-v65-saved-review-budget'::text",
        "SELECT 'gml-security-v66-event-source-isolation'::text",
        "SELECT 'gml-security-v67-device-sessions'::text",
        "SELECT 'gml-security-v68-historical-search'::text",
        "SELECT 'gml-security-v69-report-stage-recovery'::text",
        "SELECT 'gml-security-v70-verified-official-sites'::text",
        "SELECT 'gml-security-v71-request-site-refresh'::text",
        "SELECT 'gml-security-v72-market-differences'::text",
        "SELECT 'gml-security-v73-quality-study'::text",
        "SELECT 'gml-security-v74-paired-report-trial'::text",
        "SELECT 'gml-security-v75-price-refresh'::text",
        "SELECT 'gml-security-v76-paired-followup'::text",
        "SELECT 'gml-security-v77-eligible-price-refresh'::text",
        "SELECT 'gml-security-v78-site-claim-binding'::text",
        "SELECT 'gml-security-v79-late-usage-wait'::text",
        "SELECT 'gml-security-v80-closed-source-fees'::text",
        "SELECT 'gml-security-v81-event-reservation'::text",
        "SELECT 'gml-security-v82-post-review-study'::text",
        "SELECT 'gml-security-v83-saved-quality-study'::text",
        "SELECT 'gml-security-v84-reader-final-study'::text",
        "SELECT 'gml-security-v85-reader-item-study'::text",
        "SELECT 'gml-security-v86-second-game-study'::text",
        "SELECT 'gml-security-v87-corrected-game-study'::text",
        "SELECT 'gml-security-v88-factorio-study'::text",
        "SELECT 'gml-security-v89-hollow-knight-study'::text",
        "SELECT 'gml-security-v90-language-finals'::text",
        "SELECT 'gml-security-v91-final-repair'::text",
        "SELECT 'gml-security-v92-receipt-binding'::text",
        "SELECT 'gml-security-v93-traditional-final'::text",
        "SELECT 'gml-security-v94-simplified-repair'::text",
        "SELECT 'gml-security-v95-traditional-repair'::text",
        "SELECT 'gml-security-v96-reviewed-reading'::text",
        "SELECT 'gml-security-v97-cohort-study'::text",
        "SELECT 'gml-security-v98-valley-review'::text",
        "SELECT 'gml-security-v99-valley-redelivery'::text",
        "SELECT 'gml-security-v100-valley-pdf-delivery'::text",
        "SELECT 'gml-security-v101-valley-quote-review'::text",
        "SELECT 'gml-security-v102-returned-steam-readings'::text",
        "SELECT 'gml-security-v103-scoped-language-finals'::text",
        "SELECT 'gml-security-v104-scoped-reading'::text",
        "SELECT 'gml-security-v105-remaining-language-finals'::text",
        "SELECT 'gml-security-v106-first-editions'::text",
        "SELECT 'gml-security-v107-attribution-finals'::text",
        "SELECT 'gml-security-v108-save-feedback-final'::text",
        "SELECT 'gml-security-v109-remaining-editions'::text",
        "SELECT 'gml-security-v110-valley-passage-repair'::text",
        "SELECT 'gml-security-v111-factorio-synthesis'::text",
        "SELECT 'gml-security-v112-factorio-comparison'::text",
        "SELECT 'gml-security-v113-qualified-feedback'::text",
        "SELECT 'gml-security-v114-literal-feedback'::text",
        "SELECT 'gml-security-v115-blind-editions'::text",
        "SELECT 'gml-security-v116-after-final'::text",
        "SELECT 'gml-security-v117-edition-scope'::text",
        "SELECT 'gml-security-v118-first-delivery'::text",
        "SELECT 'gml-security-v119-reading-history'::text",
        "SELECT 'gml-security-v120-closed-edition-reading'::text",
        "SELECT 'gml-security-v121-saved-reading-amendment'::text",
        "SELECT 'gml-security-v122-reading-continuation'::text",
        "SELECT 'gml-security-v123-verified-reading'::text",
        "SELECT 'gml-security-v124-reading-recovery'::text",
        "SELECT 'gml-security-v125-coverage-editions'::text",
        "SELECT 'gml-security-v126-controlled-pairs'::text",
        "SELECT 'gml-security-v127-source-checkpoints'::text",
        "SELECT 'gml-security-v128-application-lookup'::text",
        "SELECT 'gml-security-v129-provider-turns'::text",
        "SELECT 'gml-security-v130-search-observation'::text",
        "SELECT 'gml-security-v131-product-observation'::text",
        "SELECT 'gml-security-v132-provider-intervals'::text",
        "SELECT 'gml-security-v133-provider-disposition'::text",
        "SELECT 'gml-security-v134-provider-intake'::text",
        "SELECT 'gml-security-v135-study-continuation'::text",
        "SELECT 'gml-security-v136-cited-custody'::text",
        "SELECT 'gml-security-v137-source-review'::text",
        "SELECT 'gml-security-v138-study-transfer'::text",
        "SELECT 'gml-security-v139-acquisition-lease'::text",
        "SELECT 'gml-security-v140-retained-draft'::text",
        "SELECT 'gml-security-v141-draft-recheck'::text",
        "SELECT 'gml-security-v142-review-resume'::text",
        "SELECT 'gml-security-v143-review-revisit'::text",
        "SELECT 'gml-security-v144-inventory-transfer'::text",
        "SELECT 'gml-security-v145-review-transfer'::text",
        "SELECT 'gml-security-v146-key-order'::text",
        "SELECT 'gml-security-v147-scoped-review'::text",
        "SELECT 'gml-security-v148-client-delivery'::text",
        "SELECT 'gml-security-v149-sealed-pair'::text",
        "SELECT 'gml-security-v150-lookup-retry'::text",
        "SELECT 'gml-security-v151-source-lease'::text",
        "SELECT 'gml-security-v152-observer-retry'::text",
        "SELECT 'gml-security-v153-comparison-resume'::text",
        "SELECT 'gml-security-v154-citation-recovery'::text",
        "SELECT 'gml-security-v155-dispatch-recovery'::text",
        "SELECT 'gml-security-v156-registered-recovery'::text",
        "SELECT 'gml-security-v157-standing-extension'::text",
        "SELECT 'gml-security-v158-operator-recovery'::text",
        "SELECT 'gml-security-v159-seal-recovery'::text",
        "SELECT 'gml-security-v160-third-recovery'::text",
        "SELECT 'gml-security-v161-frozen-segments'::text",
        "SELECT 'gml-security-v162-independent-panel'::text",
        "SELECT 'gml-security-v163-combined-panel'::text",
        "SELECT 'gml-security-v164-ordered-panel'::text",
        "SELECT 'gml-security-v165-citation-panel'::text",
        "SELECT 'gml-security-v166-replacement-panel'::text",
        "SELECT 'gml-security-v167-choice-panel'::text",
        "SELECT 'gml-security-v168-panel-execution'::text",
        "SELECT 'gml-security-v169-panel-recovery'::text",
        "SELECT 'gml-security-v170-panel-inline'::text",
        "SELECT 'gml-security-v171-panel-blocks'::text",
        "SELECT 'gml-security-v172-panel-renewal'::text",
        "SELECT 'gml-security-v173-panel-assessment'::text",
        "SELECT 'gml-security-v174-standing-followon'::text",
        "SELECT 'gml-security-v175-review-preparation'::text",
        "SELECT 'gml-security-v176-observation-validity'::text",
        "SELECT 'gml-security-v177-standing-final'::text",
        "SELECT 'gml-security-v178-standing-continuation'::text",
        "SELECT 'gml-security-v179-standing-successor'::text",
        "SELECT 'gml-security-v180-standing-resume'::text",
        "SELECT 'gml-security-v181-standing-reentry'::text",
        "SELECT 'gml-security-v182-standing-return'::text",
        "SELECT 'gml-security-v183-position-zero'::text",
        "SELECT 'gml-security-v184-standing-tenth'::text",
        "SELECT 'gml-security-v185-standing-eleventh'::text",
        "SELECT 'gml-security-v186-standing-twelfth'::text",
        "SELECT 'gml-security-v187-standing-successions'::text",
        "SELECT 'gml-security-v188-standing-expired'::text",
        "SELECT 'gml-security-v189-standing-replacement'::text",
    }:
        snapshot = connection.execute(
            text(ARTWORK_SQL),
            {"tables": [VISUAL_TABLE], "functions": sorted(ARTWORK_FUNCTIONS)},
        ).scalar_one()
        expected = (
            SAVED_READ_ARTWORK_SHA256
            if marker.strip()
            in {
                "SELECT 'gml-security-v57-saved-read-locks'::text",
                "SELECT 'gml-security-v58-model-followup'::text",
                "SELECT 'gml-security-v60-selected-sites'::text",
                "SELECT 'gml-security-v61-site-accounting'::text",
                "SELECT 'gml-security-v62-event-funding'::text",
                "SELECT 'gml-security-v63-event-review-output'::text",
                "SELECT 'gml-security-v64-saved-event-review'::text",
                "SELECT 'gml-security-v65-saved-review-budget'::text",
                "SELECT 'gml-security-v66-event-source-isolation'::text",
                "SELECT 'gml-security-v67-device-sessions'::text",
                "SELECT 'gml-security-v68-historical-search'::text",
                "SELECT 'gml-security-v69-report-stage-recovery'::text",
                "SELECT 'gml-security-v70-verified-official-sites'::text",
                "SELECT 'gml-security-v71-request-site-refresh'::text",
                "SELECT 'gml-security-v72-market-differences'::text",
                "SELECT 'gml-security-v73-quality-study'::text",
                "SELECT 'gml-security-v74-paired-report-trial'::text",
                "SELECT 'gml-security-v75-price-refresh'::text",
                "SELECT 'gml-security-v76-paired-followup'::text",
                "SELECT 'gml-security-v77-eligible-price-refresh'::text",
                "SELECT 'gml-security-v78-site-claim-binding'::text",
                "SELECT 'gml-security-v79-late-usage-wait'::text",
                "SELECT 'gml-security-v80-closed-source-fees'::text",
                "SELECT 'gml-security-v81-event-reservation'::text",
                "SELECT 'gml-security-v82-post-review-study'::text",
                "SELECT 'gml-security-v83-saved-quality-study'::text",
                "SELECT 'gml-security-v84-reader-final-study'::text",
                "SELECT 'gml-security-v85-reader-item-study'::text",
                "SELECT 'gml-security-v86-second-game-study'::text",
                "SELECT 'gml-security-v87-corrected-game-study'::text",
                "SELECT 'gml-security-v88-factorio-study'::text",
                "SELECT 'gml-security-v89-hollow-knight-study'::text",
                "SELECT 'gml-security-v90-language-finals'::text",
                "SELECT 'gml-security-v91-final-repair'::text",
                "SELECT 'gml-security-v92-receipt-binding'::text",
                "SELECT 'gml-security-v93-traditional-final'::text",
                "SELECT 'gml-security-v94-simplified-repair'::text",
                "SELECT 'gml-security-v95-traditional-repair'::text",
                "SELECT 'gml-security-v96-reviewed-reading'::text",
                "SELECT 'gml-security-v97-cohort-study'::text",
                "SELECT 'gml-security-v98-valley-review'::text",
                "SELECT 'gml-security-v99-valley-redelivery'::text",
                "SELECT 'gml-security-v100-valley-pdf-delivery'::text",
                "SELECT 'gml-security-v101-valley-quote-review'::text",
                "SELECT 'gml-security-v102-returned-steam-readings'::text",
                "SELECT 'gml-security-v103-scoped-language-finals'::text",
                "SELECT 'gml-security-v104-scoped-reading'::text",
                "SELECT 'gml-security-v105-remaining-language-finals'::text",
                "SELECT 'gml-security-v106-first-editions'::text",
                "SELECT 'gml-security-v107-attribution-finals'::text",
                "SELECT 'gml-security-v108-save-feedback-final'::text",
                "SELECT 'gml-security-v109-remaining-editions'::text",
                "SELECT 'gml-security-v110-valley-passage-repair'::text",
                "SELECT 'gml-security-v111-factorio-synthesis'::text",
                "SELECT 'gml-security-v112-factorio-comparison'::text",
                "SELECT 'gml-security-v113-qualified-feedback'::text",
                "SELECT 'gml-security-v114-literal-feedback'::text",
                "SELECT 'gml-security-v115-blind-editions'::text",
                "SELECT 'gml-security-v116-after-final'::text",
                "SELECT 'gml-security-v117-edition-scope'::text",
                "SELECT 'gml-security-v118-first-delivery'::text",
                "SELECT 'gml-security-v119-reading-history'::text",
                "SELECT 'gml-security-v120-closed-edition-reading'::text",
                "SELECT 'gml-security-v121-saved-reading-amendment'::text",
                "SELECT 'gml-security-v122-reading-continuation'::text",
                "SELECT 'gml-security-v123-verified-reading'::text",
                "SELECT 'gml-security-v124-reading-recovery'::text",
                "SELECT 'gml-security-v125-coverage-editions'::text",
                "SELECT 'gml-security-v126-controlled-pairs'::text",
                "SELECT 'gml-security-v127-source-checkpoints'::text",
                "SELECT 'gml-security-v128-application-lookup'::text",
                "SELECT 'gml-security-v129-provider-turns'::text",
                "SELECT 'gml-security-v130-search-observation'::text",
                "SELECT 'gml-security-v131-product-observation'::text",
                "SELECT 'gml-security-v132-provider-intervals'::text",
                "SELECT 'gml-security-v133-provider-disposition'::text",
                "SELECT 'gml-security-v134-provider-intake'::text",
                "SELECT 'gml-security-v135-study-continuation'::text",
                "SELECT 'gml-security-v136-cited-custody'::text",
                "SELECT 'gml-security-v137-source-review'::text",
                "SELECT 'gml-security-v138-study-transfer'::text",
                "SELECT 'gml-security-v139-acquisition-lease'::text",
                "SELECT 'gml-security-v140-retained-draft'::text",
                "SELECT 'gml-security-v141-draft-recheck'::text",
                "SELECT 'gml-security-v142-review-resume'::text",
                "SELECT 'gml-security-v143-review-revisit'::text",
                "SELECT 'gml-security-v144-inventory-transfer'::text",
                "SELECT 'gml-security-v145-review-transfer'::text",
                "SELECT 'gml-security-v146-key-order'::text",
                "SELECT 'gml-security-v147-scoped-review'::text",
                "SELECT 'gml-security-v148-client-delivery'::text",
                "SELECT 'gml-security-v149-sealed-pair'::text",
                "SELECT 'gml-security-v150-lookup-retry'::text",
                "SELECT 'gml-security-v151-source-lease'::text",
                "SELECT 'gml-security-v152-observer-retry'::text",
                "SELECT 'gml-security-v153-comparison-resume'::text",
                "SELECT 'gml-security-v154-citation-recovery'::text",
                "SELECT 'gml-security-v155-dispatch-recovery'::text",
                "SELECT 'gml-security-v156-registered-recovery'::text",
                "SELECT 'gml-security-v157-standing-extension'::text",
                "SELECT 'gml-security-v158-operator-recovery'::text",
                "SELECT 'gml-security-v159-seal-recovery'::text",
                "SELECT 'gml-security-v160-third-recovery'::text",
                "SELECT 'gml-security-v161-frozen-segments'::text",
                "SELECT 'gml-security-v162-independent-panel'::text",
                "SELECT 'gml-security-v163-combined-panel'::text",
                "SELECT 'gml-security-v164-ordered-panel'::text",
                "SELECT 'gml-security-v165-citation-panel'::text",
                "SELECT 'gml-security-v166-replacement-panel'::text",
                "SELECT 'gml-security-v167-choice-panel'::text",
                "SELECT 'gml-security-v168-panel-execution'::text",
                "SELECT 'gml-security-v169-panel-recovery'::text",
                "SELECT 'gml-security-v170-panel-inline'::text",
                "SELECT 'gml-security-v171-panel-blocks'::text",
                "SELECT 'gml-security-v172-panel-renewal'::text",
                "SELECT 'gml-security-v173-panel-assessment'::text",
                "SELECT 'gml-security-v174-standing-followon'::text",
                "SELECT 'gml-security-v175-review-preparation'::text",
                "SELECT 'gml-security-v176-observation-validity'::text",
                "SELECT 'gml-security-v177-standing-final'::text",
                "SELECT 'gml-security-v178-standing-continuation'::text",
                "SELECT 'gml-security-v179-standing-successor'::text",
                "SELECT 'gml-security-v180-standing-resume'::text",
                "SELECT 'gml-security-v181-standing-reentry'::text",
                "SELECT 'gml-security-v182-standing-return'::text",
                "SELECT 'gml-security-v183-position-zero'::text",
                "SELECT 'gml-security-v184-standing-tenth'::text",
                "SELECT 'gml-security-v185-standing-eleventh'::text",
                "SELECT 'gml-security-v186-standing-twelfth'::text",
                "SELECT 'gml-security-v187-standing-successions'::text",
                "SELECT 'gml-security-v188-standing-expired'::text",
                "SELECT 'gml-security-v189-standing-replacement'::text",
            }
            else ARTWORK_CATALOG_SHA256
        )
        if catalog_fingerprint(snapshot) != expected:
            raise ValueError("Saved visual catalog unavailable.")
        return
    digest = catalog_fingerprint(visual_catalog_snapshot(connection))
    accepted = {DURABLE_VISUAL_CATALOG_SHA256, REPORT_BOUND_VISUAL_CATALOG_SHA256}
    if not durable:
        accepted.add(VISUAL_CATALOG_SHA256)
    if application_inventory:
        # Closed startup can span the explicit upgrade. Image-resource admission
        # still requires the current catalog through the strict default below.
        accepted.add(LEGACY_VISUAL_CATALOG_SHA256)
    if digest not in accepted:
        raise ValueError("Saved visual catalog unavailable.")


def require_visual_schema(engine: Engine, *, durable: bool = False) -> None:
    with engine.connect() as connection:
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.execute(text("SET LOCAL statement_timeout = '5s'"))
        admit_visual_catalog(connection, durable=durable)
