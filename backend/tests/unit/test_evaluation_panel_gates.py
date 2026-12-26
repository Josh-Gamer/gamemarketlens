"""Exercise candidate rewrites on the actual chain of predecessor bodies.

These tests check construction only. Role, ledger and transaction effects
are separate isolated PostgreSQL acceptance cases.
"""

import pytest

from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.services import experiment_review
from game_market_intel.storage.postgresql import (
    citation_recovery_upgrade,
    comparison_budget_sql,
    comparison_resume_upgrade,
    continuation_upgrade,
    dispatch_recovery_upgrade,
    draft_upgrade,
    evaluation_actions,
    evaluation_admission,
    evaluation_contacts,
    evaluation_draft,
    evaluation_journal,
    evaluation_lane,
    evaluation_ledger,
    evaluation_native_capacity,
    evaluation_panel_history,
    evaluation_panel_start,
    evaluation_prefix,
    evaluation_reference_gates,
    evaluation_sequence,
    evaluation_transfer,
    frozen_segments_dispatch,
    frozen_segments_upgrade,
    inventory_transfer_upgrade,
    key_order_upgrade,
    lookup_retry_upgrade,
    observer_retry_upgrade,
    operator_recovery_upgrade,
    recheck_transfer_upgrade,
    recheck_upgrade,
    registered_recovery_upgrade,
    resume_upgrade,
    review_transfer_upgrade,
    revisit_upgrade,
    seal_recovery_upgrade,
    sealed_pair_upgrade,
    third_recovery_upgrade,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_gates as gates,
)


def _body(sql: str, tag: str, *updates: continuation_upgrade.Rewrite) -> str:
    start, end = f" AS ${tag}$", f"${tag}$;"
    result = sql.split(start, 1)[1].split(end, 1)[0]
    for update in updates:
        result = update(result)
    return result


@pytest.fixture(scope="module")
def before() -> dict[str, str]:
    return {
        evaluation_admission.CONTROL: _body(
            evaluation_admission.definitions(),
            "control",
            evaluation_sequence.control,
            sealed_pair_upgrade._control,
            comparison_budget_sql.control,
        ),
        evaluation_lane.ENTER: _body(
            evaluation_lane.definitions(),
            "enter",
            evaluation_native_capacity.enter,
            draft_upgrade._enter,
            review_transfer_upgrade._enter,
            key_order_upgrade._enter,
            recheck_transfer_upgrade._enter,
            sealed_pair_upgrade._enter,
            comparison_budget_sql.enter,
            third_recovery_upgrade._enter,
            frozen_segments_dispatch.enter,
        ),
        evaluation_prefix.CREDIT: _body(
            evaluation_prefix.internals(),
            "count",
            evaluation_transfer.resolve,
            evaluation_draft.credit,
            recheck_upgrade._credit,
            resume_upgrade._credit,
            revisit_upgrade._credit,
            inventory_transfer_upgrade._credit,
            review_transfer_upgrade._credit,
            key_order_upgrade._credit,
            recheck_transfer_upgrade._credit,
            sealed_pair_upgrade._credit,
            lookup_retry_upgrade._credit,
            observer_retry_upgrade._credit,
            comparison_resume_upgrade._credit,
            citation_recovery_upgrade._credit,
            dispatch_recovery_upgrade._credit,
            registered_recovery_upgrade._credit,
            operator_recovery_upgrade._credit,
            seal_recovery_upgrade._credit,
            third_recovery_upgrade._credit,
            frozen_segments_upgrade._credit,
        ),
        continuation_upgrade._MONEY: _body(
            evaluation_ledger.transactions(),
            "ledger",
            evaluation_sequence.money,
            comparison_budget_sql.money,
        ),
        evaluation_actions.RESERVE: _body(
            evaluation_actions.definitions(),
            "prepare",
            evaluation_sequence.prepare,
            inventory_transfer_upgrade._reserve,
            review_transfer_upgrade._reserve,
            key_order_upgrade._reserve,
            recheck_transfer_upgrade._reserve,
            frozen_segments_dispatch.reserve,
        ),
        evaluation_journal.FENCE: _body(
            evaluation_journal.definitions(),
            "check",
            evaluation_reference_gates.fence,
            lambda s: frozen_segments_upgrade._fresh(s, confirm=False),
        ),
        evaluation_contacts.CHECK: _body(
            evaluation_contacts.definitions(),
            "check",
            lambda s: frozen_segments_upgrade._fresh(s, confirm=True),
        ),
    }


def test_unique_predecessors_only(before: dict[str, str]) -> None:
    assert gates.INTERNAL.keys() == before.keys()
    for signature, transform in gates.INTERNAL.items():
        sql = before[signature]
        assert transform(sql) != sql
        for bad in ("", sql + sql):
            with pytest.raises(ValueError, match="ambiguous"):
                transform(bad)


