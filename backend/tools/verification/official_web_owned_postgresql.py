"""Restricted collection commands on networkless PostgreSQL.

Real journal/day/money, supplier allowance, source queue and job guards execute.
Parent/rights, session issuance and checkpoint derivation remain synthetic; no
HTTP/model call, migration or complete owned-worker acceptance is claimed.
"""
# Fixed synthetic SQL and bounded fixture values only.
# ruff: noqa: E501

from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from typing import Any

from gamalytic_allowance_postgresql import Proof, encoded
from official_web_allowance_postgresql import configured
from official_web_collection_postgresql import byte_sql, parse
from official_web_completion_postgresql import context
from official_web_money_recovery_postgresql import readback
from official_web_product_postgresql import statement
from official_web_source_postgresql import candidate, seed_call, turn
from official_web_source_postgresql import install as source_install

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_allowance import WebAllowancePolicy
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import WebObservation
from game_market_intel.storage.postgresql import official_web_allowance_schema as credit
from game_market_intel.storage.postgresql import official_web_collection_owned as owned
from game_market_intel.storage.postgresql import (
    official_web_collection_schema as journal,
)
from game_market_intel.storage.postgresql import official_web_money as money


def install(proof: Proof) -> None:
    source_install(proof)
    bodies = (
        *credit.FUNCTIONS,
        (journal.REGISTER_SIGNATURE, credit.register(money.REGISTER)),
        (journal.COMMAND_SIGNATURE, credit.command(money.COMMAND)),
        *owned.FUNCTIONS,
    )
    proof.run(
        "install-restricted-collection-and-supplier-guards",
        credit.DDL
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in bodies
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime;"
            for signature, _ in bodies
        )
        + ";".join(credit.security_statements())
        + ";"
        + credit.TRIGGER
        + ";".join(owned.security_statements())
        + ";",
        role="postgres",
    )


