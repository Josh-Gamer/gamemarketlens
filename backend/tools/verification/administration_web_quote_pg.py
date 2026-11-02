"""Networkless management boundary proof, not full login/worker acceptance.

Runs the unchanged administration identity and five-minute guard. The underlying
password-policy authority is an explicit synthetic dependency; production OIDC,
password revalidation and application construction are not established here.
"""

# Fixed synthetic SQL, never provider/user material.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import UUID

from gamalytic_allowance_postgresql import Proof, encoded, identity
from official_web_collection_postgresql import byte_sql, parse
from official_web_money_recovery_postgresql import install, readback, retain_sql
from official_web_product_postgresql import seed, statement

from game_market_intel.administration_web_quote import WebQuoteReview
from game_market_intel.research_reports.official_web_accounting import WebMoneyEvidence
from game_market_intel.storage.postgresql import administration_identity_schema as admin
from game_market_intel.storage.postgresql import administration_web_quote_schema as sql
from game_market_intel.storage.postgresql.automatic_collection import canonical

ACTOR = identity(99)
SESSION = identity(299)
DIGEST = "78" * 32

FIXTURE = """
CREATE ROLE gmi_operator_runtime NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE gmi_operator_function_owner NOLOGIN NOSUPERUSER NOBYPASSRLS;
GRANT USAGE ON SCHEMA gmi TO gmi_operator_runtime,gmi_operator_function_owner;
ALTER TABLE gmi.users ADD COLUMN role text DEFAULT 'ordinary',
    ADD COLUMN status text DEFAULT 'active',ADD COLUMN deleted_at timestamptz;
CREATE TABLE gmi.external_identities(external_identity_id uuid PRIMARY KEY,
    user_id uuid,issuer text,subject text);
CREATE TABLE gmi.application_sessions(session_id uuid PRIMARY KEY,user_id uuid,
    session_token_hash bytea,revoked_at timestamptz,idle_expires_at timestamptz,
    absolute_expires_at timestamptz);
CREATE TABLE gmi.web_review_password_fixture(enabled boolean NOT NULL);
INSERT INTO gmi.web_review_password_fixture VALUES(true);
CREATE FUNCTION gmi.password_policy_lock() RETURNS boolean
LANGUAGE sql VOLATILE AS 'SELECT true';
CREATE FUNCTION gmi.password_business_guard(p_owner uuid) RETURNS boolean
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $fixture$
    SELECT enabled AND p_owner=NULLIF(current_setting('app.current_user_id',true),'')::uuid
    FROM gmi.web_review_password_fixture
$fixture$;
REVOKE ALL ON FUNCTION gmi.password_policy_lock(),gmi.password_business_guard(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.password_policy_lock(),gmi.password_business_guard(uuid)
    TO gmi_operator_function_owner,gmi_auth_function_owner;
GRANT SELECT ON gmi.users,gmi.application_sessions,gmi.external_identities
    TO gmi_operator_function_owner;
"""


def management(proof: Proof) -> None:
    permissions = "".join(
        f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY;"
        f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY;"
        f"GRANT SELECT,INSERT{',UPDATE' if table == 'administration_grants' else ''} ON gmi.{table} TO gmi_operator_function_owner;"
        f"CREATE POLICY admin_fixture ON gmi.{table} TO gmi_operator_function_owner USING(true) WITH CHECK(true);"
        for table in admin.TABLES
    )
    proof.run(
        "install-reviewed-management-boundary",
        FIXTURE
        + admin.DDL
        + permissions
        + admin.IDENTITY
        + admin.GUARD
        + "ALTER FUNCTION gmi.administration_identity(uuid) OWNER TO gmi_operator_function_owner;"
        "ALTER FUNCTION gmi.administration_guard(uuid,text) OWNER TO gmi_operator_function_owner;"
        "REVOKE ALL ON FUNCTION gmi.administration_identity(uuid),gmi.administration_guard(uuid,text) FROM PUBLIC;"
        + "".join(sql.FUNCTIONS)
        + ";".join(sql.security_statements())
        + ";",
        role="postgres",
    )
    proof.run(
        "seed-synthetic-admin-assurance",
        f"INSERT INTO gmi.users(user_id,role) VALUES('{ACTOR}','operator_admin');"
        f"INSERT INTO gmi.external_identities VALUES('{identity(199)}','{ACTOR}','https://synthetic.invalid','synthetic-actor');"
        f"INSERT INTO gmi.application_sessions VALUES('{SESSION}','{ACTOR}',decode('{DIGEST}','hex'),NULL,clock_timestamp()+interval '1 hour',clock_timestamp()+interval '2 hours');"
        f"INSERT INTO gmi.administration_grants VALUES('{ACTOR}','{identity(199)}',"
        "encode(sha256(convert_to('https://synthetic.invalid','UTF8')),'hex'),"
        "encode(sha256(convert_to('synthetic-actor','UTF8')),'hex'),"
        "1,ARRAY['manual_recovery','observe'],clock_timestamp()-interval '10 minutes');"
        f"INSERT INTO gmi.administration_assurances VALUES('{SESSION}','{ACTOR}','{identity(399)}',1,"
        "clock_timestamp()-interval '1 minute',clock_timestamp(),clock_timestamp()+interval '1 hour');",
        role="postgres",
    )


