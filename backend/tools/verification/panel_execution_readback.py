"""Verify restricted history and replacement preview on the synthetic mirror."""

from dataclasses import asdict, replace
from uuid import uuid5

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.storage.postgresql import (
    evaluation_execution_preview as permit,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_execution as change,
)
from game_market_intel.storage.postgresql import evaluation_panel_gates as gates
from game_market_intel.storage.postgresql.panel_execution_upgrade import Preview
from tools.verification import choice_panel_probe as prior
from tools.verification import citation_panel_probe as cell
from tools.verification import combined_panel_probe as books
from tools.verification import independent_panel_role_probe as roles
from tools.verification import replacement_panel_probe as retired
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _SPENT, _local
from tools.verification.offline_isolation import attest_offline_cli_guards


def _permit(c, login, unknown, grant):
    sql = c.exec_driver_sql
    installed = sql(
        "SELECT pg_get_functiondef(%s::regprocedure)",
        ("panel_fixture." + gates.PRIOR,),
    ).scalar_one()
    prior._apply(c, login, installed, change, permit)
    old = tuple(
        Preview(*row)
        for row in sql(
            "SELECT owner_id,study,seal,release,ticket,history_pin,projection_pin,"
            "ledger_pin,cutoff FROM panel_fixture.evaluation_panel_preview "
            "WHERE singleton IN (1,2) ORDER BY singleton"
        )
    )
    assert len(old) == 2
    params = dict(**asdict(grant), old_seal=unknown.seal, decision=unknown.decision)
    assert c.execute(text(_local(permit.INSERT)), params).rowcount == 1
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    admitted = text("SELECT " + _local(permit.ADMITTED))
    assert c.execute(admitted, params).scalar_one() is True
    for key in ("old_seal", "decision", "history", "projection", "ledger"):
        changed = params | {key: _digest("altered")}
        assert c.execute(admitted, changed).scalar_one() is False
    sql("RESET ROLE")
    return old


def follow(
    resources, task, proof, gateway, sixth, retired_ticket, details, *, run=None
):
    """Only as the continuation of panel_execution_probe's guarded fixture."""
    attest_offline_cli_guards()
    admin, runtime = resources[:2]
    ledger, original, ordered, excluded, unknown, grant = details
    assert original.synthetic and unknown.ticket == retired_ticket
    assert unknown.seal == sixth.seal and unknown.study == sixth.study
    engine = runtime.authenticated_engine
    with admin.begin() as c:
        before = books._books(c)
        old = _permit(c, engine.url.username, unknown, grant)
    with engine.connect() as a, engine.connect() as b:
        left, right = a.connection.driver_connection, b.connection.driver_connection
        assert left.info.backend_pid != right.info.backend_pid
        assert left.info.hostaddr == right.info.hostaddr == "127.0.0.1"
        assert not left.autocommit and not right.autocommit

        def read(candidate=grant):
            return retired._preview(a, proof, gateway, candidate, bodies=True)

        retired._reject(lambda: read(old[0]))
        retired._reject(lambda: read(old[1]))
        retired._reject(lambda: read(replace(grant, task=retired_ticket)))
        preview_rows = read()
        stamp, _, _, accounts = _split(preview_rows)
        assert stamp.prior_ordered == ordered and stamp.prior_citation == excluded
        assert stamp.prior_choice == unknown
        assert stamp.paid == _SPENT and len(accounts) == 50
        assert not any(r[0].startswith("cell_") for r in preview_rows)
        digest = _fingerprint(preview_rows, bodies=True)
        check = retired._preview(b, proof, gateway, grant)
        assert _fingerprint(check, bodies=False) == digest

        with admin.begin() as c:
            assert books._books(c) == before
            scope, ticket, history, plan = prior._enroll(
                c, original, grant, old, execution=True
            )
        retired._reject(read)
        retired._reject(
            lambda: roles._read(a, proof, gateway, sixth, retired_ticket, ledger),
            "Unapproved operation",
        )
        pins = dict(history=history, projection=plan.pin)
        for key, pin in (
            (retired_ticket, pins),
            (ticket, pins | {"projection": old[1].projection}),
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
        cell._check_cell(rows, ordered, uuid5(task, "operation"))
        research = tuple(r for r in rows if not r[0].startswith("cell_"))
        assert _fingerprint(research, bodies=True) == digest
        final = roles._read(b, proof, gateway, scope, ticket, ledger, **pins)
        assert _fingerprint(final, bodies=False) == _fingerprint(rows, bodies=True)
        new = prior._inherit(
            rows,
            original,
            plan,
            ticket,
            ordered,
            excluded,
            execution=_digest("independent draw"),
        )
        assert new.operation not in unknown.identities
        assert new.checksum not in unknown.pins and new.proof not in unknown.pins
    with admin.begin() as c:
        after = books._books(c)
        assert before[:7] == after[:7] and before[8:] == after[8:]
        assert before[7] != after[7]
    from tools.verification import panel_execution_turn

    turn = (run or panel_execution_turn.probe)(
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
    )
    return {
        **turn,
        "authenticated_connections": 2,
        "preview_ballot_bodies": 0,
        "distinct_previews": 3,
        "preview_identity_reuse_rejections": 15,
        "duplicate_enrollment_rejections": 1,
        "binding_rejections": 4,
        "inherited_reviews": 3,
        "next_position": 4,
        "new_dispatches": 0,
    }
