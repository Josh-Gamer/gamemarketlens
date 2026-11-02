"""Private verified-money custody and audited quote recovery.

No migration, runtime grant or UoW installs this candidate. Retain verified
evidence in a committed transaction BEFORE posting via the product command.
Posting refusal keeps the immutable receipt and original hold. The caller must
surface verified-but-unposted liability, never relabel it as unknown or zero.
The review entry point requires a future authenticated operator wrapper; this
private function and a request-supplied actor are not production authority.
"""
# Fixed SQL is exercised against inherited finite ledger constraints.
# ruff: noqa: E501

from game_market_intel.storage.postgresql import official_web_money as money
from game_market_intel.storage.postgresql.private_research_upgrade import successor

TABLES = ("official_web_money_receipts", "official_web_quote_reviews")
RETAIN_SIGNATURE = "retain_official_web_money_internal(uuid,uuid,text,bytea)"
REVIEW_SIGNATURE = "review_official_web_quote_internal(uuid,uuid,uuid,bytea)"
PENDING_SIGNATURE = "official_web_money_pending_internal()"
GUARD_SIGNATURE = "guard_official_web_money_pending_internal()"
IMMUTABLE_SIGNATURE = "immutable_official_web_recovery_internal()"

DDL = """
CREATE TABLE gmi.official_web_money_receipts (
    operation_id uuid PRIMARY KEY REFERENCES gmi.official_web_collection_records(operation_id),
    owner_user_id uuid NOT NULL,
    binding_sha256 text NOT NULL CHECK(binding_sha256 ~ '^[0-9a-f]{64}$'),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 2048),
    evidence jsonb NOT NULL CHECK(evidence=convert_from(content,'UTF8')::jsonb),
    receipt_sha256 text NOT NULL CHECK(receipt_sha256=encode(sha256(content),'hex')),
    retained_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    retained_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    FOREIGN KEY(owner_user_id,operation_id) REFERENCES gmi.official_web_collection_records(owner_user_id,operation_id),
    CHECK(evidence->>'binding_sha256' IS NOT DISTINCT FROM binding_sha256)
);
CREATE TABLE gmi.official_web_quote_reviews (
    operation_id uuid NOT NULL REFERENCES gmi.official_web_money_receipts(operation_id),
    replacement_sha256 text NOT NULL CHECK(replacement_sha256 ~ '^[0-9a-f]{64}$'),
    actor_user_id uuid NOT NULL,
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 4096),
    review jsonb NOT NULL CHECK(review=convert_from(content,'UTF8')::jsonb),
    reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(operation_id,replacement_sha256),
    CHECK(replacement_sha256=encode(sha256(gmi.news_binding_canonical(review->'replacement_quote',0)),'hex')),
    CHECK(review->>'actor_user_id' IS NOT DISTINCT FROM actor_user_id::text)
);
"""

RETAIN = """
CREATE FUNCTION gmi.retain_official_web_money_internal(p_owner uuid,p_operation uuid,p_binding text,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_money_retain$
DECLARE item gmi.official_web_collection_records%ROWTYPE;
    previous gmi.official_web_money_receipts%ROWTYPE; v jsonb; stamp timestamptz;
BEGIN
    PERFORM gmi.lock_official_web_money_internal(p_owner);
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 2048
    THEN RAISE EXCEPTION 'Web verified receipt unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb;
    IF p_content IS DISTINCT FROM gmi.news_binding_canonical(v,0)
       OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(v) key)
          IS DISTINCT FROM ARRAY['actual_usd_nano','binding_sha256','evidence_sha256','verified_at']
       OR v->>'binding_sha256' IS DISTINCT FROM p_binding
       OR COALESCE(v->>'evidence_sha256','') !~ '^[0-9a-f]{64}$'
       OR jsonb_typeof(v->'actual_usd_nano') IS DISTINCT FROM 'number'
       OR COALESCE(v->>'actual_usd_nano','') !~ '^[0-9]+$'
       OR (v->>'actual_usd_nano')::bigint NOT BETWEEN 0 AND 9000000000000000
    THEN RAISE EXCEPTION 'Web verified receipt shape differs.'; END IF;
    SELECT * INTO item FROM gmi.official_web_collection_records
      WHERE owner_user_id=p_owner AND operation_id=p_operation AND binding_sha256=p_binding FOR UPDATE;
    stamp:=(v->>'verified_at')::timestamptz;
    IF NOT FOUND OR item.record->>'dispatched_at' IS NULL
       OR stamp IS NULL OR NOT isfinite(stamp) OR stamp>clock_timestamp()
       OR stamp<(item.record->>'dispatched_at')::timestamptz
       OR (item.record->>'money' IS NOT NULL AND item.record->'money' IS DISTINCT FROM v)
    THEN RAISE EXCEPTION 'Web verified receipt binding differs.'; END IF;
    INSERT INTO gmi.official_web_money_receipts(operation_id,owner_user_id,binding_sha256,content,evidence,receipt_sha256)
      VALUES(p_operation,p_owner,p_binding,p_content,v,encode(sha256(p_content),'hex'))
      ON CONFLICT(operation_id) DO NOTHING;
    SELECT * INTO previous FROM gmi.official_web_money_receipts WHERE operation_id=p_operation;
    IF previous.owner_user_id IS DISTINCT FROM p_owner OR previous.binding_sha256 IS DISTINCT FROM p_binding
       OR previous.content IS DISTINCT FROM p_content
    THEN RAISE EXCEPTION 'Web verified receipt is immutable.'; END IF;
    RETURN previous.content;
END;
$web_money_retain$;
"""

