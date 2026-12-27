"""Synthetic SC167 admission inside the guarded, disposable SC166 mirror.

Exercise the private link and both authenticated readers, then reconstruct
the inherited cell in memory. No change to the installed gmi contract, real
enrollment, worker claim, supplier request or payment is performed here.
"""

from dataclasses import asdict, replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid5

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    CHOICE_CALLS,
    CHOICE_LIMIT,
    CHOICE_TOTAL,
    CITATION_FEE,
    ORDERED_FEES,
    R2_LIMIT,
    UNIT,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.services import experiment_panel
from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.storage.postgresql import (
    evaluation_choice_preview as preview,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_choice as choice,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_gates as gates,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_markers as pointers,
)
from game_market_intel.storage.postgresql.choice_panel_upgrade import Preview
from game_market_intel.storage.postgresql.evaluation_panel_read import READ
from game_market_intel.storage.postgresql.evaluation_store import Scope
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from tools.verification import citation_panel_probe as prior
from tools.verification import combined_panel_probe as previous
from tools.verification import independent_panel_role_probe as roles
from tools.verification import replacement_panel_probe as retired
from tools.verification.citation_panel_fixture import _PRIOR, _projection
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _SPENT, _local
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)


def _install(c, login):
    """Upgrade just the projections in the task schema, retaining its ACLs."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    # The original CTAS mirror has no constraints. Restore the real keys
    # and predecessor protocol fence before applying the SC167 transition.
    check = sql(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid='gmi.evaluation_panel_r2'::regclass "
        "AND conname='evaluation_panel_protocol'"
    ).scalar_one()
    sql(
        "ALTER TABLE panel_fixture.evaluation_panel_r2 ADD PRIMARY KEY(singleton),"
        "ADD UNIQUE(study), ADD UNIQUE(ticket), "
        "ADD CONSTRAINT evaluation_panel_protocol " + check,
        execution_options=options,
    )
    installed = sql(
        "SELECT pg_get_functiondef(%s::regprocedure)", ("gmi." + gates.PRIOR,)
    ).scalar_one()
    _apply(c, login, installed, choice, preview)


def _apply(c, login, installed, change, permit):
    """Use the same login and privilege assertions for each successor."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    proof, sep, _ = change.references().partition(
        "CREATE OR REPLACE FUNCTION gmi.study_panel_markers("
    )
    assert sep and "study_panel_markers(" not in proof
    for source in (
        change.STORAGE,
        permit.STORAGE,
        change.DEFINITION,
        change.link(),
        proof,
        change.custody(),
        change.prior(installed),
    ):
        sql(_local(source), execution_options=options)
    for signature, source in ((READ, change.read()), (permit.READ, permit.gateway())):
        # CREATE OR REPLACE preserves the existing reader's owner and
        # grants. Keep the two real login checks outside the scratch schema.
        ddl, sep, _ = source.partition(f"REVOKE ALL ON FUNCTION gmi.{signature}")
        assert sep and "GRANT " not in ddl
        ddl = _local(ddl)
        if signature == READ:
            for name in ("password_business_guard(", "private_research_member("):
                ddl = replace_once(ddl, "panel_fixture." + name, "gmi." + name)
        sql(ddl, execution_options=options)
    for signature in (
        READ,
        permit.READ,
        gates.PRIOR,
        pointers._LINK,
        pointers._INTERNAL,
        change.SIGNATURE,
    ):
        permissions = sql(
            "SELECT has_function_privilege(%s,oid,'EXECUTE'),"
            "has_function_privilege('gmi_operator_runtime',oid,'EXECUTE'),"
            "has_function_privilege('gmi_auth_function_owner',oid,'EXECUTE') "
            "FROM pg_proc WHERE oid=%s::regprocedure",
            (login, "panel_fixture." + signature),
        ).one()
        assert tuple(permissions) == (signature in (READ, permit.READ), False, True)


