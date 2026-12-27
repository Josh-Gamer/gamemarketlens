"""Rollback-only SC162 history and accounting SQL on synthetic PG18 rows.

No grants, inherited data, runtime login or review authorization. The empty
R2 marker set exercises planning and refusal, never successful admission.
"""

import json
import re
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid5

from sqlalchemy import Connection, Engine
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import (
    evaluation_panel_history as history,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_read as reader,
)
from game_market_intel.storage.postgresql.choice_panel_upgrade import (
    CONTRACT as CHOICE_CONTRACT,
)
from game_market_intel.storage.postgresql.citation_panel_upgrade import (
    CONTRACT as CITATION_CONTRACT,
)
from game_market_intel.storage.postgresql.combined_panel_upgrade import (
    CONTRACT as COMBINED_CONTRACT,
)
from game_market_intel.storage.postgresql.independent_panel_upgrade import CONTRACT
from game_market_intel.storage.postgresql.ordered_panel_upgrade import (
    CONTRACT as ORDERED_CONTRACT,
)
from game_market_intel.storage.postgresql.panel_execution_upgrade import (
    CONTRACT as EXECUTION_CONTRACT,
)
from game_market_intel.storage.postgresql.replacement_panel_upgrade import (
    CONTRACT as REPLACEMENT_CONTRACT,
)
from tools.verification.frozen_history_probe import Rows, _books, _digest, _encode
from tools.verification.independent_panel_probe import _SPENT, _local, _sample
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.product_queue_linux_boundary import namespace_suffix

_VERSIONS = {
    CONTRACT: "SC162",
    COMBINED_CONTRACT: "SC163",
    ORDERED_CONTRACT: "SC164",
    CITATION_CONTRACT: "SC165",
    REPLACEMENT_CONTRACT: "SC166",
    CHOICE_CONTRACT: "SC167",
    EXECUTION_CONTRACT: "SC168",
}


