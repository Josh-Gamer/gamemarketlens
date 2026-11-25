-- SC77. Three shared ITAD turns in a rolling day, including outstanding claims.
-- Neither a report deletion nor account cleanup may refund an already sent request.
CREATE TABLE gmi.price_refresh_policy (
    singleton smallint PRIMARY KEY CHECK (singleton = 1),
    enabled boolean NOT NULL,
    synthetic boolean NOT NULL DEFAULT false
);
INSERT INTO gmi.price_refresh_policy(singleton, enabled) VALUES (1, false);

CREATE TABLE gmi.price_refresh_capacity (
    slot smallint PRIMARY KEY CHECK (slot BETWEEN 1 AND 3),
    operation uuid UNIQUE,
    owner_id uuid UNIQUE,
    available_at timestamptz,
    dispatched_at timestamptz,
    CHECK ((operation IS NULL) = (owner_id IS NULL)),
    CHECK ((operation IS NULL) = (available_at IS NULL)),
    CHECK (available_at IS NULL OR isfinite(available_at)),
    CHECK (dispatched_at IS NULL OR
           (available_at IS NOT NULL AND isfinite(dispatched_at)
            AND available_at = dispatched_at + interval '24 hours'))
);
INSERT INTO gmi.price_refresh_capacity(slot) VALUES (1), (2), (3);

REVOKE ALL ON gmi.price_refresh_policy, gmi.price_refresh_capacity FROM PUBLIC;
ALTER TABLE gmi.price_refresh_policy ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.price_refresh_policy FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.price_refresh_capacity ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.price_refresh_capacity FORCE ROW LEVEL SECURITY;

-- No login role can inspect individual owners or issue supplier turns.
GRANT SELECT, UPDATE(enabled) ON gmi.price_refresh_policy TO gmi_auth_function_owner;
CREATE POLICY price_policy_read ON gmi.price_refresh_policy FOR SELECT
    TO gmi_auth_function_owner, gmi_operator_function_owner, gmi_schema_owner USING (true);
-- The select-for-update lock serializes claims with policy withdrawal.
CREATE POLICY price_policy_lock ON gmi.price_refresh_policy FOR UPDATE
    TO gmi_auth_function_owner USING (true) WITH CHECK (false);
CREATE POLICY price_policy_adoption ON gmi.price_refresh_policy FOR UPDATE
    TO gmi_schema_owner USING (true) WITH CHECK (true);
GRANT SELECT ON gmi.price_refresh_policy TO gmi_operator_function_owner;
GRANT SELECT, UPDATE(owner_id, operation, available_at, dispatched_at)
    ON gmi.price_refresh_capacity TO gmi_auth_function_owner, gmi_operator_function_owner;
CREATE POLICY price_capacity_visibility ON gmi.price_refresh_capacity FOR SELECT
    TO gmi_auth_function_owner, gmi_operator_function_owner, gmi_schema_owner USING (true);
CREATE POLICY price_capacity_mutation ON gmi.price_refresh_capacity FOR UPDATE
    TO gmi_auth_function_owner USING (true) WITH CHECK (true);
CREATE POLICY price_capacity_cleanup ON gmi.price_refresh_capacity FOR UPDATE
    TO gmi_operator_function_owner USING (true)
    WITH CHECK (operation IS NULL AND owner_id IS NULL AND available_at IS NULL AND dispatched_at IS NULL);
CREATE POLICY price_capacity_seed ON gmi.price_refresh_capacity FOR UPDATE
    TO gmi_schema_owner USING (true) WITH CHECK (true);
