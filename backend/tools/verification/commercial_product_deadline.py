"""Natural whole-product expiry after real Linux death; synthetic providers only."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage
from tools.verification.commercial_product_uncertain import UncertainCommercial
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_queue_events import event_records
from tools.verification.product_queue_readback import record


class CommercialDeadline(UncertainCommercial):
    def start(self, fault="none", *, startup_wait=60):
        super().start(fault, startup_wait=startup_wait)

    def wait_deadline(self, request, frozen):
        started = time.monotonic()
        samples = []
        deadline = datetime.fromisoformat(frozen["details"]["execution_deadline"])
        with self.admin.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            now = c.scalar(text("SELECT clock_timestamp()"))
        remaining = (deadline - now).total_seconds()
        assert 0 < remaining < 3900, remaining
        print(
            json.dumps(
                dict(
                    event="waiting_for_original_product_deadline",
                    request=str(request),
                    deadline=deadline.isoformat(),
                    remaining_seconds=remaining,
                )
            ),
            flush=True,
        )
        cutoff = started + remaining + 15
        expired = False
        while time.monotonic() < cutoff:
            with self.admin.connect() as c:
                c.execute(text("SET TRANSACTION READ ONLY"))
                expired, remaining = c.execute(
                    text(
                        "SELECT execution_deadline<=clock_timestamp(),"
                        "extract(epoch FROM execution_deadline-clock_timestamp()) "
                        "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    dict(o=self.owners[1], r=request),
                ).one()
            sample = dict(
                elapsed_seconds=time.monotonic() - started,
                remaining_seconds=float(remaining),
            )
            samples.append(sample)
            print(json.dumps(dict(event="product_deadline_wait", **sample)), flush=True)
            if expired:
                break
            time.sleep(min(30, max(0.05, float(remaining))))
        assert expired
        assert self.snapshot(request)[0] == frozen
        self.retain(
            "whole-product-natural-expiry.json",
            dict(
                original_deadline=deadline.isoformat(),
                elapsed_seconds=time.monotonic() - started,
                samples=samples,
                timestamps_modified=False,
                budgets_modified=False,
                app_running_during_wait=False,
            ),
        )

    def run(self):
        self.start()
        self.control(False)
        for owner in (0, 1):
            session = self.request("GET", "/api/v1/session", owner=owner)
            assert session.status_code == 200
            self.headers[owner]["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
        with self.admin.connect() as c:
            existing = tuple(
                c.scalars(
                    text(
                        "SELECT report_id FROM gmi.automatic_reports "
                        "WHERE owner_user_id=:o AND lifecycle_state='active'"
                    ),
                    dict(o=self.owners[1]),
                )
            )
        for report in existing:
            assert (
                self.request("DELETE", "/api/v1/reports/" + report, body={}).status_code
                == 200
            )
        request = uuid4()
        body, before = self.select(1), self.counts()
        self.retain(
            "whole-product-request.json",
            dict(request=str(request), before=list(before)),
        )
        accepted = self.request("POST", GENERATE, body=body, request=request)
        assert accepted.status_code == 202
        assert accepted.json()["data"]["state"] == "queued"
        assert self.counts() == before
        self.stop()
        self.start("saved_commercial_comparisons")
        self.control(True)
        self.wait_event("checkpoint_committed")
        self.control(False)
        self.stop(kill=True)
        frozen, attempt = self.snapshot(request)
        self.retain("whole-product-after-kill.json", frozen)
        assert attempt.original is not None and attempt.result is None
        assert attempt.closed_at is None and attempt.dispatched
        assert not attempt.successful_report and attempt.held_units > 0
        assert all(s.state in {"planned", "settled"} for s in attempt.stages)
        assert len(frozen["commercial"]) == len(frozen["seals"]) == 2
        assert all(r["receipt"]["state"] == "settled" for r in frozen["commercial"])
        assert all(s["sealed"] and s["valid_seal"] for s in frozen["seals"])
        self.wait_deadline(request, frozen)

        # Ordinary startup maintenance owns expiry, even while claiming is off.
        # No direct terminal write, timestamp edit or shortened budget is used.
        self.start()
        cutoff = time.monotonic() + 90
        states = []
        while time.monotonic() < cutoff:
            settled, closed = self.snapshot(request)
            state = next(
                row for row in settled["jobs"] if row["request_id"] == str(request)
            )
            states.append(state["state"])
            if state["state"] in {"completed", "partial", "failed", "expired"}:
                break
            time.sleep(1)
        self.retain(
            "whole-product-terminal.json",
            dict(snapshot=settled, states=states),
        )
        readback = record(
            self.admin,
            [request],
            self.suffix,
            self.directory / "whole-product-readback.json",
        )
        assert state["state"] == "partial", states
        assert closed.closed_at is not None and closed.result is None
        assert closed.original == attempt.original and not closed.successful_report
        assert closed.expires_at == attempt.expires_at
        assert closed.execution_budget == attempt.execution_budget
        assert closed.spent_units == attempt.spent_units and closed.held_units == 0
        for old, new in zip(attempt.stages, closed.stages, strict=True):
            if old.state == "settled":
                assert new == old
            else:
                assert old.state == "planned" and new.state == "cancelled"
                assert new.actual_units is None and new.execution is None
        for key in ("commercial", "seals", "reports"):
            assert settled[key] == frozen[key]
        for key in ("execution_started_at", "execution_deadline"):
            assert settled["details"][key] == frozen["details"][key]
        assert settled["details"]["fence"] > frozen["details"]["fence"]
        assert settled["details"]["unowned"] and settled["details"]["input_purged"]
        usage = DailyUsage.model_validate_json(json.dumps(settled["days"][0]["usage"]))
        assert usage.paid_attempts == 1 and usage.successful_reports == 0
        assert usage.reserved_attempts == usage.reserved_reports == 0
        assert usage.spent_units == closed.spent_units and usage.held_units == 0
        assert settled["global_counts"] == [
            before[0] + closed.spent_units,
            0,
            0,
            before[3] + 1,
            # counts()[4] is the retained automatic plan, not a success counter.
            # The saved partial product keeps its one original plan for audit.
            before[4] + 1,
        ]
        # The untouched session naturally expired during the original product
        # window. Refusal must disclose no private state or dispatch another task.
        denied = self.request("GET", "/api/v1/research-products/" + str(request))
        assert denied.status_code == 401
        denied_replay = self.request("POST", GENERATE, body=body, request=request)
        assert denied_replay.status_code == 401
        time.sleep(5)
        assert self.snapshot(request)[0] == settled
        self.stop()
        stages = self.observed_stages()
        assert stages == ["JointExtractionContent", "JointSynthesisContent"], stages
        calls = [
            row["app"]
            for path in sorted(self.directory.glob("gmi-queue-app-*.log"))
            for row in event_records(path.read_text(encoding="utf-8"))
            if row["event"] == "commercial_source_boundary"
        ]
        assert calls == [123456, 123457], calls
        self.retain(
            "whole-product-result.json",
            dict(
                passed=True,
                request=str(request),
                readback=readback,
                model_boundaries=stages,
                commercial_source_calls=calls,
                natural_whole_product_expiry=True,
                os_kill=True,
                original_deadlines_preserved=True,
                saved_evidence_unchanged=True,
                attempts=1,
                complete_successes=0,
                spent_units=closed.spent_units,
                held_units=closed.held_units,
                duplicate_dispatch=False,
                expired_session_refused=True,
                fresh_session_saved_http_read_verified=False,
                real_provider_calls=0,
                production_operations=0,
            ),
        )
        print(json.dumps(dict(whole_product_expiry="passed")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--suffix", required=True)
    parser.add_argument(
        "--cases", choices=("commercial_product_expired",), required=True
    )
    args = parser.parse_args()
    fixture = CommercialDeadline(args.suffix, args.fixture)
    try:
        fixture.run()
    finally:
        fixture.stop()
        fixture.admin.dispose()
        fixture.operator.dispose()


if __name__ == "__main__":
    main()
