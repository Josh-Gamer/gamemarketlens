"""Exercise SC161's closed-history predicate on rollback-only synthetic rows."""

import json
import re
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid5

from sqlalchemy import Connection, Engine
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Kind,
)
from game_market_intel.research_reports.quality_pair.experiment_segments import (
    SEGMENT_REVIEW,
)
from game_market_intel.storage.postgresql import frozen_history
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.product_queue_linux_boundary import namespace_suffix

type Rows = dict[str, list[dict[str, object]]]


def _encode(value: object) -> str:
    if isinstance(value, bytes):
        return "\\x" + value.hex()
    if isinstance(value, UUID | date):
        return str(value)
    raise TypeError("Unexpected synthetic value.")


def _digest(label: str) -> str:
    return sha256(label.encode()).hexdigest()


def _books(held: int, spent: int) -> list[list[int]]:
    daily = [held, spent, 0, int(held > 0)]
    return [daily, daily, daily[:3]]


def _sample(job: UUID) -> Rows:
    def at(seconds: int) -> datetime:
        return datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=seconds)

    def uid(name: str) -> UUID:
        return uuid5(job, name)

    rows: Rows = {"evaluation_source_calls": [], "evaluation_source_proposals": []}

    def add(table: str, **row: object) -> None:
        rows.setdefault("evaluation_" + table, []).append(row)

    who, trial, study = uid("owner"), uid("trial"), uid("study")
    first, ticket, session = uid("first"), uid("second"), uid("session")
    sample, worker = uid("sample"), uid("worker")
    approval, binding = _digest("approval"), _digest("binding")
    root, strategy = _digest("root"), _digest("strategy")
    budget = {"items": charges()}
    plan = dict(study=study, owner_id=who, trial_id=trial, deadline=at(270))

    def pins(grant: str, end: datetime) -> dict[str, object]:
        return {
            "third": {
                "root": root,
                "strategy_proof": strategy,
                "authority": _digest(grant + "third"),
            },
            "comparison": {"authority": _digest(grant + "comparison"), "until": end},
            "observer": {"citation": {"until": end}},
        }

    packet = json.dumps(
        {
            "version": "paired-continuation-v1",
            "budget": budget,
            "continuation": {"ticket": first, "lookup_retry": pins("old", at(270))},
        },
        default=_encode,
    ).encode()
    seal = sha256(packet).hexdigest()
    add("plans", **plan, withdrawn=at(200), seal=seal)
    add("packets", study=study, packet=packet)
    add("decisions", study=study, lane=-2, decided=at(200))
    add(
        "rosters",
        **plan,
        stopped=at(200),
        samples=[uid("other"), sample],
        approval=approval,
        budget=budget,
    )
    add("tickets", study=study, ticket=first, lane=1, stopped=at(1))
    add(
        "drafts",
        ticket=first,
        third_retry=True,
        frozen_retry=False,
        expires=at(270),
        approved=at(1),
    )
    lane = dict(study=study, opens=at(2), deadline=at(250))
    add("tickets", **lane, ticket=ticket, lane=2, stopped=at(200), binding=binding)
    add("leases", ticket=ticket, until_at=at(200))
    add(
        "source_windows",
        **lane,
        owner_id=who,
        trial_id=trial,
        sample=sample,
        approval=approval,
        stopped_at=at(3),
    )
    rows["model_queue"] = [
        dict(
            operation_id=ticket,
            kind="experiment",
            owner_user_id=who,
            state="cancelled",
            finished_at=at(200),
            deadline=at(250),
            session_id=session,
        )
    ]
    journal: list[Entry] = []

    def append(kind: Kind, position: int, evidence: str, content: bytes) -> Entry:
        seq = len(journal) + 1
        row = Entry(
            ticket=ticket,
            seq=seq,
            kind=kind,
            position=position,
            prior=journal[-1].head if journal else binding,
            recorded=at(10 * seq),
            evidence=evidence,
            checksum=sha256(content).hexdigest(),
            head="0" * 64,
            worker=None if kind == "response" else worker,
            generation=None if kind == "response" else 1,
            content=content,
        )
        row = row.model_copy(update={"head": row.computed_head()})
        row.check()
        journal.append(row)
        add("entries", **row.model_dump())
        return row

    append("collection", 0, root, root.encode())
    prior = append("strategy", 2, strategy, strategy.encode())
    rubric = append("inventory", 3, _digest("rubric"), b"inventory")
    schedule = {"collection": _digest("collection"), "strategy": _digest("plan")}
    document = json.dumps({"schedule": schedule}).encode()
    signature = sha256(document).hexdigest()
    add(
        "attestations",
        ticket=ticket,
        prior=prior.head,
        approved=at(25),
        document=document,
        pin=signature,
        proof=rubric.evidence,
        checksum=rubric.checksum,
    )
    operations: list[UUID] = []
    requests: list[str] = []
    responses: list[str] = []
    amounts: list[int] = []
    spent = 0
    for slot in range(4, 9):
        if slot == 8:
            append("inputs", 7, _digest("inputs"), b"inputs")
        op = uuid5(ticket, f"control-v1/{slot}") if slot < 8 else uid("failed")
        pin, rid = _digest(f"pin-{slot}"), f"resp_synthetic_{slot}"
        req = append("request", slot, pin, f"request-{slot}".encode())
        sent = append("dispatch", slot, pin, op.bytes + bytes.fromhex(req.checksum))
        body = f"response-{slot}".encode()
        ans = append("response", slot, sha256(body).hexdigest(), body)
        held, amount = budget["items"][slot - 1], slot * 100
        operations.append(op)
        requests.append(req.checksum)
        responses.append(_digest(rid))
        amounts.append(amount)
        day = dict(operation=op, account_day=sent.recorded.date())
        add(
            "positions",
            operation=op,
            ticket=ticket,
            sample=sample,
            position=slot,
            slot=slot,
            request=req.checksum,
            pin=pin,
        )
        add(
            "holds",
            **day,
            issued=req.recorded,
            dispatched=sent.recorded,
            reserved_session=session,
            response_id=rid,
        )
        add(
            "results",
            operation=op,
            state="invalid" if slot == 8 else "answered",
            consumed=amount,
            recorded=ans.recorded,
            evidence=ans.checksum,
            bill={},
        )
        for index, status in enumerate(("queued", "completed")):
            stamp = sent.recorded + timedelta(seconds=index)
            add(
                "contacts",
                operation=op,
                ordinal=index,
                status=status,
                head=sent.head,
                issued=stamp,
                checked=stamp,
                received=stamp,
                worker=worker,
                generation=1,
                fingerprint=_digest(f"{slot}/{index}"),
            )
        for reason in ("reserve", "dispatch", "confirm"):
            add(
                "risk_checks",
                operation=op,
                ticket=ticket,
                reason=reason,
                exposure=held,
                checked=sent.recorded,
            )
        add(
            "postings",
            **day,
            reason="reserve",
            held_change=held,
            spent_change=0,
            prior=_books(0, spent),
            balances=_books(held, spent),
        )
        add(
            "postings",
            **day,
            reason="settle",
            held_change=-held,
            spent_change=amount,
            prior=_books(held, spent),
            balances=_books(0, spent + amount),
        )
        spent += amount

    item = dict(
        version="frozen-comparison-v1",
        protocol=SEGMENT_REVIEW,
        seal=seal,
        study=study,
        withdrawn=at(200),
        completed=journal[-1].recorded,
        ticket=ticket,
        sample=sample,
        inventory=rubric.evidence,
        signature=signature,
        head=journal[-1].head,
        inputs=journal[15].evidence,
        checksum=journal[15].checksum,
        **schedule,
        operations=operations[:-1],
        failed=operations[-1],
        requests=requests,
        responses=responses,
        amounts=amounts,
    )
    rows["replacement"] = [
        dict(who=who, trial=trial, opens=at(300), pins=pins("new", at(550)), item=item)
    ]
    return rows


