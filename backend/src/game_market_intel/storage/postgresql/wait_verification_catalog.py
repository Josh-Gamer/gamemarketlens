"""SC50 wait verification; unchanged SC49 objects, grants and retention."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v50-wait-verification"
REVISION = "r6wv0081"
# Freeze only after restricted isolated installation and independent readback.
VERIFICATION_SHA256 = "980eb1a0a2bc790540eb5f92b07d67955d9555baabc4aeaacab3468c6ba53005"
VERIFICATION_COMPACT_SHA256 = (
    "a0b6798971d31f3a6b3cb42e223283d7f1f312457c78fdb85f32519514689fdc"
)


def admit_wait_verification_catalog(connection: Connection) -> None:
    if (
        not VERIFICATION_COMPACT_SHA256
        or catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != VERIFICATION_COMPACT_SHA256
    ):
        raise ValueError("Wait verification catalog is incompatible.")


def admit_supported_web_wait_catalog(connection: Connection) -> None:
    """Admit the exact supported wait version, with no failed-gate fallback."""
    from game_market_intel.storage.postgresql import (
        commercial_regeneration_catalog,
        device_session_catalog,
        event_funding_catalog,
        event_review_output_catalog,
        event_semantic_catalog,
        event_source_isolation_catalog,
        formal_price_refresh_catalog,
        historical_search_catalog,
        market_version_catalog,
        model_followup_catalog,
        news_recovery_catalog,
        official_site_catalog,
        paired_followup_catalog,
        paired_report_catalog,
        password_probe_catalog,
        price_refresh_catalog,
        quality_study_catalog,
        report_stage_recovery_catalog,
        request_site_catalog,
        root_wait_catalog,
        saved_event_review_catalog,
        saved_read_lock_catalog,
        saved_review_budget_catalog,
        site_accounting_catalog,
        site_claim_catalog,
        strategic_wait_catalog,
        verified_site_catalog,
    )
    from game_market_intel.storage.postgresql.official_web_wait_catalog import (
        CONTRACT as PREDECESSOR,
    )
    from game_market_intel.storage.postgresql.official_web_wait_catalog import (
        admit_web_wait_catalog,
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
    elif profile == site_claim_catalog.CONTRACT:
        site_claim_catalog.admit_catalog(connection)
    elif profile == formal_price_refresh_catalog.CONTRACT:
        formal_price_refresh_catalog.admit_catalog(connection)
    elif profile == paired_followup_catalog.CONTRACT:
        paired_followup_catalog.admit_catalog(connection)
    elif profile == price_refresh_catalog.CONTRACT:
        price_refresh_catalog.admit_catalog(connection)
    elif profile == paired_report_catalog.CONTRACT:
        paired_report_catalog.admit_catalog(connection)
    elif profile == quality_study_catalog.CONTRACT:
        quality_study_catalog.admit_catalog(connection)
    elif profile == market_version_catalog.CONTRACT:
        market_version_catalog.admit_catalog(connection)
    elif profile == request_site_catalog.CONTRACT:
        request_site_catalog.admit_catalog(connection)
    elif profile == verified_site_catalog.CONTRACT:
        verified_site_catalog.admit_catalog(connection)
    elif profile == report_stage_recovery_catalog.CONTRACT:
        report_stage_recovery_catalog.admit_catalog(connection)
    elif profile == historical_search_catalog.CONTRACT:
        historical_search_catalog.admit_historical_search_catalog(connection)
    elif profile == device_session_catalog.CONTRACT:
        device_session_catalog.admit_device_session_catalog(connection)
    elif profile == event_source_isolation_catalog.CONTRACT:
        event_source_isolation_catalog.admit_event_source_isolation_catalog(connection)
    elif profile == saved_review_budget_catalog.CONTRACT:
        saved_review_budget_catalog.admit_saved_review_budget_catalog(connection)
    elif profile == saved_event_review_catalog.CONTRACT:
        saved_event_review_catalog.admit_saved_event_review_catalog(connection)
    elif profile == event_review_output_catalog.CONTRACT:
        event_review_output_catalog.admit_event_review_output_catalog(connection)
    elif profile == event_funding_catalog.CONTRACT:
        event_funding_catalog.admit_event_funding_catalog(connection)
    elif profile == site_accounting_catalog.CONTRACT:
        site_accounting_catalog.admit_site_accounting_catalog(connection)
    elif profile == official_site_catalog.CONTRACT:
        official_site_catalog.admit_selected_sites_catalog(connection)
    elif profile == model_followup_catalog.CONTRACT:
        model_followup_catalog.admit_followup_catalog(connection)
    elif profile == saved_read_lock_catalog.CONTRACT:
        saved_read_lock_catalog.admit_saved_read_catalog(connection)
    elif profile == password_probe_catalog.CONTRACT:
        password_probe_catalog.admit_password_probe_catalog(connection)
    elif profile == root_wait_catalog.CONTRACT:
        root_wait_catalog.admit_root_wait_catalog(connection)
    elif profile == commercial_regeneration_catalog.CONTRACT:
        commercial_regeneration_catalog.admit_commercial_regeneration_catalog(
            connection
        )
    elif profile == event_semantic_catalog.CONTRACT:
        event_semantic_catalog.admit_event_semantic_catalog(connection)
    elif profile == strategic_wait_catalog.CONTRACT:
        strategic_wait_catalog.admit_strategic_wait_catalog(connection)
    elif profile == news_recovery_catalog.CONTRACT:
        news_recovery_catalog.admit_news_recovery_catalog(connection)
    elif profile == CONTRACT:
        admit_wait_verification_catalog(connection)
    elif profile == PREDECESSOR:
        admit_web_wait_catalog(connection)
    else:
        raise ValueError("Web accounting wait is unavailable for this catalog.")
