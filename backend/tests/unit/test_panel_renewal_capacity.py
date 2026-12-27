"""Exercise SC172's rewritten predicates on synthetic rows, not live data.

In-memory SQL covers predicate behavior. Owners, RLS and whole function calls
still require the separate isolated PostgreSQL migration.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from unittest.mock import Mock

import pytest
from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    comparison_budget_sql,
    evaluation_ledger,
    evaluation_panel_blocks,
    evaluation_panel_execution,
    evaluation_panel_gates,
    evaluation_panel_inline,
    evaluation_panel_renewal,
    evaluation_sequence,
    finite_model_risk_schema,
    historical_risk_schema,
    official_web_budget_admission,
    official_web_budget_money,
    paired_followup_upgrade,
    paired_report_schema,
    panel_renewal_capacity,
    panel_renewal_upgrade,
    postreview_upgrade,
    quality_study_commands,
    quality_study_schema,
    root_reservation_handoff,
)

_UNIT = 255_076_000
_BATCH = 1_275_380_000
_QUEUE = "model_queue_command(uuid,text,uuid,text)"
_PRIOR = {
    "configure_model_risk(text,boolean,integer,integer,bigint)": (
        finite_model_risk_schema.CONFIGURE_FINITE
    ),
    "model_risk_availability(uuid,bigint)": (
        finite_model_risk_schema.AVAILABILITY_FINITE
    ),
    _QUEUE: finite_model_risk_schema.COMMAND_FINITE,
    historical_risk_schema.APPLY_SIGNATURE: (
        official_web_budget_admission.shared_reservations(historical_risk_schema.APPLY)
    ),
    "project_official_web_money_internal()": official_web_budget_money.PROJECT,
    "root_reservation_available(gmi.product_jobs,timestamp with time zone)": (
        root_reservation_handoff.ELIGIBLE
    ),
    quality_study_schema.CLAIM: quality_study_commands.CLAIM_SQL,
    paired_report_schema.CLAIM: paired_report_schema.statement("claim"),
    postreview_upgrade.CLAIM: postreview_upgrade.claim_definition(
        paired_followup_upgrade._statement("claim")
    ),
}


def _catalog(rows: dict[str, str]) -> Mock:
    c = Mock(spec=Connection)
    c.in_transaction.return_value = True
    c.execute.return_value.all.return_value = list(reversed(rows.items()))
    return c


def test_locked_catalog_only_and_no_install_or_replay() -> None:
    c = _catalog(_PRIOR)
    c.in_transaction.return_value = False
    with pytest.raises(ValueError):
        panel_renewal_capacity.definitions(c)
    c.execute.assert_not_called()
    c.in_transaction.return_value = True
    changes = panel_renewal_capacity.definitions(c)
    c.execute.assert_called_once()
    assert set(c.execute.call_args.args[1]["names"]) == _PRIOR.keys()
    c.exec_driver_sql.assert_not_called()
    c.commit.assert_not_called()
    c.rollback.assert_not_called()
    revised = dict(zip(_PRIOR, changes, strict=True))
    for name, sql in _PRIOR.items():
        # Missing (including wrong owner), ambiguous and already updated.
        with pytest.raises(ValueError):
            panel_renewal_capacity.definitions(
                _catalog({k: v for k, v in _PRIOR.items() if k != name})
            )
        for bad in (sql + sql, revised[name]):
            with pytest.raises(ValueError):
                panel_renewal_capacity.definitions(_catalog({**_PRIOR, name: bad}))


@pytest.fixture
def books() -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            ATTACH DATABASE ':memory:' AS gmi;
            CREATE TABLE gmi.evaluation_panel_isolations(
                singleton PRIMARY KEY,operation UNIQUE,owner_id,account_day,
                isolated_at,decision_pin);
            CREATE TABLE gmi.evaluation_panel_assessments(
                singleton UNIQUE,operation PRIMARY KEY,owner_id,account_day,
                assessed_at,decision_pin,units);
        """)
        yield db


@pytest.mark.parametrize(
    ("held", "busy", "expected"),
    [
        (False, False, None),
        (True, False, panel_renewal_upgrade.HeldProofRejected),
        (None, False, ValueError),
        (True, True, ValueError),
        (False, True, ValueError),
    ],
)
def test_replay_uses_the_locked_proof(
    held: bool | None, busy: bool, expected: type[ValueError] | None
) -> None:
    connection = Mock(spec=Connection)
    execute = connection.exec_driver_sql
    execute.return_value.one.return_value = (held, busy, False, False, False, False)
    if expected is None:
        panel_renewal_upgrade.require_closed(connection)
    else:
        with pytest.raises(ValueError) as rejected:
            panel_renewal_upgrade.require_closed(connection)
        assert type(rejected.value) is expected
    # The complete WITH statement must be used as a scalar subquery.
    guard = panel_renewal_upgrade._held_guard()
    assert f"({guard})" in execute.call_args.args[0]


def _reclassify(db: sqlite3.Connection) -> None:
    # Convert a single balanced fixture.
    for i in range(1, 6):
        key = (i, i + 20, 8, i % 2)
        db.execute(
            "INSERT INTO gmi.evaluation_panel_isolations VALUES(?,?,?,?,7,?)",
            (*key, i),
        )
        db.execute(
            "INSERT INTO gmi.evaluation_panel_assessments VALUES(?,?,?,?,7,9,?)",
            (*key, _UNIT),
        )


