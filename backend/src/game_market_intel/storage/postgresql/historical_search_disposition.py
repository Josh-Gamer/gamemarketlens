"""Finance-only historical assessment of one explicitly authorized search.

Only commitments are tracked here. The operator supplies the reduced evidence
in a separate committed transaction. The original receipt stays immutable.
"""

# Fixed PostgreSQL bodies, matched against the admitted predecessor.
# ruff: noqa: E501

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

PROOF_DIGEST = "dddc886b2fd451ad6d74a9e2f8e7c80206d6605dd0991143690b3798d14f8569"
SUPPLIER_ROW_DIGEST = "228267c3ae74a1e9c054dfaee604c8a094d9317b86c90c2ff2a4b2b082e5b286"
VERSION = "historical-single-search-v1"

# The original binding digest commits the owner, key, request, operation and quote.
# Recheck conflicts at finance posting as well as at operator deposit.
_NO_CONFLICT = """
    NOT EXISTS(SELECT 1 FROM gmi.official_web_collection_records other
        WHERE other.operation_id<>item.operation_id
          AND other.record#>>'{binding,supplier_quote,account_sha256}'=item.record#>>'{binding,supplier_quote,account_sha256}'
          AND other.record#>>'{binding,request,version}'='official-web-search-v1'
          AND (other.record#>>'{observation,receipt,request_id}'=e->>'candidate_supplier_request_id'
               OR ((other.record->>'dispatched_at')::timestamptz<=(item.record->>'completed_at')::timestamptz
                  AND COALESCE((other.record->>'completed_at')::timestamptz,'infinity')>=(item.record->>'dispatched_at')::timestamptz)))
    AND NOT EXISTS(SELECT 1 FROM gmi.administration_web_log_evidence other
        WHERE other.operation_id<>item.operation_id AND other.evidence->>'account_sha256'=e->>'account_sha256'
          AND COALESCE(other.evidence->>'supplier_request_id',other.evidence->>'candidate_supplier_request_id')=e->>'candidate_supplier_request_id')
"""

_ELIGIBLE = (
    """
    item.operation_id::text=e->>'operation_id' AND item.attempt_id::text=e->>'attempt_id'
    AND item.binding_sha256=e->>'binding_sha256'
    AND item.record#>>'{binding,supplier_quote,account_sha256}'=e->>'account_sha256'
    AND item.record#>>'{binding,request,version}'='official-web-search-v1'
    AND item.record#>>'{binding,supplier_quote,reserve_usd_nano}'='8000000'
    AND (e->>'candidate_credits')::numeric<=(item.record#>>'{binding,supplier_quote,maximum_credits}')::numeric
    AND item.record#>>'{observation,receipt,response_sha256}'=e->>'source_response_sha256'
    AND item.record#>>'{observation,receipt,request_id_status}'='invalid'
    AND item.record#>>'{observation,receipt,request_id}' IS NULL
    AND item.record#>>'{observation,status_code}'='200' AND item.record#>>'{observation,body_complete}'='true'
    AND item.record->>'state'='finished' AND item.record->>'failure'='web_response_invalid'
    AND item.record->>'snapshot' IS NULL AND item.record->>'credits' IS NULL
    AND item.record#>>'{observation,receipt,usage,exceeds_credit_bound}' IS DISTINCT FROM 'true'
    AND (item.record#>>'{observation,receipt,usage,reported_credits}' IS NULL OR
         (item.record#>>'{observation,receipt,usage,reported_credits}')::numeric<=(item.record#>>'{binding,supplier_quote,maximum_credits}')::numeric)
    AND (e->>'logged_at')::timestamptz BETWEEN (item.record->>'dispatched_at')::timestamptz AND (item.record->>'completed_at')::timestamptz
    AND e->>'candidate_supplier_request_id'<>e->>'lookup_request_id'
    AND encode(sha256(convert_to(replace(item.record#>>'{binding,request,scope,game_title}','"',' ')||
        ' official updates developer announcements','UTF8')),'hex')=e->>'query_sha256'
    AND """
    + _NO_CONFLICT
)


