"""Bounded explicit status-read recovery while a fictional model is in flight.

The ordinary worker verifier stays strict. This diagnostic records read failures
separately and never resubmits, cancels, reauthorizes, or retries model transport.
"""

import asyncio
import json
from contextlib import contextmanager
from datetime import datetime
from threading import Event
from unittest.mock import patch

from sqlalchemy import text

from tools.verification.commercial_product_pipeline import save
from tools.verification.strategy_capacity_lease import observe_renewals
from tools.verification.strategy_capacity_readback import verify_completed_lease


class StatusReadRecovery:
    def __init__(self, admin, owner, output, wire, *, inject_conflict=True):
        self.inject_conflict = inject_conflict
        self.admin, self.owner, self.output, self.wire = admin, owner, output, wire
        self.waiting, self.release = Event(), Event()
        self.injected = False
        self.natural_failures = 0
        self.rows = []
        self.identity = None

    def snapshot(self, identity):
        with self.admin.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            params = dict(owner=self.owner, request=identity)
            job = connection.execute(
                text(
                    "SELECT state,phase,fence,worker_id,report_id,reservation_pending,"
                    "reserved_units,cancellation_requested_at,execution_deadline "
                    "FROM gmi.product_jobs WHERE owner_user_id=:owner "
                    "AND request_id=:request"
                ),
                params,
            ).one()
            attempt = connection.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:owner AND attempt_id=:request"
                ),
                params,
            )
            assert type(attempt) is dict
            control = connection.execute(
                text(
                    "SELECT active_count,held_units,spent_units "
                    "FROM gmi.research_cost_control"
                )
            ).one()
            return dict(job=list(job), attempt=attempt, fees=list(control))

    def unavailable(self, response, *, forced):
        body = response.json()
        row = dict(forced=forced, status=response.status_code, body=body)
        self.rows.append(row)
        save(self.output, "status-read-recovery.json", self.rows)
        assert response.status_code == 503
        session = dict(
            data=None, warnings=[], errors=[dict(code="service_unavailable")]
        )
        research = dict(
            data=None,
            warnings=[],
            errors=[
                dict(
                    code="service_unavailable",
                    message="The research service is unavailable.",
                )
            ],
        )
        assert body in (session, research)
        row["guard_envelope"] = "session" if body == session else "research"
        assert "set-cookie" not in response.headers
        save(self.output, "status-read-recovery.json", self.rows)

    async def read(self, browser, path, headers):
        identity = path.rsplit("/", 1)[1]
        if self.identity is None:
            self.identity = identity
        assert identity == self.identity
        if self.waiting.is_set() and not self.injected:
            self.injected = True
            before = self.snapshot(identity)
            assert before["job"][0] == "processing" and before["job"][2] == 1
            assert before["job"][3] is not None and before["job"][7] is None
            assert before["fees"][0] > 0 and before["fees"][1] > 0
            try:
                with self.admin.connect() as blocker:
                    blocker.exec_driver_sql("SET LOCAL lock_timeout='2s'")
                    blocker.exec_driver_sql("SET LOCAL statement_timeout='2s'")
                    blocker.execute(
                        text(
                            "SELECT user_id FROM gmi.users "
                            "WHERE user_id=:owner FOR UPDATE"
                        ),
                        dict(owner=self.owner),
                    )
                    try:
                        failed = await browser.get(path, headers=headers)
                        self.unavailable(failed, forced=True)
                    finally:
                        blocker.rollback()
                after = self.snapshot(identity)
                assert after == before
                # Simulate the user's explicit read-only Check status action.
                recovered = await browser.get(path, headers=headers)
                assert recovered.status_code == 202
                assert recovered.json()["data"]["request_id"] == identity
                assert recovered.json()["data"]["state"] == "processing"
                assert self.snapshot(identity) == before
                self.rows[-1].update(before=before, after=after, recovered_http=202)
                return recovered
            finally:
                self.release.set()
                save(self.output, "status-read-recovery.json", self.rows)
        response = await browser.get(path, headers=headers)
        if response.status_code != 503:
            return response
        # One separately recorded natural conflict may use one explicit read.
        # Its recurrence, any other error, or an execution failure still fails.
        self.natural_failures += 1
        self.unavailable(response, forced=False)
        assert self.natural_failures <= 1
        await asyncio.sleep(0.5)
        recovered = await browser.get(path, headers=headers)
        assert recovered.status_code in (200, 202)
        assert recovered.json()["data"]["request_id"] == identity
        self.rows[-1]["recovered_http"] = recovered.status_code
        save(self.output, "status-read-recovery.json", self.rows)
        return recovered

    @contextmanager
    def running(self):
        original = self.wire.create
        probe = self

        def create(wire, **request):
            if (
                probe.inject_conflict
                and request["text"]["format"]["name"] == "DraftSynthesis"
            ):
                assert not probe.waiting.is_set()
                probe.waiting.set()
                assert probe.release.wait(10), "Status conflict was not exercised."
            return original(wire, **request)

        try:
            with (
                patch.object(self.wire, "create", create),
                observe_renewals(self.admin, self.output) as self.renewals,
            ):
                yield self
        finally:
            self.release.set()
            save(self.output, "status-read-recovery.json", self.rows)

    def verify(self):
        assert self.injected == self.inject_conflict
        assert sum(row["forced"] for row in self.rows) == int(self.inject_conflict)
        assert all("recovered_http" in row for row in self.rows)
        result = json.loads((self.output / "normal-result.json").read_text("utf-8"))
        assert result["task"]["request_id"] == self.identity
        assert result["task"]["state"] == "completed"
        assert result["model_stages"] == [
            "JointExtractionContent",
            "JointSynthesisContent",
            "NewsEventDraft",
            "NewsEventReview",
            "DraftSynthesis",
            "DraftReview",
            "JointTranslationContent",
        ]
        with self.admin.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            params = dict(owner=self.owner, request=self.identity)
            events = (
                connection.execute(
                    text(
                        "SELECT request_id,action,state,occurred_at "
                        "FROM gmi.product_job_events "
                        "WHERE owner_user_id=:owner AND request_id=:request "
                        "ORDER BY occurred_at,event_id"
                    ),
                    params,
                )
                .mappings()
                .all()
            )
            job = (
                connection.execute(
                    text(
                        "SELECT request_id,state,fence,worker_id,lease_expires_at,"
                        "reservation_pending,closed_at FROM gmi.product_jobs "
                        "WHERE owner_user_id=:owner AND request_id=:request"
                    ),
                    params,
                )
                .mappings()
                .one()
            )

        def retained(row):
            return {
                key: value.isoformat()
                if isinstance(value, datetime)
                else str(value)
                if key == "request_id"
                else value
                for key, value in row.items()
            }

        job, events = retained(job), [retained(row) for row in events]
        save(self.output, "lease-readback.json", dict(job=job, events=events))
        assert not any(
            row["state"] in {"recovering", "expired", "cancelled", "failed"}
            for row in events
        )
        lease = verify_completed_lease(
            job, events, self.renewals, allow_one_unavailable=True
        )
        save(
            self.output,
            "status-recovery-final.json",
            dict(
                passed=True,
                injected_conflicts=int(self.inject_conflict),
                natural_conflicts=self.natural_failures,
                request_id=self.identity,
                claims=1,
                active_fence=1,
                terminal_fence=2,
                model_calls=7,
                lease=lease,
                events=events,
                zero_error_availability=False,
                production_changes=0,
                live_calls=0,
            ),
        )
