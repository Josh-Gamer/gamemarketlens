"""An independent, read-only balance comparison. No real accounting or clients."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Balances,
    Posting,
    Record,
    Totals,
    audit,
    audit_budget,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    charges,
    output_caps,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import (
    Budget,
    DailyCeiling,
)
from game_market_intel.storage.postgresql import evaluation_ledger
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION
from tools.verification.experiment_ledger_audit import fixture, invoice

NOW = datetime(2026, 10, 20, 23, 59, 50, tzinfo=UTC)
ORDER = fixture(NOW, NOW + timedelta(hours=6))


def balances(held: int, spent: int, active: int) -> Balances:
    return (
        (held + 3, spent + 23, 2, active),
        (held + 37, spent + 42, 5, active),
        (held + 1, spent + 7, 1),
    )


def first() -> Record:
    hold = charges()[0]
    row = invoice(ORDER, 1, 1, NOW, NOW + timedelta(seconds=2))
    reserve = Posting(
        reason="reserve",
        account_day=NOW.date(),
        held_change=hold,
        spent_change=0,
        prior=balances(0, 0, 0),
        balances=balances(hold, 0, 1),
    )
    final = Posting(
        reason="settle",
        account_day=NOW.date(),
        held_change=-hold,
        spent_change=15000,
        prior=balances(hold, 0, 1),
        balances=balances(0, 15000, 0),
    )
    return row.model_copy(update={"postings": (reserve, final)})


def check(*rows: Record) -> Totals:
    return audit(
        ORDER,
        rows,
        expected=ORDER.key,
        custody=tuple(r.binding() for r in rows),
        policy=calibrated_cost_policy(synthetic=True),
    )


def test_day_reconciliation_includes_prior_risk_and_needs_the_exact_receipt() -> None:
    row = first()

    def compare(cap: int, receipt: str | None) -> Totals:
        budget = Budget.quoted(
            ORDER,
            daily=DailyCeiling(version="controlled-day-v1", receipt="e" * 64, nano=cap),
        )
        return audit_budget(
            ORDER,
            (row,),
            expected=ORDER.key,
            custody=(row.binding(),),
            policy=calibrated_cost_policy(synthetic=True),
            budget=budget,
            seal=budget.key,
            day_receipt=receipt,
            ordinary={row.operation: 1},
        )

    assert compare(charges()[0] + 9, "e" * 64) == check(row)
    for cap, receipt in (
        (charges()[0] + 8, "e" * 64),
        (charges()[0] + 9, None),
        (charges()[0] + 9, "a" * 64),
    ):
        with pytest.raises(ValueError):
            compare(cap, receipt)


def test_recorded_exposure_is_never_counted_three_times() -> None:
    entry = first()
    value = check(entry)
    assert value.reserved == 233572000 and value.spent == 15000
    assert not value.held and not value.complete and value.settled == 1
    assert check(entry.model_copy(update={"state": "invalid"})).invalid == 1
    hold = entry.postings[0]
    interrupted = entry.model_copy(
        update={
            "response": None,
            "bill": None,
            "state": None,
            "consumed": None,
            "evidence": None,
            "postings": (hold,),
        }
    )
    unknown = check(interrupted)
    assert (
        unknown.unknown == 1
        and unknown.held == 233572000
        and unknown.spent == 0
        and not unknown.complete
    )
    pending = interrupted.model_copy(update={"dispatched": None})
    assert check(pending).held == 233572000 and not check(pending).unknown
    close = Posting(
        reason="release",
        account_day=NOW.date(),
        held_change=-charges()[0],
        spent_change=0,
        prior=hold.balances,
        balances=hold.prior,
    )
    released = pending.model_copy(
        update={
            "state": "released",
            "evidence": entry.pin,
            "consumed": 0,
            "postings": (hold, close),
        }
    )
    assert check(released).released == 1 and check(released).held == 0
    with pytest.raises(ValueError):
        check(released.model_copy(update={"dispatched": NOW}))
    for halted in (interrupted, pending, released):
        with pytest.raises(ValueError):
            check(halted, entry.model_copy(update={"slot": 2, "operation": uuid4()}))


@pytest.mark.parametrize("side", [0, 1, 2])
def test_detect_each_changed_posting(side: int) -> None:
    entry = first()
    reserve, settle = entry.postings
    for index in range(len(settle.balances[side])):
        amounts = [list(b) for b in settle.balances]
        amounts[side][index] += 1
        bad = Posting.model_validate(
            {**settle.model_dump(), "balances": tuple(tuple(a) for a in amounts)}
        )
        with pytest.raises(ValueError):
            check(entry.model_copy(update={"postings": (reserve, bad)}))
    tomorrow = settle.model_copy(update={"account_day": NOW.date() + timedelta(days=1)})
    with pytest.raises(ValueError):
        check(entry.model_copy(update={"postings": (reserve, tomorrow)}))


def test_foreign_or_ambiguous_bill_stops_progress() -> None:
    entry = first()
    assert entry.bill
    for bad in (
        entry.model_copy(update={"operation": uuid4(), "sample": uuid4()}),
        entry.model_copy(update={"approval": digest("other")}),
        entry.model_copy(update={"owner": uuid4()}),
        entry.model_copy(update={"slot": 2}),
        entry.model_copy(update={"slot": 1, "state": "skipped"}),
        entry.model_copy(update={"consumed": 0}),
        entry.model_copy(update={"bill": {**entry.bill, "service_tier": "other"}}),
        entry.model_copy(update={"bill": {}}),
        entry.model_copy(update={"postings": entry.postings[:1]}),
        entry.model_copy(update={"dispatched": NOW + timedelta(seconds=20)}),
    ):
        with pytest.raises(ValueError):
            check(bad)
    with pytest.raises(ValueError):
        check(entry, entry)
    with pytest.raises(ValueError):
        audit(
            ORDER,
            (entry,),
            expected=ORDER.key,
            custody=(digest("other"),),
            policy=calibrated_cost_policy(synthetic=True),
        )


def test_sql_keeps_the_schedule_and_restricted_projection() -> None:
    policy = calibrated_cost_policy()
    sql = evaluation_ledger.definitions()
    assert len(output_caps()) == len(charges()) == 41
    for n, (cap, due) in enumerate(zip(output_caps(), charges(), strict=True), 1):
        assert (
            policy.input_ceiling * policy.input_rate + cap * policy.output_rate == due
        )
        assert f"({n},{cap},{due}::bigint)" in sql
    tables = (
        "rosters",
        "tickets",
        "positions",
        "holds",
        "results",
        "postings",
        "risk_checks",
    )
    assert sql.count("CREATE TABLE gmi.evaluation_") == len(tables)
    assert sql.count("FORCE ROW LEVEL SECURITY") == len(tables)
    for table in tables:
        name = "gmi.evaluation_" + table
        assert sql.count(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY;") == 1
        assert sql.count(f"ALTER TABLE {name} FORCE ROW LEVEL SECURITY;") == 1
        assert sql.count(f"REVOKE ALL ON {name} FROM PUBLIC;") == 1
    assert (
        "GRANT SELECT, INSERT ON gmi.evaluation_risk_checks TO gmi_auth_function_owner;"
        in sql
    )
    assert "SECURITY DEFINER" not in sql
    assert "GRANT EXECUTE" in sql and "gmi_authenticated_runtime" not in sql
    assert "gmi_operator_runtime" not in sql
    assert "gmi.paired_report_charge" in sql
    assert all(
        x not in PROJECTION
        for x in ("confirmation", "session_id", "credential_digest", "v.*", "h.*")
    )
    assert "sha256(convert_to(h.response_id" in PROJECTION
