"""SC48 allowance successor; retain immutable SC47 definitions and grant audit.

No table, privilege, allocation value or provider permission is created here.
The migration must admit the exact predecessor before replacing these bodies.
"""

from game_market_intel.storage.postgresql import official_web_allowance_schema as prior
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL only; finite v1 keeps its original supplier-period accounting.
# ruff: noqa: E501
CONFIGURE = replace_once(
    prior.CONFIGURE,
    """       OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(v) key)
          IS DISTINCT FROM ARRAY['account_sha256','allocated_credits','authority_sha256','enabled','period_ends_at','period_starts_at','request_limit','revision','verified_at','version']
       OR v->>'version' IS DISTINCT FROM 'official-web-allowance-v1'
""",
    """       OR (CASE v->>'version'
            WHEN 'official-web-allowance-v1' THEN
              (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(v) key)
                IS DISTINCT FROM ARRAY['account_sha256','allocated_credits','authority_sha256','enabled','period_ends_at','period_starts_at','request_limit','revision','verified_at','version']
            WHEN 'official-web-allowance-v2' THEN
              (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(v) key)
                IS DISTINCT FROM ARRAY['account_sha256','allocated_credits','authority_sha256','billing_basis','enabled','request_limit','revision','starts_at','verified_at','version','window_seconds']
              OR v->>'billing_basis' IS DISTINCT FROM 'pay_as_you_go'
              OR jsonb_typeof(v->'window_seconds') IS DISTINCT FROM 'number'
              OR v->>'window_seconds' IS DISTINCT FROM '86400'
            ELSE true END)
""",
)
CONFIGURE = replace_once(
    CONFIGURE,
    """    starts:=(v->>'period_starts_at')::timestamptz;
    ends:=(v->>'period_ends_at')::timestamptz;
    verified:=(v->>'verified_at')::timestamptz;
    IF starts IS NULL OR ends IS NULL OR verified IS NULL OR NOT isfinite(starts)
       OR NOT isfinite(ends) OR NOT isfinite(verified)
       OR NOT (starts<=verified AND verified<=clock_timestamp() AND clock_timestamp()<ends)
    THEN RAISE EXCEPTION 'Web allowance supplier period unavailable.'; END IF;
""",
    """    verified:=(v->>'verified_at')::timestamptz;
    IF v->>'version'='official-web-allowance-v1' THEN
        starts:=(v->>'period_starts_at')::timestamptz;
        ends:=(v->>'period_ends_at')::timestamptz;
        IF ends IS NULL OR NOT isfinite(ends) OR clock_timestamp()>=ends
        THEN RAISE EXCEPTION 'Web allowance supplier period unavailable.'; END IF;
    ELSE
        starts:=(v->>'starts_at')::timestamptz;
    END IF;
    IF starts IS NULL OR verified IS NULL OR NOT isfinite(starts)
       OR NOT isfinite(verified)
       OR NOT (starts<=verified AND verified<=clock_timestamp())
    THEN RAISE EXCEPTION 'Web allowance supplier period unavailable.'; END IF;
""",
)
CONFIGURE = replace_once(
    CONFIGURE,
    """           OR NOT ((starts=(previous.policy->>'period_starts_at')::timestamptz
                     AND ends=(previous.policy->>'period_ends_at')::timestamptz)
                OR starts>=(previous.policy->>'period_ends_at')::timestamptz)
""",
    """           OR (CASE
                WHEN v->>'version'='official-web-allowance-v1'
                  AND previous.policy->>'version'='official-web-allowance-v1' THEN
                  NOT ((starts=(previous.policy->>'period_starts_at')::timestamptz
                          AND ends=(previous.policy->>'period_ends_at')::timestamptz)
                       OR starts>=(previous.policy->>'period_ends_at')::timestamptz)
                WHEN v->>'version'='official-web-allowance-v2'
                  AND previous.policy->>'version'='official-web-allowance-v2' THEN
                  starts IS DISTINCT FROM (previous.policy->>'starts_at')::timestamptz
                ELSE
                  -- A change of quota basis is a newly audited authorization,
                  -- never a silent extension or reinterpretation of old grants.
                  v->>'authority_sha256' IS NOT DISTINCT FROM previous.policy->>'authority_sha256'
                  OR starts<(previous.policy->>'verified_at')::timestamptz
                END)
""",
)

