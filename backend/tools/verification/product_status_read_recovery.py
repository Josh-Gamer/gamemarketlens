"""Bounded explicit status reread after a real owner-lock timeout.

This is a fault-recovery scenario, not a zero-error latency acceptance. Ordinary
workflow assertions stay strict. No generation, cancellation or fee mutation is
retried. The enclosing scenario owns its finite local verification deadline;
production SQL, session, lease and phase deadlines remain unchanged.
"""

from sqlalchemy import text

from tools.verification.event_product_install_postgresql import save


class StatusReadRecovery:
    def __init__(self, admin, owner, output, ready, snapshot):
        self.admin, self.owner, self.output = admin, owner, output
        self.ready, self.snapshot = ready, snapshot
        self.holding = False
        self.injected = False
        self.completed = False
        self.rows = []

    def record(self, response, *, forced):
        assert response.status_code == 503
        assert response.json() == dict(
            data=None, warnings=[], errors=[dict(code="service_unavailable")]
        )
        assert len(self.rows) < 2, "Bounded status recovery exhausted."
        self.rows.append(dict(forced=forced, status=503, recovered=False))
        save(self.output, "status-read-recovery.json", self.rows)

    async def __call__(self, browser, path, headers):
        forced = self.ready() and not self.injected
        if forced:
            self.injected = True
            self.holding = True
            try:
                with self.admin.connect() as blocker:
                    blocker.exec_driver_sql("SET LOCAL statement_timeout='2s'")
                    blocker.exec_driver_sql("SET LOCAL lock_timeout='1s'")
                    blocker.execute(
                        text(
                            "SELECT user_id FROM gmi.users "
                            "WHERE user_id=:owner FOR UPDATE"
                        ),
                        dict(owner=self.owner),
                    ).one()
                    baseline = self.snapshot(blocker, self.owner)
                    try:
                        response = await browser.get(path, headers=headers)
                        self.record(response, forced=True)
                    finally:
                        blocker.rollback()
                with self.admin.connect() as check:
                    assert self.snapshot(check, self.owner) == baseline
            finally:
                self.holding = False
        else:
            response = await browser.get(path, headers=headers)
            if response.status_code != 503:
                return response
            self.record(response, forced=False)
        # Exercise one explicit Retry status read action. Never loop here or
        # repeat a POST; a second failed read immediately fails this proof.
        recovered = await browser.get(path, headers=headers)
        assert recovered.status_code in (200, 202), recovered.status_code
        self.rows[-1].update(recovered=True, recovery_status=recovered.status_code)
        if forced:
            assert recovered.json()["data"]["state"] == "recovering"
            assert recovered.json()["data"]["waiting_for"] == "source_accounting"
            self.completed = True
        save(self.output, "status-read-recovery.json", self.rows)
        return recovered

    def verify(self):
        assert self.completed and not self.holding
        assert sum(row["forced"] for row in self.rows) == 1
        assert all(row["recovered"] for row in self.rows)
        save(
            self.output,
            "status-read-recovery-result.json",
            dict(
                passed=True,
                initial_http_failures=len(self.rows),
                forced_owner_lock_timeouts=1,
                explicit_get_rereads=len(self.rows),
                repeated_product_posts=0,
                protected_rows_unchanged_during_fault=True,
                zero_error_latency_acceptance=False,
                production_changes=0,
            ),
        )