def test_no_public_execution_and_no_implicit_enrollment() -> None:
    sql = gates.helpers()
    assert sql.count("SECURITY INVOKER") == 2
    for sig in (gates.PRIOR, gates.UNTIL):
        assert f"REVOKE ALL ON FUNCTION gmi.{sig} FROM PUBLIC" in sql
        assert f"GRANT EXECUTE ON FUNCTION gmi.{sig} TO gmi_auth_function_owner" in sql
    assert "gmi_authenticated_runtime" not in sql and "gmi_operator_runtime" not in sql
    assert "Unregistered panel" in sql
    assert "i.study=g.old_study AND i.ticket=g.old_task" in sql
    assert "g.study<>i.study AND g.ticket<>i.ticket" in sql
    assert "gmi.evaluation_panel_markers(p_owner,p_study) IS NOT TRUE" in sql
    assert "gmi.evaluation_panel_history(p_owner,p_study) IS NOT TRUE" in sql
    assert "gmi.evaluation_panel_isolated(" in evaluation_panel_history.definitions()
    assert f"r.review={36 * 255_076_000}" in sql
    assert "generate_series(23,40)" in sql
    assert "to_jsonb(255076000::bigint)" in sql
    assert evaluation_panel_start._TARGET in sql
    assert evaluation_panel_start._INTACT in sql
    assert evaluation_panel_start._ACTIVE in sql
    assert "a.xmin<>pg_current_xact_id()::xid" in sql
    assert "least(l.until_at,a.auth_until)>clock_timestamp()" in sql


def test_credit_two_markers_only_after_ordinary_plan_guards(
    before: dict[str, str],
) -> None:
    old = before[evaluation_prefix.CREDIT]
    sql = gates.credit(old)
    assert sql.index("p.owner_id=who") < sql.index("gmi.evaluation_panel_prior(")
    assert "CASE WHEN lane_no=0 THEN task END" in sql
    assert "RETURN CASE WHEN lane_no=0 THEN 0 ELSE 23 END" in sql
    tail = "SELECT * INTO row_data FROM gmi.evaluation_resolved()"
    assert sql.endswith(old[old.index(tail) :])
    control = gates.control(before[evaluation_admission.CONTROL])
    enter = gates.enter(before[evaluation_lane.ENTER])
    assert "IF p_lane<>0 THEN RAISE" in control
    assert "IF k<>0 THEN RAISE" in enter
    assert "(CASE WHEN panel_prior IS NOT NULL THEN 46 ELSE coalesce(" in control
    assert "remaining_cost:=roster.review;" in enter
    assert "SELECT least(finish,g.deadline)" in enter
    for rule in (control, enter):
        assert "operation IS DISTINCT FROM panel_prior" in rule
        assert "gmi.evaluation_panel_until(" not in rule


def test_only_historical_contact_is_immutable(before: dict[str, str]) -> None:
    prior = before[continuation_upgrade._MONEY]
    sql = gates.money(prior)
    old = sql.index("i.ticket=p_ticket OR i.operation=p_op")
    live = sql.index("IF a IN ('reserve','dispatch','skip') THEN")
    authorize = sql.index("gmi.evaluation_panel_until(")
    assert old < live < authorize < sql.index("INSERT INTO gmi.evaluation_holds")
    assert "h.operation IS DISTINCT FROM panel_prior" in sql
    assert "(CASE WHEN panel_prior IS NOT NULL THEN 46 ELSE coalesce(" in sql
    tail = "-- A stopped or expired grant still owns its earlier liabilities."
    assert sql.endswith(prior[prior.index(tail) :])


def test_wire_checked_before_any_position(before: dict[str, str]) -> None:
    sql = gates.reserve(before[evaluation_actions.RESERVE])
    wire = experiment_review._payload("", linked=True)
    del wire["instructions"], wire["input"]
    assert encoded(wire).replace("'", "''") in sql
    assert "step NOT BETWEEN 24 AND 41" in sql
    assert "pos NOT BETWEEN 1 AND 36" in sql
    assert "gml_operation_id',op" in sql
    assert "IS JSON OBJECT WITH UNIQUE KEYS" in sql
    assert (
        sql.index("gmi.evaluation_panel_until(")
        < sql.index("Changed R2 review contract")
        < sql.index("Unregistered R2 wire")
        < sql.index("INSERT INTO gmi.evaluation_positions")
    )


def test_reject_unpinned_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gates, "PROTOCOL", "0" * 64)
    with pytest.raises(ValueError, match="Changed R2"):
        gates._envelope()


def test_recheck_live_worker_and_receipt_before_send(before: dict[str, str]) -> None:
    fence = gates.fence(before[evaluation_journal.FENCE])
    assert (
        fence.index("gmi.evaluation_prefix_count(")
        < fence.index("gmi.evaluation_panel_starts")
        < fence.index("gmi.evaluation_panel_until(")
    )
    sql = gates.check(before[evaluation_contacts.CHECK])
    assert (
        sql.index("gmi.evaluation_risk(")
        < sql.index("gmi.evaluation_panel_until(")
        < sql.index("least(deadline_at,authority)")
        < sql.index("UPDATE gmi.evaluation_contacts")
    )
    assert "attempt<>0" in sql and "h.dispatched+interval '240 seconds'" in sql
    for clause in (fence, sql):
        assert "Expired frozen worker" in clause
        assert "Expired panel worker" in clause
        assert "least(l.until_at,t.deadline)>clock_timestamp()" in clause
