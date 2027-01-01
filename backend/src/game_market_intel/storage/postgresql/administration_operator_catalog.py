"""Exact supported metadata adapter for the existing psycopg operator connection."""

from types import ModuleType

from game_market_intel.storage.postgresql import (
    account_restoration_catalog,
    administration_catalog,
    administration_freshness_catalog,
    administration_notification_catalog,
    automatic_research_catalog,
    commercial_product_catalog,
    commercial_regeneration_catalog,
    competition_catalog,
    competition_product_catalog,
    continuing_web_allowance_catalog,
    controlled_policy_catalog,
    daily_product_completion_catalog,
    device_session_catalog,
    durable_artwork_catalog,
    event_funding_catalog,
    event_product_catalog,
    event_review_output_catalog,
    event_semantic_catalog,
    event_source_isolation_catalog,
    formal_price_refresh_catalog,
    historical_risk_catalog,
    historical_search_catalog,
    market_version_catalog,
    model_capacity_catalog,
    model_followup_catalog,
    news_product_catalog,
    news_recovery_catalog,
    official_site_catalog,
    official_web_wait_catalog,
    ordinary_research_catalog,
    paired_followup_catalog,
    paired_report_catalog,
    password_probe_catalog,
    price_refresh_catalog,
    product_expiry_recovery_catalog,
    product_outcome_catalog,
    product_queue_catalog,
    quality_study_catalog,
    report_custody_catalog,
    report_stage_recovery_catalog,
    request_site_catalog,
    root_wait_catalog,
    saved_event_review_catalog,
    saved_read_lock_catalog,
    saved_review_budget_catalog,
    semantic_validation_catalog,
    site_accounting_catalog,
    site_claim_catalog,
    strategic_wait_catalog,
    strategy_timing_catalog,
    verified_site_catalog,
    wait_verification_catalog,
)
from game_market_intel.storage.postgresql.account_export import Connection
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)


