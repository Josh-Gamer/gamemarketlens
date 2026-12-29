"""Synthetic catalog inputs for the exact visibility verdict.

PostgreSQL policy extraction, the actual definer and business history need
their own isolated acceptance. No live role or historical input is used here.
"""

import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing

import pytest
from sqlalchemy import text

from game_market_intel.storage.postgresql import preview_history_fourth as fourth
from game_market_intel.storage.postgresql import preview_history_visibility as guard

_AUTH = "{gmi_auth_function_owner}"
_OWNER = "{gmi_schema_owner}"


def _seed_rules(c: sqlite3.Connection, table: str) -> None:
    def add(suffix: str, command: str, roles: str) -> None:
        c.execute(
            "INSERT INTO policies VALUES(?,?,?,?,'PERMISSIVE',?,?)",
            (
                table,
                f"{table}_{suffix}",
                command,
                roles,
                None if command == "INSERT" else "true",
                None if command == "SELECT" else "true",
            ),
        )

    if table in ("evaluation_mandates", "evaluation_panel_r2"):
        add("read", "SELECT", _AUTH)
        add("enroll", "INSERT", _OWNER)
    elif table == "evaluation_panel_preview":
        add("read", "SELECT", "{gmi_auth_function_owner,gmi_schema_owner}")
        add("insert", "INSERT", _OWNER)
    elif table in ("model_queue", "source_turns"):
        add("functions", "ALL", _AUTH)
        add("operator", "SELECT", "{gmi_operator_runtime}")
        if table == "model_queue":
            c.execute(
                "INSERT INTO policies VALUES('model_queue',"
                "'administration_incident_source',"
                "'SELECT','{gmi_operator_function_owner}','PERMISSIVE','true',NULL)"
            )
    else:
        add("internal", "ALL", _AUTH)


def _visible(c: sqlite3.Connection) -> bool:
    query = f"WITH {guard._MANIFEST} {guard._VERDICT}"
    assert guard.VISIBILITY_SQL.endswith(guard._VERDICT)
    rows = c.execute(query).fetchall()
    assert rows in ([(1,)], [(0,)])
    return rows == [(1,)]


@pytest.fixture
def catalog() -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(":memory:")) as c:
        c.executescript(
            """
            CREATE TABLE principal(rolname,rolcanlogin,rolsuper,rolcreatedb,
                rolcreaterole,rolreplication,rolbypassrls,rls,schema_owner,
                usage_ok,can_create,member_of_other);
            INSERT INTO principal VALUES('gmi_auth_function_owner',0,0,0,0,0,0,
                'on','gmi_schema_owner',1,0,0);
            CREATE TABLE relations(tab,relkind,relpersistence,table_owner,
                relrowsecurity,relforcerowsecurity,active,can_read,direct_read,
                unsafe_read,inherited);
            CREATE TABLE incident_columns(field,permitted);
            INSERT INTO incident_columns VALUES ('owner_user_id',1),('kind',1),
                ('operation_id',1),('state',1),('created_at',1),('deadline',1),('finished_at',1);
            CREATE TABLE policies(tab,rule_name,cmd,grantees,permissive,
                qual,with_check);
            """
        )
        names = set(re.findall(r"\bgmi\.(\w+)", fourth.PROJECTION))
        assert len(names) == 29 and names == set(guard.TABLES)
        for name in names:
            c.execute(
                "INSERT INTO relations VALUES(?,'r','p','gmi_schema_owner',"
                "1,1,1,1,1,0,0)",
                (name,),
            )
            _seed_rules(c, name)
        c.commit()
        assert _visible(c)
        yield c


def test_every_relation_is_required(catalog: sqlite3.Connection) -> None:
    for table in guard.TABLES:
        for sql in (
            "DELETE FROM relations WHERE tab=?",
            "UPDATE relations SET can_read=0 WHERE tab=?",
            "UPDATE policies SET qual='owner_only' WHERE tab=? AND cmd<>'INSERT'",
        ):
            assert catalog.execute(sql, (table,)).rowcount > 0
            assert not _visible(catalog), (table, sql)
            catalog.rollback()
    assert _visible(catalog)


