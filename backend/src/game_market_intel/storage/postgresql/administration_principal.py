"""Metadata-only least-privilege admission for the web administration connection.

The caller must also admit the complete frozen administration catalog. This
principal check is not a schema fingerprint, a user grant or an MFA requirement.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

RUNTIME = "gmi_administration_runtime"
OPERATOR_SIGNATURES = frozenset(
    {
        "read_administration_access(uuid,uuid)",
        "begin_administration_challenge(uuid,uuid,uuid)",
        "complete_administration_challenge(uuid,uuid,uuid,bigint)",
        "read_administration_allowance(uuid,uuid,uuid)",
        "read_administration_accounts(uuid,text,uuid)",
        "change_administration_allowance(uuid,uuid,uuid,text,jsonb,text)",
        "acknowledge_administration_incident(uuid,uuid,bigint,uuid)",
        "read_administration_incidents(uuid,timestamp with time zone,uuid)",
        "read_administration_incident(uuid,uuid,bigint,bigint)",
        "read_administration_incident_state(uuid,uuid)",
        "read_administration_incident_admission(uuid,uuid)",
        "read_administration_incident_attention(uuid,uuid)",
        "read_administration_attention_summary(uuid)",
        "acknowledge_administration_attention(uuid,uuid,bigint,integer,uuid)",
        "read_administration_recovery(uuid,uuid,text,uuid,text)",
        "request_administration_recovery(uuid,uuid,uuid,text,uuid,text,text,text)",
        "read_administration_recovery_request(uuid,uuid)",
    }
)
EXECUTION_SIGNATURES = frozenset(
    {
        "claim_administration_recovery(uuid,uuid,uuid)",
        "finish_administration_recovery(uuid,uuid,uuid,jsonb)",
    }
)
SIGNATURES = OPERATOR_SIGNATURES | EXECUTION_SIGNATURES
NOTIFICATION_SIGNATURES = frozenset(
    {
        "read_administration_notification_summary(uuid)",
        "read_administration_notifications(uuid,timestamp with time zone,uuid)",
        "read_administration_notification_state(uuid,uuid)",
        "read_administration_notification_batch(uuid,uuid)",
        "prepare_administration_notification_batch(uuid,uuid,text,jsonb)",
        "apply_administration_notification_batch(uuid,uuid,uuid)",
    }
)
_ERROR = "Administration database principal is invalid."


def require_runtime_role(connection: Connection) -> None:
    """Validate a separately provisioned capability; never create or repair roles."""
    attributes = connection.execute(
        text(
            "SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,"
            "rolreplication,rolbypassrls FROM pg_roles WHERE rolname=:role"
        ),
        dict(role=RUNTIME),
    ).all()
    if [tuple(row) for row in attributes] != [(False,) * 6]:
        raise ValueError(_ERROR)
    inherited = connection.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM pg_auth_members m JOIN pg_roles r "
            "ON r.oid=m.member WHERE r.rolname=:role)"
        ),
        dict(role=RUNTIME),
    )
    if inherited is not False:
        raise ValueError(_ERROR)


def admit_administration_principal(
    connection: Connection, *, profile: str | None = None
) -> None:
    """The caller admits this exact catalog before selecting its capability set."""
    if profile not in {
        None,
        "gml-security-v26-administration",
        "gml-security-v27-controlled-policy",
        "gml-security-v28-account-restoration",
        "gml-security-v29-administration-notifications",
        "gml-security-v30-bound-completion",
        "gml-security-v31-competition",
        "gml-security-v32-competition-product",
        "gml-security-v33-automatic-research",
        "gml-security-v34-report-custody",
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
    }:
        raise ValueError(_ERROR)
    signatures = SIGNATURES
    if profile in {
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
    }:
        signatures |= {"read_administration_provider_health(uuid)"}
    if profile in {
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
    }:
        signatures |= {"read_provider_disposition(uuid)"}
    if profile in {
        "gml-security-v29-administration-notifications",
        "gml-security-v30-bound-completion",
        "gml-security-v31-competition",
        "gml-security-v32-competition-product",
        "gml-security-v33-automatic-research",
        "gml-security-v34-report-custody",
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
    }:
        signatures |= NOTIFICATION_SIGNATURES
    if profile in {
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
    }:
        signatures |= {
            "read_administration_risk_inventory(uuid,text,uuid,text)",
            "read_administration_risk_review(uuid,uuid)",
            "review_administration_risk(uuid,uuid,integer)",
        }
    identity = connection.execute(
        text(
            "SELECT current_user=session_user,rolcanlogin,rolsuper,rolcreatedb,"
            "rolcreaterole,rolreplication,rolbypassrls FROM pg_roles "
            "WHERE rolname=session_user"
        )
    ).all()
    if [tuple(row) for row in identity] != [
        (True, True, False, False, False, False, False)
    ]:
        raise ValueError(_ERROR)
    require_runtime_role(connection)
    memberships = connection.execute(
        text(
            "SELECT c.rolname,m.inherit_option,m.set_option,m.admin_option "
            "FROM pg_auth_members m JOIN pg_roles c ON c.oid=m.roleid "
            "JOIN pg_roles u ON u.oid=m.member WHERE u.rolname=session_user "
            "ORDER BY c.rolname LIMIT 2"
        )
    ).all()
    if [tuple(row) for row in memberships] != [(RUNTIME, True, False, False)]:
        raise ValueError(_ERROR)
    schema = connection.execute(
        text(
            "SELECT pg_get_userbyid(nspowner),"
            "has_schema_privilege(current_user,oid,'USAGE'),"
            "has_schema_privilege(current_user,oid,'CREATE'),"
            "has_schema_privilege(current_user,oid,'USAGE WITH GRANT OPTION'),"
            "has_database_privilege(current_user,current_database(),'CREATE') "
            "FROM pg_namespace WHERE nspname='gmi'"
        )
    ).all()
    if [tuple(row) for row in schema] != [
        ("gmi_schema_owner", True, False, False, False)
    ]:
        raise ValueError(_ERROR)
    broad = connection.scalar(
        text("""