def admit_operator_administration_catalog(
    connection: Connection,
    *,
    controlled: bool = False,
    restoration: bool = False,
    notifications: bool = False,
    completion: bool = False,
    competition: bool = False,
    competition_product: bool = False,
    automatic_research: bool = False,
    report_custody: bool = False,
    ordinary_research: bool = False,
    product_expiry: bool = False,
    strategy_timing: bool = False,
    semantic_validation: bool = False,
    product_queue: bool = False,
    model_capacity: bool = False,
    historical_risk: bool = False,
    durable_artwork: bool = False,
    news_product: bool = False,
    administration_freshness: bool = False,
    product_outcomes: bool = False,
    commercial_product: bool = False,
    official_events: bool = False,
    continuing_web: bool = False,
    web_wait: bool = False,
    wait_verification: bool = False,
    news_recovery: bool = False,
    strategic_wait: bool = False,
    event_semantics: bool = False,
    commercial_regeneration: bool = False,
    root_wait: bool = False,
    password_probe: bool = False,
    saved_read_locks: bool = False,
    model_followup: bool = False,
    selected_sites: bool = False,
    site_accounting: bool = False,
    event_funding: bool = False,
    event_review_output: bool = False,
    saved_event_review: bool = False,
    saved_review_budget: bool = False,
    event_source_isolation: bool = False,
    device_sessions: bool = False,
    historical_search: bool = False,
    report_stage_recovery: bool = False,
    verified_sites: bool = False,
    request_site_refresh: bool = False,
    market_versions: bool = False,
    quality_study: bool = False,
    paired_report: bool = False,
    price_refresh: bool = False,
    followup_study: bool = False,
    eligible_price_refresh: bool = False,
    site_claim_binding: bool = False,
    late_usage_wait: bool = False,
    closed_source_fees: bool = False,
    event_reservation: bool = False,
    postreview_study: bool = False,
    saved_study: bool = False,
    reader_study: bool = False,
    row_study: bool = False,
    game_study: bool = False,
    corrected_game: bool = False,
    factorio: bool = False,
    hollow_knight: bool = False,
    language_finals: bool = False,
    final_repair: bool = False,
    receipt_binding: bool = False,
    traditional_final: bool = False,
    simplified_repair: bool = False,
    traditional_repair: bool = False,
    reviewed_reading: bool = False,
    cohort_study: bool = False,
    valley_review: bool = False,
    valley_redelivery: bool = False,
    valley_pdf_delivery: bool = False,
    valley_quote_review: bool = False,
    returned_quotes: bool = False,
    scoped_finals: bool = False,
    scoped_reading: bool = False,
    remaining_finals: bool = False,
    first_editions: bool = False,
    attribution_finals: bool = False,
    save_feedback: bool = False,
    remaining_editions: bool = False,
    valley_passage_repair: bool = False,
    factorio_synthesis: bool = False,
    factorio_comparison: bool = False,
    qualified_feedback: bool = False,
    literal_feedback: bool = False,
    blind_editions: bool = False,
    after_final: bool = False,
    edition_scope: bool = False,
    prepublication: bool = False,
    reading_history: bool = False,
    closed_reading: bool = False,
    reading_amendment: bool = False,
    reading_continuation: bool = False,
    verified_reading: bool = False,
    reading_recovery: bool = False,
    coverage_editions: bool = False,
    controlled_pairs: bool = False,
    source_checkpoints: bool = False,
    application_lookup: bool = False,
    provider_turns: bool = False,
    search_observation: bool = False,
    product_observation: bool = False,
    provider_intervals: bool = False,
    provider_disposition: bool = False,
    provider_intake: bool = False,
    study_continuation: bool = False,
    cited_custody: bool = False,
    source_review: bool = False,
    transfer: bool = False,
    acquisition: bool = False,
    draft: bool = False,
    recheck: bool = False,
    resume: bool = False,
    revisit: bool = False,
    inventory_transfer: bool = False,
    review_transfer: bool = False,
    key_order: bool = False,
    recheck_transfer: bool = False,
    standing_delivery: bool = False,
    sealed_pair: bool = False,
    lookup_retry: bool = False,
    source_lease: bool = False,
    observer_retry: bool = False,
    comparison_resume: bool = False,
    citation_recovery: bool = False,
    dispatch_recovery: bool = False,
    registered_recovery: bool = False,
    standing_extension: bool = False,
    operator_recovery: bool = False,
    seal_recovery: bool = False,
    third_recovery: bool = False,
    frozen_segments: bool = False,
    independent_panel: bool = False,
    combined_panel: bool = False,
    ordered_panel: bool = False,
    citation_panel: bool = False,
    replacement_panel: bool = False,
    choice_panel: bool = False,
    panel_execution: bool = False,
    panel_recovery: bool = False,
    panel_inline: bool = False,
    panel_blocks: bool = False,
    panel_renewal: bool = False,
    panel_retirement: bool = False,
    standing_followon: bool = False,
    review_preparation: bool = False,
    observation_validity: bool = False,
    standing_final: bool = False,
    standing_continuation: bool = False,
    standing_successor: bool = False,
    standing_resume: bool = False,
    standing_reentry: bool = False,
    standing_return: bool = False,
    position_zero: bool = False,
    standing_tenth: bool = False,
    standing_eleventh: bool = False,
    standing_twelfth: bool = False,
    standing_successions: bool = False,
    standing_expired: bool = False,
    standing_replacement: bool = False,
) -> None:
    catalog: ModuleType
    if (
        sum(
            (
                restoration,
                controlled,
                notifications,
                completion,
                competition,
                competition_product,
                automatic_research,
                report_custody,
                ordinary_research,
                product_expiry,
                strategy_timing,
                semantic_validation,
                product_queue,
                model_capacity,
                historical_risk,
                durable_artwork,
                news_product,
                administration_freshness,
                product_outcomes,
                commercial_product,
                official_events,
                continuing_web,
                web_wait,
                wait_verification,
                news_recovery,
                strategic_wait,
                event_semantics,
                commercial_regeneration,
                root_wait,
                password_probe,
                saved_read_locks,
                model_followup,
                selected_sites,
                site_accounting,
                event_funding,
                event_review_output,
                saved_event_review,
                saved_review_budget,
                event_source_isolation,
                device_sessions,
                historical_search,
                report_stage_recovery,
                verified_sites,
                request_site_refresh,
                market_versions,
                quality_study,
                paired_report,
                price_refresh,
                followup_study,
                eligible_price_refresh,
                site_claim_binding,
                late_usage_wait,
                closed_source_fees,
                event_reservation,
                postreview_study,
                saved_study,
                reader_study,
                row_study,
                game_study,
                corrected_game,
                factorio,
                hollow_knight,
                language_finals,
                final_repair,
                receipt_binding,
                traditional_final,
                simplified_repair,
                traditional_repair,
                reviewed_reading,
                cohort_study,
                valley_review,
                valley_redelivery,
                valley_pdf_delivery,
                valley_quote_review,
                returned_quotes,
                scoped_finals,
                scoped_reading,
                remaining_finals,
                first_editions,
                attribution_finals,
                save_feedback,
                remaining_editions,
                valley_passage_repair,
                factorio_synthesis,
                factorio_comparison,
                qualified_feedback,
                literal_feedback,
                blind_editions,
                after_final,
                edition_scope,
                prepublication,
                reading_history,
                closed_reading,
                reading_amendment,
                reading_continuation,
                verified_reading,
                reading_recovery,
                coverage_editions,
                controlled_pairs,
                source_checkpoints,
                application_lookup,
                provider_turns,
                search_observation,
                product_observation,
                provider_intervals,
                provider_disposition,
                provider_intake,
                study_continuation,
                cited_custody,
                source_review,
                transfer,
                acquisition,
                draft,
                recheck,
                resume,
                revisit,
                inventory_transfer,
                review_transfer,
                key_order,
                recheck_transfer,
                standing_delivery,
                sealed_pair,
                lookup_retry,
                source_lease,
                observer_retry,
                comparison_resume,
                citation_recovery,
                dispatch_recovery,
                registered_recovery,
                standing_extension,
                operator_recovery,
                seal_recovery,
                third_recovery,
                frozen_segments,
                independent_panel,
                combined_panel,
                ordered_panel,
                citation_panel,
                replacement_panel,
                choice_panel,
                panel_execution,
                panel_recovery,
                panel_inline,
                panel_blocks,
                panel_renewal,
                panel_retirement,
                standing_followon,
                review_preparation,
                observation_validity,
                standing_final,
                standing_continuation,
                standing_successor,
                standing_resume,
                standing_reentry,
                standing_return,
                position_zero,
                standing_tenth,
                standing_eleventh,
                standing_twelfth,
                standing_successions,
                standing_expired,
                standing_replacement,
            )
        )
        > 1
    ):
        raise ValueError("Administration operator revision is ambiguous.")
    if dispatch_recovery:
        from game_market_intel.storage.postgresql import dispatch_recovery_catalog

        catalog = dispatch_recovery_catalog
        expected = dispatch_recovery_catalog.FULL_SHA256
    elif registered_recovery:
        from game_market_intel.storage.postgresql import registered_recovery_catalog

        catalog = registered_recovery_catalog
        expected = registered_recovery_catalog.FULL_SHA256
    elif standing_extension:
        from game_market_intel.storage.postgresql import standing_extension_catalog

        catalog = standing_extension_catalog
        expected = standing_extension_catalog.FULL_SHA256
    elif operator_recovery:
        from game_market_intel.storage.postgresql import operator_recovery_catalog

        catalog = operator_recovery_catalog
        expected = operator_recovery_catalog.FULL_SHA256
    elif seal_recovery:
        from game_market_intel.storage.postgresql import seal_recovery_catalog

        catalog = seal_recovery_catalog
        expected = seal_recovery_catalog.FULL_SHA256
    elif third_recovery:
        from game_market_intel.storage.postgresql import third_recovery_catalog

        catalog = third_recovery_catalog
        expected = third_recovery_catalog.FULL_SHA256
    elif frozen_segments:
        from game_market_intel.storage.postgresql import frozen_segments_catalog

        catalog = frozen_segments_catalog
        expected = frozen_segments_catalog.FULL_SHA256
    elif independent_panel:
        from game_market_intel.storage.postgresql import independent_panel_catalog

        catalog = independent_panel_catalog
        expected = independent_panel_catalog.FULL_SHA256
    elif combined_panel:
        from game_market_intel.storage.postgresql import combined_panel_catalog

        catalog = combined_panel_catalog
        expected = combined_panel_catalog.FULL_SHA256
    elif ordered_panel:
        from game_market_intel.storage.postgresql import ordered_panel_catalog

        catalog = ordered_panel_catalog
        expected = ordered_panel_catalog.FULL_SHA256
    elif citation_panel:
        from game_market_intel.storage.postgresql import citation_panel_catalog

        catalog = citation_panel_catalog
        expected = citation_panel_catalog.FULL_SHA256
    elif replacement_panel:
        from game_market_intel.storage.postgresql import replacement_panel_catalog

        catalog = replacement_panel_catalog
        expected = replacement_panel_catalog.FULL_SHA256
    elif choice_panel:
        from game_market_intel.storage.postgresql import choice_panel_catalog

        catalog = choice_panel_catalog
        expected = choice_panel_catalog.FULL_SHA256
    elif panel_execution:
        from game_market_intel.storage.postgresql import panel_execution_catalog

        catalog = panel_execution_catalog
        expected = panel_execution_catalog.FULL_SHA256
    elif panel_recovery:
        from game_market_intel.storage.postgresql import panel_recovery_catalog

        catalog = panel_recovery_catalog
        expected = panel_recovery_catalog.FULL_SHA256
    elif panel_inline:
        from game_market_intel.storage.postgresql import panel_inline_catalog

        catalog = panel_inline_catalog
        expected = panel_inline_catalog.FULL_SHA256
    elif panel_blocks:
        from game_market_intel.storage.postgresql import panel_blocks_catalog

        catalog = panel_blocks_catalog
        expected = panel_blocks_catalog.FULL_SHA256
    elif panel_renewal:
        from game_market_intel.storage.postgresql import panel_renewal_catalog

        catalog = panel_renewal_catalog
        expected = panel_renewal_catalog.FULL_SHA256
    elif panel_retirement:
        from game_market_intel.storage.postgresql import panel_retirement_catalog

        catalog = panel_retirement_catalog
        expected = panel_retirement_catalog.FULL_SHA256
    elif standing_followon:
        from game_market_intel.storage.postgresql import standing_followon_catalog

        catalog = standing_followon_catalog
        expected = standing_followon_catalog.FULL_SHA256
    elif review_preparation:
        from game_market_intel.storage.postgresql import review_preparation_catalog

        catalog = review_preparation_catalog
        expected = review_preparation_catalog.FULL_SHA256
    elif observation_validity:
        from game_market_intel.storage.postgresql import observation_validity_catalog

        catalog = observation_validity_catalog
        expected = observation_validity_catalog.FULL_SHA256
    elif standing_final:
        from game_market_intel.storage.postgresql import standing_final_catalog

        catalog = standing_final_catalog
        expected = standing_final_catalog.FULL_SHA256
    elif standing_continuation:
        from game_market_intel.storage.postgresql import standing_continuation_catalog

        catalog = standing_continuation_catalog
        expected = standing_continuation_catalog.FULL_SHA256
    elif standing_successor:
        from game_market_intel.storage.postgresql import standing_successor_catalog

        catalog = standing_successor_catalog
        expected = standing_successor_catalog.FULL_SHA256
    elif standing_resume:
        from game_market_intel.storage.postgresql import standing_resume_catalog

        catalog = standing_resume_catalog
        expected = standing_resume_catalog.FULL_SHA256
    elif standing_reentry:
        from game_market_intel.storage.postgresql import standing_reentry_catalog

        catalog = standing_reentry_catalog
        expected = standing_reentry_catalog.FULL_SHA256
    elif standing_return:
        from game_market_intel.storage.postgresql import standing_return_catalog

        catalog = standing_return_catalog
        expected = standing_return_catalog.FULL_SHA256
    elif position_zero:
        from game_market_intel.storage.postgresql import position_zero_catalog

        catalog = position_zero_catalog
        expected = position_zero_catalog.measurements(connection).full
    elif standing_tenth:
        from game_market_intel.storage.postgresql import standing_tenth_catalog

        catalog = standing_tenth_catalog
        expected = standing_tenth_catalog.measurements(connection).full
    elif standing_eleventh:
        from game_market_intel.storage.postgresql import standing_eleventh_catalog

        catalog = standing_eleventh_catalog
        expected = standing_eleventh_catalog.measurements(connection).full
    elif standing_twelfth:
        from game_market_intel.storage.postgresql import standing_twelfth_catalog

        catalog = standing_twelfth_catalog
        expected = standing_twelfth_catalog.measurements(connection).full
    elif standing_successions:
        from game_market_intel.storage.postgresql import standing_successions_catalog

        catalog = standing_successions_catalog
        expected = standing_successions_catalog.measurements(connection).full
    elif standing_expired:
        from game_market_intel.storage.postgresql import standing_expired_catalog

        catalog = standing_expired_catalog
        expected = standing_expired_catalog.measurements(connection).full
    elif standing_replacement:
        from game_market_intel.storage.postgresql import standing_replacement_catalog

        catalog = standing_replacement_catalog
        expected = standing_replacement_catalog.measurements(connection).full
    elif citation_recovery:
        from game_market_intel.storage.postgresql import citation_recovery_catalog

        catalog = citation_recovery_catalog
        expected = citation_recovery_catalog.FULL_SHA256
    elif comparison_resume:
        from game_market_intel.storage.postgresql import comparison_resume_catalog

        catalog = comparison_resume_catalog
        expected = comparison_resume_catalog.FULL_SHA256
    elif observer_retry:
        from game_market_intel.storage.postgresql import observer_retry_catalog

        catalog = observer_retry_catalog
        expected = observer_retry_catalog.FULL_SHA256
    elif source_lease:
        from game_market_intel.storage.postgresql import source_lease_catalog

        catalog = source_lease_catalog
        expected = source_lease_catalog.FULL_SHA256
    elif lookup_retry:
        from game_market_intel.storage.postgresql import lookup_retry_catalog

        catalog = lookup_retry_catalog
        expected = lookup_retry_catalog.FULL_SHA256
    elif sealed_pair:
        from game_market_intel.storage.postgresql import sealed_pair_catalog

        catalog = sealed_pair_catalog
        expected = sealed_pair_catalog.FULL_SHA256
    elif standing_delivery:
        from game_market_intel.storage.postgresql import standing_delivery_catalog

        catalog = standing_delivery_catalog
        expected = standing_delivery_catalog.FULL_SHA256
    elif recheck_transfer:
        from game_market_intel.storage.postgresql import recheck_transfer_catalog

        catalog = recheck_transfer_catalog
        expected = recheck_transfer_catalog.FULL_SHA256
    elif key_order:
        from game_market_intel.storage.postgresql import key_order_catalog

        catalog = key_order_catalog
        expected = key_order_catalog.FULL_SHA256
    elif review_transfer:
        from game_market_intel.storage.postgresql import review_transfer_catalog

        catalog = review_transfer_catalog
        expected = review_transfer_catalog.FULL_SHA256
    elif inventory_transfer:
        from game_market_intel.storage.postgresql import inventory_transfer_catalog

        catalog = inventory_transfer_catalog
        expected = inventory_transfer_catalog.FULL_SHA256
    elif revisit:
        from game_market_intel.storage.postgresql import revisit_catalog

        catalog = revisit_catalog
        expected = revisit_catalog.FULL_SHA256
    elif resume:
        from game_market_intel.storage.postgresql import resume_catalog

        catalog = resume_catalog
        expected = resume_catalog.FULL_SHA256
    elif recheck:
        from game_market_intel.storage.postgresql import recheck_catalog

        catalog = recheck_catalog
        expected = recheck_catalog.FULL_SHA256
    elif draft:
        from game_market_intel.storage.postgresql import draft_catalog

        catalog = draft_catalog
        expected = draft_catalog.FULL_SHA256
    elif acquisition:
        from game_market_intel.storage.postgresql import acquisition_catalog

        catalog = acquisition_catalog
        expected = acquisition_catalog.FULL_SHA256
    elif transfer:
        from game_market_intel.storage.postgresql import transfer_catalog

        catalog = transfer_catalog
        expected = transfer_catalog.FULL_SHA256
    elif source_review:
        from game_market_intel.storage.postgresql import reviewed_catalog

        catalog = reviewed_catalog
        expected = reviewed_catalog.FULL_SHA256
    elif cited_custody:
        from game_market_intel.storage.postgresql import cited_catalog

        catalog = cited_catalog
        expected = cited_catalog.FULL_SHA256
    elif study_continuation:
        from game_market_intel.storage.postgresql import continuation_catalog

        catalog = continuation_catalog
        expected = continuation_catalog.FULL_SHA256
    elif provider_intake:
        from game_market_intel.storage.postgresql import intake_catalog

        catalog = intake_catalog
        expected = intake_catalog.FULL_SHA256
    elif provider_disposition:
        from game_market_intel.storage.postgresql import disposition_catalog

        catalog = disposition_catalog
        expected = disposition_catalog.FULL_SHA256
    elif provider_intervals:
        from game_market_intel.storage.postgresql import standing_catalog

        catalog = standing_catalog
        expected = standing_catalog.FULL_SHA256
    elif product_observation:
        from game_market_intel.storage.postgresql import product_observation_catalog

        catalog = product_observation_catalog
        expected = product_observation_catalog.FULL_SHA256
    elif search_observation:
        from game_market_intel.storage.postgresql import search_catalog

        catalog = search_catalog
        expected = search_catalog.FULL_SHA256
    elif provider_turns:
        from game_market_intel.storage.postgresql import provider_catalog

        catalog = provider_catalog
        expected = provider_catalog.FULL_SHA256
    elif application_lookup:
        from game_market_intel.storage.postgresql import lookup_catalog

        catalog = lookup_catalog
        expected = lookup_catalog.FULL_SHA256
    elif source_checkpoints:
        from game_market_intel.storage.postgresql import source_checkpoint_catalog

        catalog = source_checkpoint_catalog
        expected = source_checkpoint_catalog.FULL_SHA256
    elif controlled_pairs:
        from game_market_intel.storage.postgresql import evaluation_catalog

        catalog = evaluation_catalog
        expected = evaluation_catalog.FULL_SHA256
    elif coverage_editions:
        from game_market_intel.storage.postgresql import coverage_editions_catalog

        catalog = coverage_editions_catalog
        expected = coverage_editions_catalog.FULL_SHA256
    elif reading_recovery:
        from game_market_intel.storage.postgresql import reading_recovery_catalog

        catalog = reading_recovery_catalog
        expected = reading_recovery_catalog.FULL_SHA256
    elif verified_reading:
        from game_market_intel.storage.postgresql import verified_reading_catalog

        catalog = verified_reading_catalog
        expected = verified_reading_catalog.FULL_SHA256
    elif reading_continuation:
        from game_market_intel.storage.postgresql import reading_continuation_catalog

        catalog = reading_continuation_catalog
        expected = reading_continuation_catalog.FULL_SHA256
    elif reading_amendment:
        from game_market_intel.storage.postgresql import saved_reading_amendment_catalog

        catalog = saved_reading_amendment_catalog
        expected = saved_reading_amendment_catalog.FULL_SHA256
    elif closed_reading:
        from game_market_intel.storage.postgresql import closed_edition_reading_catalog

        catalog = closed_edition_reading_catalog
        expected = closed_edition_reading_catalog.FULL_SHA256
    elif reading_history:
        from game_market_intel.storage.postgresql import prepublication_history_catalog

        catalog = prepublication_history_catalog
        expected = prepublication_history_catalog.FULL_SHA256
    elif prepublication:
        from game_market_intel.storage.postgresql import prepublication_catalog

        catalog = prepublication_catalog
        expected = prepublication_catalog.FULL_SHA256
    elif edition_scope:
        from game_market_intel.storage.postgresql import edition_scope_catalog

        catalog = edition_scope_catalog
        expected = edition_scope_catalog.FULL_SHA256
    elif after_final:
        from game_market_intel.storage.postgresql import after_final_catalog

        catalog = after_final_catalog
        expected = after_final_catalog.FULL_SHA256
    elif blind_editions:
        from game_market_intel.storage.postgresql import blind_editions_catalog

        catalog = blind_editions_catalog
        expected = blind_editions_catalog.FULL_SHA256
    elif literal_feedback:
        from game_market_intel.storage.postgresql import literal_feedback_catalog

        catalog = literal_feedback_catalog
        expected = literal_feedback_catalog.FULL_SHA256
    elif qualified_feedback:
        from game_market_intel.storage.postgresql import qualified_feedback_catalog

        catalog = qualified_feedback_catalog
        expected = qualified_feedback_catalog.FULL_SHA256
    elif factorio_comparison:
        from game_market_intel.storage.postgresql import factorio_comparison_catalog

        catalog = factorio_comparison_catalog
        expected = factorio_comparison_catalog.FULL_SHA256
    elif factorio_synthesis:
        from game_market_intel.storage.postgresql import factorio_synthesis_catalog

        catalog = factorio_synthesis_catalog
        expected = factorio_synthesis_catalog.FULL_SHA256
    elif valley_passage_repair:
        from game_market_intel.storage.postgresql import valley_passage_repair_catalog

        catalog = valley_passage_repair_catalog
        expected = valley_passage_repair_catalog.FULL_SHA256
    elif remaining_editions:
        from game_market_intel.storage.postgresql import remaining_editions_catalog

        catalog = remaining_editions_catalog
        expected = remaining_editions_catalog.FULL_SHA256
    elif save_feedback:
        from game_market_intel.storage.postgresql import save_feedback_catalog

        catalog = save_feedback_catalog
        expected = save_feedback_catalog.FULL_SHA256
    elif attribution_finals:
        from game_market_intel.storage.postgresql import attribution_finals_catalog

        catalog = attribution_finals_catalog
        expected = attribution_finals_catalog.FULL_SHA256
    elif first_editions:
        from game_market_intel.storage.postgresql import first_editions_catalog

        catalog = first_editions_catalog
        expected = first_editions_catalog.FULL_SHA256
    elif remaining_finals:
        from game_market_intel.storage.postgresql import remaining_finals_catalog

        catalog = remaining_finals_catalog
        expected = remaining_finals_catalog.FULL_SHA256
    elif scoped_reading:
        from game_market_intel.storage.postgresql import scoped_reading_catalog

        catalog = scoped_reading_catalog
        expected = scoped_reading_catalog.FULL_SHA256
    elif scoped_finals:
        from game_market_intel.storage.postgresql import scoped_final_catalog

        catalog = scoped_final_catalog
        expected = scoped_final_catalog.FULL_SHA256
    elif returned_quotes:
        from game_market_intel.storage.postgresql import valley_returned_catalog

        catalog = valley_returned_catalog
        expected = valley_returned_catalog.FULL_SHA256
    elif valley_quote_review:
        from game_market_intel.storage.postgresql import valley_quote_review_catalog

        catalog = valley_quote_review_catalog
        expected = valley_quote_review_catalog.FULL_SHA256
    elif valley_pdf_delivery:
        from game_market_intel.storage.postgresql import valley_pdf_delivery_catalog

        catalog = valley_pdf_delivery_catalog
        expected = valley_pdf_delivery_catalog.FULL_SHA256
    elif valley_redelivery:
        from game_market_intel.storage.postgresql import valley_redelivery_catalog

        catalog = valley_redelivery_catalog
        expected = valley_redelivery_catalog.FULL_SHA256
    elif valley_review:
        from game_market_intel.storage.postgresql import valley_review_catalog

        catalog = valley_review_catalog
        expected = valley_review_catalog.FULL_SHA256
    elif cohort_study:
        from game_market_intel.storage.postgresql import cohort_study_catalog

        catalog = cohort_study_catalog
        expected = cohort_study_catalog.FULL_SHA256
    elif reviewed_reading:
        from game_market_intel.storage.postgresql import reviewed_reading_catalog

        catalog = reviewed_reading_catalog
        expected = reviewed_reading_catalog.FULL_SHA256
    elif traditional_repair:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            traditional_repair_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = traditional_repair_catalog.FULL_SHA256
    elif simplified_repair:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            hollow_simplified_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = hollow_simplified_study_catalog.FULL_SHA256
    elif traditional_final:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            hollow_traditional_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = hollow_traditional_study_catalog.FULL_SHA256
    elif receipt_binding:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            hollow_receipt_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = hollow_receipt_study_catalog.FULL_SHA256
    elif final_repair:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            hollow_repair_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = hollow_repair_study_catalog.FULL_SHA256
    elif language_finals:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            hollow_final_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = hollow_final_study_catalog.FULL_SHA256
    elif hollow_knight:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            hollow_knight_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = hollow_knight_study_catalog.FULL_SHA256
    elif factorio:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            factorio_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = factorio_study_catalog.FULL_SHA256
    elif corrected_game:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            corrected_game_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = corrected_game_study_catalog.FULL_SHA256
    elif game_study:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            second_game_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = second_game_study_catalog.FULL_SHA256
    elif row_study:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            reader_row_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = reader_row_catalog.FULL_SHA256
    elif reader_study:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            reader_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = reader_study_catalog.FULL_SHA256
    elif saved_study:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            saved_study_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = saved_study_catalog.FULL_SHA256
    elif postreview_study:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            postreview_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = postreview_catalog.FULL_SHA256
    elif event_reservation:
        from game_market_intel.storage.postgresql import (
            closed_web_fee_catalog,
            event_reservation_catalog,
        )

        catalog = closed_web_fee_catalog
        expected = event_reservation_catalog.FULL_SHA256
    elif closed_source_fees:
        from game_market_intel.storage.postgresql import closed_web_fee_catalog

        catalog = closed_web_fee_catalog
        expected = closed_web_fee_catalog.FULL_SHA256
    elif late_usage_wait:
        from game_market_intel.storage.postgresql import late_usage_wait_catalog

        catalog = formal_price_refresh_catalog
        expected = late_usage_wait_catalog.FULL_SHA256
    elif site_claim_binding:
        catalog = formal_price_refresh_catalog
        expected = site_claim_catalog.FULL_SHA256
    elif eligible_price_refresh:
        catalog = formal_price_refresh_catalog
        expected = formal_price_refresh_catalog.FULL_SHA256
    elif followup_study:
        catalog = paired_followup_catalog
        expected = paired_followup_catalog.FULL_SHA256
    elif price_refresh:
        catalog = price_refresh_catalog
        expected = price_refresh_catalog.FULL_SHA256
    elif paired_report:
        catalog = paired_report_catalog
        expected = paired_report_catalog.FULL_SHA256
    elif quality_study:
        catalog = quality_study_catalog
        expected = quality_study_catalog.FULL_SHA256
    elif market_versions:
        catalog = market_version_catalog
        expected = market_version_catalog.FULL_SHA256
    elif request_site_refresh:
        catalog = request_site_catalog
        expected = request_site_catalog.FULL_SHA256
    elif verified_sites:
        catalog = report_stage_recovery_catalog
        expected = verified_site_catalog.FULL_SHA256
    elif report_stage_recovery:
        catalog = report_stage_recovery_catalog
        expected = report_stage_recovery_catalog.FULL_SHA256
    elif historical_search:
        catalog = device_session_catalog
        expected = historical_search_catalog.FULL_SHA256
    elif device_sessions:
        catalog = device_session_catalog
        expected = device_session_catalog.FULL_SHA256
    elif event_source_isolation:
        catalog = saved_event_review_catalog
        expected = event_source_isolation_catalog.FULL_SHA256
    elif saved_review_budget:
        catalog = saved_event_review_catalog
        expected = saved_review_budget_catalog.FULL_SHA256
    elif saved_event_review:
        catalog = saved_event_review_catalog
        expected = saved_event_review_catalog.FULL_SHA256
    elif event_review_output:
        catalog = official_web_wait_catalog
        expected = event_review_output_catalog.OUTPUT_SHA256
    elif event_funding:
        catalog = official_web_wait_catalog
        expected = event_funding_catalog.FUNDING_SHA256
    elif site_accounting:
        catalog = official_web_wait_catalog
        expected = site_accounting_catalog.ACCOUNTING_SHA256
    elif selected_sites:
        catalog = official_web_wait_catalog
        expected = official_site_catalog.SELECTED_SITES_SHA256
    elif model_followup:
        catalog = official_web_wait_catalog
        expected = model_followup_catalog.FOLLOWUP_SHA256
    elif saved_read_locks:
        catalog = official_web_wait_catalog
        expected = saved_read_lock_catalog.SAVED_READ_SHA256
    elif password_probe:
        catalog = official_web_wait_catalog
        expected = password_probe_catalog.PASSWORD_PROBE_SHA256
    elif root_wait:
        catalog = official_web_wait_catalog
        expected = root_wait_catalog.ROOT_WAIT_SHA256
    elif commercial_regeneration:
        catalog = official_web_wait_catalog
        expected = commercial_regeneration_catalog.REGENERATION_SHA256
    elif event_semantics:
        catalog = official_web_wait_catalog
        expected = event_semantic_catalog.SEMANTIC_SHA256
    elif strategic_wait:
        catalog = official_web_wait_catalog
        expected = strategic_wait_catalog.WAIT_SHA256
    elif news_recovery:
        catalog = official_web_wait_catalog
        expected = news_recovery_catalog.RECOVERY_SHA256
    elif wait_verification:
        catalog = official_web_wait_catalog
        expected = wait_verification_catalog.VERIFICATION_SHA256
    elif web_wait:
        catalog = official_web_wait_catalog
        expected = official_web_wait_catalog.WAIT_SHA256
    elif continuing_web:
        catalog = event_product_catalog
        expected = continuing_web_allowance_catalog.CONTINUING_SHA256
    elif official_events:
        catalog = event_product_catalog
        expected = event_product_catalog.EVENT_SHA256
    elif commercial_product:
        catalog = commercial_product_catalog
        expected = commercial_product_catalog.COMMERCIAL_SHA256
    elif product_outcomes:
        catalog = product_outcome_catalog
        expected = product_outcome_catalog.PRODUCT_OUTCOME_SHA256
    elif administration_freshness:
        catalog = administration_freshness_catalog
        expected = administration_freshness_catalog.FRESHNESS_SHA256
    elif news_product:
        catalog = news_product_catalog
        expected = news_product_catalog.NEWS_SHA256
    elif durable_artwork:
        catalog = durable_artwork_catalog
        expected = durable_artwork_catalog.ARTWORK_SHA256
    elif historical_risk:
        catalog = historical_risk_catalog
        expected = historical_risk_catalog.HISTORICAL_RISK_SHA256
    elif model_capacity:
        catalog = product_queue_catalog
        expected = model_capacity_catalog.MODEL_CAPACITY_SHA256
    elif product_queue:
        catalog = product_queue_catalog
        expected = product_queue_catalog.PRODUCT_QUEUE_SHA256
    elif semantic_validation:
        catalog = semantic_validation_catalog
        expected = semantic_validation_catalog.SEMANTIC_VALIDATION_SHA256
    elif strategy_timing:
        catalog = strategy_timing_catalog
        expected = strategy_timing_catalog.STRATEGY_TIMING_SHA256
    elif product_expiry:
        catalog = product_expiry_recovery_catalog
        expected = product_expiry_recovery_catalog.PRODUCT_EXPIRY_SHA256
    elif ordinary_research:
        catalog = ordinary_research_catalog
        expected = ordinary_research_catalog.ORDINARY_RESEARCH_SHA256
    elif report_custody:
        catalog = report_custody_catalog
        expected = report_custody_catalog.REPORT_CUSTODY_SHA256
    elif automatic_research:
        catalog = automatic_research_catalog
        expected = automatic_research_catalog.AUTOMATIC_RESEARCH_SHA256
    elif competition_product:
        catalog = competition_product_catalog
        expected = competition_product_catalog.COMPETITION_PRODUCT_SHA256
    elif competition:
        catalog = competition_catalog
        expected = competition_catalog.COMPETITION_SHA256
    elif completion:
        catalog = daily_product_completion_catalog
        expected = daily_product_completion_catalog.COMPLETION_SHA256
    elif notifications:
        catalog = administration_notification_catalog
        expected = administration_notification_catalog.NOTIFICATIONS_SHA256
    elif restoration:
        catalog = account_restoration_catalog
        expected = account_restoration_catalog.RESTORATION_SHA256
    elif controlled:
        catalog = controlled_policy_catalog
        expected = controlled_policy_catalog.CONTROLLED_POLICY_SHA256
    else:
        catalog = administration_catalog
        expected = administration_catalog.ADMINISTRATION_SHA256
    relations = [
        list(row.values())
        for row in connection.execute(catalog.RELATIONS_SQL).fetchall()
    ]
    functions = [
        row["proname"]
        for row in connection.execute(catalog.FUNCTION_NAMES_SQL).fetchall()
    ]
    statement = catalog.CATALOG_SQL.replace(":tables", "%(tables)s").replace(
        ":functions", "%(functions)s"
    )
    row = connection.execute(
        statement,
        {
            "tables": [name for name, kind in relations if kind != "i"],
            "functions": functions,
        },
    ).fetchone()
    extra = connection.execute(catalog.EXTRA_TYPES_SQL).fetchone()
    if row is None or extra is None:
        raise ValueError("Administration operator catalog is unavailable.")
    snapshot = {
        "relations": relations,
        "schema": [
            list(row.values())
            for row in connection.execute(catalog.SCHEMA_SQL).fetchall()
        ],
        "extra_types": next(iter(extra.values())),
        "catalog": next(iter(row.values())),
        "triggers": [
            list(row.values())
            for row in connection.execute(catalog.TRIGGERS_SQL).fetchall()
        ],
    }
    if not expected or catalog_fingerprint(snapshot) != expected:
        raise ValueError("Administration operator catalog is incompatible.")