_REFUSALS = {
    "owner": "UPDATE pg_temp.replacement SET who=trial",
    "repeat": "UPDATE pg_temp.evaluation_drafts SET frozen_retry=true",
    "queue": "UPDATE pg_temp.model_queue SET state='running'",
    "lease": "UPDATE pg_temp.evaluation_leases SET until_at='infinity'",
    "calls": (
        "INSERT INTO pg_temp.evaluation_source_calls(sample) "
        "SELECT sample FROM pg_temp.evaluation_source_windows"
    ),
    "permission": "UPDATE pg_temp.replacement SET pins=pins #- '{third,authority}'",
    "model": "UPDATE pg_temp.evaluation_holds SET response_id='resp_other'",
    "request": "UPDATE pg_temp.evaluation_positions SET request=pin WHERE slot=4",
    "signature": "UPDATE pg_temp.replacement SET item=item-'signature'",
    "inputs": "UPDATE pg_temp.evaluation_entries SET content='changed' WHERE seq=16",
    "failure": "UPDATE pg_temp.evaluation_results SET state='answered'",
    "contact": "UPDATE pg_temp.evaluation_contacts SET checked=NULL WHERE ordinal=0",
    "risk": "DELETE FROM pg_temp.evaluation_risk_checks WHERE reason='dispatch'",
    "ledger": (
        "UPDATE pg_temp.evaluation_postings "
        "SET balances=jsonb_set(balances,'{2,1}','-1') WHERE reason='settle'"
    ),
}


