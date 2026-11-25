-- Keep every single-report pilot grant and its original operation.
ALTER TABLE gmi.price_refresh_allowance ADD COLUMN formal boolean NOT NULL DEFAULT false;
ALTER TABLE gmi.price_refresh_allowance DROP CONSTRAINT price_refresh_allowance_owner_id_report_id_key;
CREATE UNIQUE INDEX price_refresh_single_pilot ON gmi.price_refresh_allowance(owner_id,report_id) WHERE NOT formal;
CREATE INDEX price_refresh_library_versions ON gmi.price_refresh_allowance(owner_id,report_id,permitted_scope,keep_until DESC);
GRANT INSERT(op,owner_id,report_id,base_hash,run_id,analysis_hash,old_history,subject,
    permitted_scope,request_data,use_data,valid_until,keep_until,formal)
    ON gmi.price_refresh_allowance TO gmi_auth_function_owner;
CREATE POLICY price_refresh_formal_issue ON gmi.price_refresh_allowance FOR INSERT TO gmi_auth_function_owner
    WITH CHECK (formal AND NOT withdrawn AND owner_id=nullif(current_setting('app.current_user_id',true),'')::uuid
        AND isfinite(valid_until) AND isfinite(keep_until)
        AND valid_until>clock_timestamp() AND valid_until<=clock_timestamp()+interval '30 minutes'
        AND keep_until<=clock_timestamp()+interval '7 days'
        AND use_data->>'authorization_reference'='d-owner-selected-us-steam-history-v1'
        AND request_data @> '{"country":"US","platform":"Windows","shop":61,"currency":"USD"}'
        AND use_data @> '{"collection":true,"storage":true,"display":true,"export":true,"model_metrics":false}'
        AND (use_data->>'expires_at')::timestamptz=valid_until
        AND (use_data->>'retention_until')::timestamptz=keep_until);
