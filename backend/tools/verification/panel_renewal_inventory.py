"""SC172 management projection over an isolated PG18 synthetic mixed ledger.

Reuse the historical web posting and management fixtures unchanged. Minimal
roster, sample and isolation parents stand in for signed research. Seeding
the two accounting states is not a test of the privileged transfer itself.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid5

import risk_review_postgresql as legacy
from gamalytic_allowance_postgresql import Proof, identity

from game_market_intel.administration_risk import RiskInventory
from game_market_intel.administration_risk_review import RiskReviewReceipt
from game_market_intel.daily_product_usage import DailyUsage, DailyWindow
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import (
    administration_risk_inventory as inventory,
)
from game_market_intel.storage.postgresql import administration_risk_review as review
from game_market_intel.storage.postgresql import (
    evaluation_ledger,
    evaluation_panel_assessment,
)

_OWNER = identity(2)
_DAYS = ("2026-01-01", "2026-01-02")
_TOTAL = 5 * UNIT
_CAP = 2 * _TOTAL
_READ = f"SELECT gmi.read_administration_risk_inventory('{legacy.ACTOR}',"
_FIRST = _READ + "NULL,NULL,NULL)"


def _install(proof: Proof) -> None:
    # Keep the actual ticket, hold, posting and assessment constraints.
    source = evaluation_ledger.transactions()
    begin = source.index("CREATE TABLE gmi.evaluation_tickets (")
    end = (
        "GRANT EXECUTE ON FUNCTION gmi.evaluation_balances(uuid,date) "
        "TO gmi_auth_function_owner;"
    )
    ledger = source[begin : source.index(end, begin) + len(end)]
    proof.run(
        "install-sc172-inventory-and-review",
        """
CREATE TABLE gmi.evaluation_rosters(
    study uuid PRIMARY KEY,owner_id uuid NOT NULL REFERENCES gmi.users(user_id)
);
CREATE TABLE gmi.evaluation_source_windows(sample uuid PRIMARY KEY);
GRANT SELECT ON gmi.evaluation_rosters TO gmi_auth_function_owner;
"""
        + ledger
        + """
CREATE TABLE gmi.evaluation_panel_isolations(
    operation uuid PRIMARY KEY REFERENCES gmi.evaluation_holds(operation)
);
"""
        + evaluation_panel_assessment.STORAGE
        + inventory.READ_172
        + review.APPLY_172
        + f"""