def _permit(c, old, grant, excluded):
    sql = c.exec_driver_sql
    old_row = sql(
        "SELECT owner_id,study,seal,release,ticket,history_pin,projection_pin,"
        "ledger_pin,cutoff FROM panel_fixture.evaluation_panel_preview "
        "WHERE singleton=1"
    ).one()
    grant.validate(old.seal, excluded.decision)
    params = dict(**asdict(grant), old_seal=old.seal, decision=excluded.decision)
    assert c.execute(text(_local(preview.INSERT)), params).rowcount == 1
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SET LOCAL timezone='UTC'; SET LOCAL datestyle='ISO, MDY'; SET LOCAL jit=off")
    sql("SET LOCAL join_collapse_limit=4; SET LOCAL from_collapse_limit=4")
    closed = text("SELECT " + _local(choice.CLOSED))
    admitted = text("SELECT " + _local(preview.ADMITTED))
    pins = dict(seal=old.seal, decision=excluded.decision)
    assert c.execute(closed, pins).scalar_one() is True
    assert c.execute(admitted, params).scalar_one() is True
    for key in pins:
        assert c.execute(closed, pins | {key: _digest("wrong")}).scalar_one() is False
    sql("RESET ROLE")
    # Independently challenge the settled fee and each R5 skip. No
    # mutation of the synthetic history survives the enclosing savepoint.
    for position in (1, 2, 3, 4):
        with c.begin_nested() as point:
            if position == 4:
                changed = sql(
                    "UPDATE panel_fixture.evaluation_results SET consumed=consumed+1 "
                    "WHERE operation=%s",
                    (excluded.operation,),
                )
            else:
                changed = sql(
                    "UPDATE panel_fixture.evaluation_entries SET evidence=head "
                    "WHERE ticket=%s AND kind='skip' AND position=%s",
                    (excluded.ticket, position),
                )
            assert changed.rowcount == 1
            assert c.execute(closed, pins).scalar_one() is False
            point.rollback()
    assert c.execute(closed, pins).scalar_one() is True
    return Preview(*old_row)


def _enroll(c, original, grant, old, *, execution=False, recovery=False, archived=None):
    assert archived is None or (original.synthetic and not execution)
    assert not recovery or execution
    slot = 8 if recovery else 7 if execution else 6
    prefix = "recovery" if recovery else "r6b" if execution else "r6"
    sql = c.exec_driver_sql
    study = uuid5(grant.study, "enrolled")
    task = uuid5(study, "choice-ticket")
    opened = archived or sql("SELECT clock_timestamp()").scalar_one()
    plan = _projection(original, study, opened, CHOICE)
    reg = plan.registration.model_copy(update={"deployment": grant.release})
    plan = replace(plan, registration=reg)
    order = reg.order
    first, second = markers(reg)
    target = dict(
        study=study, owner_id=grant.owner, trial_id=reg.trial, deadline=order.closes
    )
    mandate = dict(**target, scope=reg.scope, seal=reg.seal)
    budget = reg.budget.model_dump(mode="json")
    previous._insert(
        c,
        {
            "evaluation_mandates": [dict(**mandate, budget=budget)],
            "evaluation_plans": [mandate],
            "evaluation_packets": [dict(study=study, packet=reg.pack())],
            "evaluation_rosters": [
                dict(
                    **target,
                    opens=opened,
                    samples=reg.budget.samples,
                    approval=order.approval,
                    budget=budget,
                    review=R2_LIMIT,
                )
            ],
            "evaluation_decisions": [
                dict(study=study, lane=i, decided=opened) for i in (-1, 0)
            ],
            "evaluation_tickets": [
                dict(study=study, **m.model_dump()) for m in (first, second)
            ],
            "evaluation_source_windows": [
                dict(
                    **target,
                    sample=t.sample,
                    target=t.target,
                    approval=order.approval,
                    opens=opened,
                    stopped_at=opened,
                )
                for t in order.selections
            ],
        },
    )
    params = dict(
        study=study,
        task=task,
        seal=reg.seal,
        release=reg.deployment,
        approval=order.approval,
        history=_digest(f"{prefix}-history"),
        projection=plan.pin,
        deadline=order.closes,
        ledger=grant.ledger,
    )
    link = text(
        "SELECT panel_fixture.evaluation_panel_link("
        "owner_id,:study,:task,old_study,old_task,:seal,:release,:approval,"
        ":history,:projection,:deadline,:ledger,research_paid) "
        "FROM panel_fixture.evaluation_panel_r2 "
        f"WHERE singleton={slot - 1}"
    )
    count = (
        f"SELECT count(*) FROM panel_fixture.evaluation_panel_r2 WHERE singleton={slot}"
    )
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for blocked in (*old, grant) if execution else (old, grant):
        for key in ("study", "task", "seal", "history", "projection"):
            c.execute(link, params | {key: getattr(blocked, key)}).one()
            assert sql(count).scalar_one() == 0
    c.execute(link, params).one()
    assert sql(count).scalar_one() == 1
    try:
        with c.begin_nested():
            c.execute(link, params).one()
    except DBAPIError as exc:
        if exc.orig.sqlstate != "23505":
            raise
    else:
        raise AssertionError("Duplicate enrollment.")
    assert sql(count).scalar_one() == 1
    sql("RESET ROLE")
    sql(
        "INSERT INTO panel_fixture.evaluation_panel_marker_receipts "
        "(study,first_ticket,second_ticket,installed,issued_tx) "
        "VALUES (%s,%s,%s,%s,pg_current_xact_id())",
        (study, first.ticket, second.ticket, opened),
    )
    scope = Scope(grant.owner, study, reg.seal, reg.deployment)
    return scope, task, params["history"], plan


