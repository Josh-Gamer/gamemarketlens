"""Exact admitted catalogs compose capabilities without extending admission."""

from __future__ import annotations

from unittest.mock import Mock

import pytest

from game_market_intel.api.bff_application_capabilities import application_capabilities
from game_market_intel.storage.postgresql.security_contract import (
    LEGACY_PROFILES,
    SECURITY_PROFILES,
)


def test_every_admitted_catalog_resolves_without_granting_future_capabilities() -> None:
    profiles = LEGACY_PROFILES | SECURITY_PROFILES
    assert len(profiles) == 203
    latest_recovery = "gml-security-v58-model-followup"
    latest_sites = "gml-security-v60-selected-sites"
    accounting = "gml-security-v61-site-accounting"
    funding = "gml-security-v62-event-funding"
    assert application_capabilities(funding) == application_capabilities(accounting)
    isolation = "gml-security-v66-event-source-isolation"
    device = "gml-security-v67-device-sessions"
    historical = "gml-security-v68-historical-search"
    recovery = "gml-security-v69-report-stage-recovery"
    verified = "gml-security-v70-verified-official-sites"
    refresh = "gml-security-v71-request-site-refresh"
    market = "gml-security-v72-market-differences"
    study = "gml-security-v73-quality-study"
    paired = "gml-security-v74-paired-report-trial"
    price = "gml-security-v75-price-refresh"
    followup = "gml-security-v76-paired-followup"
    eligible_price = "gml-security-v77-eligible-price-refresh"
    site_claim = "gml-security-v78-site-claim-binding"
    late_usage = "gml-security-v79-late-usage-wait"
    closed_fees = "gml-security-v80-closed-source-fees"
    event_reservation = "gml-security-v81-event-reservation"
    postreview_study = "gml-security-v82-post-review-study"
    saved_study = "gml-security-v83-saved-quality-study"
    reader_study = "gml-security-v84-reader-final-study"
    row_study = "gml-security-v85-reader-item-study"
    second_game = "gml-security-v86-second-game-study"
    corrected = "gml-security-v87-corrected-game-study"
    factorio = "gml-security-v88-factorio-study"
    hollow = "gml-security-v89-hollow-knight-study"
    finals = "gml-security-v90-language-finals"
    repair = "gml-security-v91-final-repair"
    bound = "gml-security-v92-receipt-binding"
    independent = "gml-security-v93-traditional-final"
    simplified = "gml-security-v94-simplified-repair"
    traditional_repair = "gml-security-v95-traditional-repair"
    reviewed_reading = "gml-security-v96-reviewed-reading"
    cohort_study = "gml-security-v97-cohort-study"
    valley = "gml-security-v98-valley-review"
    redelivery = "gml-security-v99-valley-redelivery"
    pdf_delivery = "gml-security-v100-valley-pdf-delivery"
    quotes = "gml-security-v101-valley-quote-review"
    returned = "gml-security-v102-returned-steam-readings"
    scoped = "gml-security-v103-scoped-language-finals"
    reading = "gml-security-v104-scoped-reading"
    finals_profile = "gml-security-v105-remaining-language-finals"
    first_editions = "gml-security-v106-first-editions"
    attribution = "gml-security-v107-attribution-finals"
    save_feedback = "gml-security-v108-save-feedback-final"
    assert application_capabilities(save_feedback) == (
        application_capabilities(attribution) | {"save_feedback"}
    )
    remaining_editions = "gml-security-v109-remaining-editions"
    assert application_capabilities(remaining_editions) == (
        application_capabilities(save_feedback) | {"remaining_editions"}
    )
    valley_passage_repair = "gml-security-v110-valley-passage-repair"
    assert application_capabilities(valley_passage_repair) == (
        application_capabilities(remaining_editions) | {"valley_passage_repair"}
    )
    factorio_synthesis = "gml-security-v111-factorio-synthesis"
    assert application_capabilities(factorio_synthesis) == (
        application_capabilities(valley_passage_repair) | {"factorio_synthesis"}
    )
    factorio_comparison = "gml-security-v112-factorio-comparison"
    assert application_capabilities(factorio_comparison) == (
        application_capabilities(factorio_synthesis) | {"factorio_comparison"}
    )
    qualified_feedback = "gml-security-v113-qualified-feedback"
    literal_feedback = "gml-security-v114-literal-feedback"
    blind_editions = "gml-security-v115-blind-editions"
    after_final = "gml-security-v116-after-final"
    assert application_capabilities(after_final) == (
        application_capabilities(blind_editions) | {"after_final"}
    )
    edition_scope = "gml-security-v117-edition-scope"
    prepublication = "gml-security-v118-first-delivery"
    reading_history = "gml-security-v119-reading-history"
    assert reading_history in profiles
    assert application_capabilities(reading_history) == application_capabilities(
        prepublication
    )
    # The successor changes the validated receipt projection only. Its entire
    # public capability set is checked against the predecessor above.
    closed_reading = "gml-security-v120-closed-edition-reading"
    assert closed_reading in profiles
    assert application_capabilities(closed_reading) == application_capabilities(
        reading_history
    )
    amendment = "gml-security-v121-saved-reading-amendment"
    assert amendment in profiles
    assert application_capabilities(amendment) == (
        application_capabilities(closed_reading) | {"saved_reading_amendment"}
    )
    continuation = "gml-security-v122-reading-continuation"
    assert continuation in profiles
    assert application_capabilities(continuation) == (
        application_capabilities(amendment) | {"reading_continuation"}
    )
    bound_pair = "gml-security-v123-verified-reading"
    assert bound_pair in profiles
    assert application_capabilities(bound_pair) == (
        application_capabilities(continuation) | {"verified_reading"}
    )
    recovery_pair = "gml-security-v124-reading-recovery"
    coverage_pair = "gml-security-v125-coverage-editions"
    controlled = "gml-security-v126-controlled-pairs"
    resumable = "gml-security-v127-source-checkpoints"
    lookup = "gml-security-v128-application-lookup"
    assert lookup in profiles
    assert application_capabilities(lookup) == (
        application_capabilities(resumable) | {"application_lookup"}
    )
    reviewed = "gml-security-v129-provider-turns"
    observed = "gml-security-v130-search-observation"
    product = "gml-security-v131-product-observation"
    standing = "gml-security-v132-provider-intervals"
    assert reviewed in profiles and observed in profiles
    assert product in profiles
    assert standing in profiles
    disposition = "gml-security-v133-provider-disposition"
    assert disposition in profiles
    intake = "gml-security-v134-provider-intake"
    assert intake in profiles
    successor = "gml-security-v135-study-continuation"
    cited = "gml-security-v136-cited-custody"
    assert cited in profiles and application_capabilities(
        cited
    ) == application_capabilities(successor)
    source_review = "gml-security-v137-source-review"
    transfer = "gml-security-v138-study-transfer"
    acquisition = "gml-security-v139-acquisition-lease"
    draft = "gml-security-v140-retained-draft"
    recheck = "gml-security-v141-draft-recheck"
    resume = "gml-security-v142-review-resume"
    revisit = "gml-security-v143-review-revisit"
    assert revisit in profiles and application_capabilities(
        revisit
    ) == application_capabilities(resume)
    inventory = "gml-security-v144-inventory-transfer"
    assert inventory in profiles and application_capabilities(
        inventory
    ) == application_capabilities(revisit)
    review_transfer = "gml-security-v145-review-transfer"
    assert review_transfer in profiles and application_capabilities(
        review_transfer
    ) == application_capabilities(inventory)
    key_order = "gml-security-v146-key-order"
    assert key_order in profiles and application_capabilities(
        key_order
    ) == application_capabilities(review_transfer)
    scoped_review = "gml-security-v147-scoped-review"
    assert scoped_review in profiles and application_capabilities(
        scoped_review
    ) == application_capabilities(key_order)
    delivery = "gml-security-v148-client-delivery"
    assert delivery in profiles and application_capabilities(
        delivery
    ) == application_capabilities(scoped_review)
    sealed = "gml-security-v149-sealed-pair"
    assert sealed in profiles and application_capabilities(
        sealed
    ) == application_capabilities(delivery)
    retry = "gml-security-v150-lookup-retry"
    assert retry in profiles and application_capabilities(
        retry
    ) == application_capabilities(sealed)
    lease = "gml-security-v151-source-lease"
    assert lease in profiles and application_capabilities(
        lease
    ) == application_capabilities(retry)
    observer = "gml-security-v152-observer-retry"
    assert observer in profiles and application_capabilities(
        observer
    ) == application_capabilities(lease)
    comparison = "gml-security-v153-comparison-resume"
    assert comparison in profiles and application_capabilities(
        comparison
    ) == application_capabilities(observer)
    citation = "gml-security-v154-citation-recovery"
    assert citation in profiles and application_capabilities(
        citation
    ) == application_capabilities(comparison)
    dispatch = "gml-security-v155-dispatch-recovery"
    assert dispatch in profiles and application_capabilities(
        dispatch
    ) == application_capabilities(citation)
    registered = "gml-security-v156-registered-recovery"
    assert registered in profiles and application_capabilities(
        registered
    ) == application_capabilities(dispatch)
    extension = "gml-security-v157-standing-extension"
    assert extension in profiles and application_capabilities(
        extension
    ) == application_capabilities(registered)
    operator = "gml-security-v158-operator-recovery"
    assert operator in profiles and application_capabilities(
        operator
    ) == application_capabilities(extension)
    seal = "gml-security-v159-seal-recovery"
    assert seal in profiles and application_capabilities(
        seal
    ) == application_capabilities(operator)
    third = "gml-security-v160-third-recovery"
    assert third in profiles and application_capabilities(
        third
    ) == application_capabilities(seal)
    segments = "gml-security-v161-frozen-segments"
    assert segments in profiles and application_capabilities(
        segments
    ) == application_capabilities(third)
    panel = "gml-security-v162-independent-panel"
    assert panel in profiles and application_capabilities(
        panel
    ) == application_capabilities(segments)
    combined = "gml-security-v163-combined-panel"
    assert combined in profiles and application_capabilities(
        combined
    ) == application_capabilities(panel)
    ordered = "gml-security-v164-ordered-panel"
    assert ordered in profiles and application_capabilities(
        ordered
    ) == application_capabilities(combined)
    citation_panel = "gml-security-v165-citation-panel"
    assert citation_panel in profiles and application_capabilities(
        citation_panel
    ) == application_capabilities(ordered)
    replacement = "gml-security-v166-replacement-panel"
    assert replacement in profiles and application_capabilities(
        replacement
    ) == application_capabilities(citation_panel)
    choice = "gml-security-v167-choice-panel"
    assert choice in profiles and application_capabilities(
        choice
    ) == application_capabilities(replacement)
    execution = "gml-security-v168-panel-execution"
    assert execution in profiles and application_capabilities(
        execution
    ) == application_capabilities(choice)
    panel_recovery = "gml-security-v169-panel-recovery"
    assert panel_recovery in profiles and application_capabilities(
        panel_recovery
    ) == application_capabilities(execution)
    panel_inline = "gml-security-v170-panel-inline"
    assert panel_inline in profiles and application_capabilities(
        panel_inline
    ) == application_capabilities(panel_recovery)
    panel_blocks = "gml-security-v171-panel-blocks"
    assert panel_blocks in profiles and application_capabilities(
        panel_blocks
    ) == application_capabilities(panel_inline)
    panel_renewal = "gml-security-v172-panel-renewal"
    assert panel_renewal in profiles and application_capabilities(
        panel_renewal
    ) == application_capabilities(panel_blocks)
    retirement = "gml-security-v173-panel-assessment"
    assert retirement in profiles and application_capabilities(
        retirement
    ) == application_capabilities(panel_renewal)
    followon = "gml-security-v174-standing-followon"
    assert followon in profiles and application_capabilities(
        followon
    ) == application_capabilities(retirement)
    preparation = "gml-security-v175-review-preparation"
    assert preparation in profiles and application_capabilities(
        preparation
    ) == application_capabilities(followon)
    validity = "gml-security-v176-observation-validity"
    assert validity in profiles and application_capabilities(
        validity
    ) == application_capabilities(preparation)
    final = "gml-security-v177-standing-final"
    assert final in profiles and application_capabilities(
        final
    ) == application_capabilities(validity)
    fifth = "gml-security-v178-standing-continuation"
    assert fifth in profiles and application_capabilities(
        fifth
    ) == application_capabilities(final)
    sixth = "gml-security-v179-standing-successor"
    assert sixth in profiles and application_capabilities(
        sixth
    ) == application_capabilities(fifth)
    seventh = "gml-security-v180-standing-resume"
    assert seventh in profiles and application_capabilities(
        seventh
    ) == application_capabilities(sixth)
    eighth = "gml-security-v181-standing-reentry"
    assert eighth in profiles and application_capabilities(
        eighth
    ) == application_capabilities(seventh)
    ninth = "gml-security-v182-standing-return"
    assert ninth in profiles and application_capabilities(
        ninth
    ) == application_capabilities(eighth)
    position_zero = "gml-security-v183-position-zero"
    assert position_zero in profiles and application_capabilities(
        position_zero
    ) == application_capabilities(ninth)
    standing_tenth = "gml-security-v184-standing-tenth"
    assert standing_tenth in profiles and application_capabilities(
        standing_tenth
    ) == application_capabilities(position_zero)
    standing_eleventh = "gml-security-v185-standing-eleventh"
    assert standing_eleventh in profiles and application_capabilities(
        standing_eleventh
    ) == application_capabilities(standing_tenth)
    standing_twelfth = "gml-security-v186-standing-twelfth"
    assert standing_twelfth in profiles and application_capabilities(
        standing_twelfth
    ) == application_capabilities(standing_eleventh)
    standing_successions = "gml-security-v187-standing-successions"
    assert standing_successions in profiles and application_capabilities(
        standing_successions
    ) == application_capabilities(standing_twelfth)
    standing_expired = "gml-security-v188-standing-expired"
    assert standing_expired in profiles and application_capabilities(
        standing_expired
    ) == application_capabilities(standing_successions)
    standing_replacement = "gml-security-v189-standing-replacement"
    assert standing_replacement in profiles and application_capabilities(
        standing_replacement
    ) == application_capabilities(standing_expired)
    assert resume in profiles and application_capabilities(
        resume
    ) == application_capabilities(recheck)
    assert recheck in profiles and application_capabilities(
        recheck
    ) == application_capabilities(draft)
    assert draft in profiles and application_capabilities(
        draft
    ) == application_capabilities(acquisition)
    assert acquisition in profiles and application_capabilities(
        acquisition
    ) == application_capabilities(transfer)
    assert transfer in profiles and application_capabilities(
        transfer
    ) == application_capabilities(source_review)
    assert source_review in profiles and application_capabilities(
        source_review
    ) == application_capabilities(cited)
    assert application_capabilities(successor) == application_capabilities(intake)
    assert application_capabilities(intake) == (
        application_capabilities(disposition) | {"provider_intake"}
    )
    assert "provider_disposition" not in application_capabilities(standing)
    assert application_capabilities(disposition) == (
        application_capabilities(standing) | {"provider_disposition"}
    )
    assert "provider_intervals" not in application_capabilities(product)
    assert application_capabilities(standing) == (
        application_capabilities(product) | {"provider_intervals"}
    )
    assert "product_observation" not in application_capabilities(observed)
    assert application_capabilities(product) == (
        application_capabilities(observed) | {"product_observation"}
    )
    assert application_capabilities(observed) == (
        application_capabilities(reviewed) | {"search_observation"}
    )
    assert application_capabilities(reviewed) == (
        application_capabilities(lookup) | {"provider_turns"}
    )
    assert {recovery_pair, coverage_pair, controlled, resumable} <= set(profiles)
    assert application_capabilities(resumable) == (
        application_capabilities(controlled) | {"source_checkpoints"}
    )
    assert application_capabilities(controlled) == (
        application_capabilities(coverage_pair) | {"controlled_pairs"}
    )
    assert application_capabilities(coverage_pair) == (
        application_capabilities(recovery_pair) | {"coverage_editions"}
    )
    assert application_capabilities(recovery_pair) == (
        application_capabilities(bound_pair) | {"reading_recovery"}
    )
    profiles -= {
        reading_history,
        closed_reading,
        amendment,
        continuation,
        bound_pair,
        recovery_pair,
        coverage_pair,
        controlled,
        resumable,
        lookup,
        reviewed,
        observed,
        product,
        standing,
        disposition,
        intake,
        successor,
        cited,
        source_review,
        transfer,
        acquisition,
        draft,
        recheck,
        resume,
        revisit,
        inventory,
        review_transfer,
        key_order,
        scoped_review,
        delivery,
        sealed,
        retry,
        lease,
        observer,
        comparison,
        citation,
        dispatch,
        registered,
        extension,
        operator,
        seal,
        third,
        segments,
        panel,
        combined,
        ordered,
        citation_panel,
        replacement,
        choice,
        execution,
        panel_recovery,
        panel_inline,
        panel_blocks,
        panel_renewal,
        retirement,
        followon,
        preparation,
        validity,
        final,
        fifth,
        sixth,
        seventh,
        eighth,
        ninth,
        position_zero,
        standing_tenth,
        standing_eleventh,
        standing_twelfth,
        standing_successions,
        standing_expired,
        standing_replacement,
    }
    assert application_capabilities(prepublication) == (
        application_capabilities(edition_scope) | {"prepublication"}
    )
    assert application_capabilities(edition_scope) == (
        application_capabilities(after_final) | {"edition_scope"}
    )
    assert application_capabilities(blind_editions) == (
        application_capabilities(literal_feedback) | {"blind_editions"}
    )
    assert application_capabilities(literal_feedback) == (
        application_capabilities(qualified_feedback) | {"literal_feedback"}
    )
    assert application_capabilities(qualified_feedback) == (
        application_capabilities(factorio_comparison) | {"qualified_feedback"}
    )
    assert application_capabilities(attribution) == application_capabilities(
        first_editions
    ) | {"attribution_finals"}
    assert application_capabilities(first_editions) == application_capabilities(
        finals_profile
    ) | {"first_editions"}
    assert application_capabilities(finals_profile) == application_capabilities(
        reading
    ) | {"remaining_finals"}
    assert application_capabilities(reading) == application_capabilities(scoped) | {
        "scoped_reading"
    }
    assert application_capabilities(scoped) == application_capabilities(returned) | {
        "scoped_finals"
    }
    assert application_capabilities(returned) == application_capabilities(quotes) | {
        "returned_quotes"
    }
    assert application_capabilities(quotes) == application_capabilities(
        pdf_delivery
    ) | {"valley_quotes"}
    assert application_capabilities(pdf_delivery) == (
        application_capabilities(redelivery) | {"valley_pdf_delivery"}
    )
    assert application_capabilities(redelivery) == application_capabilities(valley) | {
        "valley_redelivery"
    }
    assert application_capabilities(valley) == application_capabilities(
        cohort_study
    ) | {"valley_review"}
    assert application_capabilities(cohort_study) == application_capabilities(
        reviewed_reading
    ) | {"cohort_study"}
    assert application_capabilities(reviewed_reading) == application_capabilities(
        traditional_repair
    ) | {"reviewed_reading"}
    assert application_capabilities(traditional_repair) == application_capabilities(
        simplified
    ) | {"traditional_repair"}
    assert application_capabilities(simplified) == application_capabilities(
        independent
    ) | {"simplified_repair"}
    assert application_capabilities(independent) == application_capabilities(bound) | {
        "traditional_final"
    }
    assert application_capabilities(bound) == application_capabilities(repair)
    assert application_capabilities(repair) == application_capabilities(finals) | {
        "final_repair"
    }
    assert application_capabilities(finals) == application_capabilities(hollow) | {
        "language_finals"
    }
    assert application_capabilities(hollow) == application_capabilities(factorio) | {
        "hollow_knight_study"
    }
    assert application_capabilities(factorio) == application_capabilities(corrected) | {
        "factorio_study"
    }
    assert application_capabilities(corrected) == application_capabilities(
        second_game
    ) | {"corrected_game_study"}
    assert application_capabilities(second_game) == application_capabilities(
        row_study
    ) | {"second_game_study"}
    assert application_capabilities(row_study) == application_capabilities(
        reader_study
    ) | {"reader_row_study"}
    assert application_capabilities(reader_study) == application_capabilities(
        saved_study
    ) | {"reader_quality_study"}
    assert application_capabilities(saved_study) == application_capabilities(
        postreview_study
    ) | {"saved_quality_study"}
    assert application_capabilities(postreview_study) == application_capabilities(
        event_reservation
    )
    assert application_capabilities(event_reservation) == application_capabilities(
        closed_fees
    )
    assert application_capabilities(closed_fees) == application_capabilities(
        late_usage
    ) | {"closed_web_fees"}
    assert application_capabilities(late_usage) == application_capabilities(site_claim)
    assert application_capabilities(site_claim) == application_capabilities(
        eligible_price
    )
    assert application_capabilities(eligible_price) == application_capabilities(
        followup
    ) | {"eligible_price_refresh"}
    assert application_capabilities(followup) == application_capabilities(price) | {
        "paired_followup"
    }
    assert application_capabilities(price) == application_capabilities(paired) | {
        "price_refresh"
    }
    assert application_capabilities(paired) == application_capabilities(study) | {
        "paired_report"
    }
    assert application_capabilities(study) == application_capabilities(market) | {
        "quality_study"
    }
    assert application_capabilities(market) == application_capabilities(refresh) | {
        "market_versions"
    }
    assert application_capabilities(refresh) == application_capabilities(verified) | {
        "request_site_refresh"
    }
    assert application_capabilities(verified) == application_capabilities(recovery)
    assert application_capabilities(recovery) == application_capabilities(
        historical
    ) | {"interrupted_event_review"}
    assert application_capabilities(historical) == application_capabilities(device)
    assert application_capabilities(device) == application_capabilities(isolation) | {
        "device_sessions"
    }
    budget = "gml-security-v65-saved-review-budget"
    assert application_capabilities(isolation) == application_capabilities(budget)
    saved_review = "gml-security-v64-saved-event-review"
    assert application_capabilities(budget) == application_capabilities(saved_review)
    review_output = "gml-security-v63-event-review-output"
    assert application_capabilities(saved_review) == application_capabilities(
        review_output
    ) | {"saved_event_review"}
    assert application_capabilities(review_output) == application_capabilities(funding)
    assert application_capabilities(accounting) == application_capabilities(
        latest_sites
    )
    assert application_capabilities(latest_sites) == application_capabilities(
        latest_recovery
    )
    assert application_capabilities(latest_recovery) == application_capabilities(
        "gml-security-v57-saved-read-locks"
    ) | {"model_followup"}
    followup_profiles = {
        latest_recovery,
        latest_sites,
        accounting,
        funding,
        review_output,
        saved_review,
        budget,
        isolation,
        device,
        historical,
        recovery,
        verified,
        refresh,
        market,
        study,
        paired,
        price,
        followup,
        eligible_price,
        site_claim,
        late_usage,
        closed_fees,
        event_reservation,
        postreview_study,
        saved_study,
        reader_study,
        row_study,
        second_game,
        corrected,
        factorio,
        hollow,
        finals,
        repair,
        bound,
        independent,
        simplified,
        traditional_repair,
        reviewed_reading,
        cohort_study,
        valley,
        redelivery,
        pdf_delivery,
        quotes,
        returned,
        scoped,
        reading,
        finals_profile,
        first_editions,
        attribution,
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
    }
    for profile in profiles:
        selected = application_capabilities(profile)
        assert ("device_sessions" in selected) == (
            profile
            in {
                device,
                historical,
                recovery,
                verified,
                refresh,
                market,
                study,
                paired,
                price,
                followup,
                eligible_price,
                site_claim,
                late_usage,
                closed_fees,
                event_reservation,
                postreview_study,
                saved_study,
                reader_study,
                row_study,
                second_game,
                corrected,
                factorio,
                hollow,
                finals,
                repair,
                bound,
                independent,
                simplified,
                traditional_repair,
                reviewed_reading,
                cohort_study,
                valley,
                redelivery,
                pdf_delivery,
                quotes,
                returned,
                scoped,
                reading,
                finals_profile,
                first_editions,
                attribution,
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
            }
        )
        assert ("valley_quotes" in selected) == (
            profile
            in {
                quotes,
                returned,
                scoped,
                reading,
                finals_profile,
                first_editions,
                attribution,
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
            }
        )
        assert ("returned_quotes" in selected) == (
            profile
            in {
                returned,
                scoped,
                reading,
                finals_profile,
                first_editions,
                attribution,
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
            }
        )
        assert ("scoped_finals" in selected) == (
            profile
            in {
                scoped,
                reading,
                finals_profile,
                first_editions,
                attribution,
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
            }
        )
        assert ("scoped_reading" in selected) == (
            profile
            in {
                reading,
                finals_profile,
                first_editions,
                attribution,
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
            }
        )
        assert ("remaining_finals" in selected) == (
            profile
            in {
                finals_profile,
                first_editions,
                attribution,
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
            }
        )
        assert ("first_editions" in selected) == (
            profile
            in {
                first_editions,
                attribution,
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
            }
        )
        assert ("attribution_finals" in selected) == (
            profile
            in {
                attribution,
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
            }
        )
        assert ("save_feedback" in selected) == (
            profile
            in {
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
            }
        )
        assert ("remaining_editions" in selected) == (
            profile
            in {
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
            }
        )
        assert ("valley_passage_repair" in selected) == (
            profile
            in {
                valley_passage_repair,
                factorio_synthesis,
                factorio_comparison,
                qualified_feedback,
                literal_feedback,
                blind_editions,
                after_final,
                edition_scope,
                prepublication,
            }
        )
        assert ("factorio_synthesis" in selected) == (
            profile
            in {
                factorio_synthesis,
                factorio_comparison,
                qualified_feedback,
                literal_feedback,
                blind_editions,
                after_final,
                edition_scope,
                prepublication,
            }
        )
        assert ("factorio_comparison" in selected) == (
            profile
            in {
                factorio_comparison,
                qualified_feedback,
                literal_feedback,
                blind_editions,
                after_final,
                edition_scope,
                prepublication,
            }
        )
        assert ("qualified_feedback" in selected) == (
            profile
            in {
                qualified_feedback,
                literal_feedback,
                blind_editions,
                after_final,
                edition_scope,
                prepublication,
            }
        )
        assert ("literal_feedback" in selected) == (
            profile
            in {
                literal_feedback,
                blind_editions,
                after_final,
                edition_scope,
                prepublication,
            }
        )
        assert ("blind_editions" in selected) == (
            profile in {blind_editions, after_final, edition_scope, prepublication}
        )
        assert ("after_final" in selected) == (
            profile in {after_final, edition_scope, prepublication}
        )
        assert ("edition_scope" in selected) == (
            profile in {edition_scope, prepublication}
        )
        assert ("prepublication" in selected) == (profile == prepublication)
        assert ("model_followup" in selected) == (profile in followup_profiles)
        assert isinstance(selected, frozenset)
        assert selected == application_capabilities(profile)
    assert not application_capabilities("g17aj0013")
    assert "source_schedule" not in application_capabilities(
        "gml-security-v22-queue-budget"
    )
    assert "source_schedule" in application_capabilities(
        "gml-security-v25-session-idle60"
    )
    assert "administration" not in application_capabilities(
        "gml-security-v25-session-idle60"
    )
    assert "notifications" not in application_capabilities(
        "gml-security-v28-account-restoration"
    )
    latest = application_capabilities("gml-security-v29-administration-notifications")
    previous = application_capabilities("gml-security-v28-account-restoration")
    assert latest == previous | {"notifications"}
    assert application_capabilities("gml-security-v30-bound-completion") == latest
    assert application_capabilities("gml-security-v31-competition") == latest
    assert application_capabilities(
        "gml-security-v32-competition-product"
    ) == latest | {"competition_product"}
    assert application_capabilities(
        "gml-security-v33-automatic-research"
    ) == application_capabilities("gml-security-v32-competition-product") | {
        "automatic_research"
    }
    assert application_capabilities(
        "gml-security-v34-report-custody"
    ) == application_capabilities("gml-security-v33-automatic-research")
    assert application_capabilities(
        "gml-security-v35-ordinary-research"
    ) == application_capabilities("gml-security-v34-report-custody")
    assert application_capabilities(
        "gml-security-v36-product-expiry"
    ) == application_capabilities("gml-security-v35-ordinary-research")
    assert application_capabilities(
        "gml-security-v37-strategy-timing"
    ) == application_capabilities("gml-security-v36-product-expiry")
    assert application_capabilities(
        "gml-security-v38-semantic-validation"
    ) == application_capabilities("gml-security-v37-strategy-timing")
    assert application_capabilities(
        "gml-security-v39-product-queue"
    ) == application_capabilities("gml-security-v38-semantic-validation") | {
        "product_queue"
    }
    assert application_capabilities(
        "gml-security-v40-model-capacity"
    ) == application_capabilities("gml-security-v39-product-queue")
    assert application_capabilities(
        "gml-security-v41-historical-risk"
    ) == application_capabilities("gml-security-v40-model-capacity")
    assert application_capabilities(
        "gml-security-v42-durable-artwork"
    ) == application_capabilities("gml-security-v41-historical-risk") | {
        "durable_artwork"
    }
    assert application_capabilities(
        "gml-security-v43-news-product"
    ) == application_capabilities("gml-security-v42-durable-artwork") | {"news_product"}
    assert application_capabilities(
        "gml-security-v44-administration-freshness"
    ) == application_capabilities("gml-security-v43-news-product")
    assert application_capabilities(
        "gml-security-v45-product-outcomes"
    ) == application_capabilities("gml-security-v44-administration-freshness")
    assert application_capabilities(
        "gml-security-v46-commercial-product"
    ) == application_capabilities("gml-security-v45-product-outcomes") | {
        "commercial_product"
    }
    assert application_capabilities(
        "gml-security-v47-official-events"
    ) == application_capabilities("gml-security-v46-commercial-product") | {
        "official_web_product"
    }
    assert application_capabilities(
        "gml-security-v48-continuing-web"
    ) == application_capabilities("gml-security-v47-official-events")
    assert application_capabilities(
        "gml-security-v49-web-wait"
    ) == application_capabilities("gml-security-v48-continuing-web") | {
        "official_web_accounting_wait"
    }
    assert application_capabilities(
        "gml-security-v50-wait-verification"
    ) == application_capabilities("gml-security-v49-web-wait")
    assert application_capabilities(
        "gml-security-v51-news-recovery"
    ) == application_capabilities("gml-security-v50-wait-verification")
    assert application_capabilities(
        "gml-security-v52-strategic-wait"
    ) == application_capabilities("gml-security-v51-news-recovery")
    assert application_capabilities(
        "gml-security-v53-event-semantics"
    ) == application_capabilities("gml-security-v52-strategic-wait")
    assert application_capabilities(
        "gml-security-v54-commercial-regeneration"
    ) == application_capabilities("gml-security-v53-event-semantics")
    assert application_capabilities(
        "gml-security-v55-root-wait"
    ) == application_capabilities("gml-security-v54-commercial-regeneration")
    for profile in profiles - {
        "gml-security-v49-web-wait",
        "gml-security-v50-wait-verification",
        "gml-security-v51-news-recovery",
        "gml-security-v52-strategic-wait",
        "gml-security-v53-event-semantics",
        "gml-security-v54-commercial-regeneration",
        "gml-security-v55-root-wait",
        "gml-security-v56-password-probe",
        "gml-security-v57-saved-read-locks",
        *followup_profiles,
    }:
        assert "official_web_accounting_wait" not in application_capabilities(profile)
    for profile in profiles - {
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
        *followup_profiles,
    }:
        assert "official_web_product" not in application_capabilities(profile)


