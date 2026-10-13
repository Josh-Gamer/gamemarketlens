"""Candidate saved B receipt read using current, not execution-session, authority.

Installed by SC31; adopting that successor in production requires separate approval.
No model/source dispatch, accounting mutation or credential fields are exposed.
"""

SIGNATURE = "read_competition_publication(uuid,text,uuid)"

READ = """
CREATE FUNCTION gmi.read_competition_publication(p_owner uuid,p_report text,p_run uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_publication$
DECLARE item gmi.competition_collection_runs%ROWTYPE; saved bytea;
BEGIN
    saved:=gmi.read_competition_collection(p_owner,p_report,p_run);
    IF saved IS NULL THEN RETURN NULL; END IF;
    SELECT * INTO item FROM gmi.competition_collection_runs
        WHERE owner_user_id=p_owner AND report_id=p_report AND run_id=p_run;
    IF item.run_id IS NULL OR item.state IS DISTINCT FROM 'collected'
       OR item.bundle_sha256 IS DISTINCT FROM encode(sha256(saved),'hex')
    THEN RETURN NULL; END IF;
    RETURN jsonb_build_object(
        'product_attempt_id',item.product_attempt_id,
        'product_request_sha256',item.product_request_sha256,
        'receipt',(to_jsonb(item)-ARRAY['session_id','credential_digest','session_policy',
            'product_attempt_id','product_request_sha256','original_sha256',
            'source_deadline_at','revision','translation_required'])
            || jsonb_build_object('version','competition-collection-run-v1'));
END;
$competition_publication$;
"""