ALTER FUNCTION gmi.{inventory.SIGNATURE} OWNER TO gmi_auth_function_owner;
REVOKE ALL ON FUNCTION gmi.{inventory.SIGNATURE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{inventory.SIGNATURE} TO gmi_administration_runtime;
UPDATE gmi.research_cost_control SET limit_units={_CAP};
UPDATE gmi.research_cost_owners SET limit_units={_CAP} WHERE owner_user_id='{_OWNER}';
UPDATE gmi.model_risk_control SET max_held_units={_CAP};
""",
        role="postgres",
    )


def _seed(proof: Proof) -> set[UUID]:
    statements = []
    operations = set()
    for day in _DAYS:
        usage = DailyUsage.from_attempts(
            UUID(_OWNER),
            DailyWindow.containing(datetime.fromisoformat(day).replace(tzinfo=UTC)),
            [],
        )
        statements.append(
            f"INSERT INTO gmi.daily_product_days VALUES('{_OWNER}','{day}',"
            f"'{usage.model_dump_json()}'::jsonb);"
        )
    for n in range(1, 6):
        day = _DAYS[int(n > 2)]
        study, ticket, sample = (
            identity(offset + n) for offset in (11000, 12000, 13000)
        )
        operation = uuid5(UUID(ticket), "blind-v1/4")
        operations.add(operation)
        statements.append(f"""
INSERT INTO gmi.evaluation_rosters VALUES('{study}','{_OWNER}');
INSERT INTO gmi.evaluation_source_windows VALUES('{sample}');
INSERT INTO gmi.evaluation_tickets VALUES(
    '{ticket}','{study}',0,lpad('{n}',64,'0'),
    '{day} 00:00+00','{day} 03:00+00','{day} 01:00+00');
INSERT INTO gmi.evaluation_positions VALUES(
    '{operation}','{ticket}',4,'{sample}',27,repeat('b',64),repeat('c',64));
INSERT INTO gmi.evaluation_holds(
    operation,account_day,issued,reserved_session,confirmation,dispatched
) VALUES('{operation}','{day}','{day} 00:01+00',
    '{identity(14000 + n)}','{identity(15000 + n)}','{day} 00:02+00');
INSERT INTO gmi.evaluation_panel_isolations VALUES('{operation}');
""")
    proof.run("synthetic-five-two-original-days", "".join(statements), role="postgres")
    return operations


def _post(proof: Proof, *, assess: bool) -> None:
    # Assemble independent before/after samples. Only the synthetic fixture
    # administrator mutates money. The management actor has no such interface.
    held_delta = -UNIT if assess else UNIT
    assessed_delta = UNIT if assess else 0
    posting = (
        f"""
        INSERT INTO gmi.evaluation_panel_assessments VALUES(
            r.operation,n,'{_OWNER}',r.account_day,{UNIT},clock_timestamp(),
            repeat('a',64),prior,following);
"""
        if assess
        else f"""
        INSERT INTO gmi.evaluation_postings VALUES(
            r.operation,'reserve',r.account_day,{UNIT},0,prior,following);
"""
    )
    proof.run(
        "fixture-assess" if assess else "fixture-reserve",
        f"""
DO $fixture$
DECLARE r record; n int:=0; prior jsonb; following jsonb;
BEGIN
    FOR r IN SELECT operation,account_day FROM gmi.evaluation_holds
             ORDER BY account_day,operation LOOP
        n:=n+1;
        prior:=gmi.evaluation_balances('{_OWNER}',r.account_day);
        UPDATE gmi.research_cost_control
           SET held_units=held_units+({held_delta}),
               assessed_units=assessed_units+{assessed_delta};
        UPDATE gmi.research_cost_owners
           SET held_units=held_units+({held_delta}),
               assessed_units=assessed_units+{assessed_delta}
           WHERE owner_user_id='{_OWNER}';
        UPDATE gmi.daily_product_days
           SET usage=usage||jsonb_build_object(
              'held_units',(usage->>'held_units')::bigint+({held_delta}),
              'assessed_units',coalesce((usage->>'assessed_units')::bigint,0)
                  +{assessed_delta})
           WHERE owner_user_id='{_OWNER}' AND day=r.account_day;
        following:=gmi.evaluation_balances('{_OWNER}',r.account_day);
        {posting}
    END LOOP;
END
$fixture$;
""",
        role="postgres",
    )


def _books(proof: Proof, web: int, *, assessed: bool, posted: bool) -> None:
    held, protected = (0, _TOTAL) if assessed else (_TOTAL, 0)
    ordinary = web if posted else 0
    rows = json.loads(
        proof.run(
            "independent-owner-day-site-and-ledger",
            f"""
SELECT jsonb_build_array(
    gmi.evaluation_balances('{_OWNER}','{_DAYS[0]}'),
    gmi.evaluation_balances('{_OWNER}','{_DAYS[1]}'),
    (SELECT count(*) FROM gmi.evaluation_holds),
    (SELECT count(*) FROM gmi.evaluation_postings),
    (SELECT count(*) FROM gmi.evaluation_results),
    (SELECT count(*) FROM gmi.evaluation_panel_assessments),
    (SELECT count(*) FROM gmi.administration_web_log_postings),
    (SELECT sum(held_units) FROM gmi.research_cost_owners),
    (SELECT sum(assessed_units) FROM gmi.research_cost_owners))
""",
            role="postgres",
        )
    )
    for index, count in enumerate((2, 3)):
        assert rows[index] == [
            [held, 0, protected, 0],
            [75 + held + web - ordinary, 101, protected + ordinary, 2],
            [count * held // 5, 0, count * protected // 5],
        ]
    assert rows[2:] == [
        5,
        5,
        0,
        5 * int(assessed),
        int(posted),
        75 + held + web - ordinary,
        protected + ordinary,
    ]


def _page(request: int, page: int) -> str:
    who = legacy.ACTOR
    return (
        f"SELECT gmi.review_administration_risk('{who}','{identity(request)}',{page})"
    )


def _inventory(
    proof: Proof, operations: set[UUID], web: int, *, assessed: bool
) -> None:
    first = RiskInventory.model_validate_json(
        legacy.invoke(proof, "first-page", _FIRST)
    )

    def after(item):
        return RiskInventory.model_validate_json(
            legacy.invoke(
                proof,
                "next-page",
                _READ + f"'{item.kind}','{item.operation_id}','{item.stage}')",
            )
        )

    assert first.has_more and len(first.items) == 20
    second = after(first.items[-1])
    assert not second.has_more
    all_items = first.items + second.items
    keys = [item.sort_key() for item in all_items]
    assert sorted(set(keys)) == keys
    assert len(all_items) == first.count == second.count == 31 + int(bool(web))
    assert sum(i.units for i in all_items) == 75 + web + _TOTAL
    assert sum(item.kind == "research" for item in all_items) == 26
    for page in (first, second):
        assert page.balanced and page.cap == _CAP
        assert page.held == page.item_total == 75 + web + (0 if assessed else _TOTAL)
        assert page.evaluation_assessed == (_TOTAL if assessed else 0)
        assert page.available == _CAP - 75 - web - _TOTAL
    subset = [i for i in all_items if i.kind == "evaluation"]
    assert len(subset) == 5
    assert Counter(i.observed_from.date().isoformat() for i in subset) == Counter(
        {_DAYS[0]: 2, _DAYS[1]: 3}
    )
    for item in subset:
        assert item.operation_id not in operations and item.owner_user_id == UUID(
            _OWNER
        )
        assert item.units == UNIT and item.stage == "reservation"
        assert item.reason == ("evaluation_assessed" if assessed else "evaluation_held")
    assert after(subset[1]).items[:3] == tuple(subset[2:])


def _review(proof: Proof, request: int, web: int, *, assessed: bool) -> None:
    def apply(page: int) -> RiskReviewReceipt:
        return RiskReviewReceipt.model_validate_json(
            legacy.invoke(proof, "review-page", _page(request, page))
        )

    first = apply(1)
    assert first.state == "continue" and first.reviewed == 20 and first.posted == 0
    last = apply(2)
    assert last.state == "complete" and last.reviewed == 31 + int(bool(web))
    assert (
        last.posted == int(bool(web)) and last.exceptions == 0 and last.released == web
    )
    assert last.remaining == 31 and last.available == _CAP - 75 - _TOTAL
    assert last.evaluation_assessed == (_TOTAL if assessed else 0)
    assert last.held == 75 + (0 if assessed else _TOTAL)
    assert apply(1) == first and apply(2) == last
    status = (
        "SELECT gmi.read_administration_risk_review("
        f"'{legacy.ACTOR}','{identity(request)}')"
    )
    assert (
        RiskReviewReceipt.model_validate_json(
            legacy.invoke(proof, "independent-review-status", status)
        )
        == last
    )
    assert (
        proof.run(
            "all-five-untouched",
            f"""
SELECT count(*)=5 AND count(DISTINCT x->>'operation_id')=5
       AND bool_and(x->>'decision'='retained' AND x->>'posting_request_id' IS NULL)
FROM gmi.administration_risk_review_pages, jsonb_array_elements(decisions) x
WHERE request_id='{identity(request)}' AND x->>'kind'='evaluation'
""",
            role="postgres",
        )
        == "t"
    )


def _mismatch(proof: Proof, column: str, request: int, delta: int) -> None:
    assert column in ("held_units", "assessed_units") and delta in (-1, 1)

    def adjust(change: int) -> None:
        proof.run(
            "isolated-site-delta",
            f"UPDATE gmi.research_cost_control SET {column}={column}+({change})",
            role="postgres",
        )

    adjust(delta)
    try:
        page = RiskInventory.model_validate_json(
            legacy.invoke(proof, "show-conflict", _FIRST)
        )
        assert not page.balanced
        receipt = RiskReviewReceipt.model_validate_json(
            legacy.invoke(proof, "refuse-conflict", _page(request, 1))
        )
        assert receipt.state == "ledger_conflict"
        assert receipt.posted == receipt.reviewed == receipt.released == 0
    finally:
        adjust(-delta)


def exercise_renewal(proof: Proof) -> dict[str, int]:
    if not __debug__:
        raise RuntimeError("Validation requires assertions.")
    sample = legacy.prepare(proof)
    legacy.seed_closed(proof, sample)
    legacy.install(proof)
    web = sample.journal.binding.supplier_quote.reserve_usd_nano
    assert web > 1
    _install(proof)
    operations = _seed(proof)
    _post(proof, assess=False)
    for command in (_FIRST, _page(8100, 1)):
        legacy.invoke(proof, "wrong-owner", command, actor=1, error="42501")
    for command in (
        "SELECT operation FROM gmi.evaluation_holds",
        "DELETE FROM gmi.evaluation_panel_assessments",
        "UPDATE gmi.research_cost_control SET held_units=held_units",
    ):
        legacy.invoke(proof, "no-direct-ledger-access", command, error="42501")
    _books(proof, web, assessed=False, posted=False)
    _inventory(proof, operations, web, assessed=False)
    for delta in (-1, 1):
        _mismatch(proof, "held_units", 8110 + delta, delta)
    _books(proof, web, assessed=False, posted=False)
    _review(proof, 8120, web, assessed=False)
    _books(proof, web, assessed=False, posted=True)
    _inventory(proof, operations, 0, assessed=False)
    _post(proof, assess=True)
    _books(proof, web, assessed=True, posted=True)
    for delta in (-1, 1):
        _mismatch(proof, "assessed_units", 8130 + delta, delta)
    _inventory(proof, operations, 0, assessed=True)
    _review(proof, 8140, 0, assessed=True)
    _books(proof, web, assessed=True, posted=True)
    return {
        "held_then_assessed": 5,
        "source_days": 2,
        "ordinary_postings": 1,
        "evaluation_review_postings": 0,
        "conflicts": 4,
        "permission_denials": 5,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("Use a new evidence path.")
    proof = Proof(args.container, args.output)
    result = exercise_renewal(proof)
    args.output.write_text(
        json.dumps(
            {"status": "passed", "result": result, "calls": proof.calls}, indent=2
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