def test_scoped_recheck_needs_one_current_profile_and_full_history() -> None:
    from game_market_intel.api import bff_study_host as host
    from game_market_intel.research_reports.quality_pair import (
        experiment_frozen_prefix,
        experiment_panel_compact,
        experiment_panel_relations,
    )
    from game_market_intel.research_reports.quality_pair.experiment_admission import (
        SettledComparison,
    )

    packet = Mock(dispatch_retry=None, third=None, frozen=None)
    link = Mock(acquisition_seconds=180, sealed=None, lookup_retry=None)
    packet.continuation = link
    current = {host.SCOPED_REVIEW_PROFILE}
    assert host._timing_supported(packet, current)
    assert host._timing_supported(packet, {host.CLIENT_DELIVERY_PROFILE})
    assert host._timing_supported(packet, {host.SEALED_PAIR_PROFILE})
    assert not host._timing_supported(packet, current | {host.SEALED_PAIR_PROFILE})
    assert not host._timing_supported(packet, current | {host.CLIENT_DELIVERY_PROFILE})
    assert not host._timing_supported(packet, {host.KEY_ORDER_PROFILE})
    assert not host._timing_supported(packet, {host.REVIEW_TRANSFER_PROFILE})
    assert not host._timing_supported(packet, current | {host.KEY_ORDER_PROFILE})
    link.sealed = Mock()
    sealed = {host.SEALED_PAIR_PROFILE}
    assert host._timing_supported(packet, sealed)
    retry = {host.LOOKUP_RETRY_PROFILE}
    assert host._timing_supported(packet, retry)
    link.lookup_retry = Mock(observer=None, comparison=None, citation_retry=None)
    assert host._timing_supported(packet, retry)
    lease = {host.SOURCE_LEASE_PROFILE}
    assert host._timing_supported(packet, lease)
    assert not host._timing_supported(packet, retry | lease)
    observer = {host.OBSERVER_RETRY_PROFILE}
    link.lookup_retry.observer = Mock()
    assert host._timing_supported(packet, observer)
    for earlier in (lease, retry, lease | observer, retry | observer):
        assert not host._timing_supported(packet, earlier)
    comparison = {host.COMPARISON_RESUME_PROFILE}
    assert host._timing_supported(packet, comparison)
    link.lookup_retry.comparison = Mock()
    assert host._timing_supported(packet, comparison)
    citation = {host.CITATION_RECOVERY_PROFILE}
    for older in (retry, lease, observer, comparison | observer, citation):
        assert not host._timing_supported(packet, older)
    dispatch = {host.DISPATCH_RECOVERY_PROFILE}
    packet.dispatch_retry = "b" * 64
    assert not host._timing_supported(packet, dispatch)
    link.lookup_retry.citation_retry = "a" * 64
    assert host._timing_supported(packet, dispatch)
    assert not host._timing_supported(packet, citation)
    assert not host._timing_supported(packet, dispatch | citation)
    extension = {host.STANDING_EXTENSION_PROFILE}
    registered = {host.REGISTERED_RECOVERY_PROFILE}
    operator = {host.OPERATOR_RECOVERY_PROFILE}
    seal = {host.SEAL_RECOVERY_PROFILE}
    for candidate in (registered, extension, operator):
        assert not host._timing_supported(packet, candidate)
    packet.registered_retry = "c" * 64
    assert not host._timing_supported(packet, operator)
    for candidate in (registered, extension):
        assert host._timing_supported(packet, candidate)
        assert not host._timing_supported(packet, candidate | dispatch)
    packet.operator_retry = "d" * 64
    assert host._timing_supported(packet, operator)
    assert not host._timing_supported(packet, seal)
    packet.seal_retry = "e" * 64
    assert host._timing_supported(packet, seal)
    third = {host.THIRD_RECOVERY_PROFILE}
    assert not host._timing_supported(packet, third)
    packet.third = "f" * 64
    assert not host._timing_supported(packet, third)
    assert not host._timing_supported(packet, seal)
    packet.third = Mock(spec=SettledComparison)
    assert host._timing_supported(packet, third)
    frozen = {host.FROZEN_SEGMENTS_PROFILE}
    assert not host._timing_supported(packet, frozen)
    packet.frozen = Mock(spec=experiment_frozen_prefix.FrozenTransfer)
    assert host._timing_supported(packet, frozen)
    panel = {host.PANEL_PROFILE}
    assert not host._timing_supported(packet, panel)
    original = packet.order.rules.review_protocol
    packet.order.rules.review_protocol = experiment_panel_relations.PROTOCOL
    assert host._timing_supported(packet, panel)
    assert not host._timing_supported(packet, frozen)
    assert not host._timing_supported(packet, frozen | panel)
    combined = {host.COMBINED_PROFILE}
    ordered = {host.ORDERED_PROFILE}
    cited = {host.CITATION_PROFILE}
    replacement = {host.REPLACEMENT_PROFILE}
    assert not host._timing_supported(packet, replacement)
    assert not host._timing_supported(packet, combined)
    assert not host._timing_supported(packet, ordered)
    assert not host._timing_supported(packet, cited)
    packet.order.rules.review_protocol = experiment_panel_compact.COMBINED
    assert host._timing_supported(packet, combined)
    assert not host._timing_supported(packet, replacement)
    assert not host._timing_supported(packet, ordered)
    assert not host._timing_supported(packet, cited)
    assert not host._timing_supported(packet, panel)
    assert not host._timing_supported(packet, combined | panel)
    assert not host._timing_supported(packet, frozen)
    packet.order.rules.review_protocol = experiment_panel_compact.ORDERED
    assert host._timing_supported(packet, ordered)
    assert not host._timing_supported(packet, ordered | combined)
    assert not host._timing_supported(packet, combined)
    assert not host._timing_supported(packet, panel)
    assert not host._timing_supported(packet, frozen)
    assert not host._timing_supported(packet, cited)
    assert not host._timing_supported(packet, replacement)
    packet.order.rules.review_protocol = experiment_panel_compact.CITATION
    assert host._timing_supported(packet, cited)
    assert host._timing_supported(packet, replacement)
    choice = {host.CHOICE_PROFILE}
    execution = {host.EXECUTION_PROFILE}
    recovery = {host.RECOVERY_PROFILE}
    assert not host._timing_supported(packet, recovery)
    inline = {host.INLINE_PROFILE}
    assert not host._timing_supported(packet, inline)
    blocks = {host.BLOCKS_PROFILE}
    assert not host._timing_supported(packet, blocks)
    renewed = {host.RENEWED_PROFILE}
    assert not host._timing_supported(packet, renewed)
    assert not host._timing_supported(packet, choice)
    assert not host._timing_supported(packet, execution)
    packet.order.rules.review_protocol = experiment_panel_compact.CHOICE
    assert host._timing_supported(packet, choice)
    assert host._timing_supported(packet, execution)
    assert host._timing_supported(packet, recovery)
    assert host._timing_supported(packet, inline)
    assert host._timing_supported(packet, blocks)
    assert host._timing_supported(packet, renewed)
    for previous in (blocks, inline, recovery, execution, choice):
        assert not host._timing_supported(packet, renewed | previous)
    assert not host._timing_supported(packet, blocks | inline)
    assert not host._timing_supported(packet, blocks | recovery)
    assert not host._timing_supported(packet, inline | recovery)
    assert not host._timing_supported(packet, execution | recovery)
    assert not host._timing_supported(packet, choice | recovery)
    assert not host._timing_supported(packet, choice | execution)
    for old in (replacement, cited, combined, ordered, panel, frozen):
        assert not host._timing_supported(packet, old)
        assert not host._timing_supported(packet, choice | old)
        assert not host._timing_supported(packet, execution | old)
        assert not host._timing_supported(packet, recovery | old)
    transfer = packet.frozen
    packet.frozen = None
    assert not host._timing_supported(packet, choice)
    assert not host._timing_supported(packet, execution)
    assert not host._timing_supported(packet, recovery)
    packet.frozen = transfer
    packet.order.rules.review_protocol = experiment_panel_compact.CITATION
    assert not host._timing_supported(packet, replacement | cited)
    assert not host._timing_supported(packet, cited | ordered)
    for prior in (frozen, panel, combined, ordered):
        assert not host._timing_supported(packet, prior)
    transfer = packet.frozen
    packet.frozen = None
    assert not host._timing_supported(packet, cited)
    assert not host._timing_supported(packet, replacement)
    packet.frozen = transfer
    packet.order.rules.review_protocol = experiment_panel_relations.PROTOCOL
    transfer = packet.frozen
    packet.frozen = None
    assert not host._timing_supported(packet, panel)
    packet.frozen = transfer
    packet.order.rules.review_protocol = original
    for older in (registered, extension, dispatch, operator, seal, third):
        assert not host._timing_supported(packet, older)
        assert not host._timing_supported(packet, frozen | older)
    packet.third = None
    assert not host._timing_supported(packet, frozen)
    packet.third = Mock(spec=SettledComparison)
    packet.frozen = None
    for earlier in (registered, extension, dispatch, operator, seal):
        assert not host._timing_supported(packet, earlier)
        assert not host._timing_supported(packet, third | earlier)
    for field in ("seal_retry", "operator_retry", "registered_retry", "dispatch_retry"):
        original = getattr(packet, field)
        setattr(packet, field, None)
        assert not host._timing_supported(packet, third)
        setattr(packet, field, original)
    packet.third = None
    for previous in (registered, extension, dispatch, operator):
        assert not host._timing_supported(packet, previous)
        assert not host._timing_supported(packet, previous | seal)
    packet.operator_retry = None
    assert not host._timing_supported(packet, seal)
    packet.seal_retry = None
    packet.operator_retry = "d" * 64
    for older in (registered, extension, dispatch):
        assert not host._timing_supported(packet, older)
        assert not host._timing_supported(packet, older | operator)
    assert not host._timing_supported(packet, registered | extension)
    assert not host._timing_supported(packet, registered | operator)
    assert not host._timing_supported(packet, extension | operator)
    assert not host._timing_supported(packet, dispatch)
    packet.dispatch_retry = None
    for candidate in (registered, extension, operator):
        assert not host._timing_supported(packet, candidate)
    packet.registered_retry = None
    assert not host._timing_supported(packet, operator)
    packet.operator_retry = None
    assert not host._timing_supported(packet, dispatch)
    assert host._timing_supported(packet, citation)
    for mismatched in (retry, lease, observer, comparison, comparison | citation):
        assert not host._timing_supported(packet, mismatched)
    link.lookup_retry.comparison = None
    assert not host._timing_supported(packet, citation)
    link.lookup_retry.comparison = Mock()
    link.lookup_retry.observer = None
    assert not host._timing_supported(packet, citation)
    link.lookup_retry.citation_retry = None
    assert not host._timing_supported(packet, comparison)
    link.lookup_retry.comparison = None
    assert not host._timing_supported(packet, sealed)
    assert not host._timing_supported(packet, sealed | retry)
    for field in (
        "sealed",
        "recheck",
        "recovery",
        "review",
        "draft",
        "acquisition_seconds",
    ):
        original = getattr(link, field)
        setattr(link, field, None)
        assert not host._timing_supported(packet, retry)
        assert not host._timing_supported(packet, lease)
        assert not host._timing_supported(packet, observer)
        setattr(link, field, original)
    link.lookup_retry = None
    for profile in (host.CLIENT_DELIVERY_PROFILE, host.SCOPED_REVIEW_PROFILE):
        assert not host._timing_supported(packet, {profile})
        assert not host._timing_supported(packet, sealed | {profile})
    for field in ("draft", "review", "recovery", "recheck", "acquisition_seconds"):
        original = getattr(link, field)
        setattr(link, field, None)
        assert not host._timing_supported(packet, sealed)
        setattr(link, field, original)
    link.sealed = None
    for field in ("draft", "review", "recovery", "acquisition_seconds"):
        original = getattr(link, field)
        setattr(link, field, None)
        assert not host._timing_supported(packet, current)
        setattr(link, field, original)
    link.recheck = None
    assert host._timing_supported(packet, {host.KEY_ORDER_PROFILE})
    assert host._timing_supported(packet, current)
    assert not host._timing_supported(packet, {host.REVIEW_TRANSFER_PROFILE})


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("independent-panel-v6c", "gml-security-v170-panel-inline"),
        ("independent-panel-v6d", "gml-security-v171-panel-blocks"),
        ("independent-panel-v6e", "gml-security-v172-panel-renewal"),
    ],
)
def test_host_binds_the_exact_durable_panel_execution(
    monkeypatch: pytest.MonkeyPatch, version: str, expected: str
) -> None:
    from uuid import uuid4

    from game_market_intel.api import bff_study_host as host
    from game_market_intel.api import bff_study_panel
    from game_market_intel.research_reports.quality_pair import experiment_panel_compact
    from game_market_intel.research_reports.quality_pair.experiment_admission import (
        Registration,
        SettledComparison,
    )
    from game_market_intel.services.experiment_deployment import Manifest
    from game_market_intel.services.experiment_native import REQUIRED
    from game_market_intel.services.experiment_panel_runtime import PanelGrant

    # Isolate version binding after manifest verification. No keys or worker.
    packet = Mock(
        trial=uuid4(),
        continuation=Mock(acquisition_seconds=180),
        third=Mock(spec=SettledComparison),
        dispatch_retry="a" * 64,
        registered_retry="b" * 64,
        operator_retry="c" * 64,
        seal_retry="d" * 64,
    )
    packet.order.rules.review_protocol = experiment_panel_compact.CHOICE
    grant = PanelGrant.model_construct(version=version)
    approval = Mock(panel=grant)
    config = Mock(repair=None, clearance=None)
    resources = Mock(
        configured_streams=REQUIRED,
        synthetic=False,
        transport_factory=None,
        igdb_credentials=None,
        reviewed_igdb=None,
        critic_key=None,
    )
    queue, transport = Mock(), Mock()
    monkeypatch.setattr(Registration, "model_validate_json", Mock(return_value=packet))
    monkeypatch.setattr(Manifest, "read", Mock(return_value=approval))
    monkeypatch.setattr(PanelGrant, "accepts_profile", Mock(return_value=True))
    monkeypatch.setattr(PanelGrant, "queue", queue)
    monkeypatch.setattr(bff_study_panel, "check_panel_transport", transport)
    for profile in (
        host.RECOVERY_PROFILE,
        host.INLINE_PROFILE,
        host.BLOCKS_PROFILE,
        host.RENEWED_PROFILE,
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
    ):
        created = host.host_if_adopted(
            config,
            profiles={profile},
            trial=packet.trial,
            factory=Mock(),
            clock=Mock(),
            resources=resources,
            client=Mock(),
            continuation=host.Continuation(Mock(), Mock(), approval.enrollment),
            review_client=Mock(),
        )
        if profile == expected:
            assert created and created.panel and created.panel.durable_launch
            assert created.panel.grant is grant
            created.close()
        else:
            assert created is None
    transport.assert_called_once_with()
    queue.assert_called_once_with(packet, config.release)