def _history(job: UUID, *, epoch: datetime | None = None) -> Rows:
    epoch = epoch or datetime(2026, 1, 1, tzinfo=UTC)
    rows, _ = _sample(job, epoch=epoch)
    owner, trial = uuid5(job, "owner"), uuid5(job, "trial")
    items = charges()
    paid = spent = 0

    def add(table: str, **row: object) -> None:
        rows.setdefault("evaluation_" + table, []).append(row)

    def group(
        name: str, lane: int, start: int, end: int, *, failed: bool = False
    ) -> dict[str, object]:
        nonlocal paid, spent
        current = name == "current"
        if current:
            ticket, sample = uuid5(job, "2"), uuid5(job, "two")
            opened = epoch + timedelta(seconds=1)
        else:
            study = uuid5(job, name)
            ticket, sample = uuid5(study, "ticket"), uuid5(study, "sample")
            opened = epoch + timedelta(
                milliseconds=90 * (len(rows["evaluation_plans"]) - 1)
            )
            stopped = opened + timedelta(milliseconds=85)
            identity = dict(study=study, owner_id=owner, trial_id=trial)
            add("plans", **identity, seal=_digest(name), withdrawn=stopped)
            add(
                "rosters",
                **identity,
                approval=_digest(name + "/approval"),
                budget={"items": items},
                stopped=stopped,
            )
            add(
                "tickets",
                study=study,
                ticket=ticket,
                binding=_digest(name + "/binding"),
                lane=lane,
                opens=opened,
                stopped=stopped,
            )

        operations = []
        for slot in range(start, end + 1):
            op = uuid5(ticket, f"control-v1/{slot}")
            operations.append(op)
            issued = opened + timedelta(milliseconds=5 * (slot - start + 1))
            step = timedelta(microseconds=500)
            skip = slot == 17 or (lane == 1 and slot in (9, 10))
            state = "invalid" if failed and slot == end else "answered"
            amount, extra = divmod(_SPENT, 45)
            price = 0 if skip else amount + int(paid < extra)
            add(
                "positions",
                ticket=ticket,
                operation=op,
                position=slot,
                slot=slot,
                sample=sample,
                pin=_digest(op.hex),
                request=None if skip else _digest(op.hex + "/request"),
            )
            add(
                "results",
                operation=op,
                state="skipped" if skip else state,
                recorded=issued + 6 * step,
                evidence=_digest(op.hex + "/result"),
                consumed=price,
                bill=None if skip else {"synthetic": True},
            )
            if skip:
                continue
            held = items[slot - 1]
            assert 0 < price <= held
            day = dict(operation=op, account_day=issued.date())
            add(
                "holds",
                **day,
                reserved_session=uuid5(job, "session"),
                issued=issued,
                dispatched=issued + step,
                response_id="resp_" + op.hex,
            )
            add(
                "contacts",
                operation=op,
                ordinal=0,
                contact=uuid5(op, "contact"),
                issued=issued + 2 * step,
                checked=issued + 4 * step,
                received=issued + 5 * step,
                status="completed",
                fingerprint=_digest(op.hex + "/receipt"),
            )
            before, reserve = _books(0, spent), _books(held, spent)
            for n, reason in enumerate(("reserve", "dispatch", "confirm")):
                add(
                    "risk_checks",
                    operation=op,
                    ticket=ticket,
                    reason=reason,
                    checked=issued + (n + 1) * step,
                    exposure=held,
                    balances=reserve,
                )
            paid += 1
            spent += price
            for reason, delta, cost, old, new in (
                ("reserve", held, 0, before, reserve),
                ("settle", -held, price, reserve, _books(0, spent)),
            ):
                add(
                    "postings",
                    **day,
                    reason=reason,
                    held_change=delta,
                    spent_change=cost,
                    prior=old,
                    balances=new,
                )
        result: dict[str, object] = {"ticket": ticket}
        if failed and len(operations) > 1:
            result["failed"] = operations.pop()
        if len(operations) == 1:
            result["operation"] = operations[0]
        else:
            result["operations"] = operations
        return result

    # The original and recovered first-game slot 12 were both charged.
    link = group("first", 1, 1, 2)
    link.update(
        draft=group("draft", 1, 3, 3),
        review=group("review", 1, 4, 12, failed=True),
        recovery=group("recovery", 1, 12, 12, failed=True),
        recheck=group("recheck", 1, 13, 19, failed=True),
        sealed=group("sealed", 1, 19, 23),
        lookup_retry={
            "comparison": group("comparison", 2, 1, 2),
            "third": group("third", 2, 3, 3),
        },
    )
    frozen = group("frozen", 2, 4, 8, failed=True)
    group("current", 2, 8, 23)
    assert (paid, spent) == (45, _SPENT)

    first, second = rows["evaluation_tickets"][:2]
    link["ticket"] = first["ticket"]
    first.update(opens=epoch, binding=_digest("pointer"))
    second.update(opens=first["stopped"], binding=_digest("second"))
    add(
        "drafts",
        ticket=first["ticket"],
        approved=first["stopped"],
        expires=rows["evaluation_plans"][0]["deadline"],
        frozen_retry=True,
    )
    for name, ticket in (
        ("sealed", uuid5(uuid5(job, "sealed"), "ticket")),
        ("current", second["ticket"]),
    ):
        document = name.encode()
        approved = second["opens"] if name == "current" else epoch
        evidence = dict(
            ticket=ticket,
            prior=_digest(name + "/prior"),
            checksum=_digest(name + "/checksum"),
        )
        proof = _digest(name + "/proof")
        add(
            "attestations",
            **evidence,
            proof=proof,
            pin=sha256(document).hexdigest(),
            document=document,
            approved=approved,
        )
        add(
            "entries",
            **evidence,
            seq=1,
            kind="inventory",
            position=3,
            evidence=proof,
            recorded=approved,
        )
    add(
        "entries",
        ticket=second["ticket"],
        seq=2,
        kind="pair",
        position=23,
        head=_digest("closed-pair"),
        recorded=second["stopped"],
    )
    packet = rows["evaluation_packets"][0]
    doc = json.loads(packet["packet"])
    doc.update(version="paired-continuation-v1", continuation=link)
    doc["frozen"].update(frozen)
    raw = json.dumps(doc, default=_encode).encode()
    packet["packet"] = raw
    for name in ("evaluation_plans", "evaluation_mandates"):
        rows[name][0]["seal"] = sha256(raw).hexdigest()
    rows["evaluation_rosters"][0]["approval"] = _digest("closed-approval")
    return rows


