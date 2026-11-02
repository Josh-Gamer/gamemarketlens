"""Natural source-window expiry in a live, renewing Linux worker; no providers."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from tools.verification.commercial_product_uncertain import UncertainCommercial
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_queue_events import event_records
from tools.verification.product_queue_readback import record


class RunningExpiry(UncertainCommercial):
    def run(self, *, target_timeout=False):
        self.start()
        self.control(False)
        for owner in (0, 1):
            response = self.request("GET", "/api/v1/session", owner=owner)
            assert response.status_code == 200
            self.headers[owner]["X-GMI-CSRF"] = response.json()["data"]["csrf_token"]
        with self.admin.connect() as connection:
            existing = tuple(
                connection.scalars(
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
        self.retain("running-expiry-request.json", dict(request=str(request)))
        accepted = self.request("POST", GENERATE, body=body, request=request)
        assert accepted.status_code == 202
        assert accepted.json()["data"]["state"] == "queued"
        assert self.counts() == before
        self.stop()
        self.start(
            "commercial_target_timeout"
            if target_timeout
            else "commercial_running_expired"
        )
        self.control(True)
        self.wait_event("checkpoint_committed")
        frozen, original = self.snapshot(request)
        self.retain("running-expiry-before.json", frozen)
        phase = frozen["details"]["checkpoint"]["current"]
        expected_phase = (
            "commercial_target" if target_timeout else "commercial_comparisons"
        )
        assert phase["phase"] == expected_phase
        assert (original.original is None) == target_timeout
        assert original.result is None
        assert not original.successful_report
        assert sorted(row["receipt"]["state"] for row in frozen["commercial"]) == (
            ["settled"] if target_timeout else ["settled", "settled"]
        )
        states = []
        until = time.monotonic() + 210
        while time.monotonic() < until:
            state = self.state(request, 1)
            states.append(dict(state=state["state"], phase=state["phase"]))
            if state["state"] in {"completed", "partial", "failed", "expired"}:
                break
            time.sleep(1)
        settled, closed = self.snapshot(request)
        self.retain(
            "running-expiry-terminal.json",
            dict(snapshot=settled, state=state, states=states),
        )
        readback = record(
            self.admin,
            [request],
            self.suffix,
            self.directory / "running-expiry-readback.json",
        )
        assert state["state"] == "completed"
        assert closed.original is not None and closed.result is not None
        if not target_timeout:
            assert closed.original == original.original
        assert closed.successful_report and closed.spent_units == 139700
        assert closed.held_units == 0 and closed.closed_at is not None
        assert all(stage.state in {"settled", "cancelled"} for stage in closed.stages)
        # Terminal closure deliberately advances the fence while clearing owner.
        assert frozen["details"]["fence"] == 1
        assert settled["details"]["fence"] == 2
        with self.admin.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            actions = list(
                connection.scalars(
                    text(
                        "SELECT action FROM gmi.product_job_events "
                        "WHERE owner_user_id=:o AND request_id=:r ORDER BY revision"
                    ),
                    dict(o=self.owners[1], r=request),
                )
            )
        self.retain("running-expiry-events.json", dict(actions=actions))
        assert actions.count("claimed") == actions.count("completed") == 1
        assert not {"recovering", "requeued", "awaiting_auth"}.intersection(actions)
        assert settled["details"]["unowned"] and settled["details"]["input_purged"]
        for key in ("execution_started_at", "execution_deadline"):
            assert settled["details"][key] == frozen["details"][key]
        if target_timeout:
            assert not frozen["reports"] and len(settled["reports"]) == 1
        else:
            assert settled["reports"] == frozen["reports"]
        assert len(settled["seals"]) == len(settled["commercial"]) == 2
        assert all(row["valid_binding"] for row in settled["commercial"])
        assert all(row["sealed"] and row["valid_seal"] for row in settled["seals"])
        if not target_timeout:
            target = next(
                s for s in frozen["seals"] if s["phase"] == "commercial_target"
            )
            assert target in settled["seals"]
        seal = next(s for s in settled["seals"] if s["phase"] == expected_phase)
        assert seal["result"]["version"] == (
            "gamalytic-phase-result-v1"
            if target_timeout
            else "gamalytic-phase-result-v3"
        )
        (raw_gap,) = seal["result"]["records"]
        gap = GamalyticCollectionRecord.model_validate_json(json.dumps(raw_gap))
        assert gap.snapshot is None and gap.receipt.state == "settled"
        assert gap.receipt.observation is None
        assert gap.receipt.spent_usd_nano == 0
        assert gap.receipt.dispatched_request_units == 1
        assert gap.allowance.state == "finished"
        new = settled["details"]["checkpoint"]["completed"]
        old = frozen["details"]["checkpoint"]["completed"]
        assert new[: len(old)] == old
        finished = new[len(old)]
        for key in ("phase", "started_at", "deadline_at"):
            assert finished[key] == phase[key]
        assert finished["reference"]["content_sha256"] == seal["result_sha256"]
        completed_at = datetime.fromisoformat(finished["completed_at"])
        phase_deadline = datetime.fromisoformat(phase["deadline_at"])
        if target_timeout:
            assert gap.binding.deadline_at < completed_at < phase_deadline
            assert (
                settled["details"]["checkpoint"]["inventory"]
                == frozen["details"]["checkpoint"]["inventory"]
            )
        else:
            assert completed_at >= phase_deadline
        assert datetime.fromisoformat(
            finished["completed_at"]
        ) == datetime.fromisoformat(seal["published_at"])
        usage = DailyUsage.model_validate_json(json.dumps(settled["days"][0]["usage"]))
        assert usage.successful_reports == usage.paid_attempts == 1
        assert (
            usage.reserved_attempts == usage.reserved_reports == usage.held_units == 0
        )
        assert usage.spent_units == closed.spent_units
        assert settled["global_counts"] == [
            before[0] + closed.spent_units,
            0,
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
        assert self.snapshot(request)[0] == settled
        self.stop()
        stages = self.observed_stages()
        assert stages == [
            "JointExtractionContent",
            "JointSynthesisContent",
            "NewsEventDraft",
            "NewsEventReview",
            "DraftSynthesis",
            "DraftReview",
            "JointTranslationContent",
        ]
        calls = [
            row["app"]
            for path in sorted(self.directory.glob("gmi-queue-app-*.log"))
            for row in event_records(path.read_text(encoding="utf-8"))
            if row["event"] == "commercial_source_boundary"
        ]
        assert calls == [123456, 123457]
        self.retain(
            "running-expiry-result.json",
            dict(
                passed=True,
                request=str(request),
                readback=readback,
                model_boundaries=stages,
                commercial_source_calls=calls,
                complete_success=closed.successful_report,
                executing_fence=1,
                terminal_revocation_fence=2,
                claims=actions.count("claimed"),
                prior_report_preserved=not target_timeout,
                natural_phase_expiry=not target_timeout,
                target_timeout_and_reserved_completion=target_timeout,
                delayed_known_collection_handoff=True,
                timestamps_modified=False,
                dispatched_timeout_acknowledged=True,
                unknown_fees_cleared=False,
                duplicate_dispatch=False,
                whole_product_expiry_verified=False,
                real_provider_calls=0,
                production_operations=0,
            ),
        )
        print(json.dumps(dict(running_expiry="passed")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--suffix", required=True)
    parser.add_argument(
        "--cases",
        choices=("commercial_running_expired", "commercial_target_timeout"),
        required=True,
    )
    args = parser.parse_args()
    fixture = RunningExpiry(args.suffix, args.fixture)
    try:
        fixture.run(target_timeout=args.cases == "commercial_target_timeout")
    finally:
        fixture.stop()
        fixture.admin.dispose()
        fixture.operator.dispose()


if __name__ == "__main__":
    main()