PENDING = """
CREATE FUNCTION gmi.official_web_money_pending_internal()
RETURNS boolean LANGUAGE sql STABLE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_money_pending$
    SELECT EXISTS(SELECT 1 FROM gmi.official_web_money_receipts m
      JOIN gmi.official_web_collection_records r USING(operation_id)
      WHERE r.record->'money' IS DISTINCT FROM m.evidence)
$web_money_pending$;
"""

GUARD = """
CREATE FUNCTION gmi.guard_official_web_money_pending_internal()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_money_guard$
BEGIN
    -- Shared row lock serializes new positive model/source holds with retention.
    -- Existing settlement and known-unsent release remain possible.
    IF NEW.held_units>OLD.held_units AND gmi.official_web_money_pending_internal()
    THEN RAISE EXCEPTION 'Verified web money is pending ledger posting.'; END IF;
    RETURN NEW;
END;
$web_money_guard$;
"""

REVIEW = """
CREATE FUNCTION gmi.review_official_web_quote_internal(p_owner uuid,p_operation uuid,p_actor uuid,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_quote_review$
DECLARE item gmi.official_web_collection_records%ROWTYPE;
    receipt gmi.official_web_money_receipts%ROWTYPE; v jsonb; q jsonb; old_quote jsonb;
    h text; previous bytea;
BEGIN
    PERFORM gmi.lock_official_web_money_internal(p_owner);
    IF p_actor IS NULL OR p_actor='00000000-0000-0000-0000-000000000000'
       OR p_actor IS DISTINCT FROM NULLIF(current_setting('app.operator_user_id',true),'')::uuid
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 4096
    THEN RAISE EXCEPTION 'Web quote review authority unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; q:=v->'replacement_quote';
    IF p_content IS DISTINCT FROM gmi.news_binding_canonical(v,0)
       OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(v) key)
          IS DISTINCT FROM ARRAY['actor_user_id','authority_sha256','reason','receipt_sha256','replacement_quote']
       OR v->>'actor_user_id' IS DISTINCT FROM p_actor::text
       OR COALESCE(v->>'authority_sha256','') !~ '^[0-9a-f]{64}$'
       OR v->>'reason' IS DISTINCT FROM 'verified-price-correction'
    THEN RAISE EXCEPTION 'Web quote review shape differs.'; END IF;
    SELECT * INTO item FROM gmi.official_web_collection_records
      WHERE owner_user_id=p_owner AND operation_id=p_operation FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web reviewed operation unavailable.'; END IF;
    SELECT * INTO receipt FROM gmi.official_web_money_receipts WHERE operation_id=p_operation;
    old_quote:=item.record#>'{binding,supplier_quote}';
    IF NOT FOUND OR receipt.receipt_sha256 IS DISTINCT FROM v->>'receipt_sha256'
       OR receipt.retained_xid=pg_current_xact_id()
       OR item.record->'money' IS DISTINCT FROM receipt.evidence
       OR (receipt.evidence->>'actual_usd_nano')::bigint<=(old_quote->>'reserve_usd_nano')::bigint
       OR (item.record#>>'{credits,charged_credits}')::numeric>(old_quote->>'maximum_credits')::numeric
    THEN RAISE EXCEPTION 'Web over-quote review requires posted verified money.'; END IF;
    -- Only reviewed pricing changes. Supplier/account/allowance/credit limits,
    -- and synthetic status stay bound; corrected prices require a bounded charge.
    IF q-ARRAY['pricing_evidence_sha256','reserve_usd_nano','charge_basis'] IS DISTINCT FROM old_quote-ARRAY['pricing_evidence_sha256','reserve_usd_nano','charge_basis']
       OR q->>'charge_basis' IS DISTINCT FROM 'bounded-incremental-charge'
       OR COALESCE(q->>'pricing_evidence_sha256','') !~ '^[0-9a-f]{64}$'
       OR q->>'pricing_evidence_sha256' IS NOT DISTINCT FROM old_quote->>'pricing_evidence_sha256'
       OR jsonb_typeof(q->'reserve_usd_nano') IS DISTINCT FROM 'number'
       OR COALESCE(q->>'reserve_usd_nano','') !~ '^[0-9]+$'
       OR (q->>'reserve_usd_nano')::bigint NOT BETWEEN (receipt.evidence->>'actual_usd_nano')::bigint AND 9000000000000000
    THEN RAISE EXCEPTION 'Web replacement quote differs from reviewed scope.'; END IF;
    h:=encode(sha256(gmi.news_binding_canonical(q,0)),'hex');
    INSERT INTO gmi.official_web_quote_reviews(operation_id,replacement_sha256,actor_user_id,content,review)
      VALUES(p_operation,h,p_actor,p_content,v) ON CONFLICT(operation_id,replacement_sha256) DO NOTHING;
    SELECT content INTO previous FROM gmi.official_web_quote_reviews
      WHERE operation_id=p_operation AND replacement_sha256=h;
    IF previous IS DISTINCT FROM p_content THEN RAISE EXCEPTION 'Web quote review is immutable.'; END IF;
    RETURN previous;
END;
$web_quote_review$;
"""

