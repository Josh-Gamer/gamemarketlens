"""Commercial dispatch process-loss proof; synthetic isolated Linux only."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_queue_events import event_records
from tools.verification.product_queue_linux import Fixture
from tools.verification.product_queue_readback import capture, record


class UncertainCommercial(Fixture):
    def retain(self, name, value):
        with (self.directory / name).open("x", encoding="utf-8") as output:
            json.dump(value, output, indent=2)
            output.write("\n")

    def snapshot(self, request):
        result = capture(self.admin, [request], self.suffix)
        values = dict(o=self.owners[1], r=request)
        with self.admin.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            result["details"] = dict(
                c.execute(
                    text(
                        "SELECT execution_started_at::text,execution_deadline::text,"
                        "lease_expires_at::text,fence,worker_id IS NULL AS unowned,"
                        "command_content IS NULL AND quote_content IS NULL AND "
                        "credential_digest IS NULL AS input_purged,"
                        "convert_from(execution_checkpoint_content,'UTF8')::jsonb "
                        "AS checkpoint "
                        "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    values,
                )
                .mappings()
                .one()
            )
            result["commercial"] = [
                dict(row)
                for row in c.execute(
                    text(
                        "SELECT r.operation_id::text,r.revision,r.binding_sha256,"
                        "r.binding_sha256=encode(sha256(r.binding_content),'hex') "
                        "AS valid_binding,r.binding,r.receipt,"
                        "a.state AS allowance_state,a.dispatched_at::text,"
                        "r.snapshot_content IS NULL AS no_snapshot "
                        "FROM gmi.gamalytic_collection_records r "
                        "JOIN gmi.gamalytic_allowance_requests a USING(operation_id) "
                        "WHERE r.owner_user_id=:o AND r.attempt_id=:r "
                        "ORDER BY r.binding->>'phase',r.operation_id"
                    ),
                    values,
                ).mappings()
            ]
            result["seals"] = [
                dict(row)
                for row in c.execute(
                    text(
                        "SELECT phase,published_at::text,result_sha256,"
                        "result_content IS NOT NULL "
                        "AS sealed,result_sha256=encode(sha256(result_content),'hex') "
                        "AS valid_seal,convert_from(result_content,'UTF8')::jsonb "
                        "AS result FROM gmi.gamalytic_collection_phases "
                        "WHERE owner_user_id=:o AND attempt_id=:r ORDER BY phase"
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
        response = self.request("GET", path)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert self.request("GET", path, owner=0).status_code == 404
        assert (
            self.request(
                "GET", "/api/v1/research-products/" + str(request), owner=0
            ).status_code
            == 404
        )

    def wait_phase_expiry(self, request, frozen):
        phase = frozen["details"]["checkpoint"]["current"]
        assert phase["phase"] == "commercial_comparisons"
        started = time.monotonic()
        expired = False
        while time.monotonic() - started < 165:
            with self.admin.connect() as c:
                c.execute(text("SET TRANSACTION READ ONLY"))
                expired, product_valid = c.execute(
                    text(
                        "SELECT (convert_from(execution_checkpoint_content,'UTF8')"
                        "::jsonb#>>'{current,deadline_at}')::timestamptz"
                        "<=clock_timestamp(),execution_deadline>clock_timestamp() "
                        "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    dict(o=self.owners[1], r=request),
                ).one()
            assert product_valid
            if expired:
                break
            time.sleep(1)
        assert expired
        assert self.snapshot(request)[0] == frozen
        self.retain(
            "commercial-natural-expiry.json",
            dict(
                phase=phase,
                elapsed_seconds=time.monotonic() - started,
                natural_phase_expiry=True,
                product_deadline_still_valid=True,
                timestamps_modified=False,
            ),
        )

    def run_uncertain(
        self,
        *,
        pre_root=False,
        natural_expiry=False,
        unsealed_expiry=False,
        unstarted_expiry=False,
    ):
        assert not (pre_root and natural_expiry)
        assert not unsealed_expiry or natural_expiry
        assert not unstarted_expiry or (natural_expiry and not unsealed_expiry)
        sealed_expiry = natural_expiry and not (unsealed_expiry or unstarted_expiry)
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
        self.retain(
            "commercial-uncertain-request.json",
            dict(request=str(request), before=list(before)),
        )
        accepted = self.request("POST", GENERATE, body=body, request=request)
        assert accepted.status_code == 202
        assert accepted.json()["data"]["state"] == "queued"
        assert self.counts() == before
        self.stop()
        fault = "commercial_target_dispatched" if pre_root else "commercial_dispatched"
        self.start(
            "commercial_unstarted"
            if unstarted_expiry
            else "saved_commercial_comparisons"
            if sealed_expiry
            else fault
        )
        self.control(True)
        self.wait_event("checkpoint_committed")
        self.stop(kill=True)
        frozen, attempt = self.snapshot(request)
        self.retain("commercial-uncertain-after-kill.json", frozen)
        assert (attempt.original is None) == pre_root and attempt.result is None
        assert attempt.closed_at is None and not attempt.successful_report
        assert len(frozen["commercial"]) == (1 if pre_root or unstarted_expiry else 2)
        assert all(row["valid_binding"] for row in frozen["commercial"])
        assert sorted(row["receipt"]["state"] for row in frozen["commercial"]) == (
            ["settled"]
            if unstarted_expiry
            else ["settled", "settled"]
            if sealed_expiry
            else ["dispatched"]
            if pre_root
            else ["dispatched", "settled"]
        )
        assert sorted(row["allowance_state"] for row in frozen["commercial"]) == (
            ["finished"]
            if unstarted_expiry
            else ["finished", "finished"]
            if sealed_expiry
            else ["dispatched"]
            if pre_root
            else ["dispatched", "finished"]
        )
        assert sorted(row["sealed"] for row in frozen["seals"]) == (
            [True]
            if unstarted_expiry
            else [True, True]
            if sealed_expiry
            else [False]
            if pre_root
            else [False, True]
        )
        assert all(row["valid_seal"] for row in frozen["seals"] if row["sealed"])
        if natural_expiry:
            self.wait_phase_expiry(request, frozen)
        if not (sealed_expiry or unstarted_expiry):
            pending = next(
                row
                for row in frozen["commercial"]
                if row["receipt"]["state"] == "dispatched"
            )
            assert pending["no_snapshot"] and pending["dispatched_at"] is not None
        self.start()
        if attempt.original is not None:
            self.saved_read(attempt.original.report_id, request)
        states = []
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            state = self.state(request, 1)
            states.append(dict(state=state["state"], phase=state["phase"]))
            if state["state"] in {"completed", "partial", "failed", "expired"}:
                break
            time.sleep(1)
        settled, closed = self.snapshot(request)
        self.retain(
            "commercial-uncertain-terminal.json",
            dict(snapshot=settled, state=state, states=states),
        )
        readback = record(
            self.admin,
            [request],
            self.suffix,
            self.directory / "commercial-uncertain-readback.json",
        )
        assert state["state"] == "completed"
        assert closed.original is not None and closed.result is not None
        assert closed.successful_report and closed.spent_units == 139700
        if attempt.original is not None:
            assert closed.original == attempt.original
        assert settled["details"]["fence"] > frozen["details"]["fence"]
        assert len(settled["seals"]) == 2
        assert len(settled["commercial"]) == (1 if unstarted_expiry else 2)
        for prior in frozen["commercial"]:
            assert prior in settled["commercial"]
        if sealed_expiry:
            for key in ("commercial", "seals", "reports"):
                assert settled[key] == frozen[key]
            old = frozen["details"]["checkpoint"]
            new = settled["details"]["checkpoint"]
            assert new["completed"][: len(old["completed"])] == old["completed"]
            finished = new["completed"][len(old["completed"])]
            for key in ("phase", "started_at", "deadline_at"):
                assert finished[key] == old["current"][key]
            sealed = next(s for s in frozen["seals"] if s["phase"] == finished["phase"])
            completed_at = datetime.fromisoformat(finished["completed_at"])
            assert completed_at == datetime.fromisoformat(sealed["published_at"])
            assert completed_at < datetime.fromisoformat(finished["deadline_at"])
            assert (
                new["completed"][len(old["completed"]) + 1]["started_at"]
                > finished["deadline_at"]
            )
        elif unstarted_expiry:
            assert settled["commercial"] == frozen["commercial"]
            assert settled["reports"] == frozen["reports"]
            assert frozen["seals"][0] in settled["seals"]
            late = next(
                s for s in settled["seals"] if s["phase"] == "commercial_comparisons"
            )
            assert late["sealed"] and late["valid_seal"]
            assert late["result"]["version"] == "gamalytic-phase-result-v3"
            assert late["result"]["records"] == []
            old = frozen["details"]["checkpoint"]
            new = settled["details"]["checkpoint"]
            assert new["completed"][: len(old["completed"])] == old["completed"]
            finished = new["completed"][len(old["completed"])]
            for key in ("phase", "started_at", "deadline_at"):
                assert finished[key] == old["current"][key]
            assert finished["reference"]["content_sha256"] == late["result_sha256"]
            assert datetime.fromisoformat(
                finished["completed_at"]
            ) == datetime.fromisoformat(late["published_at"])
            assert datetime.fromisoformat(
                finished["completed_at"]
            ) >= datetime.fromisoformat(finished["deadline_at"])
        else:
            unknown = [
                row
                for row in settled["commercial"]
                if row["receipt"]["state"] == "dispatched"
            ]
            assert len(unknown) == 1 and unknown[0] == pending
            assert unknown[0]["receipt"]["spent_usd_nano"] is None
            assert unknown[0]["allowance_state"] == "dispatched"
            assert all(r["valid_binding"] for r in settled["commercial"])
            assert all(r["sealed"] and r["valid_seal"] for r in settled["seals"])
            for prior in frozen["seals"]:
                if prior["sealed"]:
                    assert prior in settled["seals"]
            expected_version = (
                "gamalytic-phase-result-v3"
                if unsealed_expiry
                else "gamalytic-phase-result-v2"
            )
            omissions = [
                s
                for s in settled["seals"]
                if s["result"]["version"] == expected_version
            ]
            assert len(omissions) == 1
            omitted = [
                r
                for r in omissions[0]["result"]["records"]
                if r["receipt"]["state"] == "dispatched"
            ]
            assert len(omitted) == 1 and omitted[0]["snapshot"] is None
            assert omitted[0]["receipt"]["spent_usd_nano"] is None
            if unsealed_expiry:
                old = frozen["details"]["checkpoint"]
                new = settled["details"]["checkpoint"]
                assert new["completed"][: len(old["completed"])] == old["completed"]
                finished = new["completed"][len(old["completed"])]
                for key in ("phase", "started_at", "deadline_at"):
                    assert finished[key] == old["current"][key]
                assert (
                    finished["reference"]["content_sha256"]
                    == omissions[0]["result_sha256"]
                )
                completed_at = datetime.fromisoformat(finished["completed_at"])
                assert completed_at == datetime.fromisoformat(
                    omissions[0]["published_at"]
                )
                assert completed_at >= datetime.fromisoformat(finished["deadline_at"])
                assert (
                    new["completed"][len(old["completed"]) + 1]["started_at"]
                    >= finished["completed_at"]
                )
                assert settled["reports"] == frozen["reports"]
        assert closed.original is not None
        assert state["report_id"] == closed.original.report_id
        assert closed.closed_at is not None and closed.dispatched
        assert closed.held_units == 0
        assert all(stage.state in {"settled", "cancelled"} for stage in closed.stages)
        assert settled["details"]["unowned"] and settled["details"]["input_purged"]
        for key in ("execution_started_at", "execution_deadline"):
            assert settled["details"][key] == frozen["details"][key]
        usage = DailyUsage.model_validate_json(json.dumps(settled["days"][0]["usage"]))
        assert usage.successful_reports == 1
        assert usage.paid_attempts == 1
        assert usage.reserved_attempts == usage.reserved_reports == 0
        assert usage.held_units == 0 and usage.spent_units == closed.spent_units
        assert settled["global_counts"] == [
            before[0] + closed.spent_units,
            0,
            0,
            before[3] + 1,
            before[4] + 1,
        ]
        if closed.original is not None:
            self.saved_read(closed.original.report_id, request)
        else:
            assert settled["reports"] == []
            assert (
                self.request(
                    "GET", "/api/v1/research-products/" + str(request), owner=0
                ).status_code
                == 404
            )
        replay = self.request("POST", GENERATE, body=body, request=request)
        assert replay.status_code == 200
        assert replay.json()["data"] == {
            key: value for key, value in state.items() if key != "reading_outcome"
        }
        time.sleep(5)
        assert self.state(request, 1) == state
        assert self.snapshot(request)[0] == settled
        self.stop()
        stages = self.observed_stages()
        expected_stages = [
            "JointExtractionContent",
            "JointSynthesisContent",
            "NewsEventDraft",
            "NewsEventReview",
            "DraftSynthesis",
            "DraftReview",
            "JointTranslationContent",
        ]
        assert stages == expected_stages, stages
        calls = [
            row["app"]
            for path in sorted(self.directory.glob("gmi-queue-app-*.log"))
            for row in event_records(path.read_text(encoding="utf-8"))
            if row["event"] == "commercial_source_boundary"
        ]
        assert calls == ([123456] if unstarted_expiry else [123456, 123457]), calls
        self.retain(
            "commercial-uncertain-result.json",
            dict(
                passed=True,
                request=str(request),
                readback=readback,
                model_boundaries=stages,
                commercial_source_calls=calls,
                retained_report=closed.original is not None,
                pre_root_dispatch_loss=pre_root,
                complete_success=closed.successful_report,
                independent_stage_continuation=True,
                unknown_supplier_requests=0 if sealed_expiry or unstarted_expiry else 1,
                untouched_expiry_verified=unstarted_expiry,
                unsealed_expiry_verified=unsealed_expiry,
                duplicate_dispatch=False,
                model_fee_unknown=False,
                natural_phase_expiry_verified=natural_expiry,
                product_expiry_verified=False,
                real_provider_calls=0,
                production_operations=0,
            ),
        )
        print(json.dumps(dict(commercial_uncertain="passed")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--suffix", required=True)
    parser.add_argument(
        "--cases",
        choices=(
            "commercial_uncertain",
            "commercial_target_uncertain",
            "commercial_phase_expired",
            "commercial_unsealed_expired",
            "commercial_unstarted_expired",
        ),
        required=True,
    )
    args = parser.parse_args()
    fixture = UncertainCommercial(args.suffix, args.fixture)
    try:
        fixture.run_uncertain(
            pre_root=args.cases == "commercial_target_uncertain",
            natural_expiry=args.cases
            in {
                "commercial_phase_expired",
                "commercial_unsealed_expired",
                "commercial_unstarted_expired",
            },
            unsealed_expiry=args.cases == "commercial_unsealed_expired",
            unstarted_expiry=args.cases == "commercial_unstarted_expired",
        )
    finally:
        fixture.stop()
        fixture.admin.dispose()
        fixture.operator.dispose()


if __name__ == "__main__":
    main()
