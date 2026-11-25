-- Isolated D pilot, grant row provisioned only after validating a specific old observation and new use.
CREATE TABLE gmi.price_refresh (
 owner_id uuid NOT NULL, report_id text COLLATE "C" NOT NULL, artifact_kind text NOT NULL DEFAULT 'json' CHECK(artifact_kind='json'),
 base_hash text NOT NULL, run_id uuid NOT NULL, analysis_hash text NOT NULL, old_history text NOT NULL,
 op uuid PRIMARY KEY, scope text NOT NULL CHECK(scope IN ('chart','analysis')), subject text NOT NULL,
 request_data jsonb NOT NULL, use_data jsonb NOT NULL, valid_until timestamptz NOT NULL, keep_until timestamptz NOT NULL,
 request_key uuid, session_id uuid, source_turn uuid UNIQUE, revoked boolean NOT NULL DEFAULT false,
 state text NOT NULL DEFAULT 'offered' CHECK(state IN ('offered','waiting','sent_unconfirmed','received','saved','cancelled','retired')),
 normalized bytea CHECK(octet_length(normalized) BETWEEN 1 AND 2097152), snapshot_hash text, result_hash text,
 CHECK(keep_until>valid_until AND isfinite(valid_until) AND isfinite(keep_until)),
 CHECK((state IN ('received','saved'))=(normalized IS NOT NULL)),
 CHECK(snapshot_hash IS NULL OR snapshot_hash ~ '^[a-f0-9]{64}$'),CHECK(result_hash IS NULL OR result_hash ~ '^[a-f0-9]{64}$'),
 UNIQUE(owner_id,request_key),FOREIGN KEY(owner_id,report_id,artifact_kind) REFERENCES gmi.automatic_report_artifacts(owner_user_id,report_id,artifact_kind) ON DELETE CASCADE
);
ALTER TABLE gmi.price_refresh ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.price_refresh FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.price_refresh FROM PUBLIC;
GRANT SELECT ON gmi.price_refresh TO gmi_auth_function_owner;
GRANT UPDATE(request_key,session_id,state,source_turn,normalized,snapshot_hash,result_hash) ON gmi.price_refresh TO gmi_auth_function_owner;
CREATE POLICY price_owner ON gmi.price_refresh TO gmi_auth_function_owner USING(owner_id=nullif(current_setting('app.current_user_id',true),'')::uuid)
  WITH CHECK(owner_id=nullif(current_setting('app.current_user_id',true),'')::uuid);

-- Isolated selection of a fresh D-use permit, prepared for one owner and baseline.
CREATE TABLE gmi.price_refresh_allowance (
 op uuid PRIMARY KEY, owner_id uuid NOT NULL, report_id text NOT NULL, base_hash text NOT NULL,
 run_id uuid NOT NULL, analysis_hash text NOT NULL, old_history text NOT NULL, subject text NOT NULL,
 permitted_scope text NOT NULL CHECK(permitted_scope IN ('chart','analysis')),
 request_data jsonb NOT NULL, use_data jsonb NOT NULL, valid_until timestamptz NOT NULL,
 keep_until timestamptz NOT NULL, withdrawn boolean NOT NULL DEFAULT false,
 artifact_kind text NOT NULL DEFAULT 'json' CHECK(artifact_kind='json'),
 FOREIGN KEY(owner_id,report_id,artifact_kind) REFERENCES gmi.automatic_report_artifacts(owner_user_id,report_id,artifact_kind) ON DELETE CASCADE,
 UNIQUE(owner_id,report_id), CHECK(isfinite(keep_until) AND keep_until>valid_until),
 CHECK(isfinite(valid_until))
);
ALTER TABLE gmi.price_refresh_allowance ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.price_refresh_allowance FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.price_refresh_allowance FROM PUBLIC;
GRANT SELECT ON gmi.price_refresh_allowance TO gmi_auth_function_owner;
CREATE POLICY price_refresh_install ON gmi.price_refresh_allowance FOR INSERT TO gmi_schema_owner
 WITH CHECK(NOT withdrawn AND valid_until>clock_timestamp()
   AND base_hash ~ '^[0-9a-f]{64}$' AND analysis_hash ~ '^[0-9a-f]{64}$' AND old_history ~ '^[0-9a-f]{64}$'
   AND octet_length(request_data::text)<=16384 AND octet_length(use_data::text)<=4096 AND keep_until>valid_until
   AND valid_until<=clock_timestamp()+interval '30 minutes' AND keep_until<=clock_timestamp()+interval '7 days'
   AND jsonb_typeof(request_data)='object' AND jsonb_typeof(use_data)='object'
   AND use_data->>'collection'='true' AND use_data->>'storage'='true' AND use_data->>'model_metrics'='false'
   AND use_data->>'display'='true' AND use_data->>'export'='true'
   AND request_data->>'country'='US' AND request_data->>'currency'='USD'
   AND request_data->>'platform'='Windows' AND request_data->>'shop'='61'
   AND (use_data->>'expires_at')::timestamptz=valid_until
   AND (use_data->>'retention_until')::timestamptz=keep_until);
CREATE POLICY price_refresh_allowance_owner ON gmi.price_refresh_allowance FOR SELECT
 TO gmi_auth_function_owner USING(owner_id=nullif(current_setting('app.current_user_id',true),'')::uuid);
GRANT INSERT(owner_id,report_id,base_hash,run_id,analysis_hash,old_history,op,scope,subject,request_data,use_data,valid_until,keep_until)
 ON gmi.price_refresh TO gmi_auth_function_owner;

-- Revocation and effective retention deny stored reads and new attempts before the sweeper runs.
CREATE POLICY price_refresh_current_allowance ON gmi.price_refresh AS RESTRICTIVE TO gmi_auth_function_owner
 USING (EXISTS (SELECT 1 FROM gmi.price_refresh_allowance a WHERE a.op=price_refresh.op AND a.owner_id=price_refresh.owner_id
      AND a.report_id=price_refresh.report_id AND a.permitted_scope=price_refresh.scope AND NOT a.withdrawn AND a.keep_until>clock_timestamp()))
 WITH CHECK (EXISTS (SELECT 1 FROM gmi.price_refresh_allowance a WHERE a.op=price_refresh.op AND a.owner_id=price_refresh.owner_id
      AND a.report_id=price_refresh.report_id AND a.permitted_scope=price_refresh.scope AND NOT a.withdrawn AND a.keep_until>clock_timestamp()));

GRANT SELECT ON gmi.price_refresh_allowance, gmi.price_refresh TO gmi_operator_function_owner;
GRANT UPDATE(state,normalized) ON gmi.price_refresh TO gmi_operator_function_owner;
CREATE POLICY price_refresh_expiry_authority ON gmi.price_refresh_allowance FOR SELECT TO gmi_operator_function_owner USING(true);
CREATE POLICY price_refresh_expiry_locked ON gmi.price_refresh TO gmi_operator_function_owner USING (true) WITH CHECK (state='retired' AND normalized IS NULL);