REQUIRE = replace_once(
    prior.REQUIRE,
    "    requests bigint; spent numeric; held numeric; overage boolean;\n",
    "    requests bigint; spent numeric; held numeric; overage boolean; continuing boolean;\n",
)
REQUIRE = replace_once(
    REQUIRE,
    """       OR NOT ((policy->>'period_starts_at')::timestamptz<=stamp
            AND stamp<(policy->>'period_ends_at')::timestamptz)
    THEN RAISE EXCEPTION 'Web supplier allowance unavailable.'; END IF;
    starts:=(policy->>'period_starts_at')::timestamptz;
    ends:=(policy->>'period_ends_at')::timestamptz;
""",
    """       OR NOT COALESCE(CASE policy->>'version'
            WHEN 'official-web-allowance-v1' THEN
              (policy->>'period_starts_at')::timestamptz<=stamp
              AND stamp<(policy->>'period_ends_at')::timestamptz
            WHEN 'official-web-allowance-v2' THEN
              policy->>'billing_basis'='pay_as_you_go'
              AND policy->>'window_seconds'='86400'
              AND (policy->>'starts_at')::timestamptz<=stamp
            ELSE false END,false)
       OR (policy->>'verified_at')::timestamptz>stamp
    THEN RAISE EXCEPTION 'Web supplier allowance unavailable.'; END IF;
    continuing:=policy->>'version'='official-web-allowance-v2';
    starts:=CASE WHEN continuing THEN stamp-interval '86400 seconds'
        ELSE (policy->>'period_starts_at')::timestamptz END;
    ends:=(policy->>'period_ends_at')::timestamptz;
""",
)
REQUIRE = replace_once(
    REQUIRE,
    """    SELECT count(*) FILTER(WHERE r.record->>'credits' IS NULL
                 OR ((r.record->>'dispatched_at')::timestamptz>=starts
                   AND (r.record->>'dispatched_at')::timestamptz<ends)),
        COALESCE(sum((r.record#>>'{credits,charged_credits}')::numeric)
          FILTER(WHERE (r.record->>'dispatched_at')::timestamptz>=starts
            AND (r.record->>'dispatched_at')::timestamptz<ends),0),
        COALESCE(sum((r.record#>>'{binding,supplier_quote,maximum_credits}')::numeric)
          FILTER(WHERE r.record->>'credits' IS NULL),0),
        COALESCE(bool_or((r.record#>>'{credits,charged_credits}')::numeric
          >(r.record#>>'{binding,supplier_quote,maximum_credits}')::numeric),false)
      INTO requests,spent,held,overage
      FROM gmi.official_web_collection_records r
      WHERE r.record#>>'{binding,supplier_quote,account_sha256}'=quote->>'account_sha256'
        AND r.record->>'state'<>'released' AND r.operation_id<>operation;
""",
    """    WITH inventory AS (
      SELECT r.record,CASE WHEN continuing THEN
          r.record->>'state'<>'finished'
          OR COALESCE(GREATEST((r.record->>'completed_at')::timestamptz,
                (r.record#>>'{credits,verified_at}')::timestamptz)>starts,true)
        ELSE (r.record->>'dispatched_at')::timestamptz>=starts
          AND (r.record->>'dispatched_at')::timestamptz<ends
        END AS counted
      FROM gmi.official_web_collection_records r
      WHERE r.record#>>'{binding,supplier_quote,account_sha256}'=quote->>'account_sha256'
        AND r.record->>'state'<>'released' AND r.operation_id<>operation)
    SELECT count(*) FILTER(WHERE r.record->>'credits' IS NULL OR r.counted),
        COALESCE(sum((r.record#>>'{credits,charged_credits}')::numeric)
          FILTER(WHERE r.counted),0),
        COALESCE(sum((r.record#>>'{binding,supplier_quote,maximum_credits}')::numeric)
          FILTER(WHERE r.record->>'credits' IS NULL),0),
        COALESCE(bool_or((r.record#>>'{credits,charged_credits}')::numeric
          >(r.record#>>'{binding,supplier_quote,maximum_credits}')::numeric),false)
      INTO requests,spent,held,overage FROM inventory r;
""",
)

FUNCTIONS = (
    (prior.CONFIGURE_SIGNATURE, prior.CONFIGURE, CONFIGURE),
    (prior.REQUIRE_SIGNATURE, prior.REQUIRE, REQUIRE),
)
