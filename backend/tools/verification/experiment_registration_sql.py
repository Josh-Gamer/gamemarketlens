"""Candidate PostgreSQL registry. Installed only in the attested offline namespace.

A trusted inventory is separate from owner registration and from operator
approval. All command inputs are bounded. No request supplies a price,
piece of content, operation type, target service or executable instruction.
"""

# ruff: noqa: E501
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    MAXIMUM,
    PLAN,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY

INVENTORY = """
CREATE TABLE gmi.experiment_samples (
    owner_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id),
    declaration jsonb NOT NULL CHECK(jsonb_typeof(declaration)='object' AND octet_length(declaration::text)<=4096),
    digest text PRIMARY KEY CHECK(digest ~ '^[a-f0-9]{64}$'),
    valid_until timestamptz NOT NULL CHECK(isfinite(valid_until)),
    plan jsonb NOT NULL CHECK(jsonb_array_length(plan)=16),
    publication jsonb NOT NULL,
    material bytea NOT NULL CHECK(octet_length(material) BETWEEN 1 AND 4194304
        AND encode(sha256(material),'hex')=declaration->>'material_sha256'
        AND publication->>'material_sha256'=declaration->>'material_sha256'),
    registration_id uuid UNIQUE, registered_at timestamptz, registered_by text,
    decided_at timestamptz, decided_by text, grant_id uuid UNIQUE REFERENCES gmi.lab_runs(id),
    CHECK ((registration_id IS NULL)=(registered_at IS NULL) AND (registered_at IS NULL)=(registered_by IS NULL)),
    CHECK ((decided_at IS NULL)=(decided_by IS NULL) AND (decided_at IS NOT NULL OR grant_id IS NULL)
        AND (decided_at IS NULL OR (registered_at IS NOT NULL AND registered_at<=decided_at)))
);
CREATE UNIQUE INDEX experiment_sample_once ON gmi.experiment_samples
    ((declaration#>>'{spec,study}'),(declaration#>>'{spec,sample}'));
ALTER TABLE gmi.experiment_samples ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.experiment_samples FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.experiment_samples FROM PUBLIC;
GRANT SELECT,INSERT,UPDATE(registration_id,registered_at,registered_by,decided_at,decided_by,grant_id)
    ON gmi.experiment_samples TO gmi_auth_function_owner;
CREATE POLICY experiment_inventory ON gmi.experiment_samples TO gmi_auth_function_owner USING(true) WITH CHECK(true);
"""

REGISTER = """
CREATE FUNCTION gmi.register_experiment_sample(p_owner uuid, data jsonb)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $f$
DECLARE r gmi.experiment_samples%ROWTYPE;
BEGIN
    IF NOT pg_has_role(session_user,'gmi_authenticated_runtime','member')
        OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
        OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Active owner required' USING ERRCODE='42501'; END IF;
    IF data IS NULL OR jsonb_typeof(data)<>'object' OR octet_length(data::text)>4096
        OR data->>'version' IS DISTINCT FROM 'experiment-sample-v1'
    THEN RAISE EXCEPTION 'Invalid declaration'; END IF;
    SELECT * INTO r FROM gmi.experiment_samples WHERE owner_id=p_owner AND declaration=data
        AND digest=gmi.lab_digest(data) FOR UPDATE;
    IF NOT FOUND OR r.decided_at IS NOT NULL OR r.valid_until<=clock_timestamp()
    THEN RAISE EXCEPTION 'Unregistered material'; END IF;
    IF r.registered_at IS NULL THEN
        UPDATE gmi.experiment_samples SET registration_id=gen_random_uuid(),registered_at=clock_timestamp(),
            registered_by=encode(sha256(convert_to(session_user,'UTF8')),'hex')
            WHERE digest=r.digest RETURNING * INTO STRICT r;
    END IF;
    RETURN jsonb_build_object('registration_id',r.registration_id,'owner',r.owner_id,
        'registered_at',r.registered_at,'expires_at',r.valid_until,'declaration',r.declaration);
END;$f$;
REVOKE ALL ON FUNCTION gmi.register_experiment_sample(uuid,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.register_experiment_sample(uuid,jsonb) TO gmi_authenticated_runtime;
"""