IMMUTABLE = """
CREATE FUNCTION gmi.immutable_official_web_recovery_internal()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_recovery_immutable$
BEGIN
    RAISE EXCEPTION 'Web recovery audit is append-only.';
END;
$web_recovery_immutable$;
"""

PROJECT = successor(
    money.PROJECT,
    (
        (
            "    IF TG_OP='UPDATE' THEN",
            """
    IF NEW.record->>'money' IS NOT NULL AND NOT EXISTS(
        SELECT 1 FROM gmi.official_web_money_receipts m
        WHERE m.operation_id=NEW.operation_id AND m.owner_user_id=NEW.owner_user_id
          AND m.binding_sha256=NEW.binding_sha256 AND m.evidence=NEW.record->'money'
          AND m.retained_xid<>pg_current_xact_id())
    THEN RAISE EXCEPTION 'Commit verified web receipt before ledger posting.'; END IF;
    IF TG_OP='UPDATE' THEN""",
        ),
        (
            "           OR EXISTS(SELECT 1 FROM gmi.official_web_collection_records r",
            """           OR gmi.official_web_money_pending_internal()
           OR EXISTS(SELECT 1 FROM gmi.official_web_collection_records r""",
        ),
        (
            "                 AND (r.record#>>'{money,actual_usd_nano}')::bigint>(r.record#>>'{binding,supplier_quote,reserve_usd_nano}')::bigint)",
            """                 AND (r.record#>>'{money,actual_usd_nano}')::bigint>(r.record#>>'{binding,supplier_quote,reserve_usd_nano}')::bigint
                 AND NOT EXISTS(SELECT 1 FROM gmi.official_web_quote_reviews a
                    WHERE a.operation_id=r.operation_id
                      AND a.review->'replacement_quote'=NEW.record#>'{binding,supplier_quote}'))""",
        ),
    ),
)

TRIGGERS = """
CREATE TRIGGER web_verified_pending_reservation BEFORE UPDATE OF held_units
ON gmi.research_cost_control FOR EACH ROW
EXECUTE FUNCTION gmi.guard_official_web_money_pending_internal();
CREATE TRIGGER web_money_receipt_immutable BEFORE UPDATE OR DELETE
ON gmi.official_web_money_receipts FOR EACH ROW
EXECUTE FUNCTION gmi.immutable_official_web_recovery_internal();
CREATE TRIGGER web_quote_review_immutable BEFORE UPDATE OR DELETE
ON gmi.official_web_quote_reviews FOR EACH ROW
EXECUTE FUNCTION gmi.immutable_official_web_recovery_internal();
"""

FUNCTIONS = (RETAIN, PENDING, GUARD, REVIEW, IMMUTABLE, PROJECT)
FUNCTION_SIGNATURES = (
    RETAIN_SIGNATURE,
    PENDING_SIGNATURE,
    GUARD_SIGNATURE,
    REVIEW_SIGNATURE,
    IMMUTABLE_SIGNATURE,
)


def security_statements() -> tuple[str, ...]:
    statements: list[str] = []
    for table in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{table} FROM PUBLIC",
                f"GRANT SELECT,INSERT ON gmi.{table} TO gmi_auth_function_owner",
                f"CREATE POLICY web_recovery_internal ON gmi.{table} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        )
    statements.extend(
        f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        for signature in FUNCTION_SIGNATURES
    )
    return tuple(statements)