@pytest.mark.parametrize(
    "change",
    (
        "DELETE FROM principal",
        "UPDATE principal SET rolname='gmi_operator_runtime'",
        "UPDATE principal SET schema_owner='unverified'",
        "UPDATE principal SET rolcanlogin=1",
        "UPDATE principal SET rolsuper=1",
        "UPDATE principal SET rolbypassrls=1",
        "UPDATE principal SET member_of_other=1",
        "UPDATE principal SET can_create=1",
        "UPDATE principal SET usage_ok=0",
        "UPDATE principal SET rls='off'",
        "UPDATE relations SET tab='foreign' WHERE tab='evaluation_entries'",
        "UPDATE relations SET relkind='v' WHERE tab='evaluation_source_plan'",
        "UPDATE relations SET relpersistence='t' WHERE tab='evaluation_positions'",
        "UPDATE relations SET table_owner='foreign' WHERE tab='evaluation_plans'",
        "UPDATE relations SET relrowsecurity=0 WHERE tab='evaluation_tickets'",
        "UPDATE relations SET relforcerowsecurity=0 WHERE tab='evaluation_holds'",
        "UPDATE relations SET active=0 WHERE tab='evaluation_source_windows'",
        "UPDATE relations SET direct_read=0 WHERE tab='evaluation_panel_starts'",
        "UPDATE relations SET can_read=NULL WHERE tab='evaluation_contacts'",
        "UPDATE relations SET unsafe_read=1 WHERE tab='evaluation_packets'",
        "UPDATE relations SET inherited=1 WHERE tab='evaluation_postings'",
        "DELETE FROM policies WHERE rule_name='administration_incident_source'",
        "UPDATE policies SET grantees='{public}' "
        "WHERE rule_name='administration_incident_source'",
        "DELETE FROM incident_columns WHERE field='kind'",
        "UPDATE incident_columns SET permitted=0 WHERE field='state'",
        "UPDATE incident_columns SET permitted=NULL WHERE field='deadline'",
        "UPDATE incident_columns SET field='other' WHERE field='kind'",
        "UPDATE incident_columns SET field='created_at' WHERE field='kind'",
        "INSERT INTO incident_columns VALUES('other',1)",
        "DELETE FROM policies WHERE tab='evaluation_leases'",
        "UPDATE policies SET grantees='{public}' WHERE tab='evaluation_results'",
        "UPDATE policies SET cmd='SELECT' WHERE tab='evaluation_attestations'",
        "UPDATE policies SET qual=NULL WHERE tab='evaluation_positions'",
        "UPDATE policies SET with_check=NULL WHERE tab='evaluation_risk_checks'",
        "UPDATE policies SET permissive='RESTRICTIVE' WHERE tab='evaluation_tickets'",
        "UPDATE policies SET rule_name='other' WHERE tab='evaluation_drafts'",
        "INSERT INTO policies VALUES('source_turns','extra','SELECT','{public}',"
        "'RESTRICTIVE','false',NULL)",
        "INSERT INTO policies VALUES('model_queue','extra','ALL','{public}',"
        "'PERMISSIVE','true','true')",
    ),
)
def test_partial_or_foreign_catalog(catalog: sqlite3.Connection, change: str) -> None:
    assert catalog.execute(change).rowcount == 1
    assert not _visible(catalog)


@pytest.mark.parametrize(
    ("read_only", "isolation", "allowed"),
    (
        ("on", "repeatable read", True),
        ("on", "serializable", True),
        ("off", "repeatable read", False),
        ("off", "serializable", False),
        ("on", "read committed", False),
        ("on", "read uncommitted", False),
        (None, "repeatable read", False),
        ("on", None, False),
    ),
)
def test_active_transaction_settings(
    catalog: sqlite3.Connection,
    read_only: str | None,
    isolation: str | None,
    allowed: bool,
) -> None:
    # Substitute only the PostgreSQL settings lookup in this synthetic verdict.
    settings = {"transaction_read_only": read_only, "transaction_isolation": isolation}
    catalog.create_function("current_setting", 1, settings.__getitem__)
    predicate = guard._SNAPSHOT.replace("pg_catalog.", "")
    result = catalog.execute(f"SELECT ({predicate}) IS TRUE").fetchone()
    assert result == (int(allowed),)


def test_guard_uses_the_projection_snapshot() -> None:
    sql = guard.GUARDED_PROJECTION
    assert f"checked.fourth_visible AND ({guard._SNAPSHOT}) AS fourth_visible" in sql
    assert sql.count(guard.VISIBILITY_SQL) == sql.count(fourth.PROJECTION) == 1
    assert "WITH gate AS MATERIALIZED" in sql and "LEFT JOIN LATERAL" in sql
    assert "LIMIT CASE WHEN gate.fourth_visible IS TRUE THEN 2 ELSE 0 END" in sql
    assert text(sql).compile().params == text(fourth.PROJECTION).compile().params
    for changed in (
        fourth.PROJECTION + " JOIN gmi.extra_hidden_source s ON true",
        fourth.PROJECTION.replace("gmi.evaluation_entries", "gmi.evaluation_plans"),
        fourth.PROJECTION.replace("gmi.source_turns", "gmi.other_turns"),
    ):
        with pytest.raises(ValueError, match="^Unverified fourth visibility scope[.]$"):
            guard._check_scope(changed)


def test_no_zero_activity_without_visibility() -> None:
    facts: dict[str, object] = {"enrollment__singleton": 4, "counts__entries": 0}
    valid = dict(facts, fourth_visible=True)
    assert guard.visible_rows([valid]) == (facts,)
    assert valid["fourth_visible"] is True
    for value in (False, None, 1, "true"):
        with pytest.raises(ValueError, match="^Incomplete fourth visibility[.]$"):
            guard.visible_rows([dict(facts, fourth_visible=value)])
    with pytest.raises(ValueError, match="^Incomplete fourth visibility[.]$"):
        guard.visible_rows([facts])
    missing = dict(valid, enrollment__singleton=None)
    invalid: tuple[list[dict[str, object]], ...] = ([], [missing], [valid, valid])
    for rows in invalid:
        with pytest.raises(ValueError, match="^Missing or repeated fourth history[.]$"):
            guard.visible_rows(rows)
