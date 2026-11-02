"""Networkless proposal/review proof; synthetic policy fixture, not adoption."""

# Fixed synthetic fixtures; no production data or live provider.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

from administration_web_quote_pg import ACTOR, SESSION, invoke, seeded
from gamalytic_allowance_postgresql import Proof, encoded, identity
from official_web_collection_postgresql import byte_sql
from official_web_money_recovery_postgresql import readback

from game_market_intel.administration_web_quote_proposal import WebQuoteProposal
from game_market_intel.storage.postgresql import (
    administration_web_quote_proposal_schema as sql,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical


def policy_sql(quote, *, revision=1, expired=False, tampered=False):
    stamp = datetime.now(UTC)
    policy = {
        "version": "uniform-research-policy-v9",
        "starts_at": (stamp - timedelta(hours=1)).isoformat(),
        "expires_at": (stamp - timedelta(minutes=1)).isoformat() if expired else None,
        "official_web": {
            "search_quote": quote.model_dump(mode="json"),
            "extract_quote": quote.model_dump(mode="json"),
        },
    }
    content = encoded(policy).encode()
    digest = "f" * 64 if tampered else sha256(content).hexdigest()
    return (
        "INSERT INTO gmi.uniform_research_policies VALUES("
        f"{revision},'{digest}',{byte_sql(content)},convert_from({byte_sql(content)},'UTF8')::jsonb);"
        f"UPDATE gmi.uniform_research_control SET revision={revision} WHERE singleton=1;"
    )


def verify(proof):
    journal = seeded(proof)
    receipt = sha256(canonical(journal.money)).hexdigest()
    quote = journal.binding.supplier_quote.model_copy(
        update={
            "reserve_usd_nano": 140,
            "pricing_evidence_sha256": "9" * 64,
        }
    )
    proof.run(
        "install-proposal-with-synthetic-policy-tables",
        "CREATE TABLE gmi.uniform_research_policies(revision integer PRIMARY KEY,sha256 text,content bytea,policy jsonb);"
        "CREATE TABLE gmi.uniform_research_control(singleton integer PRIMARY KEY,revision integer,enabled boolean);"
        "INSERT INTO gmi.uniform_research_control VALUES(1,1,false);"
        "GRANT SELECT ON gmi.uniform_research_control,gmi.uniform_research_policies TO gmi_auth_function_owner;"
        + policy_sql(quote)
        + "".join(sql.FUNCTIONS)
        + ";".join(sql.security_statements())
        + ";",
        role="postgres",
    )

    def query(apply=False, digest=None, owner=None, receipt_hash=receipt):
        name = "apply" if apply else "read"
        token = "NULL" if digest is None else "'" + digest + "'"
        return (
            f"SELECT COALESCE(gmi.{name}_administration_web_quote_proposal('{ACTOR}',"
            f"'{owner or identity(1)}','{journal.binding.operation_id}','{receipt_hash}',{token})::text,'null')"
        )

    def parse(raw):
        data = json.loads(raw)
        return (
            None
            if data is None
            else WebQuoteProposal.model_validate_json(encoded(data))
        )

    before = readback(proof, "before-proposal")
    pending = parse(
        invoke(proof, "prepare-from-current-policy-with-admission-disabled", query())
    )
    assert pending and pending.reviewed_by is None
    assert pending.request.replacement_quote == quote
    assert pending.original_reserved_usd_nano == 100 and pending.actual_usd_nano == 140
    decision = query(True, pending.proposal_sha256)
    status = query(False, pending.proposal_sha256)
    assert parse(invoke(proof, "pending-is-not-an-audit", status)) == pending
    for name, query_text in [
        ("foreign-owner-no-proposal", query(owner=identity(2))),
        ("wrong-receipt-no-proposal", query(receipt_hash="e" * 64)),
        ("unrelated-proposal-no-audit", query(digest="e" * 64)),
    ]:
        assert parse(invoke(proof, name, query_text)) is None
    proof.run(
        "ordinary-cannot-prepare",
        query(),
        role="gmi_authenticated_runtime",
        owner=99,
        error="42501",
    )
    for name, mutation in (
        ("expired-policy", policy_sql(quote, revision=2, expired=True)),
        ("tampered-policy", policy_sql(quote, revision=2, tampered=True)),
        (
            "different-account",
            policy_sql(
                quote.model_copy(update={"account_sha256": "a" * 64}), revision=2
            ),
        ),
        (
            "insufficient-quote",
            policy_sql(quote.model_copy(update={"reserve_usd_nano": 139}), revision=2),
        ),
    ):
        invoke(
            proof,
            name + "-cannot-apply",
            decision,
            mutation=mutation,
            error="proposal changed",
        )
    invoke(
        proof, "stale-proposal-refused", query(True, "f" * 64), error="proposal changed"
    )
    for name, mutation in (
        (
            "sensitive-expired",
            f"UPDATE gmi.administration_assurances SET authenticated_at=clock_timestamp()-interval '301 seconds' WHERE session_id='{SESSION}';",
        ),
        (
            "revoked-admin",
            f"UPDATE gmi.administration_grants SET capabilities=ARRAY['observe'] WHERE user_id='{ACTOR}';",
        ),
        (
            "disabled-admin",
            f"UPDATE gmi.users SET status='disabled' WHERE user_id='{ACTOR}';",
        ),
    ):
        invoke(proof, name, decision, mutation=mutation, error="42501")
    invoke(proof, "wrong-credential", decision, digest="79" * 32, error="42501")
    assert readback(proof, "refusals-preserve-costs-and-audits") == before
    invoke(
        proof,
        "review-rollback",
        decision + ";DO $$ BEGIN RAISE EXCEPTION 'synthetic rollback'; END $$;",
        error="synthetic rollback",
    )
    assert readback(proof, "rollback-readback") == before
    saved = parse(invoke(proof, "apply-current-proposal", decision))
    assert (
        saved
        and str(saved.reviewed_by) == ACTOR
        and saved.proposal_sha256 == pending.proposal_sha256
    )
    assert parse(invoke(proof, "exact-replay-no-second-audit", decision)) == saved
    after = readback(proof, "independent-immutable-fees-and-one-audit")
    assert len(after["reviews"]) == 1
    assert {k: v for k, v in after.items() if k != "reviews"} == {
        k: v for k, v in before.items() if k != "reviews"
    }
    proof.run(
        "replace-policy-after-lost-ack",
        policy_sql(quote.model_copy(update={"reserve_usd_nano": 150}), revision=2),
        role="postgres",
    )
    assert (
        parse(invoke(proof, "find-original-audit-after-policy-changed", status))
        == saved
    )
    invoke(
        proof,
        "old-proposal-cannot-write-new-policy",
        decision,
        error="proposal changed",
    )
    proof.run(
        "expire-sensitive-assurance",
        f"UPDATE gmi.administration_assurances SET authenticated_at=clock_timestamp()-interval '301 seconds' WHERE session_id='{SESSION}'",
        role="postgres",
    )
    assert (
        parse(invoke(proof, "expired-sensitive-can-read-original-audit", status))
        == saved
    )
    catalog = json.loads(
        proof.run(
            "independent-proposal-function-acls",
            "SELECT jsonb_agg(jsonb_build_object('name',p.proname,'body',p.prosrc,'definer',p.prosecdef,"
            "'owner',r.rolname,'settings',p.proconfig,'operator',has_function_privilege('gmi_operator_runtime',p.oid,'EXECUTE'),"
            "'ordinary',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE'),"
            "'public',EXISTS(SELECT 1 FROM aclexplode(p.proacl) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE')))"
            "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid IN("
            + ",".join("'gmi." + s + "'::regprocedure" for s in sql.FUNCTION_SIGNATURES)
            + ")",
            role="postgres",
        )
    )
    expected = {
        "read_administration_web_quote_proposal": sql.READ.split(
            "$admin_web_proposal$"
        )[1],
        "apply_administration_web_quote_proposal": sql.APPLY.split(
            "$admin_web_proposal_apply$"
        )[1],
    }
    assert len(catalog) == 2
    for row in catalog:
        assert (
            row["body"] == expected[row["name"]] and row["definer"] and row["operator"]
        )
        assert (
            not row["ordinary"]
            and not row["public"]
            and row["owner"] == "gmi_auth_function_owner"
        )
        assert row["settings"] == ["search_path=pg_catalog, gmi, pg_temp"]
    return {
        "status": "passed",
        "calls": proof.calls,
        "audit_count": 1,
        "catalog": catalog,
        "boundary": "Actual administrator and fee constraints; synthetic policy/password/parent fixtures. Not whole migration or hosted acceptance.",
        "production": False,
        "live_calls": 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(encoded({k: v for k, v in result.items() if k not in {"calls", "catalog"}}))


if __name__ == "__main__":
    main()
