CREATE FUNCTION gmi.price_refresh_retire_due() RETURNS timestamptz LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $retire$
DECLARE next_deadline timestamptz;
BEGIN
 WITH batch AS (SELECT p.op FROM gmi.price_refresh p LEFT JOIN gmi.price_refresh_allowance a ON a.op=p.op AND a.owner_id=p.owner_id
    WHERE p.state<>'retired' AND (p.revoked OR a.op IS NULL OR a.withdrawn OR least(a.keep_until,p.keep_until)<=clock_timestamp())
    ORDER BY p.keep_until,p.op LIMIT 64 FOR UPDATE OF p SKIP LOCKED)
 UPDATE gmi.price_refresh p SET state='retired',normalized=NULL FROM batch WHERE p.op=batch.op;
 SELECT min(CASE WHEN p.revoked OR a.withdrawn OR a.op IS NULL THEN clock_timestamp() ELSE least(p.keep_until,a.keep_until) END)
 INTO next_deadline FROM gmi.price_refresh p LEFT JOIN gmi.price_refresh_allowance a ON a.op=p.op AND a.owner_id=p.owner_id
 WHERE p.state<>'retired';
 RETURN next_deadline;
END;$retire$;