def invoke(
    proof: Proof,
    name: str,
    query: str,
    *,
    mutation="",
    error=None,
    actor=99,
    digest=DIGEST,
):
    return proof.run(
        name,
        mutation + f"SET LOCAL app.password_session_id='{SESSION}';"
        f"SET LOCAL app.password_credential_digest='{digest}';"
        "SET LOCAL ROLE gmi_operator_runtime;" + query,
        owner=actor,
        role="postgres",
        error=error,
    )


def seeded(proof: Proof):
    install(proof)
    management(proof)
    attempt, journal = seed(proof, 1)
    revision = 1
    for action, target in (
        ("register", journal),
        ("dispatch", journal.dispatch(datetime.now(UTC))),
    ):
        query, after = statement(attempt, revision, target, action)
        assert parse(proof.run(action, query, owner=1)) == target
        attempt, journal, revision = after, target, revision + 1
    evidence = WebMoneyEvidence(
        binding_sha256=journal.binding.sha256,
        evidence_sha256="8" * 64,
        actual_usd_nano=140,
        verified_at=datetime.now(UTC),
    )
    proof.run("retain-verified-receipt", retain_sql(journal, evidence), owner=1)
    settled = journal.verify_money(evidence, datetime.now(UTC))
    query, _after = statement(attempt, revision, settled, "money")
    parse(proof.run("post-verified-actual", query, owner=1))
    return settled