def _inherit(rows, original, plan, ticket, ordered, excluded, *, execution=None):
    """Rebuild all three R4 envelopes, then advance only to the unsent fourth."""
    if TYPE_CHECKING:
        from test_experiment_progress import POLICY, Storage
    else:
        from tests.unit.test_experiment_progress import POLICY, Storage

    assert original.synthetic and POLICY.synthetic
    frames = tuple(r for r in rows if r[0] in ("cell_request", "cell_response"))
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        opened = ordered.opened - timedelta(seconds=1)
        earlier = _projection(original, ordered.study, opened, ORDERED).build()
        active = replace(plan.build(), execution=execution)
        excluded.check(
            ordered.closed,
            active.batch,
            ordered.identities | {ticket, active.batch.rules.study},
            fee=CITATION_FEE,
            position=4,
        )
        assert not ordered.pins.intersection(excluded.pins)
        cell = verify_cell(earlier, active, ordered, frames, POLICY)
        panel = replace(active, inherited=cell)
        store = Storage(panel.batch, 0, panel.key, registration=panel.registration)
        store.ticket = store.ticket.model_copy(
            update=dict(ticket=ticket, opens=panel.opened)
        )
        store.agent = uuid5(ticket, "worker")
        store.now = panel.opened
        checkpoint = experiment_panel.advance(panel, store.recover(), POLICY)
        assert isinstance(checkpoint, Checkpoint)
        store.mark(checkpoint)
        for index in (1, 2, 3):
            step = experiment_panel.advance(panel, store.recover(), POLICY)
            assert isinstance(step, Action) and step.kind == "skip"
            ref = step.proposal
            assert ref.position == index and ref.request is None
            assert ref.proof == ordered.reference(panel.key, index)
            assert ref.operation == uuid5(ticket, f"blind-v1/{index}")
            store.record(step)
        next_step = experiment_panel.advance(panel, store.recover(), POLICY)
        assert isinstance(next_step, Action) and next_step.kind == "prepare"
        new = next_step.proposal
        assert new.position == 4 and new.slot == 27 and new.request is not None
        assert new.operation == uuid5(ticket, "blind-v1/4") != excluded.operation
        assert new.checksum and new.checksum != excluded.request
        return new


def _books(c, excluded, *, same_day=False):
    sql = c.exec_driver_sql
    held = sql(
        "SELECT panel_fixture.evaluation_balances(owner_id,%s) "
        "FROM panel_fixture.evaluation_panel_r2 WHERE singleton=5",
        (excluded.closed.date(),),
    ).scalar_one()
    charges = _PRIOR + sum(ORDERED_FEES) + CITATION_FEE
    account = [UNIT, _SPENT + charges, 0, 0]
    daily = account[:3] if same_day else [0, CITATION_FEE, 0]
    assert held == [account, account, daily]
    assert CHOICE_CALLS == 45 + 1 + 2 + len(ORDERED_FEES) + 1 + 33
    assert CHOICE_LIMIT == UNIT + charges + 33 * UNIT
    assert CHOICE_TOTAL == CHOICE_LIMIT + _SPENT
    return previous._books(c)


