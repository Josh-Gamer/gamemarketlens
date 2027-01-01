"""Exact G18M catalog fingerprint, independent of data or task login names.

Generated expectations are reviewed against the frozen Alembic DDL. Never learn
an expected fingerprint at startup. Old catalog compatibility is handled by the
existing admission owner and never grants access to the new cost execution path.
"""

from __future__ import annotations

import hashlib
import json
from typing import Literal, NamedTuple

from sqlalchemy import text
from sqlalchemy.engine import Connection

COST_TABLES = frozenset(
    {
        "research_cost_control",
        "research_cost_owners",
        "research_cost_operations",
    }
)
COST_FUNCTIONS = frozenset(
    {
        "research_cost_command",
        "configure_research_cost",
        "research_cost_revision",
    }
)
COST_CATALOG_SHA256 = "c8a4779ac4b7c459b2cd6cf9138d23dcd572bb3a43245f6d392420494839e433"


class CatalogLimits(NamedTuple):
    tables: int
    columns: int
    constraints: int
    indexes: int
    policies: int
    functions: int


# Reviewed from the delivered DDL, including PostgreSQL 18 NOT NULL constraints.
# Each limit is the largest legal projection + one overflow sentinel. The cost
# profiles have 7 / 11 policies; exact revision fingerprints reject any extras.
COST_CATALOG_LIMITS = CatalogLimits(4, 27, 57, 5, 12, 4)
DISABLEMENT_CATALOG_LIMITS = CatalogLimits(6, 44, 90, 12, 27, 3)

# Every limited input is ordered by its unique catalog key before LIMIT. Aggregate
# order keeps the original canonical representation; no OID enters the fingerprint.
_CATALOG_TEMPLATE = """
SELECT jsonb_build_object(
 'tables', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name) FROM (
    SELECT c.relname AS name,c.relkind,c.relrowsecurity,c.relforcerowsecurity,
      pg_get_userbyid(c.relowner) AS owner,c.relacl::text AS acl
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables)
    ORDER BY c.relname LIMIT {tables}) x),
 'columns', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,attnum) FROM (
    SELECT c.relname AS name,a.attnum,a.attname,
      format_type(a.atttypid,a.atttypmod) AS type,
      a.attnotnull,a.attidentity,a.attgenerated,a.attndims,a.attacl::text AS acl,
      coll.collname AS collation,pg_get_expr(d.adbin,d.adrelid) AS default_expression
    FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
    LEFT JOIN pg_collation coll ON coll.oid=a.attcollation
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables) AND a.attnum>0
      AND NOT a.attisdropped
    ORDER BY c.relname,a.attnum LIMIT {columns}) x),
 'constraints', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,conname) FROM (
    SELECT c.relname AS name,k.conname,k.contype,k.condeferrable,k.condeferred,
      k.convalidated,pg_get_constraintdef(k.oid) AS definition
    FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables)
    ORDER BY c.relname,k.conname,k.oid LIMIT {constraints}) x),
 'indexes', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,definition) FROM (
    SELECT c.relname AS name,i.indisvalid,i.indisready,
      pg_get_indexdef(i.indexrelid) AS definition
    FROM pg_index i JOIN pg_class c ON c.oid=i.indrelid
    JOIN pg_class ix ON ix.oid=i.indexrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables)
    ORDER BY c.relname,ix.relname LIMIT {indexes}) x),
 'policies', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,polname) FROM (
    SELECT c.relname AS name,p.polname,p.polcmd,p.polpermissive,
      ARRAY(SELECT CASE WHEN r=0 THEN 'PUBLIC' ELSE pg_get_userbyid(r) END
        FROM unnest(p.polroles) r ORDER BY 1) AS roles,
      pg_get_expr(p.polqual,p.polrelid) AS using_expression,
      pg_get_expr(p.polwithcheck,p.polrelid) AS check_expression
    FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables)
    ORDER BY c.relname,p.polname LIMIT {policies}) x),
 'triggers', (SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables) AND NOT t.tgisinternal),
 'functions', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,args) FROM (
    SELECT p.proname AS name,p.prokind,p.prosecdef,p.proleakproof,p.proisstrict,
      p.provolatile,p.proparallel,p.proretset,p.proconfig,p.prosrc,
      p.proacl::text AS acl,
      pg_get_userbyid(p.proowner) AS owner,l.lanname AS language,
      oidvectortypes(p.proargtypes) AS args,pg_get_function_result(p.oid) AS result
    FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
    JOIN pg_language l ON l.oid=p.prolang
    WHERE n.nspname='gmi' AND p.proname=ANY(:functions)
    ORDER BY p.proname,oidvectortypes(p.proargtypes) LIMIT {functions}) x),
 'revision_read', has_column_privilege('gmi_auth_function_owner',
    'public.gmi_alembic_version','version_num','SELECT')
)
"""


def catalog_sql(scope: Literal["cost", "disablement"]) -> str:
    """Render only one of two fixed internal scopes, never user-supplied SQL."""
    limits = {"cost": COST_CATALOG_LIMITS, "disablement": DISABLEMENT_CATALOG_LIMITS}[
        scope
    ]
    return _CATALOG_TEMPLATE.format(**limits._asdict())


CATALOG_SQL = catalog_sql("cost")


def cost_catalog_snapshot(connection: Connection) -> object:
    return connection.execute(
        text(CATALOG_SQL),
        {"tables": sorted(COST_TABLES), "functions": sorted(COST_FUNCTIONS)},
    ).scalar_one()


def catalog_fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("utf-8")
    ).hexdigest()


DISABLEMENT_COST_CATALOG_SHA256 = (
    "9ceca0d41d3f71befea4a4d3ac55244d751cee14761c2cfe2beab7355a0c447d"
)


def admit_cost_catalog(connection: Connection) -> None:
    from game_market_intel.storage.postgresql.security_contract import security_profile

    try:
        revision = security_profile(
            connection,
            connection.execute(
                text("SELECT gmi.research_cost_revision()")
            ).scalar_one(),
        )
    except ValueError:
        raise ValueError("Research cost revision is incompatible.") from None
    if revision in {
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
        "gml-security-v1",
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
    }:
        from game_market_intel.storage.postgresql.password_recovery_catalog import (
            admit_password_catalog,
        )

        admit_password_catalog(connection)
        return
    profiles = {
        # Existing revisions retain their exact historical catalog.
        "g18m0014": COST_CATALOG_SHA256,
        "r4ad0015": DISABLEMENT_COST_CATALOG_SHA256,
        "r4it0016": DISABLEMENT_COST_CATALOG_SHA256,
    }
    if revision not in profiles:
        raise ValueError("Research cost revision is incompatible.")
    if catalog_fingerprint(cost_catalog_snapshot(connection)) != profiles[revision]:
        raise ValueError("Research cost catalog is incompatible.")