def verify(proof: Proof, journal=None):
    if journal is None:
        journal = seeded(proof)
    evidence = journal.money
    assert evidence is not None
    replacement = journal.binding.supplier_quote.model_copy(
        update={"reserve_usd_nano": 140, "pricing_evidence_sha256": "9" * 64}
    )
    review = WebQuoteReview(
        actor_user_id=UUID(ACTOR),
        authority_sha256="a" * 64,
        receipt_sha256=sha256(canonical(evidence)).hexdigest(),
        replacement_quote=replacement,
    )
    decision = (
        f"SELECT encode(gmi.review_administration_web_quote('{ACTOR}',"
        f"'{identity(1)}','{journal.binding.operation_id}',{byte_sql(canonical(review))}),'hex')"
    )
    replacement_hash = sha256(canonical(replacement)).hexdigest()
    observe = (
        f"SELECT encode(gmi.read_administration_web_quote_review('{ACTOR}',"
        f"'{identity(1)}','{journal.binding.operation_id}','{replacement_hash}'),'hex')"
    )
    before = readback(proof, "before-management-review")
    proof.run(
        "runtime-private-helper-refused",
        f"SELECT gmi.review_official_web_quote_internal('{identity(1)}','{journal.binding.operation_id}','{ACTOR}',{byte_sql(canonical(review))})",
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "ordinary-runtime-wrapper-refused",
        decision,
        role="gmi_authenticated_runtime",
        owner=99,
        error="42501",
    )
    invoke(
        proof,
        "operator-direct-table-refused",
        "SELECT * FROM gmi.official_web_quote_reviews",
        error="42501",
    )
    invoke(
        proof,
        "unbound-actor-refused",
        decision,
        actor=1,
        error="Web review authorization unavailable",
    )
    invoke(
        proof,
        "wrong-credential-refused",
        decision,
        digest="79" * 32,
        error="Administration access denied",
    )
    for name, mutation in (
        ("password-gate", "UPDATE gmi.web_review_password_fixture SET enabled=false;"),
        (
            "disabled-account",
            f"UPDATE gmi.users SET status='disabled' WHERE user_id='{ACTOR}';",
        ),
        (
            "ordinary-role",
            f"UPDATE gmi.users SET role='ordinary' WHERE user_id='{ACTOR}';",
        ),
        (
            "revoked-session",
            f"UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() WHERE session_id='{SESSION}';",
        ),
        (
            "expired-session",
            f"UPDATE gmi.application_sessions SET idle_expires_at=clock_timestamp() WHERE session_id='{SESSION}';",
        ),
        (
            "wrong-external-binding",
            f"UPDATE gmi.external_identities SET subject='different' WHERE user_id='{ACTOR}';",
        ),
        (
            "observe-only",
            f"UPDATE gmi.administration_grants SET capabilities=ARRAY['observe'] WHERE user_id='{ACTOR}';",
        ),
        (
            "grant-revised",
            f"UPDATE gmi.administration_grants SET revision=2 WHERE user_id='{ACTOR}';",
        ),
        (
            "assurance-expired",
            f"UPDATE gmi.administration_assurances SET expires_at=clock_timestamp()-interval '1 second',verified_at=clock_timestamp()-interval '2 seconds' WHERE session_id='{SESSION}';",
        ),
        (
            "sensitive-expired",
            f"UPDATE gmi.administration_assurances SET authenticated_at=clock_timestamp()-interval '300 seconds' WHERE session_id='{SESSION}';",
        ),
    ):
        reason = (
            "Administrator reauthentication required"
            if name in ("grant-revised", "assurance-expired", "sensitive-expired")
            else "Administration access denied"
        )
        invoke(proof, name, decision, mutation=mutation, error=reason)
    assert readback(proof, "denials-preserve-all-fees-and-receipts") == before
    assert invoke(proof, "not-yet-reviewed", observe) == ""
    invalid = review.model_copy(update={"receipt_sha256": "f" * 64})
    invoke(
        proof,
        "wrong-receipt-cannot-clear",
        decision.replace(canonical(review).hex(), canonical(invalid).hex()),
        error="requires posted verified money",
    )
    invoke(
        proof,
        "failed-helper-restores-context",
        "DO $check$ BEGIN BEGIN "
        + decision.replace(canonical(review).hex(), canonical(invalid).hex()).replace(
            "SELECT encode(", "PERFORM encode(", 1
        )
        + "; EXCEPTION WHEN SQLSTATE 'P0001' THEN NULL; END;"
        f"IF current_setting('app.current_user_id')<>'{ACTOR}' OR COALESCE(current_setting('app.operator_user_id',true),'')<>'' THEN RAISE EXCEPTION 'context leaked'; END IF; END $check$",
    )
    assert (
        invoke(proof, "review-with-current-capability", decision)
        == canonical(review).hex()
    )
    assert invoke(proof, "exact-review-replay", decision) == canonical(review).hex()
    assert (
        invoke(proof, "independent-review-readback", observe) == canonical(review).hex()
    )
    invoke(
        proof,
        "successful-review-restores-context",
        decision
        + f";DO $check$ BEGIN IF current_setting('app.current_user_id')<>'{ACTOR}' OR COALESCE(current_setting('app.operator_user_id',true),'')<>'' THEN RAISE EXCEPTION 'context leaked'; END IF; END $check$",
    )
    after = readback(proof, "immutable-original-money-and-one-audit")
    assert len(after["reviews"]) == 1
    assert {k: v for k, v in before.items() if k != "reviews"} == {
        k: v for k, v in after.items() if k != "reviews"
    }
    # Expired sensitive proof can observe an exact saved decision, not mutate.
    expiry = f"UPDATE gmi.administration_assurances SET authenticated_at=clock_timestamp()-interval '301 seconds' WHERE session_id='{SESSION}';"
    assert (
        invoke(proof, "expired-sensitive-can-read", observe, mutation=expiry)
        == canonical(review).hex()
    )
    invoke(
        proof, "expired-sensitive-still-cannot-replay-write", decision, error="42501"
    )
    # Exact function bodies and no runtime table/helper authority.
    catalog = json.loads(
        proof.run(
            "independent-wrapper-body-and-acl",
            "SELECT jsonb_agg(jsonb_build_object('name',p.proname,'body',p.prosrc,"
            "'definer',p.prosecdef,'owner',r.rolname,'settings',p.proconfig,"
            "'operator',has_function_privilege('gmi_operator_runtime',p.oid,'EXECUTE'),"
            "'ordinary',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE')) ORDER BY p.proname) "
            "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
            "WHERE p.oid IN('gmi.review_administration_web_quote(uuid,uuid,uuid,bytea)'::regprocedure,"
            "'gmi.read_administration_web_quote_review(uuid,uuid,uuid,text)'::regprocedure)",
            role="postgres",
        )
    )
    expected = {
        "review_administration_web_quote": sql.REVIEW.split("$admin_web_review$")[1],
        "read_administration_web_quote_review": sql.READ.split("$admin_web_read$")[1],
    }
    assert len(catalog) == 2
    for entry in catalog:
        assert entry["body"] == expected[entry["name"]]
        assert entry["definer"] and entry["operator"] and not entry["ordinary"]
        assert entry["owner"] == "gmi_auth_function_owner"
        assert entry["settings"] == ["search_path=pg_catalog, gmi, pg_temp"]
    return dict(
        status="passed",
        calls=proof.calls,
        wrapper_catalog=catalog,
        preserved=[
            "original quote",
            "verified actual",
            "shared and owner fees",
            "product counts",
        ],
        audit_count=1,
        production=False,
        live_calls=0,
        boundary="Actual management identity/guard; synthetic password authority and product parent. Full authenticated application not claimed.",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        encoded(
            {
                key: value
                for key, value in result.items()
                if key not in ("calls", "wrapper_catalog")
            }
        )
    )


if __name__ == "__main__":
    main()
