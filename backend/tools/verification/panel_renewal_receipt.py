"""Exercise the one-shot local reader against the disposable SC172 mirror."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime
from hashlib import sha256
from queue import Queue

from sqlalchemy import event
from sqlalchemy.exc import DBAPIError

from tools import panel_failure_receipt as local
from tools.verification import panel_execution_turn as turn
from tools.verification import panel_renewal_relay as relay
from tools.verification.offline_isolation import attest_offline_cli_guards


@contextmanager
def _connect(operator, statements, *, fault=None, waiter=None):
    """Bind only the two reviewed function calls to the synthetic schema."""
    with operator.connect() if waiter is None else nullcontext(waiter) as c:
        assert c.engine is operator and not c.in_transaction()

        @event.listens_for(c, "before_cursor_execute", retval=True)
        def project(conn, cursor, statement, params, context, many):
            assert not many
            if statement == local._ROLE:
                statements.append("role")
                return statement, params
            assert statement in (local._TAKE, local._ERASE)
            assert statement.count("gmi.take_panel_failure(") == 1
            statements.append("take" if statement == local._TAKE else "erase")
            with conn.connection.driver_connection.cursor() as limits:
                limits.execute("SET LOCAL statement_timeout='5s'")
                limits.execute("SET LOCAL lock_timeout='1s'")
            return statement.replace("gmi.", "panel_fixture."), params

        @event.listens_for(c, "commit")
        def commit(conn):
            statements.append("commit")
            if fault == "lost_ack":
                # Commit on this physical connection, then interrupt the
                # acknowledgement before the application sees success.
                conn.connection.driver_connection.commit()
                statements.append("driver_commit")
                conn.invalidate()
                raise ConnectionError("Synthetic lost acknowledgement.")
            if fault == "disconnect":
                conn.invalidate()
                raise ConnectionError("Synthetic disconnect before commit.")

        yield c


def _revoke(control, holder, waiting, deadline):
    """Change only the synthetic guard, after a proven wait on a different row."""
    active = "SELECT panel_fixture.evaluation_policy_active()"

    def switch(enabled):
        with control.begin():
            relay._limits(control)
            assert (
                control.exec_driver_sql(
                    "UPDATE ONLY panel_fixture.uniform_research_control "
                    "SET enabled=%s WHERE singleton=1 AND revision=39 AND enabled=%s",
                    (enabled, not enabled),
                ).rowcount
                == 1
            )
            assert control.exec_driver_sql(active).scalar_one() is enabled

    def revoked():
        assert holder.exec_driver_sql(
            "SELECT NOT panel_fixture.evaluation_policy_active() "
            "AND clock_timestamp()<%s",
            (deadline,),
        ).scalar_one()

    switch(False)
    try:
        revoked()
        assert not waiting.done()
        holder.rollback()
        waiting.result(timeout=6)
        revoked()
    finally:
        holder.rollback()
        switch(True)
    assert holder.exec_driver_sql(active).scalar_one() is True


def send_wait(admin, reader, cmd, msg, data):
    """Use the authenticated, redirected command including its own transaction."""
    attest_offline_cli_guards()
    assert cmd.func is turn._command
    engine = cmd.args[0]
    assert engine.pool is reader.pool
    ready = Queue(maxsize=1)

    def identify(conn, cursor, statement, params, context, many):
        # Connection and Engine listeners may see different stages of redirect.
        if statement.startswith(
            (
                "SELECT * FROM gmi.study_panel_failure(",
                "SELECT * FROM panel_fixture.study_panel_failure(",
            )
        ):
            ready.put_nowait(conn.connection.driver_connection.info.backend_pid)

    def send():
        event.listen(engine, "before_cursor_execute", identify)
        try:
            cmd(relay.ROUTE.name, *msg, *data)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Revoked synthetic write succeeded.")
        finally:
            event.remove(engine, "before_cursor_execute", identify)

    with (
        ThreadPoolExecutor(max_workers=1) as pool,
        admin.connect() as holder,
        admin.connect() as control,
    ):
        relay._limits(holder)
        sql = holder.exec_driver_sql
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        deadline = sql(
            "SELECT least(a.auth_until,l.until_at) "
            "FROM panel_fixture.evaluation_panel_starts a "
            "JOIN panel_fixture.evaluation_leases l USING(ticket) WHERE ticket=%s",
            (msg[0],),
        ).scalar_one()
        assert sql(
            f"SELECT queued IS NULL AND cleared IS NULL FROM {relay._TABLE} "
            "WHERE singleton=7 FOR UPDATE"
        ).scalar_one()
        waiting = relay._overlap(holder, pool.submit(send), ready)
        _revoke(control, holder, waiting, deadline)


def exercise(admin, operator, args, prior, sealed, witness, provider_tag):
    """No additional dispatch. Fork only the already synthetic encrypted row."""
    attest_offline_cli_guards()
    if not (
        __debug__
        and admin.url.host == operator.url.host == "127.0.0.1"
        and admin.url.database == operator.url.database
        and admin.url.username != operator.url.username
    ):
        raise PermissionError("Expected separate local roles.")
    row, books = prior
    assert row.digest == sha256(sealed.ciphertext).digest()
    assert row.attempt == sealed.binding.attempt
    assert row[:3] == args[:3] and row.cleared is None
    with operator.connect() as c:
        assert c.exec_driver_sql(local._ROLE).scalar_one() is True

    def observe(target):
        fresh, ledger = relay._state(admin, args)
        assert fresh[:5] == row[:5] and fresh.cutoff == target.cutoff
        assert fresh.digest in (None, row.digest) and books == ledger
        return local.Clearance(
            *fresh[:4],
            fresh.cutoff,
            witness.fingerprint,
            witness.reader,
            fresh.queued,
            fresh.cleared,
            fresh.digest is None,
            ledger == books,
        )

    def consume(fault=None, *, waiter=None, cutoff=row.cutoff):
        target = local.Target(*row[:4], provider_tag, cutoff)
        secret = bytearray(witness.proof)
        reader = local.Witness(witness.key, secret, portable=True)
        assert reader.fingerprint == witness.fingerprint
        assert reader.reader == witness.reader
        token = bytearray()
        if fault == "disconnect":
            reader.transfer_cleanup(token.extend)
        statements = []
        try:

            def take():
                return reader.consume(
                    target,
                    connect=lambda: _connect(
                        operator, statements, fault=fault, waiter=waiter
                    ),
                    authorize=lambda subject: subject == target,
                    readback=observe,
                    clock=lambda: datetime.now(UTC),
                )

            result = take()
            assert not any(secret)
            assert take() == local.Receipt("spent", "not_attempted", False)
            expected = ["role", "take", "commit"]
            if fault == "lost_ack":
                expected.append("driver_commit")
                assert result == local.Receipt("commit", "unknown", True)
            elif fault == "disconnect":
                assert result == local.Receipt("commit", "unknown", False)
                _cleanup(admin, operator, args, prior, target, token, observe)
            elif waiter is not None or fault == "withdrawn":
                assert result == local.Receipt("cleared", "acknowledged", True)
            else:
                assert result == local.Receipt("matched", "acknowledged", True)
            assert statements == expected
        finally:
            reader.close()
            token[:] = bytes(len(token))

    def take_after_wait(c):
        # Witness opens its own transaction on the same observed backend.
        c.rollback()
        consume(waiter=c)

    for fault in ("policy", None, "lost_ack", "disconnect", "withdrawn"):
        assert relay._state(admin, args) == prior
        if fault == "policy":
            with (
                ThreadPoolExecutor(max_workers=1) as pool,
                admin.connect() as holder,
                admin.connect() as control,
            ):
                relay._limits(holder)
                assert holder.exec_driver_sql(
                    "SELECT true FROM panel_fixture.evaluation_tickets "
                    "WHERE ticket=%s FOR UPDATE",
                    (row.ticket,),
                ).scalar_one()
                waiting = relay._blocked(pool, holder, operator, take_after_wait)
                _revoke(control, holder, waiting, row.cutoff)
        elif fault == "withdrawn":
            relay._destroy(
                admin, args, fault, row.cutoff, after_probe=lambda: consume("withdrawn")
            )
        else:
            consume(fault)
        cleared, ledger = relay._state(admin, args)
        assert cleared[:6] == row[:6] and cleared.cleared >= row.queued
        assert cleared.digest is None and books == ledger
        relay._refused(operator, args)
        relay._restore(admin, args, prior, sealed.ciphertext, cleared)
    relay._cross_cutoff(
        admin,
        operator,
        args,
        prior,
        sealed.ciphertext,
        consume=lambda db, end: consume(waiter=db, cutoff=end),
    )
    return {
        "local_reader_matched_spent": 1,
        "local_reader_commit_unknown_cleared": 1,
        "local_reader_aborted_cleanup": 1,
        "local_reader_lock_expiry_cleared": 1,
        "local_reader_lock_revocation_cleared": 1,
        "local_reader_withdrawn_cleared": 1,
    }


def _cleanup(admin, operator, args, prior, target, token, observe):
    # The read connection has gone away. Fence its rollback before reconciling.
    with admin.begin() as c:
        relay._limits(c)
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert c.exec_driver_sql(
            f"SELECT cleared IS NULL AND opaque IS NOT NULL FROM {relay._TABLE} "
            "WHERE singleton=7 FOR UPDATE"
        ).scalar_one()
    assert relay._state(admin, args) == prior
    statements = []
    checks = []

    def reconcile(subject):
        evidence = observe(subject)
        checks.append(evidence.empty)
        return evidence

    def erase(proof):
        result = local.cleanup(
            target,
            proof,
            fingerprint=args[3],
            reader=sha256(sha256(args[4]).digest()).hexdigest(),
            connect=lambda: _connect(operator, statements),
            readback=reconcile,
        )
        assert not any(proof)
        return result

    assert erase(token) == local.Receipt("cleared", "acknowledged", True)
    assert checks == [False, True]
    # Simulate an independent custodian with the same synthetic erase-only token.
    repeat = bytearray(sha256(args[4]).digest())
    assert erase(repeat) == local.Receipt("already_cleared", "not_attempted", True)
    assert checks == [False, True, True]
    assert statements == ["role", "erase", "commit"]