DECIDE = (
    """
CREATE FUNCTION gmi.decide_experiment_sample(p_owner uuid,p_registration uuid,p_digest text,v jsonb)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $f$
DECLARE r gmi.experiment_samples%ROWTYPE; stamp timestamptz; g jsonb:=v->'grant'; k uuid;
    spec jsonb; opened timestamptz; deadline timestamptz; plan_value jsonb; actor text;
BEGIN
    IF NOT pg_has_role(session_user,'gmi_operator_runtime','member')
    THEN RAISE EXCEPTION 'Operator required' USING ERRCODE='42501'; END IF;
    SELECT * INTO r FROM gmi.experiment_samples WHERE owner_id=p_owner AND registration_id=p_registration
        AND digest=p_digest FOR UPDATE;
    IF NOT FOUND OR r.decided_at IS NOT NULL OR r.registered_at IS NULL
    THEN RAISE EXCEPTION 'No pending registration'; END IF;
    stamp:=clock_timestamp(); actor:=encode(sha256(convert_to(session_user,'UTF8')),'hex');
    IF actor=r.registered_by THEN RAISE EXCEPTION 'Distinct authority required'; END IF;
    IF v IS NULL THEN
        UPDATE gmi.experiment_samples SET decided_at=stamp,decided_by=actor WHERE digest=r.digest;
        RETURN jsonb_build_object('revoked',true);
    END IF;
    spec:=r.declaration->'spec';
    IF octet_length(v::text)>4096 OR jsonb_typeof(g) IS DISTINCT FROM 'object'
        OR v-ARRAY['grant','binding','operations']<>'{}'::jsonb
        OR NOT (g ?& ARRAY['opened','deadline','grant_id'])
        OR g-ARRAY['opened','deadline','grant_id'] IS DISTINCT FROM jsonb_build_object(
            'owner',p_owner,'spec_sha256',gmi.lab_digest(spec),'plan_sha256','__PLAN__',
            'pricing_sha256','__PRICE__','policy_revision',39,'budget',__BUDGET__::bigint,
            'closed',NULL,'revoked',NULL)
        OR v->>'binding' IS DISTINCT FROM gmi.lab_digest(g-ARRAY['closed','revoked'])
        OR jsonb_array_length(v->'operations') IS DISTINCT FROM 16
        OR (SELECT count(DISTINCT x::uuid) FROM jsonb_array_elements_text(v->'operations') AS t(x)
            WHERE x ~ '^[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')<>16
    THEN RAISE EXCEPTION 'Invalid authorization'; END IF;
    k:=(g->>'grant_id')::uuid; opened:=(g->>'opened')::timestamptz; deadline:=(g->>'deadline')::timestamptz;
    IF k IS NULL OR k::text IS DISTINCT FROM g->>'grant_id' OR k IN (p_registration,(spec->>'sample')::uuid,
            (spec->>'study')::uuid,'00000000-0000-0000-0000-000000000000'::uuid)
        OR opened IS NULL OR deadline IS NULL OR opened<r.registered_at OR opened>stamp OR deadline<=stamp
        OR deadline>r.valid_until OR deadline>opened+interval '3 hours'
    THEN RAISE EXCEPTION 'Invalid grant window'; END IF;
    SELECT jsonb_agg(step||jsonb_build_object('id',v->'operations'->(n::int-1)) ORDER BY n)
        INTO STRICT plan_value FROM jsonb_array_elements(r.plan) WITH ORDINALITY AS t(step,n);
    INSERT INTO gmi.lab_runs(id,owner_id,spec,admission,plan,binding,publication,deadline,head,material)
        VALUES(k,p_owner,spec,g,plan_value,v->>'binding',r.publication,deadline,gmi.lab_digest(spec),r.material);
    UPDATE gmi.experiment_samples SET decided_at=stamp,decided_by=actor,grant_id=k WHERE digest=r.digest;
    RETURN g;
END;$f$;
REVOKE ALL ON FUNCTION gmi.decide_experiment_sample(uuid,uuid,text,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.decide_experiment_sample(uuid,uuid,text,jsonb) TO gmi_operator_runtime;
""".replace("__PLAN__", PLAN)
    .replace("__PRICE__", POSTREVIEW_POLICY)
    .replace("__BUDGET__", str(MAXIMUM))
)
