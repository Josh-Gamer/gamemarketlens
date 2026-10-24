"""SC43 in-flight C process-death and natural model-expiry proof, offline only."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_queue_events import event_records
from tools.verification.product_queue_linux import Fixture
from tools.verification.product_queue_readback import capture, record


class UncertainNews(Fixture):
    def retain(self, name, value):
        with (self.directory / name).open("x", encoding="utf-8") as output:
            json.dump(value, output, indent=2)
            output.write("\n")

    def snapshot(self, request):
        result = capture(self.admin, [request], self.suffix)
        with self.admin.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            values = dict(o=self.owners[1], r=request)
            details = dict(
                c.execute(
                    text(
                        "SELECT j.execution_started_at::text,"
                        "j.execution_deadline::text,j.lease_expires_at::text,"
                        "j.fence,j.worker_id IS NULL AS unowned,"
                        "j.command_content IS NULL AND j.quote_content IS NULL AND "
                        "j.credential_digest IS NULL AS input_purged,"
                        "q.deadline::text AS model_deadline,q.state AS model_state,"
                        "extract(epoch FROM(q.deadline-clock_timestamp())) "
                        "AS remaining,"
                        "n.operation_id::text,n.extraction_state,n.synthesis_state,"
                        "n.extraction_reserved,n.synthesis_reserved,"
                        "n.closed,n.slot_released "
                        "FROM gmi.product_jobs j JOIN gmi.news_model_operations n "
                        "ON n.owner_user_id=j.owner_user_id "
                        "AND n.attempt_id=j.request_id JOIN gmi.model_queue q "
                        "ON q.kind='news' AND q.operation_id=n.operation_id "
                        "WHERE j.owner_user_id=:o AND j.request_id=:r"
                    ),
                    values,
                )
                .mappings()
                .one()
            )
            details["remaining"] = float(details["remaining"])
            details["saved_news_count"] = c.scalar(
                text(
                    "SELECT count(*) FROM gmi.saved_news_outcomes "
                    "WHERE owner_user_id=:o AND attempt_id=:r"
                ),
                values,
            )
            result["details"] = details
            result["risk"] = [
                dict(row)
                for row in c.execute(
                    text(
                        "SELECT i.held_units,q.state,r.retained_unknown,"
                        "r.released_undispatched FROM gmi.model_risk_isolations i "
                        "JOIN gmi.model_queue q USING(kind,operation_id) "
                        "JOIN gmi.model_queue_recoveries r USING(kind,operation_id) "
                        "JOIN gmi.daily_product_operations o "
                        "ON o.kind=i.kind AND o.operation_id=i.operation_id "
                        "WHERE o.owner_user_id=:o AND o.attempt_id=:r "
                        "AND i.resolved_at IS NULL"
                    ),
                    values,
                ).mappings()
            ]
        result["global_counts"] = list(self.counts())
        raw = next(
            row["state"]
            for row in result["attempts"]
            if row["attempt_id"] == str(request)
        )
        return result, ProductAttempt.model_validate_json(json.dumps(raw))

    def saved_read(self, report, request):
        path = "/api/v1/reports/" + report
        for resource in (path, path + "/news"):
            response = self.request("GET", resource)
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
            if resource.endswith("/news"):
                assert response.json()["data"]["news"] is None
            assert self.request("GET", resource, owner=0).status_code == 404
        assert (
            self.request(
                "GET", "/api/v1/research-products/" + str(request), owner=0
            ).status_code
            == 404
        )

    def run_uncertain(self):
        self.start()
        self.control(False)
        for owner in (0, 1):
            response = self.request("GET", "/api/v1/session", owner=owner)
            assert response.status_code == 200
            self.headers[owner]["X-GMI-CSRF"] = response.json()["data"]["csrf_token"]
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
        response = self.request("POST", GENERATE, body=body, request=request)
        assert response.status_code == 202
        assert response.json()["data"]["state"] == "queued" and self.counts() == before
        self.retain(
            "uncertain-request.json", dict(request=str(request), before=list(before))
        )
        self.stop()
        self.start("news_dispatched")
        self.control(True)
        self.wait_event("checkpoint_committed")
        self.stop(kill=True)
        frozen, attempt = self.snapshot(request)
        self.retain("news-uncertain-after-kill.json", frozen)
        assert attempt.original is not None and attempt.result is None
        assert attempt.closed_at is None and not attempt.successful_report
        assert frozen["details"]["extraction_state"] == "dispatched"
        assert frozen["details"]["synthesis_state"] == "reserved"
        assert frozen["details"]["saved_news_count"] == 0
        self.start()
        states = []
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            state = self.state(request, 1)
            states.append(dict(state=state["state"], phase=state["phase"]))
            if state["state"] == "recovering":
                break
            assert state["state"] not in {"completed", "partial", "failed"}
            time.sleep(1)
        assert state["state"] == "recovering"
        self.saved_read(attempt.original.report_id, request)
        recovering, pending = self.snapshot(request)
        self.retain("news-uncertain-recovering.json", recovering)
        assert pending.original == attempt.original and pending.result is None
        assert (
            recovering["details"]["unowned"]
            and not recovering["details"]["input_purged"]
        )
        assert recovering["reports"] == frozen["reports"]
        remaining = recovering["details"]["remaining"]
        assert 0 < remaining <= 300
        # Wait for the real model permit. No SQL clock edits or cost overrides.
        started = time.monotonic()
        deadline = started + remaining + 45
        while time.monotonic() < deadline:
            state = self.state(request, 1)
            states.append(dict(state=state["state"], phase=state["phase"]))
            if state["state"] in {"completed", "partial", "failed", "expired"}:
                break
            assert state["state"] == "recovering"
            time.sleep(2)
        settled, closed = self.snapshot(request)
        self.retain(
            "news-uncertain-terminal.json",
            dict(snapshot=settled, state=state, states=states),
        )
        readback = record(
            self.admin,
            [request],
            self.suffix,
            self.directory / "news-uncertain-readback.json",
        )
        assert (
            state["state"] == "partial"
            and state["report_id"] == attempt.original.report_id
        )
        assert closed.original == attempt.original and closed.result is None
        assert closed.closed_at is not None and closed.closed_at < closed.expires_at
        assert not closed.successful_report and closed.dispatched
        stage = next(item for item in closed.stages if item.stage == "news_research")
        assert (
            stage.state == "unconfirmed"
            and closed.held_units == stage.reserved_units > 0
        )
        assert closed.spent_units == attempt.spent_units > 0
        remaining_stages = [
            item
            for item in closed.stages
            if item.stage
            in {"news_review", "strategic_synthesis", "strategic_review", "language"}
        ]
        assert len(remaining_stages) == 4
        assert all(item.state == "cancelled" for item in remaining_stages)
        details = settled["details"]
        assert details["closed"] and details["slot_released"] and details["unowned"]
        assert details["input_purged"] and details["model_state"] == "expired"
        assert (
            details["synthesis_state"] == "released"
            and details["saved_news_count"] == 0
        )
        for key in ("execution_started_at", "execution_deadline", "model_deadline"):
            assert details[key] == frozen["details"][key]
        assert settled["reports"] == frozen["reports"]
        usage = DailyUsage.model_validate_json(json.dumps(settled["days"][0]["usage"]))
        assert usage.successful_reports == 0 and usage.paid_attempts == 1
        assert usage.reserved_attempts == usage.reserved_reports == 0
        assert (
            usage.held_units == closed.held_units
            and usage.spent_units == closed.spent_units
        )
        assert settled["risk"] == [
            dict(
                held_units=closed.held_units,
                state="expired",
                retained_unknown=closed.held_units,
                released_undispatched=frozen["details"]["synthesis_reserved"],
            )
        ]
        assert settled["global_counts"] == [
            before[0] + closed.spent_units,
            closed.held_units,
            0,
            before[3] + 1,
            before[4] + 1,
        ]
        self.saved_read(closed.original.report_id, request)
        replay = self.request("POST", GENERATE, body=body, request=request)
        assert replay.status_code == 200
        assert replay.json()["data"] == {
            key: value for key, value in state.items() if key != "reading_outcome"
        }
        time.sleep(5)
        assert self.state(request, 1) == state
        assert list(self.counts()) == settled["global_counts"]
        self.stop()
        stages = self.observed_stages()
        assert stages == [
            "JointExtractionContent",
            "JointSynthesisContent",
            "NewsEventDraft",
        ]
        source_calls = [
            row["app"]
            for path in sorted(self.directory.glob("gmi-queue-app-*.log"))
            for row in event_records(path.read_text(encoding="utf-8"))
            if row["event"] == "news_source_boundary"
        ]
        assert len(source_calls) == len(set(source_calls)) == 2
        self.retain(
            "news-uncertain-result.json",
            dict(
                passed=True,
                request=str(request),
                readback=readback,
                recovery_observation_seconds=time.monotonic() - started,
                model_boundaries=stages,
                news_source_calls=source_calls,
                unknown_held_units=closed.held_units,
                known_spent_units=closed.spent_units,
                retained_report=True,
                complete_success=False,
                duplicate_dispatch=False,
                execution_released=True,
                live_calls=0,
                production_operations=0,
                full_product_deadline_expiry_verified=False,
            ),
        )
        print(
            json.dumps(dict(uncertain_news="passed", request=str(request))), flush=True
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--suffix", required=True)
    parser.add_argument("--cases", choices=("news_uncertain",), required=True)
    args = parser.parse_args()
    fixture = UncertainNews(args.suffix, args.fixture)
    try:
        fixture.run_uncertain()
    finally:
        fixture.stop()
        fixture.admin.dispose()
        fixture.operator.dispose()


if __name__ == "__main__":
    main()