def _prepare(c: Connection, rows: Rows, *, contract: str = CONTRACT) -> None:
    sql = c.exec_driver_sql
    sql("SET LOCAL search_path=pg_catalog; SET LOCAL timezone='UTC'")
    sql("SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'")
    sql("SET LOCAL jit=off; SET LOCAL datestyle='ISO, MDY'")
    sql("SET LOCAL join_collapse_limit=4; SET LOCAL from_collapse_limit=4")

    def body(signature: str) -> str:
        return sql(
            "SELECT prosrc FROM pg_proc WHERE oid=%s::regprocedure",
            ("gmi." + signature,),
        ).scalar_one()

    actual = body(reader.READ)
    if (
        contract not in _VERSIONS
        or contract not in body("security_contract_version()")
        or history.LEDGER not in body(history.HISTORY)
        or reader._AUTHORITY not in actual
        or reader._accounting() not in actual
    ):
        raise ValueError("Installed panel contract or SQL differs.")
    declarations = actual.split("\nDECLARE\n", 1)[1].split("\nBEGIN\n", 1)[0]

    # An uncommitted private schema, with no grants even to application roles.
    sql("CREATE SCHEMA panel_fixture")
    for name in (
        "model_queue",
        "uniform_research_control",
        "uniform_research_policies",
        "evaluation_panel_r2",
        "evaluation_plans",
        "evaluation_packets",
        "evaluation_rosters",
        "evaluation_decisions",
        "evaluation_tickets",
        "evaluation_attestations",
        "evaluation_drafts",
        "evaluation_entries",
        "evaluation_positions",
        "evaluation_results",
        "evaluation_holds",
        "evaluation_postings",
        "evaluation_contacts",
        "evaluation_risk_checks",
    ):
        sql(
            f"CREATE TABLE panel_fixture.{name} AS "
            f"SELECT * FROM gmi.{name} WITH NO DATA"
        )
        if name in rows:
            sql(
                f"INSERT INTO panel_fixture.{name} SELECT * FROM "
                f"jsonb_populate_recordset(NULL::panel_fixture.{name}, %s::jsonb)",
                (json.dumps(rows[name], default=_encode),),
            )
        sql(f"ANALYZE panel_fixture.{name}")

    policy = sql(
        "SELECT pg_get_functiondef('gmi.evaluation_policy_active()'::regprocedure)"
    ).scalar_one()
    wrappers = f"""
    CREATE FUNCTION panel_fixture.ledger(who uuid,prior_study uuid,prior_task uuid,
        expected_paid bigint) RETURNS text LANGUAGE plpgsql AS $ledger$
    BEGIN
        RETURN ({history.LEDGER});
    END $ledger$;

    CREATE FUNCTION panel_fixture.authority(p_owner uuid,p_study uuid,p_seal text,
        p_release text,p_task uuid,p_history text,p_projection text,p_ledger text)
    RETURNS void LANGUAGE plpgsql AS $authority$
    DECLARE
    {declarations}
    BEGIN
    {reader._AUTHORITY}
    END $authority$;

    CREATE FUNCTION panel_fixture.statement_rows(p_owner uuid,study_id uuid,
        task_id uuid,unresolved uuid)
    RETURNS TABLE(section_name text,lane_no integer,item_no integer,info_out jsonb,
        body_out bytea) LANGUAGE plpgsql AS $frames$
    DECLARE
    {declarations}
    BEGIN
        prior_study:=study_id; prior_task:=task_id; held:=unresolved;
        SELECT convert_from(packet,'UTF8')::jsonb INTO STRICT page
            FROM gmi.evaluation_packets WHERE study=prior_study;
        SELECT jsonb_build_array(pointer.binding,pair.head) INTO STRICT heads
            FROM gmi.evaluation_tickets pointer
            JOIN gmi.evaluation_tickets b USING(study)
            JOIN gmi.evaluation_entries pair ON pair.ticket=b.ticket
            WHERE pointer.study=prior_study AND pointer.lane=1 AND b.lane=2
                AND pair.kind='pair';
        {reader._accounting()}
    END $frames$;
    """
    sql(_local(policy + ";\n" + wrappers), execution_options={"no_parameters": True})


_CHANGES = {
    "settlement": "UPDATE panel_fixture.evaluation_postings SET spent_change=0 "
    "WHERE operation=%s AND reason='settle'",
    "contact": "UPDATE panel_fixture.evaluation_contacts SET checked=NULL "
    "WHERE operation=%s",
    "exposure": "UPDATE panel_fixture.evaluation_risk_checks SET exposure=1 "
    "WHERE operation=%s AND reason='confirm'",
    "evidence": "UPDATE panel_fixture.evaluation_results SET evidence=repeat('e',64) "
    "WHERE operation=%s",
}