@pytest.mark.parametrize(("inherited", "contacts"), [(2, 1), (3, 0)])
def test_inventory_reports_paid_prefix_apart_from_this_window(
    monkeypatch: pytest.MonkeyPatch, inherited: int, contacts: int
) -> None:
    from typing import Literal
    from uuid import uuid4

    from game_market_intel.api.bff_study_host import Continuation, Host
    from game_market_intel.services.experiment_control import Command, Control, View
    from game_market_intel.services.experiment_successor import Successor

    reviews: tuple[Literal["prepare", "waiting"], ...] = ("prepare", "waiting")
    seal, ticket = "a" * 64, uuid4()
    study = Mock()
    study.bridge.registration = Mock(
        seal=seal,
        dispatch_retry="b" * 64,
        second_prefix=tuple(uuid4() for _ in range(inherited)),
    )
    lane = Mock(spec=Successor, study=study)
    host = Host(
        Mock(repair=None),
        uuid4(),
        Mock(),
        Mock(),
        Mock(),
        Mock(),
        Continuation(Mock(), Mock(return_value=lane)),
    )
    monkeypatch.setattr(Host, "bind", Mock(return_value=study))
    command = Command(experiment="controlled-pair-v1", action="read", registration=seal)
    owner, session = uuid4(), uuid4()
    try:
        for review in reviews:
            view = View(
                "inventory", 2, ticket, "c" * 64, "d" * 64, contacts, review=review
            )
            monkeypatch.setattr(Control, "follow", Mock(return_value=view))
            progress = host.handle(command, owner, session, Mock(), lambda: False)
            assert progress["inherited"] == inherited
            assert progress["contacts"] == contacts
            assert progress["review"] == review
    finally:
        host.close()