# Extract the actual new expression and check that everything else, including
# general assessed budgets, queue rules and authorization, stays byte-identical.
def _expression(prior: str, revised: str, old: str) -> str:
    left, *middle, right = prior.split(old)
    expression = revised.removeprefix(left).removesuffix(right)
    if middle:
        expression = expression.split(middle[0], 1)[0]
    assert prior.replace(old, expression) == revised
    return expression


@pytest.mark.parametrize(
    ("prior", "account", "cap", "extra", "negative"),
    [
        ("p_held<control.held_units", "control", "risk", 0, True),
        (
            "control.held_units+p_reserve>risk.max_held_units",
            "control",
            "risk",
            3,
            True,
        ),
        ("control.held_units<=risk.max_held_units", "control", "risk", 0, False),
        ("control.held_units+p_original<=max_held_units", "control", "risk", 3, False),
        (
            "control.held_units+reserve_value>risk.max_held_units",
            "control",
            "risk",
            3,
            True,
        ),
        ("ctl.held_units<=risk.max_held_units", "ctl", "risk", 0, False),
        ("c.held_units BETWEEN due AND m.max_held_units", "c", "m", 0, False),
    ],
)
def test_unchanged_risk_before_and_after_transfer(
    books: sqlite3.Connection,
    prior: str,
    account: str,
    cap: str,
    extra: int,
    negative: bool,
) -> None:
    changes = panel_renewal_capacity.definitions(_catalog(_PRIOR))
    expressions = [
        _expression(sql, change, prior)
        for sql, change in zip(_PRIOR.values(), changes, strict=True)
        if prior in sql
    ]
    if account == "c":
        # The SC166 role mirror and full migration apply the same rewrites
        # to evaluation_money before SC172 adjusts its embedded claim.
        money = evaluation_ledger.transactions().split(" AS $ledger$")[1]
        money = money.split("$ledger$")[0]
        for transform in (
            evaluation_sequence.money,
            comparison_budget_sql.money,
            evaluation_panel_gates.money,
            evaluation_panel_execution.holds,
            evaluation_panel_inline.holds,
            evaluation_panel_blocks.holds,
            evaluation_panel_renewal.holds,
        ):
            money = transform(money)
        updated = panel_renewal_capacity.confirm(money)
        expressions.append(_expression(money, updated, prior))
        for bad in (updated, money + money):
            with pytest.raises(ValueError):
                panel_renewal_capacity.confirm(bad)
        assert len(expressions) == 4
    else:
        assert len(expressions) == 1
    for expression in expressions:
        sign = "IS NOT TRUE" if negative else "IS TRUE"
        query = f"""SELECT ({expression}) {sign}
            FROM (SELECT ? AS held_units,? AS assessed_units) {account}
            CROSS JOIN (SELECT ? AS max_held_units,? AS p_held) {cap}
            CROSS JOIN (SELECT 3 AS p_reserve,3 AS reserve_value,
                               3 AS p_original,11 AS due)"""

        def allowed(held: int, assessed: int, limit: int) -> bool:
            row = books.execute(query, (held, assessed, limit, limit)).fetchone()
            return bool(row[0])

        # Even with an unrelated assessment, the hard limit counts just the
        # outstanding exposure. Only a real hold can cover a confirmation.
        limit = _BATCH + 11 + extra
        assert allowed(_BATCH + 11, 53, limit)
        assert not allowed(_BATCH + 11, 53, limit - 1)
        _reclassify(books)
        assert allowed(11, _BATCH + 53, limit)
        assert not allowed(11, _BATCH + 53, limit - 1)
        assert not allowed(11, _BATCH - 1, limit + 50)
        if account == "c":
            assert not allowed(10, _BATCH, limit)
        books.execute("DELETE FROM gmi.evaluation_panel_assessments")
        assert not allowed(11, _BATCH, limit + 50)
        books.execute("DELETE FROM gmi.evaluation_panel_isolations")


@pytest.mark.parametrize(
    "damage",
    [
        "DELETE FROM gmi.evaluation_panel_assessments WHERE singleton=5",
        "DELETE FROM gmi.evaluation_panel_isolations",
        "DELETE FROM gmi.evaluation_panel_isolations WHERE singleton=1",
        "UPDATE gmi.evaluation_panel_assessments SET units=units+1 WHERE singleton=3",
        "UPDATE gmi.evaluation_panel_assessments SET decision_pin=4",
        "UPDATE gmi.evaluation_panel_assessments SET decision_pin=8 WHERE singleton=2",
        "UPDATE gmi.evaluation_panel_assessments SET assessed_at=6 WHERE singleton=3",
        "UPDATE gmi.evaluation_panel_assessments SET owner_id=2",
        "UPDATE gmi.evaluation_panel_assessments SET account_day=7 WHERE singleton=1",
        "UPDATE gmi.evaluation_panel_assessments SET operation=0 WHERE singleton=2",
        "UPDATE gmi.evaluation_panel_assessments SET singleton=6 WHERE singleton=5",
    ],
)
def test_invalid_projection_never_counts_as_zero(
    books: sqlite3.Connection, damage: str
) -> None:
    _reclassify(books)
    query = f"""SELECT {panel_renewal_capacity._CONTROL}
        FROM (SELECT 7 AS held_units,? AS assessed_units) control"""
    assert books.execute(query, (_BATCH,)).fetchone() == (_BATCH + 7,)
    books.execute(damage)
    assert books.execute(query, (_BATCH,)).fetchone() == (None,)