def _exercise(c: Connection, rows: Rows) -> dict[str, int]:
    sql = frozen_history.CLOSED
    if set(re.findall(r"\bgmi\.([a-z_]+)", sql)) != rows.keys() - {"replacement"}:
        raise AssertionError("SC161 history fixture tables drifted.")
    c.exec_driver_sql("SET LOCAL search_path=pg_catalog,pg_temp")
    c.exec_driver_sql(
        "CREATE TEMP TABLE replacement(who uuid, trial uuid, opens timestamptz, "
        "item jsonb, pins jsonb) ON COMMIT DROP"
    )
    for table, records in rows.items():
        if table != "replacement":
            # Copy the installed column types only, never rows or triggers.
            c.exec_driver_sql(
                f"CREATE TEMP TABLE {table} ON COMMIT DROP AS "
                f"SELECT * FROM gmi.{table} WITH NO DATA"
            )
        if records:
            c.exec_driver_sql(
                f"INSERT INTO pg_temp.{table} SELECT * FROM "
                f"jsonb_populate_recordset(NULL::pg_temp.{table}, %s::jsonb)",
                (json.dumps(records, default=_encode),),
            )
        c.exec_driver_sql(f"ANALYZE pg_temp.{table}")

    statement = (
        "SELECT count(*) FROM pg_temp.replacement replacement "
        "CROSS JOIN LATERAL (SELECT 1 "
        + sql.replace("gmi.", "pg_temp.")
        + ") AS accepted"
    )
    assert c.exec_driver_sql(statement).scalar_one() == 1, "original"
    for name, change in _REFUSALS.items():
        savepoint = c.begin_nested()
        try:
            assert c.exec_driver_sql(change).rowcount > 0, name
            assert c.exec_driver_sql(statement).scalar_one() == 0, name
        finally:
            savepoint.rollback()
    assert c.exec_driver_sql(statement).scalar_one() == 1, "restored"
    return {"accepted": 1, "rejected": len(_REFUSALS)}


def probe(admin: Engine, job: UUID) -> dict[str, int]:
    """Verify one isolated PostgreSQL 18 task and always discard the fixture."""
    if not __debug__ or not isinstance(job, UUID) or not job.int:
        raise PermissionError("Expected an isolated task with assertions enabled.")
    suffix = namespace_suffix("gmi-r6-" + job.hex[:12], job)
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
        rows = _sample(job)
    try:
        with admin.connect() as c:
            driver = c.connection.driver_connection
            if driver is None or driver.autocommit or driver.info.hostaddr != url.host:
                raise PermissionError("Expected local transactional task connection.")
            tx = c.begin()
            try:
                identity = c.exec_driver_sql(
                    "SELECT current_database(),session_user,current_user,"
                    "inet_server_addr()=inet '127.0.0.1',"
                    "current_setting('server_version_num')::int/10000"
                ).one()
                if tuple(identity) != (database, login, login, True, 18):
                    raise PermissionError("Unexpected task database, server or role.")
                return _exercise(c, rows)
            finally:
                tx.rollback()
    except DBAPIError as exc:
        state = getattr(exc.orig, "sqlstate", None)
        raise RuntimeError(f"SC161 isolated history SQL failure ({state}).") from None