SELECT EXISTS(
    SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname NOT IN ('pg_catalog','information_schema')
    AND n.nspname NOT LIKE 'pg_toast%' AND n.nspname NOT LIKE 'pg_temp_%'
    AND (
        CASE WHEN c.relkind IN ('r','p','v','m','f') THEN
            has_any_column_privilege(current_user,c.oid,
                'SELECT,INSERT,UPDATE,REFERENCES')
            OR has_table_privilege(current_user,c.oid,
                'DELETE,TRUNCATE,TRIGGER,MAINTAIN')
        WHEN c.relkind='S' THEN
            has_sequence_privilege(current_user,c.oid,'USAGE,SELECT,UPDATE')
        ELSE false END
        OR pg_get_userbyid(c.relowner) IN (session_user,:role)
    )
)
OR EXISTS(
    SELECT 1 FROM pg_namespace n
    WHERE n.nspname NOT IN ('pg_catalog','information_schema','public','gmi')
    AND n.nspname NOT LIKE 'pg_toast%' AND n.nspname NOT LIKE 'pg_temp_%'
    AND has_schema_privilege(current_user,n.oid,'CREATE')
)
OR has_schema_privilege(current_user,'public','CREATE')
"""),
        dict(role=RUNTIME),
    )
    if broad is not False:
        raise ValueError(_ERROR)
    functions = connection.execute(
        text("""
SELECT n.nspname,p.proname||'('||
    replace(oidvectortypes(p.proargtypes),', ',',')||')' AS signature,
    has_function_privilege(current_user,p.oid,'EXECUTE WITH GRANT OPTION')
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname NOT IN ('pg_catalog','information_schema')
    AND n.nspname NOT LIKE 'pg_toast%' AND n.nspname NOT LIKE 'pg_temp_%'
    AND has_function_privilege(current_user,p.oid,'EXECUTE')
ORDER BY n.nspname,p.proname,oidvectortypes(p.proargtypes) LIMIT :limit
"""),
        dict(limit=len(signatures) + 1),
    ).all()
    expected = {("gmi", signature, False) for signature in signatures}
    if len(functions) != len(expected) or {tuple(row) for row in functions} != expected:
        raise ValueError(_ERROR)