@pytest.mark.parametrize(
    "profile",
    [
        "",
        "r6an0060",
        "gml-security-v29",
        "gml-security-v29-administration-notifications ",
        "gml-security-v30-administration-notifications",
        "gml-security-v48-official-events",
        "r6sf0205",
        "gml-security-v174-standing-followon ",
        "gml-security-v175-standing-followon",
        "r6rp0206",
        "gml-security-v175-review-preparation ",
        "gml-security-v176-review-preparation",
        "r6ov0207",
        "gml-security-v176-observation-validity ",
        "gml-security-v177-observation-validity",
        "r6fz0208",
        "gml-security-v177-standing-final ",
        "gml-security-v178-standing-final",
        "r6nz0209",
        "gml-security-v178-standing-continuation ",
        "gml-security-v179-standing-continuation",
        "r6sz0210",
        "gml-security-v179-standing-successor ",
        "gml-security-v180-standing-successor",
        "r6sr0211",
        "gml-security-v180-standing-resume ",
        "gml-security-v181-standing-resume",
        "r6re0212",
        "gml-security-v181-standing-reentry ",
        "gml-security-v182-standing-reentry",
        "r6rt0213",
        "gml-security-v182-standing-return ",
        "gml-security-v183-standing-return",
        "r6pz0214",
        "gml-security-v183-position-zero ",
        "gml-security-v184-position-zero",
        "r6tn0215",
        "gml-security-v184-standing-tenth ",
        "gml-security-v185-standing-tenth",
        "r6el0216",
        "gml-security-v185-standing-eleventh ",
        "gml-security-v186-standing-eleventh",
        "r6tw0217",
        "gml-security-v186-standing-twelfth ",
        "gml-security-v187-standing-twelfth",
        "r6su0218",
        "gml-security-v187-standing-successions ",
        "gml-security-v188-standing-successions",
        "r6ex0219",
        "gml-security-v188-standing-expired ",
        "r6rp0220",
        "gml-security-v189-standing-replacement ",
        "gml-security-v189-standing-expired",
    ],
)
def test_unknown_or_revision_only_identity_cannot_inherit_capabilities(
    profile: str,
) -> None:
    with pytest.raises(RuntimeError, match="capability profile is unavailable"):
        application_capabilities(profile)