def retain(definition: str) -> str:
    """Deposit only the preapproved manifest, or keep using exact-ID retention."""
    definition = replace_once(
        definition,
        "digest text; observed timestamptz;",
        "digest text; observed timestamptz; e jsonb:=p_row;",
    )
    start = "    IF p_row IS NULL OR jsonb_typeof(p_row)"
    definition = replace_once(
        definition,
        start,
        f"""    IF e->>'version'='{VERSION}' THEN
        IF octet_length(e::text)>3072 OR encode(sha256(gmi.news_binding_canonical(e,0)),'hex') IS DISTINCT FROM '{PROOF_DIGEST}'
            OR p_envelope IS DISTINCT FROM e->>'envelope_sha256'
            OR p_verified IS NULL OR NOT isfinite(p_verified) OR p_verified>clock_timestamp()
        THEN RAISE EXCEPTION 'Historical search evidence differs from approval.'; END IF;
        PERFORM pg_advisory_xact_lock(18413,14);
        SELECT * INTO STRICT item FROM gmi.official_web_collection_records WHERE operation_id=p_operation FOR UPDATE;
        IF ({_ELIGIBLE}) IS NOT TRUE OR p_verified<(item.record->>'completed_at')::timestamptz
        THEN RAISE EXCEPTION 'Historical search attribution is unavailable.'; END IF;
    ELSE
        IF encode(sha256(convert_to((e->>'account_sha256')||'/'||(e->>'supplier_request_id'),'UTF8')),'hex')='{SUPPLIER_ROW_DIGEST}'
        THEN
            PERFORM pg_advisory_xact_lock(18413,14);
            IF EXISTS(SELECT 1 FROM gmi.administration_web_log_evidence WHERE receipt_sha256='{PROOF_DIGEST}')
            THEN RAISE EXCEPTION 'Supplier row already retained for historical financial review.'; END IF;
        END IF;
"""
        + start,
    )
    return replace_once(
        definition,
        "    digest:=encode(sha256(",
        "    END IF;\n    digest:=encode(sha256(",
    )


def assess(definition: str) -> str:
    definition = replace_once(
        definition,
        "source_index integer; received bytea;",
        "source_index integer; e jsonb; historical boolean; received bytea;",
    )
    anchor = "    IF proof.deposit_xid=pg_current_xact_id()"
    definition = replace_once(
        definition,
        anchor,
        f"""    e:=proof.evidence; historical:=e->>'version'='{VERSION}';
    IF historical AND (proof.receipt_sha256 IS DISTINCT FROM '{PROOF_DIGEST}'
        OR proof.envelope_sha256 IS DISTINCT FROM e->>'envelope_sha256' OR attempt.day::text IS DISTINCT FROM e->>'original_day'
        OR ({_ELIGIBLE}) IS NOT TRUE)
    THEN RAISE EXCEPTION 'Historical search no longer meets its disposition conditions.'; END IF;
"""
        + anchor,
    )
    definition = replace_once(
        definition,
        "('version','matched-log-full-reservation-v1','binding_sha256'",
        "('version',CASE WHEN historical THEN e->>'version' ELSE 'matched-log-full-reservation-v1' END,'binding_sha256'",
    )
    definition = replace_once(
        definition,
        "IF step='credits' AND item.record->>'credits' IS NOT NULL",
        "IF step='credits' AND (historical OR item.record->>'credits' IS NOT NULL)",
    )
    # Register the administrator's authorization before invoking the private money
    # command. All writes, including the audit row, roll back together on refusal.
    first = definition.index("    result:=jsonb_build_object('request_id'")
    last = definition.index("    RETURN result;", first)
    posting = definition[first:last]
    definition = replace_once(definition, posting, "")
    posting = replace_once(
        posting,
        "    INSERT INTO",
        """    IF historical THEN
        result:=result||jsonb_build_object('basis',e->>'version','original_request_id_missing',true,'actual_units',NULL);
    END IF;
    INSERT INTO""",
    )
    anchor = "    source_index:=CASE WHEN"
    return replace_once(definition, anchor, posting + anchor)


