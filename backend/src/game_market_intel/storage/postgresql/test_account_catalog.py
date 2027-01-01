"""Finite additive product-policy catalog, separate from unchanged SC10."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.joint_recovery_catalog import (
    admit_joint_recovery_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.test_account_schema import FUNCTIONS, TABLES

# Reviewed PostgreSQL 18.6: two tables, twelve columns, twenty-six constraints,
# five indexes, two forced-RLS policies and three narrowly granted functions.
TEST_ACCOUNT_CATALOG_SHA256 = (
    "68afa0d657935b18ecfda37bae6c60b2126c3a05f6b616780782363c9f06d956"
)
TEST_ACCOUNT_CATALOG_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(3, 13, 27, 6, 3, 4)._asdict()
)


def test_account_catalog_snapshot(connection: Connection) -> object:
    return connection.execute(
        text(TEST_ACCOUNT_CATALOG_SQL),
        {"tables": list(TABLES), "functions": list(FUNCTIONS)},
    ).scalar_one()


def admit_test_account_catalog(connection: Connection) -> None:
    # Metadata is readable by the restricted migration principal before SET ROLE.
    marker = connection.execute(
        text(
            "SELECT prosrc FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
            "WHERE n.nspname='gmi' AND p.proname='security_contract_version' "
            "AND p.pronargs=0"
        )
    ).scalar_one()
    if isinstance(marker, str) and marker.strip() in {
        "SELECT 'gml-security-v26-administration'::text",
        "SELECT 'gml-security-v27-controlled-policy'::text",
        "SELECT 'gml-security-v28-account-restoration'::text",
        "SELECT 'gml-security-v29-administration-notifications'::text",
        "SELECT 'gml-security-v31-competition'::text",
        "SELECT 'gml-security-v32-competition-product'::text",
        "SELECT 'gml-security-v33-automatic-research'::text",
        "SELECT 'gml-security-v35-ordinary-research'::text",
        "SELECT 'gml-security-v36-product-expiry'::text",
        "SELECT 'gml-security-v37-strategy-timing'::text",
        "SELECT 'gml-security-v38-semantic-validation'::text",
        "SELECT 'gml-security-v39-product-queue'::text",
        "SELECT 'gml-security-v40-model-capacity'::text",
        "SELECT 'gml-security-v41-historical-risk'::text",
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
        "SELECT 'gml-security-v34-report-custody'::text",
        "SELECT 'gml-security-v30-bound-completion'::text",
    }:
        from game_market_intel.storage.postgresql.controlled_policy_catalog import (
            admit_administration_version,
        )

        admit_administration_version(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v25-session-idle60'::text"
    ):
        from game_market_intel.storage.postgresql.session_idle60_catalog import (
            admit_session_idle60_catalog,
        )

        admit_session_idle60_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v24-session-intent'::text"
    ):
        from game_market_intel.storage.postgresql.session_intent_read_catalog import (
            admit_session_intent_catalog,
        )

        admit_session_intent_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v23-source-schedule'::text"
    ):
        from game_market_intel.storage.postgresql.source_schedule_catalog import (
            admit_source_schedule_catalog,
        )

        admit_source_schedule_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v22-queue-budget'::text"
    ):
        from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
            admit_queue_budget_catalog,
        )

        admit_queue_budget_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v21-daily-product'::text"
    ):
        from game_market_intel.storage.postgresql.daily_product_catalog import (
            admit_daily_product_catalog,
        )

        admit_daily_product_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v20-auto-recovery'::text"
    ):
        from game_market_intel.storage.postgresql.automatic_recovery_catalog import (
            admit_automatic_recovery,
        )

        admit_automatic_recovery(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v19-cost-input'::text"
    ):
        from game_market_intel.storage.postgresql.cost_input_catalog import (
            admit_cost_input_catalog,
        )

        admit_cost_input_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v18-finite-risk'::text"
    ):
        from game_market_intel.storage.postgresql.finite_model_risk_catalog import (
            admit_finite_risk_catalog,
        )

        admit_finite_risk_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v17-model-queue'::text"
    ):
        from game_market_intel.storage.postgresql.model_queue_catalog import (
            admit_model_queue_catalog,
        )

        admit_model_queue_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v16-model-risk'::text"
    ):
        from game_market_intel.storage.postgresql.model_risk_catalog import (
            admit_model_risk_catalog,
        )

        admit_model_risk_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v15-model-execution'::text"
    ):
        from game_market_intel.storage.postgresql.model_execution_catalog import (
            admit_model_execution_catalog,
        )

        admit_model_execution_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v14-model-recovery'::text"
    ):
        from game_market_intel.storage.postgresql.model_recovery_catalog import (
            admit_model_recovery_catalog,
        )

        admit_model_recovery_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v13-strategic-research'::text"
    ):
        from game_market_intel.storage.postgresql.strategy_catalog import (
            admit_strategy_catalog,
        )

        admit_strategy_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v12-visual-read'::text"
    ):
        from game_market_intel.storage.postgresql.visual_read_catalog import (
            admit_visual_read_catalog,
        )

        admit_visual_read_catalog(connection)
        return
    elif isinstance(marker, str) and marker.strip() == (
        "SELECT 'gml-security-v11-language-versions'::text"
    ):
        from game_market_intel.storage.postgresql.report_language_catalog import (
            admit_language_catalog,
        )

        admit_language_catalog(connection)
        return
    admit_joint_recovery_catalog(connection)
    if (
        catalog_fingerprint(test_account_catalog_snapshot(connection))
        != TEST_ACCOUNT_CATALOG_SHA256
    ):
        raise ValueError("Designated test-account policy catalog is incompatible.")