def _exercise(c: Connection, job: UUID) -> dict[str, int]:
    sql = c.exec_driver_sql
    ids = tuple(uuid5(job, name) for name in ("owner", "study", "panel"))
    held = uuid5(job, "operation")

    def ledger(amount: int = _SPENT) -> str | None:
        return sql(
            "SELECT panel_fixture.ledger(%s,%s,%s,%s)", (*ids, amount)
        ).scalar_one()

    baseline = ledger()
    assert baseline and re.fullmatch("[a-f0-9]{64}", baseline)
    assert ledger(_SPENT + 1) is None
    changed = uuid5(uuid5(job, "2"), "control-v1/8")
    for name, statement in _CHANGES.items():
        savepoint = c.begin_nested()
        try:
            assert sql(statement, (changed,)).rowcount == 1, name
            actual = ledger()
            if name == "evidence":
                assert actual is not None and actual != baseline
            else:
                assert actual is None, name
        finally:
            savepoint.rollback()
    assert ledger() == baseline

    frames = sql(
        """SELECT section_name,info_out FROM
            panel_fixture.statement_rows(%s,%s,%s,%s)""",
        (*ids, held),
    ).all()
    research = [data["record"] for tag, data in frames if tag == "research"]
    (panel,) = [data for tag, data in frames if tag == "panel"]
    assert len(frames) == 50 and len(research) == 49
    assert len({row["operation"] for row in research}) == 49
    assert all(row["operation"] != str(held) for row in research)
    assert sum(row["consumed"] for row in research) == _SPENT
    assert panel["unresolved"] == [str(held)] and panel["new_evidence"] is False
    assert panel["record"]["operation"] == str(held)
    assert panel["record"]["state"] is None and len(panel["checks"]) == 4
    assert len(panel["record"]["postings"]) == 1

    # Match the three session GUCs used by the protected application query.
    # A missing current_setting can fail at planning even with no matching row.
    sql(
        "SELECT set_config('app.password_session_id', %s, true),"
        "set_config('app.password_credential_digest', %s, true),"
        "set_config('app.password_policy_version', 'fixture-only', true)",
        (str(job), _digest("session")),
    )
    # INTO STRICT must actually plan the joins before rejecting absent authority.
    savepoint = c.begin_nested()
    try:
        sql(
            """SELECT panel_fixture.authority(%s,%s,repeat('a',64),repeat('b',40),
                %s,repeat('c',64),repeat('d',64),%s)""",
            (*ids, baseline),
        )
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) != "P0002":
            raise
    else:
        raise AssertionError("Empty authority was accepted.")
    finally:
        savepoint.rollback()
    return {
        "research_rows": len(research),
        "held_rows": 1,
        "rejected": len(_CHANGES),
        "digest_changed": 1,
        "authority_no_data": 1,
    }


def probe(admin: Engine, task: UUID) -> dict[str, int]:
    """Require the disconnected task DB and always roll back its local mirror."""
    if not __debug__ or not isinstance(task, UUID) or not task.int:
        raise PermissionError("Expected an isolated task with assertions enabled.")
    suffix = namespace_suffix("gmi-r6-" + task.hex[:12], task)
    login, database = "gmi_g16w_admin_" + suffix, "gmi_g16w_" + suffix
    url = admin.url
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or url.port not in (None, 5432)
        or url.database != database
        or url.username != login
    ):
        raise PermissionError("Expected local task administrator.")
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        rows = _history(task)
    stage = "identity"
    try:
        with admin.connect() as c:
            driver = c.connection.driver_connection
            if driver is None or driver.autocommit or driver.info.hostaddr != url.host:
                raise PermissionError("Expected local transactional task connection.")
            tx = c.begin()
            try:
                identity = c.exec_driver_sql(
                    "SELECT current_database(),session_user,current_user,"
                    "inet_server_addr()=inet '127.0.0.1',inet_server_port(),"
                    "current_setting('server_version_num')::int/10000"
                ).one()
                if tuple(identity) != (database, login, login, True, 5432, 18):
                    raise PermissionError("Unexpected task database, server or role.")
                stage = "fixture"
                _prepare(c, rows)
                stage = "history"
                return _exercise(c, task)
            finally:
                tx.rollback()
    except DBAPIError as exc:
        state = getattr(exc.orig, "sqlstate", None)
        raise RuntimeError(f"SC162 isolated {stage} SQL failure ({state}).") from None
