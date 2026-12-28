"""Additive, read-only saved-image capability; never installed by startup."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

FUNCTION = "read_saved_report_image"
SIGNATURE = FUNCTION + "(uuid,text,text,integer,text,boolean)"
# Filled only from the reviewed restricted PostgreSQL acceptance, never at runtime.
CATALOG_SHA256 = "1825ad6918267ceb8c819fe905ed850e7d21a8095cee344f3cca749ce0b00e0e"
REPORT_BOUND_SHA256 = "48bf6660ae55575d62ddb9dd6db5b0d2306ef9cf02e9bcb409d4f04dcfc36054"
SAVED_READ_SHA256 = "49ee40c2f5ce0b3a0e1e1d616a72f4adc3a93ace8fa9a3c657e5ad8291f841b5"
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(1, 1, 1, 1, 1, 2)._asdict())
DDL = """
CREATE FUNCTION gmi.read_saved_report_image(
    p_trial uuid,p_report text,p_digest text,p_game integer,p_use text,p_check boolean
) RETURNS TABLE(state text,configuration jsonb,payload bytea)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $saved_image_read$
DECLARE
    owner_id uuid;
    item gmi.saved_report_visual_admissions%ROWTYPE;
    bytes bytea;
BEGIN
    owner_id:=NULLIF(current_setting('app.current_user_id',true),'')::uuid;
    state:='denied'; configuration:=NULL; payload:=NULL;
    IF owner_id IS NULL OR p_trial IS NULL
       OR p_report IS NULL OR p_report !~ '^report-[0-9a-f]{12}$'
       OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
       OR p_game IS NULL OR p_game<1
       OR p_use IS NULL OR p_use NOT IN ('web','pdf') OR p_check IS NULL
       OR gmi.password_business_guard(owner_id) IS DISTINCT FROM true
       OR NULLIF(current_setting('app.password_session_id',true),'') IS NULL
       OR NULLIF(current_setting('app.password_credential_digest',true),'') IS NULL
       OR gmi.private_research_member(owner_id,p_trial) IS DISTINCT FROM true
    THEN RETURN NEXT; RETURN; END IF;
    -- No row lock, configuration creation, claim consumption or cache mutation.
    SELECT * INTO item FROM gmi.saved_report_visual_admissions
      WHERE owner_user_id=owner_id AND report_id=p_report AND NOT closed;
    IF NOT FOUND THEN
        IF EXISTS(SELECT 1 FROM gmi.saved_report_visual_admissions
            WHERE owner_user_id=owner_id AND report_id=p_report AND closed)
        THEN state:='denied'; ELSE state:='not_saved'; END IF;
        RETURN NEXT; RETURN;
    END IF;
    IF item.configuration->>'canonical_sha256' IS DISTINCT FROM p_digest
       OR item.configuration->>'game_id' IS DISTINCT FROM p_game::text
    THEN state:='changed'; RETURN NEXT; RETURN; END IF;
    IF item.configuration->>'version' IS DISTINCT FROM 'saved-report-visual-v2'
       OR item.configuration->>(p_use || '_preparations') IS DISTINCT FROM '1'
       OR item.display_ends_at IS NULL OR clock_timestamp()<item.starts_at
    THEN RETURN NEXT; RETURN; END IF;
    IF clock_timestamp()>=item.display_ends_at
    THEN state:='expired'; RETURN NEXT; RETURN; END IF;
    bytes:=CASE WHEN p_use='web' THEN item.web_cache ELSE item.pdf_cache END;
    IF bytes IS NULL OR NOT item.claims ? p_use
    THEN state:='not_saved'; RETURN NEXT; RETURN; END IF;
    state:='available'; configuration:=item.configuration;
    IF NOT p_check THEN payload:=bytes; END IF;
    RETURN NEXT;
END;
$saved_image_read$;
"""


def snapshot(connection: Connection) -> object:
    return connection.execute(
        text(CATALOG_SQL), {"tables": [], "functions": [FUNCTION]}
    ).scalar_one()


def admit(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection)) not in {
        CATALOG_SHA256,
        REPORT_BOUND_SHA256,
        SAVED_READ_SHA256,
    }:
        raise ValueError("Saved image read catalog is incompatible.")


def install(connection: Connection) -> None:
    """Explicit operator-authorized additive installation on SC18/19/20."""
    from game_market_intel.storage.postgresql.password_recovery_catalog import (
        admit_password_catalog,
    )
    from game_market_intel.storage.postgresql.security_contract import (
        latest_security_profile,
    )

    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    profile = latest_security_profile(connection)
    if profile not in {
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
        "gml-security-v34-report-custody",
        "gml-security-v30-bound-completion",
        "gml-security-v26-administration",
    }:
        raise ValueError("Saved image reading requires an admitted private profile.")
    admit_password_catalog(connection, revision=profile)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    # A repeat must verify the exact previous installation, never replace it.
    existing = connection.scalar(
        text(
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON "
            "n.oid=p.pronamespace WHERE n.nspname='gmi' AND p.proname=:name"
        ),
        {"name": FUNCTION},
    )
    if existing:
        admit(connection)
        return
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(text(DDL))
    connection.exec_driver_sql(f"REVOKE ALL ON FUNCTION gmi.{SIGNATURE} FROM PUBLIC")
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{SIGNATURE} TO gmi_authenticated_runtime"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    admit(connection)
