"""Operation-level receipt checks for closed tasks, including preexisting holds."""

# ruff: noqa: E501

DDL = """
CREATE TABLE gmi.closed_web_fee_control (
    singleton integer PRIMARY KEY CHECK (singleton=1),
    enabled boolean NOT NULL DEFAULT false,
    next_scan_at timestamptz NOT NULL DEFAULT now() CHECK(isfinite(next_scan_at))
);
INSERT INTO gmi.closed_web_fee_control(singleton) VALUES (1);
CREATE TABLE gmi.closed_web_fee_cases (
    operation_id uuid PRIMARY KEY REFERENCES gmi.official_web_collection_records(operation_id),
    discovered_at timestamptz NOT NULL DEFAULT now() CHECK(isfinite(discovered_at)),
    due_at timestamptz CHECK(isfinite(due_at)),
    reason text NOT NULL CHECK(reason IN ('discovered','missing','page_incomplete','unavailable',
        'identity_missing','account_mismatch','over_quote','posting_pending','lease_expired',
        'source_busy','settled','assessed','financial_exception')),
    failures integer NOT NULL DEFAULT 0 CHECK(failures>=0),
    CHECK((due_at IS NULL)=(reason IN ('settled','assessed')))
);
CREATE INDEX closed_web_fee_due ON gmi.closed_web_fee_cases(due_at,operation_id) WHERE due_at IS NOT NULL;
CREATE TABLE gmi.closed_web_fee_reads (
    read_id uuid PRIMARY KEY,
    operation_id uuid NOT NULL REFERENCES gmi.closed_web_fee_cases(operation_id),
    opened_at timestamptz NOT NULL CHECK(isfinite(opened_at)),
    expires_at timestamptz NOT NULL CHECK(expires_at>opened_at AND expires_at<=opened_at+interval '120 seconds'),
    sent_at timestamptz CHECK(sent_at>=opened_at AND sent_at<expires_at),
    finished_at timestamptz CHECK(finished_at>=opened_at AND isfinite(finished_at)),
    outcome text CHECK(outcome IN ('missing','page_incomplete','unavailable','identity_missing','account_mismatch',
        'over_quote','posting_pending','lease_expired','source_busy','settled','assessed','financial_exception')),
    CHECK((outcome IS NULL)=(finished_at IS NULL)),
    UNIQUE(operation_id,read_id)
);
CREATE UNIQUE INDEX closed_web_fee_one_live ON gmi.closed_web_fee_reads(operation_id)
    WHERE finished_at IS NULL;
"""

DISCOVER = """
CREATE FUNCTION gmi.discover_closed_web_fees() RETURNS integer
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $discover$
DECLARE stamp timestamptz:=clock_timestamp(); found_count integer;
BEGIN
    IF NOT EXISTS(SELECT 1 FROM gmi.closed_web_fee_control WHERE singleton=1 AND enabled AND next_scan_at<=stamp)
        THEN RETURN 0; END IF;
    PERFORM singleton FROM gmi.closed_web_fee_control
        WHERE singleton=1 AND enabled AND next_scan_at<=stamp FOR UPDATE SKIP LOCKED;
    IF NOT FOUND THEN RETURN 0; END IF;
    INSERT INTO gmi.closed_web_fee_cases(operation_id,due_at,reason)
    SELECT r.operation_id,stamp,'discovered' FROM gmi.official_web_collection_records r
      JOIN gmi.product_jobs j ON (j.owner_user_id,j.request_id)=(r.owner_user_id,r.attempt_id)
      JOIN gmi.daily_product_attempts a ON (a.owner_user_id,a.attempt_id)=(r.owner_user_id,r.attempt_id)
      WHERE j.closed_at IS NOT NULL AND j.worker_id IS NULL AND j.lease_expires_at IS NULL
        AND a.state->>'closed_at' IS NOT NULL
        AND r.record->>'dispatched_at' IS NOT NULL AND r.record->>'state'<>'released'
        AND r.record->>'money' IS NULL AND r.record->>'budget_assessment' IS NULL
        AND (r.record#>>'{binding,supplier_quote,reserve_usd_nano}')::bigint>0
        AND NOT EXISTS(SELECT FROM gmi.closed_web_fee_cases c WHERE c.operation_id=r.operation_id)
      ORDER BY j.closed_at,r.operation_id LIMIT 32 ON CONFLICT(operation_id) DO NOTHING;
    GET DIAGNOSTICS found_count=ROW_COUNT;
    UPDATE gmi.closed_web_fee_control SET next_scan_at=stamp+
        CASE WHEN found_count=32 THEN interval '5 seconds' ELSE interval '5 minutes' END WHERE singleton=1;
    RETURN found_count;
END $discover$;
"""

# Cases survive both process loss and the original research retention window.
# Short source contention does not grow the progressively spaced supplier schedule.
CLOSE = """
CREATE FUNCTION gmi.finish_closed_web_fee_internal(p_read uuid,p_reason text) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog,gmi,pg_temp AS $finish$
DECLARE item gmi.closed_web_fee_reads%ROWTYPE; stamp timestamptz:=clock_timestamp();
BEGIN
    SELECT * INTO STRICT item FROM gmi.closed_web_fee_reads WHERE read_id=p_read FOR UPDATE;
    IF item.finished_at IS NOT NULL THEN
        IF item.outcome IS DISTINCT FROM p_reason THEN RAISE EXCEPTION 'Fee follow-up result conflicts.'; END IF;
        RETURN;
    END IF;
    UPDATE gmi.closed_web_fee_reads SET finished_at=stamp,outcome=p_reason WHERE read_id=p_read;
    UPDATE gmi.closed_web_fee_cases SET reason=p_reason,
        due_at=CASE WHEN p_reason IN('assessed','settled') THEN NULL
                    WHEN p_reason='source_busy' THEN stamp+interval '1 minute'
                    WHEN p_reason='posting_pending' THEN stamp+interval '5 seconds'
                    ELSE stamp+CASE failures WHEN 0 THEN interval '15 minutes' WHEN 1 THEN interval '1 hour'
                        WHEN 2 THEN interval '6 hours' ELSE interval '24 hours' END END,
        failures=CASE WHEN p_reason IN('settled','assessed','source_busy','posting_pending')
                      THEN failures ELSE least(3,failures+1) END
        WHERE operation_id=item.operation_id;
END $finish$;
"""