def validate(definition: str) -> str:
    definition = replace_once(
        definition,
        "OR e->>'version' IS DISTINCT FROM 'matched-log-full-reservation-v1'",
        f"OR e->>'version' IS NULL OR e->>'version' NOT IN('matched-log-full-reservation-v1','{VERSION}')",
    )
    original_evidence = "           OR e->>'request_log_sha256' IS DISTINCT FROM v#>>'{credits,evidence_sha256}'\n"
    definition = replace_once(definition, original_evidence, "\n")
    definition = replace_once(
        definition,
        """           OR jsonb_typeof(v->'credits') IS DISTINCT FROM 'object'
           OR (v#>>'{credits,charged_credits}')::numeric>(q->>'maximum_credits')::numeric""",
        """           OR (e->>'version'='matched-log-full-reservation-v1' AND (
                jsonb_typeof(v->'credits') IS DISTINCT FROM 'object'
                OR (v#>>'{credits,charged_credits}')::numeric>(q->>'maximum_credits')::numeric
                OR e->>'request_log_sha256' IS DISTINCT FROM v#>>'{credits,evidence_sha256}'
                OR v#>>'{observation,receipt,request_id_status}' IS DISTINCT FROM 'reported'))""",
    )
    original_id = "           OR v#>>'{observation,receipt,request_id_status}' IS DISTINCT FROM 'reported'\n"
    return replace_once(
        definition,
        original_id,
        f"""           OR (e->>'version'='{VERSION}' AND (
                e->>'request_log_sha256' IS DISTINCT FROM '{PROOF_DIGEST}' OR q->>'reserve_usd_nano' IS DISTINCT FROM '8000000'
                OR b#>>'{{request,version}}' IS DISTINCT FROM 'official-web-search-v1' OR v->>'credits' IS NOT NULL
                OR v->>'failure' IS DISTINCT FROM 'web_response_invalid' OR v->>'snapshot' IS NOT NULL
                OR v#>>'{{observation,status_code}}' IS DISTINCT FROM '200' OR v#>>'{{observation,body_complete}}' IS DISTINCT FROM 'true'
                OR v#>>'{{observation,receipt,request_id_status}}' IS DISTINCT FROM 'invalid'
                OR v#>>'{{observation,receipt,request_id}}' IS NOT NULL))
""",
    )


def command(definition: str) -> str:
    anchor = "    old:=item.record;"
    return replace_once(
        definition,
        anchor,
        anchor
        + f"""
    IF p_action='assessment' AND v#>>'{{budget_assessment,version}}'='{VERSION}' AND NOT EXISTS(
        SELECT 1 FROM gmi.administration_web_log_postings p JOIN gmi.administration_web_log_evidence d USING(operation_id)
        WHERE p.operation_id=p_operation AND d.receipt_sha256='{PROOF_DIGEST}'
          AND p.outcome->>'basis'='{VERSION}' AND p.outcome->>'owner_user_id'=p_owner::text
          AND d.receipt_sha256=v#>>'{{budget_assessment,request_log_sha256}}'
          AND d.envelope_sha256=v#>>'{{budget_assessment,log_response_sha256}}'
          AND p.outcome->>'assessed_at'=v#>>'{{budget_assessment,assessed_at}}'
          AND d.evidence->>'binding_sha256'=p_binding)
    THEN RAISE EXCEPTION 'Historical disposition requires its authorized financial posting.'; END IF;
    IF p_action='credits' AND encode(sha256(convert_to((v#>>'{{binding,supplier_quote,account_sha256}}')||'/'||
        (v#>>'{{observation,receipt,request_id}}'),'UTF8')),'hex')='{SUPPLIER_ROW_DIGEST}'
       AND EXISTS(SELECT 1 FROM gmi.administration_web_log_evidence WHERE receipt_sha256='{PROOF_DIGEST}')
    THEN RAISE EXCEPTION 'Search log already retained for financial review.'; END IF;""",
    )
