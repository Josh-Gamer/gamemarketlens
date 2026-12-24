"""SC159. Exercise the actual gateway rewrites and retained seal conditions."""

import sqlite3
from contextlib import closing

import pytest

from game_market_intel.storage.postgresql import (
    acquisition_upgrade,
    citation_handoff,
    comparison_reference_sql,
    dispatch_reference_sql,
    draft_upgrade,
    evaluation_actions,
    evaluation_source_review,
    evaluation_transfer,
    observer_reference_sql,
    seal_handoff_sql,
)


def _operator() -> str:
    gateway = evaluation_source_review.gateway()
    original = gateway.split("CREATE FUNCTION gmi.study_endorse_sources(")[1]
    sql = evaluation_transfer.join(original.split("$source$;")[0])
    sql = acquisition_upgrade._age(sql, "p_study", 2)
    sql = draft_upgrade._transfer(sql, count=2)
    sql = observer_reference_sql.matching(sql)
    sql = comparison_reference_sql.endorse(sql)
    sql = citation_handoff.endorse(sql)
    return dispatch_reference_sql.matching(sql)


def _checkpoint() -> str:
    original = evaluation_actions.definitions().split("$checkpoint$;")[0]
    return seal_handoff_sql.checkpoint(dispatch_reference_sql.checkpoint(original))


def test_readback_reuses_authority_and_is_never_a_second_signature() -> None:
    original = _operator()
    sql = seal_handoff_sql.endorse(original)
    assert "strategy_readback" not in original
    assert sql.count("INSERT INTO gmi.evaluation_source_endorsements") == 1
    before, update = sql.split("UPDATE gmi.evaluation_drafts d SET seal_ready_at=")
    write, after = update.split("    ELSE\n    INSERT INTO")
    for rule in (
        "c.rolname='gmi_operator_runtime'",
        "pg_current_xact_id_if_assigned() IS NOT NULL",
        "p_kind:='strategy'",
        "WHERE ticket=p_task FOR UPDATE",
        "NOT root AND lane_number=2",
        "gmi.evaluation_source_steps(subject)=ARRAY[]::integer[]",
        "CASE WHEN auth.seal_retry THEN auth.ticket END",
        "gmi.evaluation_tip(p_task)=p_head",
        "Expired comparison use",
        "gmi.evaluation_prefix_count(p_owner,p_task)",
        "gmi.evaluation_policy_active() IS TRUE",
        "p.withdrawn IS NULL",
        "p.seal=p_seal",
        "->>'deployment'=p_release",
        "z.rights=p_rights AND z.scope=p_scope AND z.receipt=p_receipt",
        "z.checked=p_checked AND z.inventory=material AND z.review=p_review",
        "z.proof=p_proof",
        "Conflicting citation decision",
    ):
        assert rule in before
    assert before.rstrip().endswith("IF is_readback THEN")
    for clause in (
        "d.ticket=handoff_ticket AND d.seal_retry AND d.seal_ready_at IS NULL",
        "y.request=p_request AND y.approved BETWEEN z.proposed AND stamp",
        "seal_ready_tx=pg_current_xact_id()",
        "y.actor=encode(sha256(convert_to(session_user::text,'UTF8')),'hex')",
        "y.accepted_tx<>z.issued_tx AND y.accepted_tx<>pg_current_xact_id()",
        "IF NOT FOUND OR ready_at<stamp OR ready_at>=p_checked+interval '180 seconds'",
    ):
        assert clause in write
    assert "l.ticket=p_task AND l.until_at>stamp" in after
    assert "Source approval expired" in after and "240 seconds" not in sql
    for bad in (sql, original + original):
        with pytest.raises(ValueError, match="ambiguous"):
            seal_handoff_sql.endorse(bad)


def test_pending_receipt_only_hides_the_retained_strategy_from_the_worker() -> None:
    ddl = seal_handoff_sql.STORAGE
    assert "CHECK ((seal_ready_at IS NULL AND seal_ready_tx IS NULL)" in ddl
    assert "seal_ready_tx IS NOT NULL AND isfinite(seal_ready_at)" in ddl
    assert ddl.count("GRANT") == 1
    assert "GRANT UPDATE (seal_ready_at,seal_ready_tx) ON gmi.evaluation_drafts" in ddl
    assert ddl.strip().endswith("TO gmi_auth_function_owner")
    original = evaluation_source_review.gateway().split(
        "CREATE FUNCTION gmi.study_source_review("
    )[1]
    old = citation_handoff.active(original.split("$source$;")[0])
    sql = seal_handoff_sql.reader(old)
    assert sql.count("gmi.evaluation_fence(") == 2
    assert "lane_number=2 AND z.kind='strategy'" in sql
    assert "a.study=p_study AND a.lane=1 AND d.seal_retry" in sql
    assert "d.seal_ready_at IS NULL)" in sql
    assert "THEN NULL ELSE y.approved END)" in sql
    with pytest.raises(ValueError, match="ambiguous"):
        seal_handoff_sql.reader(sql)


def test_checkpoint_requires_a_committed_timely_readback_and_original_clock() -> None:
    sql = _checkpoint()
    assert "accepted.accepted_tx<>pg_current_xact_id()" in sql
    assert "l.ticket=task AND l.fence=num" in sql
    assert sql.count("240 seconds") == 1
    assert "IF clock_timestamp()>=least(t.deadline,stamp)" in sql
    deadline = sql.split("SELECT replacement.checked + ")[1].split("INTO STRICT")[0]
    start = sql.index("AND (NOT auth.seal_retry OR (")
    end = sql.index("AND accepted.accepted_tx<>pg_current_xact_id()", start)
    # Use the actual guard and deadline with integer offsets and transaction ids.
    query = f"""
        WITH auth(seal_retry,seal_ready_at,seal_ready_tx) AS
            (VALUES (:retry,:ready,:tx)),
        replacement(checked) AS (VALUES (100)),
        accepted(approved,accepted_tx) AS (VALUES (155,19))
        SELECT count(*) FROM auth, replacement, accepted
        WHERE :now < replacement.checked + {deadline} {sql[start:end]}
    """
    query = query.replace("interval '240 seconds'", "240")
    query = query.replace("interval '180 seconds'", "180")
    query = query.replace("clock_timestamp()", ":now")
    query = query.replace("pg_current_xact_id()", "21")
    current: dict[str, int | None] = {"retry": 1, "ready": 279, "tx": 20, "now": 339}
    with closing(sqlite3.connect(":memory:")) as db:
        assert db.execute(query, current).fetchone() == (1,)
        for rejected in (
            {"ready": None},
            {"ready": 154},
            {"ready": 280},
            {"now": 278},
            {"now": 340},
            {"tx": 21},
            {"tx": 19},
            {"tx": None},
        ):
            assert db.execute(query, current | rejected).fetchone() == (0,)
        legacy = current | {"retry": 0, "ready": None}
        assert db.execute(query, legacy | {"now": 279}).fetchone() == (1,)
        assert db.execute(query, legacy | {"now": 280}).fetchone() == (0,)
    with pytest.raises(ValueError, match="ambiguous"):
        seal_handoff_sql.checkpoint(sql)
