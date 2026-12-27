"""One synthetic SC168 turn on the disposable PG18 role mirror. No network model."""

import re
from dataclasses import replace
from datetime import timedelta
from functools import partial
from time import sleep
from typing import TYPE_CHECKING
from uuid import uuid5

from sqlalchemy import event
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
    compare,
)
from game_market_intel.services import experiment_observation, experiment_panel
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.storage.postgresql import (
    continuation_upgrade,
    evaluation_actions,
    evaluation_budget,
    evaluation_choice_shape,
    evaluation_contacts,
    evaluation_gateway,
    evaluation_journal,
    evaluation_lane,
    evaluation_panel_choice,
    evaluation_panel_execution,
    evaluation_panel_gates,
    evaluation_panel_start,
    evaluation_prefix,
    evaluation_risk,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.citation_panel_fixture import _projection
from tools.verification.combined_panel_probe import _insert
from tools.verification.experiment_journal_audit import fixture
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _local
from tools.verification.offline_isolation import attest_offline_cli_guards

_INTERNAL = (
    "read_owned_daily_product_allowance(uuid,date,text)",
    "research_cost_availability(uuid)",
    "model_risk_availability(uuid,bigint)",
    evaluation_budget.LIMITS,
    evaluation_budget.WITHIN,
    evaluation_risk.RISK,
    evaluation_lane.ACTIVE,
    evaluation_prefix.CREDIT,
    evaluation_panel_gates.UNTIL,
    evaluation_journal.FENCE,
    evaluation_journal.PUT,
    continuation_upgrade._MONEY,
    evaluation_actions.RESERVE,
    evaluation_actions.SEND,
    evaluation_actions.FINISH,
    evaluation_contacts.CONTACT,
    evaluation_contacts.CHECK,
    evaluation_contacts.SEEN,
    evaluation_contacts.COMPLETE,
)
_ROUTES = {
    r.name: r.signature
    for r in (*evaluation_gateway._ROUTES, *evaluation_panel_start.ROUTES)
    if r.name
    in ("panel_accept", "prepare", "contact", "confirm", "seen", "matches", "complete")
}
_OWNER = "gmi_auth_function_owner"


def _mirror(ddl):
    result = _local(ddl)
    for target in (
        "password_business_guard(",
        "private_research_member(",
        "application_sessions ",
        "evaluation_ordered_shape(",
        "paired_report_charge(",
    ):
        result = result.replace("panel_fixture." + target, "gmi." + target)
    return result


def _commands(c, login):
    """Apply only the two post-SC166 changes to these installed commands."""
    sql = c.exec_driver_sql
    sql(
        _mirror(evaluation_choice_shape.SHAPE),
        execution_options={"no_parameters": True},
    )
    for signature in (*_INTERNAL, *_ROUTES.values()):
        ddl, owner, allowed = sql(
            "SELECT pg_get_functiondef(oid),pg_get_userbyid(proowner),"
            "has_function_privilege(%s,oid,'EXECUTE') FROM pg_proc "
            "WHERE oid=%s::regprocedure",
            (login, "gmi." + signature),
        ).one()
        assert owner in (_OWNER, "gmi_schema_owner")
        if signature == evaluation_actions.RESERVE:
            ddl = evaluation_panel_choice.reserve(ddl)
            ddl = evaluation_panel_execution.reserve(ddl)
        if signature == continuation_upgrade._MONEY:
            ddl = evaluation_panel_execution.holds(ddl)
        sql(_mirror(ddl), execution_options={"no_parameters": True})
        mirror = "panel_fixture." + signature
        sql(f"ALTER FUNCTION {mirror} OWNER TO {owner}")
        sql(f"REVOKE ALL ON FUNCTION {mirror} FROM PUBLIC")
        sql(f"GRANT EXECUTE ON FUNCTION {mirror} TO {_OWNER}")
        if signature in _ROUTES.values():
            assert allowed and owner == _OWNER
            sql(f"GRANT EXECUTE ON FUNCTION {mirror} TO {login}")


def _tables(c):
    """CTAS carries neither the transition defaults nor the conflict targets."""
    sql = c.exec_driver_sql
    for name in (
        "paired_report_cases quality_study_cases paired_followup_cases "
        "daily_product_control daily_product_policies administration_allowances "
        "model_risk_control model_risk_isolations evaluation_key_orders"
    ).split():
        if not sql("SELECT to_regclass(%s)", ("panel_fixture." + name,)).scalar_one():
            sql(
                f"CREATE TABLE panel_fixture.{name} AS SELECT * "
                f"FROM gmi.{name} WITH NO DATA"
            )
            sql(f"GRANT SELECT ON panel_fixture.{name} TO {_OWNER}")
    for name in (
        "evaluation_panel_starts evaluation_positions evaluation_entries "
        "evaluation_holds evaluation_results evaluation_contacts "
        "evaluation_risk_checks evaluation_postings daily_product_days"
    ).split():
        sql(f"GRANT INSERT ON panel_fixture.{name} TO {_OWNER}")
    sql(f"GRANT UPDATE(state) ON panel_fixture.model_queue TO {_OWNER}")
    for name in ("evaluation_holds", "evaluation_contacts"):
        sql(
            f"ALTER TABLE panel_fixture.{name} ALTER COLUMN transition_xid "
            "SET DEFAULT pg_current_xact_id()"
        )
    sql("ALTER TABLE panel_fixture.daily_product_days ADD UNIQUE(owner_user_id,day)")
    sql("UPDATE panel_fixture.product_queue_control SET accepting=true,claiming=true")
    sql(
        "UPDATE panel_fixture.research_cost_control SET enabled=true,"
        "max_active=1,limit_units=14000000000"
    )
    sql(
        "UPDATE panel_fixture.research_cost_owners SET eligible=true,"
        "max_active=1,limit_units=14000000000"
    )
    sql(
        "INSERT INTO panel_fixture.model_risk_control "
        "(singleton,enabled,max_active,max_unresolved,max_held_units) "
        "VALUES(1,true,1,4,14000000000)"
    )
    sql(
        "INSERT INTO panel_fixture.daily_product_control(singleton,active_version) "
        "VALUES (1,'synthetic-turn')"
    )
    sql(
        "INSERT INTO panel_fixture.daily_product_policies(version,limits) "
        "VALUES ('synthetic-turn',jsonb_build_object('risk_units',14000000000::bigint))"
    )


def _seed(c, proof, scope, store, token):
    """Only a ticket, first checkpoint and lease are fixture state."""
    ticket = store.ticket
    _insert(
        c,
        {
            "evaluation_tickets": [dict(study=scope.study, **ticket.model_dump())],
            "evaluation_entries": [store.entries[0].model_dump()],
            "model_queue": [
                dict(
                    kind="experiment",
                    operation_id=ticket.ticket,
                    owner_user_id=scope.owner,
                    session_id=proof.session,
                    session_policy=proof.policy_version,
                    credential_digest=proof.credential_digest,
                    state="ready",
                    deadline=ticket.deadline,
                )
            ],
        },
    )
    sql = c.exec_driver_sql
    sql(
        "UPDATE panel_fixture.evaluation_rosters "
        "SET research=(budget->>'research')::bigint WHERE study=%s "
        "AND research IS NULL",
        (scope.study,),
    )
    sql(
        "INSERT INTO panel_fixture.evaluation_leases "
        "(ticket,worker,fence,token_hash,until_at) "
        "VALUES(%s,%s,1,sha256(uuid_send(%s)),clock_timestamp()+interval '60 seconds')",
        (ticket.ticket, store.agent, token),
    )


def _command(engine, proof, gateway, scope, method, *args, routes=_ROUTES):
    def redirect(conn, cursor, statement, params, context, many):
        assert method in routes and not many
        if method in ("claim", "panel_launch_claim") and statement.startswith(
            "SELECT pg_catalog.set_config('join_collapse_limit','4',true),"
        ):
            return statement, params
        assert statement.startswith(f"SELECT * FROM gmi.study_{method}(")
        return _local(statement), params

    with engine.connect() as c:
        factory = AuthenticatedPostgresqlSessionFactory(
            sessionmaker(bind=c, expire_on_commit=False)
        )
        with (
            authorization_scope(proof),
            PostgresqlAuthenticatedPersistenceUnitOfWork(
                factory, owner_user_id=proof.owner, revalidate=gateway.ensure
            ) as tx,
        ):
            c.exec_driver_sql(
                "SET LOCAL jit=off; SET LOCAL join_collapse_limit=4; "
                "SET LOCAL from_collapse_limit=4"
            )
            event.listen(c, "before_cursor_execute", redirect, retval=True)
            try:
                result = tx.evaluation.apply(scope, method, args)
            finally:
                event.remove(c, "before_cursor_execute", redirect)
            tx.commit()
            return result


def _balances(raw):
    a, b, d = raw
    return tuple(a), tuple(b), tuple(d)


def _read(admin, ticket, proposal, unknown, *, paid=None, slot=7):
    """Another login checks the two protected liabilities and the current books."""
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        row = sql(
            "SELECT panel_fixture.evaluation_panel_isolated("
            "g.owner_id,g.old_study,g.old_task) AS both,"
            "panel_fixture.evaluation_panel_prior(g.owner_id,g.study,g.ticket) AS old,"
            "panel_fixture.evaluation_choice_unknown(g.owner_id,g.old_study,g.old_task)"
            " AS second,i.operation AS first,p.account_day,p.prior,p.balances,"
            "panel_fixture.evaluation_balances(g.owner_id,p.account_day) AS current,"
            "h.issued,h.dispatched,h.response_id,r.state,r.consumed "
            "FROM panel_fixture.evaluation_panel_r2 g "
            "JOIN panel_fixture.evaluation_panel_isolations i ON i.singleton=1 "
            "AND i.owner_id=g.owner_id AND i.ticket=g.old_task "
            "JOIN panel_fixture.evaluation_positions v ON v.ticket=g.ticket "
            "JOIN panel_fixture.evaluation_holds h ON h.operation=v.operation "
            "JOIN panel_fixture.evaluation_postings p ON p.operation=v.operation "
            "LEFT JOIN panel_fixture.evaluation_results r ON r.operation=v.operation "
            "WHERE g.singleton=%s AND g.ticket=%s AND v.operation=%s "
            "AND v.position=%s AND v.request=%s AND p.reason='reserve'",
            (
                slot,
                ticket,
                proposal.operation,
                proposal.position if slot == 8 else 4,
                proposal.checksum,
            ),
        ).one()
        assert row.both and row.old == row.first
        assert row.second["decision"] == unknown.decision
        assert row.second["operation"] == str(unknown.operation)
        assert row.second["held"] == UNIT
        assert row.issued <= row.dispatched
        assert (
            sql(
                "SELECT count(*) FROM panel_fixture.evaluation_contacts "
                "WHERE operation=%s AND checked IS NOT NULL AND (received IS NULL)=%s",
                (proposal.operation, paid is None),
            ).scalar_one()
            == 1
        )
        assert sql(
            "SELECT count(*) FROM panel_fixture.evaluation_postings WHERE operation=%s",
            (proposal.operation,),
        ).scalar_one() == (1 if paid is None else 2)
        assert (
            sql(
                "SELECT count(*) FROM panel_fixture.evaluation_positions v "
                "JOIN panel_fixture.evaluation_results r USING(operation) "
                "LEFT JOIN panel_fixture.evaluation_holds h USING(operation) "
                "LEFT JOIN panel_fixture.evaluation_contacts k USING(operation) "
                "WHERE v.ticket=%s AND v.position BETWEEN 1 AND 3 "
                "AND r.state='skipped' AND h.operation IS NULL AND k.operation IS NULL",
                (ticket,),
            ).scalar_one()
            == 3
        )
        reserve = Posting(
            reason="reserve",
            account_day=row.account_day,
            held_change=UNIT,
            spent_change=0,
            prior=_balances(row.prior),
            balances=_balances(row.balances),
        )
        assert reserve.prior[0] == reserve.prior[1]
        assert reserve.prior[0][0] == 2 * UNIT and reserve.prior[0][3] == 0
        for i, (before, booked, now) in enumerate(
            zip(reserve.prior, reserve.balances, _balances(row.current), strict=True)
        ):
            assert booked[:3] == (before[0] + UNIT, *before[1:3])
            if i < 2:
                assert booked[3] == 1 and now[3] == int(paid is None)
            if paid is None:
                assert now == booked and row.state is row.response_id is None
            else:
                assert now[:3] == (before[0], before[1] + paid, before[2])
                assert row.state == "answered" and row.consumed == paid
        entries = sql(
            "SELECT head,recorded FROM panel_fixture.evaluation_entries "
            "WHERE ticket=%s ORDER BY seq",
            (ticket,),
        ).all()
        return reserve, row.issued, row.dispatched, entries


def _answer(store, proposal, panel, policy, snapshot):
    if TYPE_CHECKING:
        from test_experiment_panel_choice import from_citation
        from test_experiment_panel_citation import _answer as citation
        from test_experiment_panel_relations import linked_answer
    else:
        from tests.unit.test_experiment_panel_choice import from_citation
        from tests.unit.test_experiment_panel_citation import _answer as citation
        from tests.unit.test_experiment_panel_relations import linked_answer

    reserve, issued, dispatched, entries = snapshot
    for idx, (entry, actual) in enumerate(zip(store.entries, entries, strict=True)):
        assert entry.head == actual.head
        store.entries[idx] = entry.model_copy(update={"recorded": actual.recorded})
    store.rows.append(
        Record(
            study=panel.batch.rules.study,
            owner=panel.batch.owner,
            approval=panel.batch.approval,
            sample=proposal.sample,
            operation=proposal.operation,
            slot=proposal.slot,
            pin=proposal.proof,
            request=proposal.checksum,
            issued=issued,
            dispatched=dispatched,
            response=None,
            state=None,
            consumed=None,
            evidence=None,
            bill=None,
            postings=(reserve,),
        )
    )
    journal = store.recover()
    pending = compare(journal, proposal, policy)
    assert isinstance(pending, Action) and pending.kind == "unknown"
    votes, nonce = experiment_panel._recover(journal, panel)
    current, _ = panel.inspect(votes, expected=panel.key, at=panel.opened, nonce=nonce)
    ask = current.next_vote
    answer = from_citation(citation(ask.packet, linked_answer(ask.packet.body)))
    raw = {
        **fixture(1)[1].bill,
        "id": "resp_" + proposal.operation.hex,
        "status": "completed",
        "metadata": proposal.request.envelope["metadata"],
        "store": False,
        "background": False,
        "tools": [],
        "tool_choice": "none",
        "output": [
            dict(
                type="message",
                status="completed",
                content=[dict(type="output_text", text=encoded(answer))],
            )
        ],
    }
    observed = experiment_observation.inspect(
        journal, pending, raw, policy, panel=panel
    )
    assert observed.state == "answered" and 0 < observed.actual <= UNIT
    assert observed.document and observed.document.review_seal
    return observed


def _exercise(cmd, lease, history, store, proof, panel, policy, new):
    assert (
        cmd(
            "panel_accept",
            *lease,
            store.tip,
            proof.admission_deadline,
            history,
            store.ticket.deadline,
        )
        is True
    )

    def prepare(p):
        return cmd(
            "prepare",
            *lease,
            store.tip,
            p.operation,
            p.sample,
            p.position,
            p.slot,
            p.proof,
            p.checksum,
            p.content,
        )

    for position in (1, 2, 3):
        skip = experiment_panel.advance(panel, store.recover(), policy)
        assert isinstance(skip, Action) and skip.kind == "skip"
        assert skip.proposal.position == position
        head = prepare(skip.proposal)
        store.record(skip)
        assert head == store.tip
    head = prepare(new)
    store.append("request", 4, new.content, new.proof)
    assert head == store.tip
    op = new.operation
    contact = uuid5(op, "contact")
    head = cmd("contact", *lease, head, op, 0, contact)
    store.append("dispatch", 4, op.bytes + bytes.fromhex(new.checksum), new.proof)
    assert head == store.tip
    checked = cmd("confirm", *lease, head, op, 0, contact)
    assert checked["operation"] == str(op) and checked["contact"] == str(contact)
    assert checked["request"] == new.checksum and checked["response_id"] is None
    return head, contact


def _settle(cmd, store, panel, new, head, contact, observation):
    args = (store.ticket.ticket, panel.key, new.operation, head, contact)
    assert cmd("seen", *args, observation.remote.model_dump(mode="json")) is True
    receipt = observation.proof()
    assert cmd("matches", *args, receipt | {"request": _digest("misbound")}) is False
    assert cmd("matches", *args, receipt) is True
    match = experiment_observation.Match(head, receipt)
    invoice, payload = observation.settlement(match)
    tip = cmd("complete", *args, invoice, payload)
    assert tip != head and cmd("matches", *args, observation.proof(tip)) is True
    try:
        cmd("complete", *args, invoice, payload)
    except DBAPIError as exc:
        if exc.orig.sqlstate != "P0001" or exc.orig.diag.message_primary not in (
            "Stale observation",
            "Unconfirmed terminal observation",
        ):
            raise
    else:
        raise AssertionError("Duplicate settlement.")


def probe(
    resources,
    proof,
    gateway,
    scope,
    ticket,
    history,
    plan,
    original,
    ordered,
    rows,
    new,
    unknown,
):
    """No dispatch transport. The only remote result is generated in memory."""
    if TYPE_CHECKING:
        from test_experiment_progress import POLICY, Storage
    else:
        from tests.unit.test_experiment_progress import POLICY, Storage

    attest_offline_cli_guards()
    admin, runtime = resources[:2]
    engine = runtime.authenticated_engine
    assert __debug__ and original.synthetic and POLICY.synthetic
    assert engine.url.host == admin.url.host == "127.0.0.1"
    frames = tuple(r for r in rows if r[0] in ("cell_request", "cell_response"))
    opened = ordered.opened - timedelta(seconds=1)
    old = _projection(original, ordered.study, opened, ORDERED).build()
    active = replace(plan.build(), execution=_digest("independent draw"))
    panel = replace(active, inherited=verify_cell(old, active, ordered, frames, POLICY))
    store = Storage(panel.batch, 0, panel.key, registration=panel.registration)
    store.ticket = store.ticket.model_copy(
        update=dict(ticket=ticket, opens=panel.opened)
    )
    store.agent = uuid5(ticket, "worker")
    store.now = panel.opened
    checkpoint = experiment_panel.advance(panel, store.recover(), POLICY)
    assert isinstance(checkpoint, Checkpoint)
    store.mark(checkpoint)
    token = uuid5(ticket, "lease")
    lease = ticket, panel.key, store.agent, 1, token
    execute = partial(_command, engine, proof, gateway, scope)
    stage = "setup"

    def cmd(method, *args):
        nonlocal stage
        stage = method
        return execute(method, *args)

    try:
        with admin.begin() as c:
            _tables(c)
            _commands(c, engine.url.username)
            now = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
        if now < store.now:
            assert store.now - now < timedelta(seconds=2)
            sleep((store.now - now).total_seconds())
        with admin.begin() as c:
            _seed(c, proof, scope, store, token)
        head, contact = _exercise(cmd, lease, history, store, proof, panel, POLICY, new)
        stage = "live"
        snapshot = _read(admin, ticket, new, unknown)
        observed = _answer(store, new, panel, POLICY, snapshot)
        _settle(cmd, store, panel, new, head, contact, observed)
        stage = "settled"
        settled = _read(admin, ticket, new, unknown, paid=observed.actual)
        assert settled[:3] == snapshot[:3]
        assert settled[3][:-1] == snapshot[3]
    except DBAPIError as exc:
        context = getattr(getattr(exc.orig, "diag", None), "context", "") or ""
        calls = re.findall(
            r"function (?:panel_fixture\.)?([a-z_]+)\([^)]*\) line (\d+)", context
        )
        code = getattr(exc.orig, "sqlstate", None)
        if not re.fullmatch("[0-9A-Z]{5}", code or ""):
            code = "unknown"
        print("synthetic-turn", stage, code, calls[:3], flush=True)
        raise
    return {
        "synthetic_commit": 1,
        "synthetic_live_units": 3 * UNIT,
        "synthetic_remaining_units": 2 * UNIT,
        "synthetic_mismatches_rejected": 1,
        "synthetic_duplicates_rejected": 1,
    }
