"""Product-scoped personal cooldown projection; no implicit policy adoption."""

# Keep reviewed PostgreSQL function literals byte-exact in the catalog.
# ruff: noqa: E501
TABLE = "product_personal_risk"
FUNCTIONS = ("project_product_personal_risk", "public_product_cooldown")
SIGNATURES = ("project_product_personal_risk()", "public_product_cooldown(uuid)")

DDL = """
CREATE TABLE gmi.product_personal_risk (
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    closed_at timestamptz NOT NULL CHECK(isfinite(closed_at)),
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 64),
    pending boolean NOT NULL,
    PRIMARY KEY(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,attempt_id)
        REFERENCES gmi.daily_product_attempts(owner_user_id,attempt_id)
        ON DELETE RESTRICT
);
CREATE INDEX product_personal_risk_pending
    ON gmi.product_personal_risk(owner_user_id,closed_at,attempt_id) WHERE pending;
"""

PROJECT = """
CREATE FUNCTION gmi.project_product_personal_risk() RETURNS trigger
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $product_risk$
DECLARE closed timestamptz; unverified boolean;
BEGIN
    -- AFTER the journal's immutable binding/sequence checks, in the same
    -- transaction. No global lock, queue mutation, settlement or provider call.
    closed:=(NEW.state->>'closed_at')::timestamptz;
    IF closed IS NULL THEN RETURN NEW; END IF;
    SELECT EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state->'stages') s
        WHERE s->>'state'='uncertain'
          AND (s->>'dispatched_at' IS NOT NULL
               OR s->>'late_invocation_observed_at' IS NOT NULL))
    INTO unverified;
    INSERT INTO gmi.product_personal_risk(
        owner_user_id,attempt_id,closed_at,revision,pending)
    VALUES(NEW.owner_user_id,NEW.attempt_id,closed,NEW.revision,unverified)
    ON CONFLICT(owner_user_id,attempt_id) DO UPDATE
        SET revision=EXCLUDED.revision,pending=EXCLUDED.pending
        WHERE gmi.product_personal_risk.closed_at=EXCLUDED.closed_at
          AND gmi.product_personal_risk.revision<EXCLUDED.revision;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Product risk projection binding conflict.';
    END IF;
    RETURN NEW;
END;
$product_risk$;
"""

COOLDOWN = """
CREATE FUNCTION gmi.public_product_cooldown(p_owner uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $product_cooldown$
DECLARE stamp timestamptz:=statement_timestamp(); result jsonb;
BEGIN
    -- Internal projection: only existing purpose-specific server functions call
    -- it. Ordinary sessions receive no direct execute permission.
    IF p_owner IS NULL OR gmi.designated_test_account(p_owner)
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_control
           WHERE singleton=1 AND active_version='public-five-stage-2026-10-10-v1')
    THEN RETURN NULL; END IF;
    WITH pending AS MATERIALIZED (
        SELECT attempt_id,closed_at FROM gmi.product_personal_risk
        WHERE owner_user_id=p_owner AND pending
          AND closed_at>stamp-interval '4 hours' AND closed_at<=stamp
    ), counted AS (
        SELECT attempt_id,closed_at,count(*) OVER(
            ORDER BY closed_at RANGE BETWEEN interval '3599.999999 seconds'
            PRECEDING AND CURRENT ROW) AS products
        FROM pending
    ), selected AS (
        SELECT * FROM counted
        WHERE closed_at>stamp-interval '3 hours' AND products>=3
        ORDER BY closed_at DESC,attempt_id DESC LIMIT 1
    )
    SELECT jsonb_build_object(
        'owner_user_id',p_owner,
        'policy_version','public-five-stage-2026-10-10-v1',
        'triggered_at',s.closed_at,
        'recovers_at',s.closed_at+interval '3 hours',
        'trigger_product_id',s.attempt_id,
        'qualifying_products',s.products,
        'contributing_product_ids',(
            SELECT jsonb_agg(p.attempt_id ORDER BY p.closed_at,p.attempt_id)
            FROM (SELECT * FROM pending p
                WHERE p.closed_at>s.closed_at-interval '1 hour'
                  AND p.closed_at<=s.closed_at
                ORDER BY p.closed_at DESC,p.attempt_id DESC LIMIT 3) p))
    INTO result FROM selected s;
    -- Expiry and early verified recovery need no write or running scheduler.
    -- Historical risk remains held by the independent monetary ledger.
    RETURN result;
END;
$product_cooldown$;
"""

BACKFILL = """
INSERT INTO gmi.product_personal_risk(
    owner_user_id,attempt_id,closed_at,revision,pending)
SELECT owner_user_id,attempt_id,(state->>'closed_at')::timestamptz,revision,
    EXISTS(SELECT 1 FROM jsonb_array_elements(state->'stages') s
        WHERE s->>'state'='uncertain'
          AND (s->>'dispatched_at' IS NOT NULL
               OR s->>'late_invocation_observed_at' IS NOT NULL))
FROM gmi.daily_product_attempts WHERE state->>'closed_at' IS NOT NULL;
"""

TRIGGER = """
CREATE TRIGGER product_personal_risk_projection
AFTER INSERT OR UPDATE OF state,revision ON gmi.daily_product_attempts
FOR EACH ROW EXECUTE FUNCTION gmi.project_product_personal_risk();
"""

# Only this exact already-adopted ordinary policy selects the new semantics.
# Older profiles/policies remain independent until the successor is adopted.
PRIOR_PREDICATE = """    IF NOT gmi.designated_test_account(p_owner) AND EXISTS(
        SELECT 1 FROM gmi.model_risk_isolations trigger_event
        WHERE trigger_event.owner_user_id=p_owner AND trigger_event.resolved_at IS NULL
            AND trigger_event.isolated_at>statement_timestamp()-interval '3 hours'
            AND (SELECT count(*) FROM gmi.model_risk_isolations prior_event
                WHERE prior_event.owner_user_id=p_owner AND prior_event.resolved_at IS NULL
                    AND prior_event.isolated_at<=trigger_event.isolated_at
                    AND prior_event.isolated_at>trigger_event.isolated_at-interval '1 hour')>=3)
    THEN RETURN 'owner_risk_rate_limit'; END IF;"""

PRODUCT_PREDICATE = (
    """    IF EXISTS(SELECT 1 FROM gmi.daily_product_control
        WHERE singleton=1 AND active_version='public-five-stage-2026-10-10-v1')
    THEN
        IF gmi.public_product_cooldown(p_owner) IS NOT NULL
        THEN RETURN 'owner_risk_rate_limit'; END IF;
    ELSE
"""
    + PRIOR_PREDICATE
    + """
    END IF;"""
)

APPROVED_POLICY_GUARD = """
    IF p_limits->>'version'='public-five-stage-2026-10-10-v1'
       AND p_limits<>jsonb_build_object(
           'version','public-five-stage-2026-10-10-v1','timezone','UTC',
           'successful_reports',5,'paid_attempts',8,'risk_units',10000000000::bigint)
    THEN RAISE EXCEPTION 'Approved public policy parameters differ.'; END IF;
"""


def security_statements() -> tuple[str, ...]:
    return (
        f"ALTER TABLE gmi.{TABLE} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE gmi.{TABLE} FORCE ROW LEVEL SECURITY",
        f"REVOKE ALL ON gmi.{TABLE} FROM PUBLIC",
        f"GRANT SELECT,INSERT,UPDATE ON gmi.{TABLE} TO gmi_auth_function_owner",
        f"CREATE POLICY {TABLE}_functions ON gmi.{TABLE} "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
    )
