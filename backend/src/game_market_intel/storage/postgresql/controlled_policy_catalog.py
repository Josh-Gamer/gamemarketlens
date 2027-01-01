"""SC27 complete metadata; activation state remains independently audited data."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL,
    SCHEMA_SQL,
    TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

CONTRACT = "gml-security-v27-controlled-policy"
REVISION = "r6cp0058"
# Isolated PostgreSQL18.6 preparation; independent migration acceptance is required.
# 93 tables, 722 columns, 1384 constraints, 192 indexes, 233 policies, 167 functions.
CONTROLLED_POLICY_SHA256 = (
    "08a43a8245026de83e835bf316821e0af0d3091ec3301d45c28f5cda944c969b"
)
LIMITS = CatalogLimits(94, 723, 1385, 193, 234, 168)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
RELATIONS_SQL = """
SELECT c.relname,c.relkind FROM pg_class c JOIN pg_namespace n
    ON n.oid=c.relnamespace WHERE n.nspname='gmi'
ORDER BY c.relname LIMIT 286
"""
FUNCTION_NAMES_SQL = """
SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n
    ON n.oid=p.pronamespace WHERE n.nspname='gmi'
ORDER BY p.proname LIMIT 168
"""


def controlled_policy_snapshot(connection: Connection) -> object:
    relations = connection.execute(text(RELATIONS_SQL)).all()
    functions = connection.execute(text(FUNCTION_NAMES_SQL)).scalars().all()
    return {
        "relations": [list(row) for row in relations],
        "schema": [list(row) for row in connection.execute(text(SCHEMA_SQL)).all()],
        "extra_types": connection.scalar(text(EXTRA_TYPES_SQL)),
        "catalog": connection.execute(
            text(CATALOG_SQL),
            {
                "tables": [name for name, kind in relations if kind != "i"],
                "functions": list(functions),
            },
        ).scalar_one(),
        "triggers": [list(row) for row in connection.execute(text(TRIGGERS_SQL)).all()],
    }


def admit_controlled_policy_catalog(connection: Connection) -> None:
    if (
        not CONTROLLED_POLICY_SHA256
        or catalog_fingerprint(controlled_policy_snapshot(connection))
        != CONTROLLED_POLICY_SHA256
    ):
        raise ValueError("Controlled policy catalog is incompatible.")


def admit_administration_version(connection: Connection) -> str:
    """Only the exact supported predecessor/successor; no failed-gate fallback."""
    from game_market_intel.storage.postgresql.administration_catalog import (
        CONTRACT as PREDECESSOR,
    )
    from game_market_intel.storage.postgresql.administration_catalog import (
        admit_administration_catalog,
    )
    from game_market_intel.storage.postgresql.security_contract import (
        latest_security_profile,
    )

    profile = latest_security_profile(connection)
    if profile == "gml-security-v155-dispatch-recovery":
        from game_market_intel.storage.postgresql import dispatch_recovery_catalog

        dispatch_recovery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v156-registered-recovery":
        from game_market_intel.storage.postgresql import registered_recovery_catalog

        registered_recovery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v157-standing-extension":
        from game_market_intel.storage.postgresql import standing_extension_catalog

        standing_extension_catalog.admit_catalog(connection)
    elif profile == "gml-security-v158-operator-recovery":
        from game_market_intel.storage.postgresql import operator_recovery_catalog

        operator_recovery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v159-seal-recovery":
        from game_market_intel.storage.postgresql import seal_recovery_catalog

        seal_recovery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v160-third-recovery":
        from game_market_intel.storage.postgresql import third_recovery_catalog

        third_recovery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v161-frozen-segments":
        from game_market_intel.storage.postgresql import frozen_segments_catalog

        frozen_segments_catalog.admit_catalog(connection)
    elif profile == "gml-security-v162-independent-panel":
        from game_market_intel.storage.postgresql import independent_panel_catalog

        independent_panel_catalog.admit_catalog(connection)
    elif profile == "gml-security-v163-combined-panel":
        from game_market_intel.storage.postgresql import combined_panel_catalog

        combined_panel_catalog.admit_catalog(connection)
    elif profile == "gml-security-v164-ordered-panel":
        from game_market_intel.storage.postgresql import ordered_panel_catalog

        ordered_panel_catalog.admit_catalog(connection)
    elif profile == "gml-security-v165-citation-panel":
        from game_market_intel.storage.postgresql import citation_panel_catalog

        citation_panel_catalog.admit_catalog(connection)
    elif profile == "gml-security-v166-replacement-panel":
        from game_market_intel.storage.postgresql import replacement_panel_catalog

        replacement_panel_catalog.admit_catalog(connection)
    elif profile == "gml-security-v167-choice-panel":
        from game_market_intel.storage.postgresql import choice_panel_catalog

        choice_panel_catalog.admit_catalog(connection)
    elif profile == "gml-security-v168-panel-execution":
        from game_market_intel.storage.postgresql import panel_execution_catalog

        panel_execution_catalog.admit_catalog(connection)
    elif profile == "gml-security-v169-panel-recovery":
        from game_market_intel.storage.postgresql import panel_recovery_catalog

        panel_recovery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v170-panel-inline":
        from game_market_intel.storage.postgresql import panel_inline_catalog

        panel_inline_catalog.admit_catalog(connection)
    elif profile == "gml-security-v171-panel-blocks":
        from game_market_intel.storage.postgresql import panel_blocks_catalog

        panel_blocks_catalog.admit_catalog(connection)
    elif profile == "gml-security-v172-panel-renewal":
        from game_market_intel.storage.postgresql import panel_renewal_catalog

        panel_renewal_catalog.admit_catalog(connection)
    elif profile == "gml-security-v173-panel-assessment":
        from game_market_intel.storage.postgresql import panel_retirement_catalog

        panel_retirement_catalog.admit_catalog(connection)
    elif profile == "gml-security-v174-standing-followon":
        from game_market_intel.storage.postgresql import standing_followon_catalog

        standing_followon_catalog.admit_catalog(connection)
    elif profile == "gml-security-v175-review-preparation":
        from game_market_intel.storage.postgresql import review_preparation_catalog

        review_preparation_catalog.admit_catalog(connection)
    elif profile == "gml-security-v176-observation-validity":
        from game_market_intel.storage.postgresql import observation_validity_catalog

        observation_validity_catalog.admit_catalog(connection)
    elif profile == "gml-security-v177-standing-final":
        from game_market_intel.storage.postgresql import standing_final_catalog

        standing_final_catalog.admit_catalog(connection)
    elif profile == "gml-security-v178-standing-continuation":
        from game_market_intel.storage.postgresql import standing_continuation_catalog

        standing_continuation_catalog.admit_catalog(connection)
    elif profile == "gml-security-v179-standing-successor":
        from game_market_intel.storage.postgresql import standing_successor_catalog

        standing_successor_catalog.admit_catalog(connection)
    elif profile == "gml-security-v180-standing-resume":
        from game_market_intel.storage.postgresql import standing_resume_catalog

        standing_resume_catalog.admit_catalog(connection)
    elif profile == "gml-security-v181-standing-reentry":
        from game_market_intel.storage.postgresql import standing_reentry_catalog

        standing_reentry_catalog.admit_catalog(connection)
    elif profile == "gml-security-v182-standing-return":
        from game_market_intel.storage.postgresql import standing_return_catalog

        standing_return_catalog.admit_catalog(connection)
    elif profile == "gml-security-v183-position-zero":
        from game_market_intel.storage.postgresql import position_zero_catalog

        position_zero_catalog.admit_catalog(connection)
    elif profile == "gml-security-v184-standing-tenth":
        from game_market_intel.storage.postgresql import standing_tenth_catalog

        standing_tenth_catalog.admit_catalog(connection)
    elif profile == "gml-security-v185-standing-eleventh":
        from game_market_intel.storage.postgresql import standing_eleventh_catalog

        standing_eleventh_catalog.admit_catalog(connection)
    elif profile == "gml-security-v186-standing-twelfth":
        from game_market_intel.storage.postgresql import standing_twelfth_catalog

        standing_twelfth_catalog.admit_catalog(connection)
    elif profile == "gml-security-v187-standing-successions":
        from game_market_intel.storage.postgresql import standing_successions_catalog

        standing_successions_catalog.admit_catalog(connection)
    elif profile == "gml-security-v188-standing-expired":
        from game_market_intel.storage.postgresql import standing_expired_catalog

        standing_expired_catalog.admit_catalog(connection)
    elif profile == "gml-security-v189-standing-replacement":
        from game_market_intel.storage.postgresql import standing_replacement_catalog

        standing_replacement_catalog.admit_catalog(connection)
    elif profile == "gml-security-v154-citation-recovery":
        from game_market_intel.storage.postgresql import citation_recovery_catalog

        citation_recovery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v153-comparison-resume":
        from game_market_intel.storage.postgresql import comparison_resume_catalog

        comparison_resume_catalog.admit_catalog(connection)
    elif profile == "gml-security-v152-observer-retry":
        from game_market_intel.storage.postgresql import observer_retry_catalog

        observer_retry_catalog.admit_catalog(connection)
    elif profile == "gml-security-v151-source-lease":
        from game_market_intel.storage.postgresql import source_lease_catalog

        source_lease_catalog.admit_catalog(connection)
    elif profile == "gml-security-v150-lookup-retry":
        from game_market_intel.storage.postgresql import lookup_retry_catalog

        lookup_retry_catalog.admit_catalog(connection)
    elif profile == "gml-security-v149-sealed-pair":
        from game_market_intel.storage.postgresql import sealed_pair_catalog

        sealed_pair_catalog.admit_catalog(connection)
    elif profile == "gml-security-v148-client-delivery":
        from game_market_intel.storage.postgresql import standing_delivery_catalog

        standing_delivery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v147-scoped-review":
        from game_market_intel.storage.postgresql import recheck_transfer_catalog

        recheck_transfer_catalog.admit_catalog(connection)
    elif profile == "gml-security-v146-key-order":
        from game_market_intel.storage.postgresql import key_order_catalog

        key_order_catalog.admit_catalog(connection)
    elif profile == "gml-security-v145-review-transfer":
        from game_market_intel.storage.postgresql import review_transfer_catalog

        review_transfer_catalog.admit_catalog(connection)
    elif profile == "gml-security-v144-inventory-transfer":
        from game_market_intel.storage.postgresql import inventory_transfer_catalog

        inventory_transfer_catalog.admit_catalog(connection)
    elif profile == "gml-security-v143-review-revisit":
        from game_market_intel.storage.postgresql import revisit_catalog

        revisit_catalog.admit_catalog(connection)
    elif profile == "gml-security-v142-review-resume":
        from game_market_intel.storage.postgresql import resume_catalog

        resume_catalog.admit_catalog(connection)
    elif profile == "gml-security-v141-draft-recheck":
        from game_market_intel.storage.postgresql import recheck_catalog

        recheck_catalog.admit_catalog(connection)
    elif profile == "gml-security-v140-retained-draft":
        from game_market_intel.storage.postgresql import draft_catalog

        draft_catalog.admit_catalog(connection)
    elif profile == "gml-security-v139-acquisition-lease":
        from game_market_intel.storage.postgresql import acquisition_catalog

        acquisition_catalog.admit_catalog(connection)
    elif profile == "gml-security-v138-study-transfer":
        from game_market_intel.storage.postgresql import transfer_catalog

        transfer_catalog.admit_catalog(connection)
    elif profile == "gml-security-v137-source-review":
        from game_market_intel.storage.postgresql import reviewed_catalog

        reviewed_catalog.admit_catalog(connection)
    elif profile == "gml-security-v136-cited-custody":
        from game_market_intel.storage.postgresql import cited_catalog

        cited_catalog.admit_catalog(connection)
    elif profile == "gml-security-v135-study-continuation":
        from game_market_intel.storage.postgresql import continuation_catalog

        continuation_catalog.admit_catalog(connection)
    elif profile == "gml-security-v134-provider-intake":
        from game_market_intel.storage.postgresql import intake_catalog

        intake_catalog.admit_catalog(connection)
    elif profile == "gml-security-v133-provider-disposition":
        from game_market_intel.storage.postgresql import disposition_catalog

        disposition_catalog.admit_catalog(connection)
    elif profile == "gml-security-v132-provider-intervals":
        from game_market_intel.storage.postgresql import standing_catalog

        standing_catalog.admit_catalog(connection)
    elif profile == "gml-security-v131-product-observation":
        from game_market_intel.storage.postgresql import product_observation_catalog

        product_observation_catalog.admit_catalog(connection)
    elif profile == "gml-security-v130-search-observation":
        from game_market_intel.storage.postgresql import search_catalog

        search_catalog.admit_catalog(connection)
    elif profile == "gml-security-v129-provider-turns":
        from game_market_intel.storage.postgresql import provider_catalog

        provider_catalog.admit_catalog(connection)
    elif profile == "gml-security-v128-application-lookup":
        from game_market_intel.storage.postgresql import lookup_catalog

        lookup_catalog.admit_catalog(connection)
    elif profile == "gml-security-v127-source-checkpoints":
        from game_market_intel.storage.postgresql import source_checkpoint_catalog

        source_checkpoint_catalog.admit_catalog(connection)
    elif profile == "gml-security-v126-controlled-pairs":
        from game_market_intel.storage.postgresql import evaluation_catalog

        evaluation_catalog.admit_catalog(connection)
    elif profile == "gml-security-v125-coverage-editions":
        from game_market_intel.storage.postgresql import coverage_editions_catalog

        coverage_editions_catalog.admit_catalog(connection)
    elif profile == "gml-security-v124-reading-recovery":
        from game_market_intel.storage.postgresql import reading_recovery_catalog

        reading_recovery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v123-verified-reading":
        from game_market_intel.storage.postgresql import verified_reading_catalog

        verified_reading_catalog.admit_catalog(connection)
    elif profile == "gml-security-v122-reading-continuation":
        from game_market_intel.storage.postgresql import reading_continuation_catalog

        reading_continuation_catalog.admit_catalog(connection)
    elif profile == "gml-security-v121-saved-reading-amendment":
        from game_market_intel.storage.postgresql import saved_reading_amendment_catalog

        saved_reading_amendment_catalog.admit_catalog(connection)
    elif profile == "gml-security-v120-closed-edition-reading":
        from game_market_intel.storage.postgresql import closed_edition_reading_catalog

        closed_edition_reading_catalog.admit_catalog(connection)
    elif profile == "gml-security-v119-reading-history":
        from game_market_intel.storage.postgresql import prepublication_history_catalog

        prepublication_history_catalog.admit_catalog(connection)
    elif profile == "gml-security-v118-first-delivery":
        from game_market_intel.storage.postgresql import prepublication_catalog

        prepublication_catalog.admit_catalog(connection)
    elif profile == "gml-security-v117-edition-scope":
        from game_market_intel.storage.postgresql import edition_scope_catalog

        edition_scope_catalog.admit_catalog(connection)
    elif profile == "gml-security-v116-after-final":
        from game_market_intel.storage.postgresql import after_final_catalog

        after_final_catalog.admit_catalog(connection)
    elif profile == "gml-security-v115-blind-editions":
        from game_market_intel.storage.postgresql import blind_editions_catalog

        blind_editions_catalog.admit_catalog(connection)
    elif profile == "gml-security-v114-literal-feedback":
        from game_market_intel.storage.postgresql import literal_feedback_catalog

        literal_feedback_catalog.admit_catalog(connection)
    elif profile == "gml-security-v113-qualified-feedback":
        from game_market_intel.storage.postgresql import qualified_feedback_catalog

        qualified_feedback_catalog.admit_catalog(connection)
    elif profile == "gml-security-v112-factorio-comparison":
        from game_market_intel.storage.postgresql import factorio_comparison_catalog

        factorio_comparison_catalog.admit_catalog(connection)
    elif profile == "gml-security-v111-factorio-synthesis":
        from game_market_intel.storage.postgresql import factorio_synthesis_catalog

        factorio_synthesis_catalog.admit_catalog(connection)
    elif profile == "gml-security-v110-valley-passage-repair":
        from game_market_intel.storage.postgresql import valley_passage_repair_catalog

        valley_passage_repair_catalog.admit_catalog(connection)
    elif profile == "gml-security-v109-remaining-editions":
        from game_market_intel.storage.postgresql import remaining_editions_catalog

        remaining_editions_catalog.admit_catalog(connection)
    elif profile == "gml-security-v108-save-feedback-final":
        from game_market_intel.storage.postgresql import save_feedback_catalog

        save_feedback_catalog.admit_catalog(connection)
    elif profile == "gml-security-v107-attribution-finals":
        from game_market_intel.storage.postgresql import attribution_finals_catalog

        attribution_finals_catalog.admit_catalog(connection)
    elif profile == "gml-security-v106-first-editions":
        from game_market_intel.storage.postgresql import first_editions_catalog

        first_editions_catalog.admit_catalog(connection)
    elif profile == "gml-security-v105-remaining-language-finals":
        from game_market_intel.storage.postgresql import remaining_finals_catalog

        remaining_finals_catalog.admit_catalog(connection)
    elif profile == "gml-security-v104-scoped-reading":
        from game_market_intel.storage.postgresql import scoped_reading_catalog

        scoped_reading_catalog.admit_catalog(connection)
    elif profile == "gml-security-v103-scoped-language-finals":
        from game_market_intel.storage.postgresql import scoped_final_catalog

        scoped_final_catalog.admit_catalog(connection)
    elif profile == "gml-security-v102-returned-steam-readings":
        from game_market_intel.storage.postgresql import valley_returned_catalog

        valley_returned_catalog.admit_catalog(connection)
    elif profile == "gml-security-v101-valley-quote-review":
        from game_market_intel.storage.postgresql import valley_quote_review_catalog

        valley_quote_review_catalog.admit_catalog(connection)
    elif profile == "gml-security-v100-valley-pdf-delivery":
        from game_market_intel.storage.postgresql import valley_pdf_delivery_catalog

        valley_pdf_delivery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v99-valley-redelivery":
        from game_market_intel.storage.postgresql import valley_redelivery_catalog

        valley_redelivery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v98-valley-review":
        from game_market_intel.storage.postgresql import (
            valley_review_catalog,
        )

        valley_review_catalog.admit_catalog(connection)
    elif profile == "gml-security-v97-cohort-study":
        from game_market_intel.storage.postgresql import (
            cohort_study_catalog,
        )

        cohort_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v96-reviewed-reading":
        from game_market_intel.storage.postgresql import (
            reviewed_reading_catalog,
        )

        reviewed_reading_catalog.admit_catalog(connection)
    elif profile == "gml-security-v95-traditional-repair":
        from game_market_intel.storage.postgresql import (
            traditional_repair_catalog,
        )

        traditional_repair_catalog.admit_catalog(connection)
    elif profile == "gml-security-v94-simplified-repair":
        from game_market_intel.storage.postgresql import (
            hollow_simplified_study_catalog,
        )

        hollow_simplified_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v93-traditional-final":
        from game_market_intel.storage.postgresql import (
            hollow_traditional_study_catalog,
        )

        hollow_traditional_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v92-receipt-binding":
        from game_market_intel.storage.postgresql import hollow_receipt_study_catalog

        hollow_receipt_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v91-final-repair":
        from game_market_intel.storage.postgresql import hollow_repair_study_catalog

        hollow_repair_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v90-language-finals":
        from game_market_intel.storage.postgresql import hollow_final_study_catalog

        hollow_final_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v89-hollow-knight-study":
        from game_market_intel.storage.postgresql import hollow_knight_study_catalog

        hollow_knight_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v88-factorio-study":
        from game_market_intel.storage.postgresql import factorio_study_catalog

        factorio_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v87-corrected-game-study":
        from game_market_intel.storage.postgresql import corrected_game_study_catalog

        corrected_game_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v86-second-game-study":
        from game_market_intel.storage.postgresql import second_game_study_catalog

        second_game_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v85-reader-item-study":
        from game_market_intel.storage.postgresql import reader_row_catalog

        reader_row_catalog.admit_catalog(connection)
    elif profile == "gml-security-v84-reader-final-study":
        from game_market_intel.storage.postgresql import reader_study_catalog

        reader_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v83-saved-quality-study":
        from game_market_intel.storage.postgresql import saved_study_catalog

        saved_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v82-post-review-study":
        from game_market_intel.storage.postgresql import postreview_catalog

        postreview_catalog.admit_catalog(connection)
    elif profile == "gml-security-v81-event-reservation":
        from game_market_intel.storage.postgresql import event_reservation_catalog

        event_reservation_catalog.admit_catalog(connection)
    elif profile == "gml-security-v80-closed-source-fees":
        from game_market_intel.storage.postgresql import closed_web_fee_catalog

        closed_web_fee_catalog.admit_catalog(connection)
    elif profile == "gml-security-v79-late-usage-wait":
        from game_market_intel.storage.postgresql import late_usage_wait_catalog

        late_usage_wait_catalog.admit_catalog(connection)
    elif profile == "gml-security-v78-site-claim-binding":
        from game_market_intel.storage.postgresql import site_claim_catalog

        site_claim_catalog.admit_catalog(connection)
    elif profile == "gml-security-v77-eligible-price-refresh":
        from game_market_intel.storage.postgresql import formal_price_refresh_catalog

        formal_price_refresh_catalog.admit_catalog(connection)
    elif profile == "gml-security-v76-paired-followup":
        from game_market_intel.storage.postgresql import paired_followup_catalog

        paired_followup_catalog.admit_catalog(connection)
    elif profile == "gml-security-v75-price-refresh":
        from game_market_intel.storage.postgresql import price_refresh_catalog

        price_refresh_catalog.admit_catalog(connection)
    elif profile == "gml-security-v74-paired-report-trial":
        from game_market_intel.storage.postgresql import paired_report_catalog

        paired_report_catalog.admit_catalog(connection)
    elif profile == "gml-security-v73-quality-study":
        from game_market_intel.storage.postgresql import quality_study_catalog

        quality_study_catalog.admit_catalog(connection)
    elif profile == "gml-security-v72-market-differences":
        from game_market_intel.storage.postgresql import market_version_catalog

        market_version_catalog.admit_catalog(connection)
    elif profile == "gml-security-v71-request-site-refresh":
        from game_market_intel.storage.postgresql import request_site_catalog

        request_site_catalog.admit_catalog(connection)
    elif profile == "gml-security-v70-verified-official-sites":
        from game_market_intel.storage.postgresql import verified_site_catalog

        verified_site_catalog.admit_catalog(connection)
    elif profile == "gml-security-v69-report-stage-recovery":
        from game_market_intel.storage.postgresql import report_stage_recovery_catalog

        report_stage_recovery_catalog.admit_catalog(connection)
    elif profile == "gml-security-v68-historical-search":
        from game_market_intel.storage.postgresql import historical_search_catalog

        historical_search_catalog.admit_historical_search_catalog(connection)
    elif profile == "gml-security-v67-device-sessions":
        from game_market_intel.storage.postgresql import device_session_catalog

        device_session_catalog.admit_device_session_catalog(connection)
    elif profile == "gml-security-v66-event-source-isolation":
        from game_market_intel.storage.postgresql import event_source_isolation_catalog

        event_source_isolation_catalog.admit_event_source_isolation_catalog(connection)
    elif profile == "gml-security-v65-saved-review-budget":
        from game_market_intel.storage.postgresql import saved_review_budget_catalog

        saved_review_budget_catalog.admit_saved_review_budget_catalog(connection)
    elif profile == "gml-security-v64-saved-event-review":
        from game_market_intel.storage.postgresql import saved_event_review_catalog

        saved_event_review_catalog.admit_saved_event_review_catalog(connection)
    elif profile == "gml-security-v63-event-review-output":
        from game_market_intel.storage.postgresql import event_review_output_catalog

        event_review_output_catalog.admit_event_review_output_catalog(connection)
    elif profile == "gml-security-v62-event-funding":
        from game_market_intel.storage.postgresql import event_funding_catalog

        event_funding_catalog.admit_event_funding_catalog(connection)
    elif profile == "gml-security-v61-site-accounting":
        from game_market_intel.storage.postgresql import site_accounting_catalog

        site_accounting_catalog.admit_site_accounting_catalog(connection)
    elif profile == "gml-security-v60-selected-sites":
        from game_market_intel.storage.postgresql import official_site_catalog

        official_site_catalog.admit_selected_sites_catalog(connection)
    elif profile == "gml-security-v58-model-followup":
        from game_market_intel.storage.postgresql import model_followup_catalog

        model_followup_catalog.admit_followup_catalog(connection)
    elif profile == "gml-security-v57-saved-read-locks":
        from game_market_intel.storage.postgresql import saved_read_lock_catalog

        saved_read_lock_catalog.admit_saved_read_catalog(connection)
    elif profile == "gml-security-v56-password-probe":
        from game_market_intel.storage.postgresql import password_probe_catalog

        password_probe_catalog.admit_password_probe_catalog(connection)
    elif profile == "gml-security-v55-root-wait":
        from game_market_intel.storage.postgresql import root_wait_catalog

        root_wait_catalog.admit_root_wait_catalog(connection)
    elif profile == "gml-security-v54-commercial-regeneration":
        from game_market_intel.storage.postgresql import commercial_regeneration_catalog

        commercial_regeneration_catalog.admit_commercial_regeneration_catalog(
            connection
        )
    elif profile == "gml-security-v53-event-semantics":
        from game_market_intel.storage.postgresql import event_semantic_catalog

        event_semantic_catalog.admit_event_semantic_catalog(connection)
    elif profile == "gml-security-v52-strategic-wait":
        from game_market_intel.storage.postgresql import strategic_wait_catalog

        strategic_wait_catalog.admit_strategic_wait_catalog(connection)
    elif profile == "gml-security-v51-news-recovery":
        from game_market_intel.storage.postgresql import news_recovery_catalog

        news_recovery_catalog.admit_news_recovery_catalog(connection)
    elif profile == "gml-security-v50-wait-verification":
        from game_market_intel.storage.postgresql import wait_verification_catalog

        wait_verification_catalog.admit_wait_verification_catalog(connection)
    elif profile == "gml-security-v49-web-wait":
        from game_market_intel.storage.postgresql import official_web_wait_catalog

        official_web_wait_catalog.admit_web_wait_catalog(connection)
    elif profile == "gml-security-v48-continuing-web":
        from game_market_intel.storage.postgresql import (
            continuing_web_allowance_catalog,
        )

        continuing_web_allowance_catalog.admit_continuing_web_catalog(connection)
    elif profile == "gml-security-v47-official-events":
        from game_market_intel.storage.postgresql.event_product_catalog import (
            admit_event_catalog,
        )

        admit_event_catalog(connection)
    elif profile == "gml-security-v46-commercial-product":
        from game_market_intel.storage.postgresql.commercial_product_catalog import (
            admit_commercial_catalog,
        )

        admit_commercial_catalog(connection)
    elif profile == "gml-security-v45-product-outcomes":
        from game_market_intel.storage.postgresql import product_outcome_catalog

        product_outcome_catalog.admit_product_outcome_catalog(connection)
    elif profile == "gml-security-v44-administration-freshness":
        from game_market_intel.storage.postgresql import (
            administration_freshness_catalog,
        )

        administration_freshness_catalog.admit_freshness_catalog(connection)
    elif profile == "gml-security-v43-news-product":
        from game_market_intel.storage.postgresql.news_product_catalog import (
            admit_news_catalog,
        )

        admit_news_catalog(connection)
    elif profile == "gml-security-v42-durable-artwork":
        from game_market_intel.storage.postgresql import durable_artwork_catalog

        durable_artwork_catalog.admit_artwork_catalog(connection)
    elif profile == "gml-security-v41-historical-risk":
        from game_market_intel.storage.postgresql import historical_risk_catalog

        historical_risk_catalog.admit_historical_risk_catalog(connection)
    elif profile == "gml-security-v40-model-capacity":
        from game_market_intel.storage.postgresql import model_capacity_catalog

        model_capacity_catalog.admit_model_capacity_catalog(connection)
    elif profile == "gml-security-v39-product-queue":
        from game_market_intel.storage.postgresql import product_queue_catalog

        product_queue_catalog.admit_product_queue_catalog(connection)
    elif profile == "gml-security-v38-semantic-validation":
        from game_market_intel.storage.postgresql import semantic_validation_catalog

        semantic_validation_catalog.admit_semantic_validation_catalog(connection)
    elif profile == "gml-security-v37-strategy-timing":
        from game_market_intel.storage.postgresql import strategy_timing_catalog

        strategy_timing_catalog.admit_strategy_timing_catalog(connection)
    elif profile == "gml-security-v36-product-expiry":
        from game_market_intel.storage.postgresql import product_expiry_recovery_catalog

        product_expiry_recovery_catalog.admit_product_expiry_catalog(connection)
    elif profile == "gml-security-v35-ordinary-research":
        from game_market_intel.storage.postgresql.ordinary_research_catalog import (
            admit_ordinary_research_catalog,
        )

        admit_ordinary_research_catalog(connection)
    elif profile == "gml-security-v34-report-custody":
        from game_market_intel.storage.postgresql.report_custody_catalog import (
            admit_report_custody_catalog,
        )

        admit_report_custody_catalog(connection)
    elif profile == "gml-security-v33-automatic-research":
        from game_market_intel.storage.postgresql.automatic_research_catalog import (
            admit_automatic_research_catalog,
        )

        admit_automatic_research_catalog(connection)
    elif profile == "gml-security-v32-competition-product":
        from game_market_intel.storage.postgresql.competition_product_catalog import (
            admit_competition_product_catalog,
        )

        admit_competition_product_catalog(connection)
    elif profile == "gml-security-v31-competition":
        from game_market_intel.storage.postgresql.competition_catalog import (
            admit_competition_catalog,
        )

        admit_competition_catalog(connection)
    elif profile == "gml-security-v30-bound-completion":
        from game_market_intel.storage.postgresql import (
            daily_product_completion_catalog as completion,
        )

        completion.admit_completion_catalog(connection)
    elif profile == "gml-security-v29-administration-notifications":
        from game_market_intel.storage.postgresql import (
            administration_notification_catalog as notifications,
        )

        notifications.admit_notification_catalog(connection)
    elif profile == "gml-security-v28-account-restoration":
        from game_market_intel.storage.postgresql.account_restoration_catalog import (
            admit_restoration_catalog,
        )

        admit_restoration_catalog(connection)
    elif profile == CONTRACT:
        admit_controlled_policy_catalog(connection)
    elif profile == PREDECESSOR:
        admit_administration_catalog(connection)
    else:
        raise ValueError("Administration policy revision is incompatible.")
    return profile