def owned_statement(
    attempt: ProductAttempt,
    revision: int,
    record: OfficialWebCollectionRecord,
    action: str,
) -> tuple[str, ProductAttempt]:
    raw, after = statement(attempt, revision, record, action)
    assert raw.count("gmi.official_web_product_command_internal(") == 1
    return raw.replace(
        "gmi.official_web_product_command_internal(",
        "gmi.command_official_web_collection(",
        1,
    ), after


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    now = datetime.now(UTC)
    allowance = WebAllowancePolicy(
        revision=1,
        enabled=True,
        account_sha256="4" * 64,
        authority_sha256="e" * 64,
        period_starts_at=now - timedelta(hours=1),
        period_ends_at=now + timedelta(hours=1),
        verified_at=now,
        allocated_credits=Decimal(3),
        request_limit=3,
    )
    configured(proof, allowance)
    candidates = []
    for number in (1, 2, 3):
        raw = candidate(number).model_dump(mode="json")
        raw["binding"]["supplier_quote"]["allowance_sha256"] = allowance.sha256
        raw["binding"]["supplier_quote"]["account_sha256"] = allowance.account_sha256
        candidates.append(OfficialWebCollectionRecord.model_validate_json(encoded(raw)))
    sample = candidates[0].binding
    policy = {
        "version": "uniform-research-policy-v9",
        "starts_at": (now - timedelta(minutes=1)).isoformat(),
        "expires_at": None,
        "official_web": {
            "provider_permission": {
                **sample.provider_permission.model_dump(mode="json"),
                "expires_at": None,
            },
            "search_quote": sample.supplier_quote.model_dump(mode="json"),
            "extract_quote": sample.supplier_quote.model_dump(mode="json"),
        },
    }
    content = byte_sql(encoded(policy).encode())
    proof.run(
        "seed-synthetic-current-policy",
        f"INSERT INTO gmi.uniform_research_policies VALUES(1,'{fingerprint(policy)}',{content},convert_from({content},'UTF8')::jsonb);"
        "INSERT INTO gmi.uniform_research_control VALUES(1,1,true)",
        role="postgres",
    )
    a, unsent, b = [
        seed_call(proof, number, policy, journal=candidates[number - 1])
        for number in (1, 2, 3)
    ]
    baseline = readback(proof, "registered-baseline")
    attempts = {
        int(
            row["owner_user_id"].replace("-", ""), 16
        ): ProductAttempt.model_validate_json(encoded(row))
        for row in baseline["attempts"]
    }
    dispatched = a.dispatch(datetime.now(UTC))
    query, a_attempt = owned_statement(attempts[1], 2, dispatched, "dispatch")
    bound = context(a)
    for name, prefix, owner, error in (
        ("wrong-owner", bound, 2, "Web completion authority unavailable."),
        ("missing-origin", "", 1, "Web completion proof differs"),
        (
            "wrong-worker",
            bound + "SET LOCAL app.product_job_fence='99';",
            1,
            "Web completion proof differs",
        ),
        ("no-source-turn", bound, 1, "Web dispatch requires its active source turn."),
    ):
        proof.run(
            name,
            prefix + query,
            owner=owner,
            role="gmi_authenticated_runtime",
            error=error,
        )
    private, _ = statement(attempts[1], 2, dispatched, "dispatch")
    proof.run(
        "private-command-denied",
        bound + private,
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied for function",
    )
    proof.run(
        "settlement-action-denied",
        bound + query.replace("'dispatch'", "'money'"),
        owner=1,
        role="gmi_authenticated_runtime",
        error="Web collection action unavailable.",
    )
    assert readback(proof, "refusals-conserve-every-ledger") == baseline

    for value, owner in ((a, 1), (b, 3)):
        proof.run(
            "enter-source",
            turn(value, "enter"),
            owner=owner,
            role="gmi_authenticated_runtime",
        )
    proof.run(
        "claim-source-a", turn(a, "claim"), owner=1, role="gmi_authenticated_runtime"
    )
    proof.run(
        "revoked-current-dispatch",
        bound + "SET LOCAL app.synthetic_revoked='true';" + query,
        owner=1,
        role="gmi_authenticated_runtime",
        error="Product execution authentication unavailable.",
    )
    barrier = Barrier(2)

    def dispatch(_: int) -> str:
        barrier.wait(timeout=5)
        return proof.run(
            "same-call-dispatch-race",
            bound + query,
            owner=1,
            role="gmi_authenticated_runtime",
            may_conflict=True,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(dispatch, (0, 1)))
    assert sum(bool(result) for result in results) == 1
    assert parse(next(result for result in results if result)) == dispatched
    assert all(
        "Web source phase or original authority unavailable." in call["stderr"]
        for call in proof.calls
        if call["case"] == "same-call-dispatch-race" and call["exit_code"]
    )
    request = a.binding.request
    assert isinstance(request, OfficialWebSearch)
    raw = encoded(
        {"query": request.query, "results": [], "usage": {"credits": 0}}
    ).encode()
    snapshot = project_web_search(raw, request, datetime.now(UTC))
    observed = dispatched.observe(
        WebObservation(
            status_code=200, received_bytes=len(raw), body_complete=True, elapsed_ms=1
        ),
        datetime.now(UTC),
    )
    query, a_attempt = owned_statement(a_attempt, 3, observed, "observe")
    saved_response = proof.run(
        "owned-response", bound + query, owner=1, role="gmi_authenticated_runtime"
    )
    assert parse(saved_response) == observed
    proof.run(
        "finish-source-a-before-projection",
        turn(a, "finish"),
        owner=1,
        role="gmi_authenticated_runtime",
    )
    projected = observed.project(snapshot, datetime.now(UTC))
    query, a_attempt = owned_statement(a_attempt, 4, projected, "project")
    proof.run(
        "projection-needs-current-auth",
        bound + "SET LOCAL app.synthetic_revoked='true';" + query,
        owner=1,
        role="gmi_authenticated_runtime",
        error="Product execution authentication unavailable.",
    )
    saved_projection = proof.run(
        "owned-saved-projection",
        bound + query,
        owner=1,
        role="gmi_authenticated_runtime",
    )
    assert parse(saved_projection) == projected

    proof.run(
        "claim-source-b", turn(b, "claim"), owner=3, role="gmi_authenticated_runtime"
    )
    sent_b = b.dispatch(datetime.now(UTC))
    query, b_attempt = owned_statement(attempts[3], 2, sent_b, "dispatch")
    sent_response = proof.run(
        "owned-extract-dispatch",
        context(b) + query,
        owner=3,
        role="gmi_authenticated_runtime",
    )
    assert parse(sent_response) == sent_b
    proof.run(
        "expire-current-lease-b",
        f"UPDATE gmi.product_jobs SET lease_expires_at=claimed_at+interval '1 second' WHERE owner_user_id='{b.binding.owner_user_id}'",
        role="postgres",
    )
    got_b = sent_b.observe(
        WebObservation(
            status_code=502, received_bytes=0, body_complete=True, elapsed_ms=1
        ),
        datetime.now(UTC),
    )
    query, b_attempt = owned_statement(b_attempt, 3, got_b, "observe")
    late = context(b) + "SET LOCAL app.synthetic_revoked='true';"
    late_response = proof.run(
        "late-response-original-proof",
        late + query,
        owner=3,
        role="gmi_authenticated_runtime",
    )
    assert parse(late_response) == got_b
    failed_b = got_b.fail("web_upstream", datetime.now(UTC))
    query, b_attempt = owned_statement(b_attempt, 4, failed_b, "fail")
    late_failure = proof.run(
        "late-failure-keeps-unknown-fee",
        late + query,
        owner=3,
        role="gmi_authenticated_runtime",
    )
    assert parse(late_failure) == failed_b
    proof.run(
        "finish-source-b", turn(b, "finish"), owner=3, role="gmi_authenticated_runtime"
    )

    # A revoked supplier allowance cannot create another send; known-unsent work
    # still releases safely under original proof without editing the old policy.
    disabled = allowance.model_copy(
        update={"revision": 2, "enabled": False, "verified_at": datetime.now(UTC)}
    )
    configured(proof, disabled)
    proof.run(
        "enter-source-unsent",
        turn(unsent, "enter"),
        owner=2,
        role="gmi_authenticated_runtime",
    )
    proof.run(
        "claim-source-unsent",
        turn(unsent, "claim"),
        owner=2,
        role="gmi_authenticated_runtime",
    )
    proposed = unsent.dispatch(datetime.now(UTC))
    query, _ = owned_statement(attempts[2], 2, proposed, "dispatch")
    proof.run(
        "supplier-revocation-refuses-dispatch",
        context(unsent) + query,
        owner=2,
        role="gmi_authenticated_runtime",
        error="Web supplier allowance unavailable.",
    )
    released = unsent.release("cancelled_before_dispatch", datetime.now(UTC))
    query, _ = owned_statement(attempts[2], 2, released, "release")
    release_response = proof.run(
        "known-unsent-release-under-revocation",
        context(unsent) + "SET LOCAL app.synthetic_revoked='true';" + query,
        owner=2,
        role="gmi_authenticated_runtime",
    )
    assert parse(release_response) == released
    proof.run(
        "cancel-unsent-turn",
        turn(unsent, "cancel"),
        owner=2,
        role="gmi_authenticated_runtime",
    )
    final = readback(proof, "independent-final-journal-day-money")
    records = [
        OfficialWebCollectionRecord.model_validate_json(encoded(row))
        for row in final["records"]
    ]
    assert [row.state for row in records] == ["finished", "released", "finished"]
    assert [row.actual_usd_nano for row in records] == [None, 0, None]
    assert [row.held_usd_nano for row in records] == [40, 0, 40]
    assert [day["paid_attempts"] for day in final["days"]] == [1, 0, 1]
    assert [day["successful_reports"] for day in final["days"]] == [0, 0, 0]
    assert final["control"]["held_units"] == baseline["control"]["held_units"] - 40
    assert final["control"]["spent_units"] == baseline["control"]["spent_units"]

    stored = json.loads(
        proof.run(
            "independent-owned-definition-acl-readback",
            "SELECT jsonb_agg(jsonb_build_object('name',p.oid::regprocedure::text,'body',prosrc,"
            "'owner',pg_get_userbyid(proowner),'config',proconfig,'definer',prosecdef,"
            "'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE'))) FROM pg_proc p WHERE p.oid IN("
            + ",".join(
                f"'gmi.{signature}'::regprocedure" for signature, _ in owned.FUNCTIONS
            )
            + ")",
            role="postgres",
        )
    )
    for signature, body in owned.FUNCTIONS:
        row = next(value for value in stored if value["name"] == "gmi." + signature)
        match = re.search(r"AS \$([a-z_]+)\$(.*?)\$\1\$;", body, re.S)
        assert match and row["body"] == match.group(2)
        assert row["owner"] == "gmi_auth_function_owner"
        assert row["config"] == ["search_path=pg_catalog, gmi, pg_temp"]
        assert row["runtime"] is (signature == owned.COMMAND_SIGNATURE)
        assert row["definer"] is (signature == owned.COMMAND_SIGNATURE)
    return {"accounting": final, "definitions": stored, "scope": __doc__}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    proof.check_container()
    try:
        result = verify(proof)
    except Exception:
        args.output.write_text(
            json.dumps({"status": "failed", "calls": proof.calls}, indent=2),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {"status": "passed", "calls": proof.calls, "readback": result}, indent=2
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "operations": len(proof.calls)}))


if __name__ == "__main__":
    main()
