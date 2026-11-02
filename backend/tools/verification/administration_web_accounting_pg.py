"""Offline ledger-view proof with real journals, fees and administrator guard.

Parent plans and password authority are synthetic. Pagination rows share one
synthetic parent only to exercise the bounded query; this is not task-admission,
supplier, production or full-worker acceptance.
"""

# Fixed synthetic SQL.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from administration_web_quote_pg import ACTOR, SESSION, invoke, management
from gamalytic_allowance_postgresql import Proof, identity
from official_web_collection_postgresql import initial, parse, register_sql
from official_web_money_recovery_postgresql import install, readback, retain_sql
from official_web_product_postgresql import seed, statement

from game_market_intel.administration_web_accounting import WebAccountingPage
from game_market_intel.research_reports.official_web_accounting import WebMoneyEvidence
from game_market_intel.storage.postgresql import (
    administration_web_accounting_schema as sql,
)


def view(proof, owner, after=None, *, label="observe"):
    cursor = "NULL" if after is None else f"'{after}'::uuid"
    query = f"SELECT gmi.read_administration_web_accounting('{ACTOR}','{identity(owner)}',{cursor})"
    return WebAccountingPage.model_validate_json(invoke(proof, label, query))


def verify(proof):
    proof.check_container()
    install(proof)
    management(proof)
    proof.run(
        "install-candidate-accounting-view",
        sql.READ + ";".join(sql.security_statements()) + ";",
        role="postgres",
    )
    journals = {}
    attempts = {}
    revisions = {}
    for owner in range(1, 8):
        fixture = initial(owner)
        quote = fixture.binding.supplier_quote.model_copy(
            update={"reserve_usd_nano": 1 if owner == 7 else 20}
        )
        fixture = fixture.model_copy(
            update={
                "binding": fixture.binding.model_copy(update={"supplier_quote": quote})
            }
        )
        attempt, journal = seed(proof, owner, fixture)
        query, after = statement(attempt, 1, journal, "register")
        assert parse(proof.run(f"register-{owner}", query, owner=owner)) == journal
        attempts[owner], journals[owner], revisions[owner] = after, journal, 2

    # Query-size fixture only, not an assertion that a product may dispatch
    # twenty-one searches. No source command, usage or fee evidence is invented.
    prototype = journals[7]
    for number in range(3001, 3021):
        journal = prototype.model_copy(
            update={
                "binding": prototype.binding.model_copy(
                    update={"operation_id": UUID(int=number)}
                )
            }
        )
        assert (
            parse(proof.run(f"pagination-row-{number}", register_sql(journal), owner=7))
            == journal
        )

    def change(owner, journal, action):
        query, after = statement(attempts[owner], revisions[owner], journal, action)
        assert parse(proof.run(f"{action}-{owner}", query, owner=owner)) == journal
        attempts[owner], journals[owner] = after, journal
        revisions[owner] += 1

    change(
        2,
        journals[2].release("cancelled_before_dispatch", datetime.now(UTC)),
        "release",
    )
    for owner in (3, 4, 5, 6):
        change(owner, journals[owner].dispatch(datetime.now(UTC)), "dispatch")
    for owner, amount in ((5, 0), (6, 25), (4, 20)):
        journal = journals[owner]
        evidence = WebMoneyEvidence(
            binding_sha256=journal.binding.sha256,
            evidence_sha256="8" * 64,
            actual_usd_nano=amount,
            verified_at=datetime.now(UTC),
        )
        proof.run(f"retain-{owner}", retain_sql(journal, evidence), owner=owner)
        if owner != 4:
            change(owner, journal.verify_money(evidence, datetime.now(UTC)), "money")

    before = readback(proof, "before-readonly-views")
    expected = {
        1: "not_dispatched",
        2: "released",
        3: "unknown",
        4: "posting_pending",
        5: "posted",
        6: "posted",
    }
    pages = {}
    for owner, status in expected.items():
        page = view(proof, owner, label=f"observe-{status}-{owner}")
        assert page.owner_user_id == UUID(int=owner)
        assert page.next_operation_id is None and len(page.items) == 1
        row = page.items[0]
        assert row.operation_id == journals[owner].binding.operation_id
        assert row.money_status == status
        assert row.actual_credits is None
        assert row.held_credits == (0 if owner == 2 else 1)
        assert row.actual_usd_nano == ({5: 0, 6: 25}.get(owner))
        assert row.verified_usd_nano == ({4: 20, 5: 0, 6: 25}.get(owner))
        assert row.quote_review_required is (owner == 6)
        assert row.held_usd_nano == (0 if owner in (2, 5, 6) else 20)
        pages[str(owner)] = page.model_dump(mode="json")

    first = view(proof, 7, label="bounded-page-one")
    assert len(first.items) == 20 and first.next_operation_id == UUID(int=3019)
    second = view(proof, 7, first.next_operation_id, label="bounded-page-two")
    assert len(second.items) == 1 and second.items[0].operation_id == UUID(int=3020)
    assert second.next_operation_id is None
    assert len({item.operation_id for item in (*first.items, *second.items)}) == 21
    assert not view(proof, 8, label="empty-owner-is-not-another-owner").items
    query = (
        f"SELECT gmi.read_administration_web_accounting('{ACTOR}','{identity(1)}',NULL)"
    )
    proof.run(
        "ordinary-runtime-denied",
        query,
        owner=99,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    invoke(proof, "forged-actor-denied", query, actor=1, error="42501")
    invoke(proof, "bad-credential-denied", query, digest="79" * 32, error="42501")
    invoke(
        proof,
        "operator-no-direct-journal-read",
        "SELECT * FROM gmi.official_web_collection_records",
        error="42501",
    )
    invoke(
        proof,
        "disabled-observer-denied",
        query,
        mutation=f"UPDATE gmi.users SET status='disabled' WHERE user_id='{ACTOR}';",
        error="42501",
    )
    invoke(
        proof,
        "revoked-session-denied",
        query,
        mutation=f"UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() WHERE session_id='{SESSION}';",
        error="42501",
    )
    assert (
        json.loads(
            invoke(
                proof,
                "expired-sensitive-can-observe",
                query,
                mutation=f"UPDATE gmi.administration_assurances SET authenticated_at=clock_timestamp()-interval '301 seconds' WHERE session_id='{SESSION}';",
            )
        )
        == pages["1"]
    )
    assert readback(proof, "after-readonly-views") == before
    definition = json.loads(
        proof.run(
            "independent-view-body-and-acl",
            "SELECT jsonb_build_object('definition',pg_get_functiondef(p.oid),"
            "'owner',pg_get_userbyid(proowner),'security_definer',prosecdef,'config',proconfig,"
            "'operator',has_function_privilege('gmi_operator_runtime',p.oid,'EXECUTE'),"
            "'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE'),"
            "'public',EXISTS(SELECT 1 FROM aclexplode(p.proacl) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'))"
            f" FROM pg_proc p WHERE p.oid='gmi.{sql.SIGNATURE}'::regprocedure",
            role="postgres",
        )
    )
    assert (
        definition["owner"] == "gmi_auth_function_owner"
        and definition["security_definer"]
    )
    assert (
        definition["operator"]
        and not definition["runtime"]
        and not definition["public"]
    )
    assert definition["config"] == ["search_path=pg_catalog, gmi, pg_temp"]
    body = sql.READ.split("$admin_web_accounting$")[1].strip()
    assert body in definition["definition"]
    return dict(
        status="passed",
        calls=proof.calls,
        views=pages,
        pagination=[first.model_dump(mode="json"), second.model_dump(mode="json")],
        definition=definition,
        before=before,
        after=before,
        live_calls=0,
        production=False,
        boundary=__doc__,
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
        json.dumps(
            {"status": result["status"], "calls": len(proof.calls), "live_calls": 0}
        )
    )


if __name__ == "__main__":
    main()