def _exercise(resources, task, proof, gateway, fifth, retired_ticket, details):
    admin, runtime = resources[:2]
    ledger, original, ordered, excluded = details
    assert original.synthetic and excluded.ticket == retired_ticket
    assert excluded.seal == fifth.seal and excluded.study == fifth.study
    engine = runtime.authenticated_engine
    with admin.begin() as c:
        before = _books(c, excluded)
        _install(c, engine.url.username)
        now = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
        grant = Preview(
            fifth.owner,
            uuid5(task, "r6-preview"),
            _digest("r6-preview"),
            "e" * 40,
            uuid5(task, "r6-preview-ticket"),
            _digest("r6-preview-history"),
            _digest("r6-preview-projection"),
            ledger,
            now + timedelta(minutes=10),
        )
        old = _permit(c, fifth, grant, excluded)
    with engine.connect() as a, engine.connect() as b:
        left, right = a.connection.driver_connection, b.connection.driver_connection
        assert left.info.backend_pid != right.info.backend_pid
        assert left.info.hostaddr == right.info.hostaddr == "127.0.0.1"
        assert not left.autocommit and not right.autocommit

        def read(candidate=grant):
            return retired._preview(a, proof, gateway, candidate, bodies=True)

        retired._reject(lambda: read(old))
        retired._reject(lambda: read(replace(grant, task=retired_ticket)))
        preview_rows = read()
        stamp, _, _, accounts = _split(preview_rows)
        assert stamp.prior_ordered == ordered and stamp.prior_citation == excluded
        assert stamp.paid == _SPENT and len(accounts) == 50
        assert not any(r[0].startswith("cell_") for r in preview_rows)
        digest = _fingerprint(preview_rows, bodies=True)
        check = retired._preview(b, proof, gateway, grant)
        assert _fingerprint(check, bodies=False) == digest

        with admin.begin() as c:
            assert _books(c, excluded) == before
            scope, ticket, history, plan = _enroll(c, original, grant, old)
        retired._reject(read)
        retired._reject(
            lambda: roles._read(a, proof, gateway, fifth, retired_ticket, ledger),
            "Unapproved operation",
        )
        pins = dict(history=history, projection=plan.pin)
        for key, pin in (
            (retired_ticket, pins),
            (ticket, pins | {"projection": old.projection}),
            (ticket, pins | {"history": grant.history}),
        ):
            try:
                roles._read(a, proof, gateway, scope, key, ledger, **pin)
            except DBAPIError as exc:
                if exc.orig.sqlstate != "P0002":
                    raise
            else:
                raise AssertionError("Unbound history read.")
        rows = roles._read(
            a, proof, gateway, scope, ticket, ledger, bodies=True, **pins
        )
        prior._check_cell(rows, ordered, uuid5(task, "operation"))
        research = tuple(r for r in rows if not r[0].startswith("cell_"))
        assert _fingerprint(research, bodies=True) == digest
        final = roles._read(b, proof, gateway, scope, ticket, ledger, **pins)
        assert _fingerprint(final, bodies=False) == _fingerprint(rows, bodies=True)
        _inherit(rows, original, plan, ticket, ordered, excluded)
    with admin.begin() as c:
        after = _books(c, excluded)
        assert before[:7] == after[:7] and before[8:] == after[8:]
        assert before[7] != after[7]
        assert (
            c.exec_driver_sql(
                "SELECT count(*) FROM panel_fixture.evaluation_panel_r2 "
                "WHERE singleton=6 AND study=%s AND ticket=%s AND protocol_hash=%s",
                (scope.study, ticket, CHOICE),
            ).scalar_one()
            == 1
        )
    return {
        "authenticated_connections": 2,
        "balance_books": 3,
        "preview_ballot_bodies": 0,
        "distinct_previews": 2,
        "preview_identity_reuse_rejections": 10,
        "duplicate_enrollment_rejections": 1,
        "binding_rejections": 4,
        "inherited_reviews": 3,
        "excluded_r5_charges": 1,
        "next_position": 4,
        "new_dispatches": 0,
    }


def probe(
    resources,
    task: UUID,
    proof: BusinessSessionAuthorization,
    gateway,
    *,
    static_history=None,
):
    """Give the synthetic source a cross-window term before it is captured."""
    from unittest.mock import patch

    from game_market_intel.sources.itad_history_contract import HistoryUse

    if TYPE_CHECKING:
        import test_native_collection as native
        from test_experiment_comparison import Comparisons
    else:
        from tests.unit import test_native_collection as native
        from tests.unit.test_experiment_comparison import Comparisons

    issue = Comparisons.history
    capture = native.project_history

    def term(permit: HistoryUse) -> HistoryUse:
        assert permit.synthetic and permit.retention_until is not None
        fields = permit.model_dump()
        fields.update(version="strategic-itad-history-use-v2", retention_until=None)
        return HistoryUse.model_validate(fields)

    def initial_use(provider, root, request):
        return term(issue(provider, root, request))

    def initial_reference(body, request, use, at):
        return capture(body, request, term(use), at)

    # Target and reference have separate synthetic issuers. Use explicit v2
    # retention at capture only. Neither collection deadline changes.
    with (
        patch.object(Comparisons, "history", initial_use),
        patch.object(native, "project_history", initial_reference),
    ):
        if static_history is not None:
            return static_history(resources, task, proof, gateway)
        return retired.closed_probe(resources, task, proof, gateway, _exercise)
