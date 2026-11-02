"""Commercial successor process-death proof at both durable boundaries."""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.services import owned_commercial_phase as commercial
from game_market_intel.services.owned_commercial_phase import OwnedCommercialPhase
from tools.verification import product_queue_server as server
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.commercial_product_pipeline_fixture import CommercialSources
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_queue_events import event_records
from tools.verification.product_queue_linux import Fixture
from tools.verification.product_queue_readback import record

CASES = ("commercial_target", "commercial_comparisons")
AUTH_CASES = tuple(phase + "_auth" for phase in CASES)
FAULTS = (
    "none",
    "commercial_dispatched",
    "commercial_target_dispatched",
    "commercial_running_expired",
    "commercial_target_timeout",
    "commercial_unstarted",
    *(f"saved_{phase}" for phase in CASES),
)


def save(directory, name, value):
    (directory / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def serve(path, fault):
    assert fault in FAULTS

    class Sources(CommercialSources):
        def transport(self, stream):
            transport = super().transport(stream)

            async def observed(request):
                if stream == "gamalytic":
                    app = int(request.url.path.rsplit("/", 1)[-1])
                    server.emit("commercial_source_boundary", app=app)
                    if (
                        fault in {"commercial_dispatched", "commercial_running_expired"}
                        and app == 123457
                    ) or (
                        fault
                        in {"commercial_target_dispatched", "commercial_target_timeout"}
                        and app == 123456
                    ):
                        if fault not in {
                            "commercial_running_expired",
                            "commercial_target_timeout",
                        }:
                            server.emit("checkpoint_committed", checkpoint=fault)
                        await asyncio.sleep(120)
                        raise AssertionError("Unreleased commercial dispatch boundary.")
                return await transport.handle_async_request(request)

            return httpx.MockTransport(observed)

    execute = OwnedCommercialPhase.execute
    collect = commercial.collect_owned_gamalytic_phase

    async def late_collection_handoff(*args, **kwargs):
        result = await collect(*args, **kwargs)
        phase = result.binding.preview.phase
        if (
            fault == "commercial_running_expired"
            and phase.phase == "commercial_comparisons"
        ):
            # Known timeout has already been recorded. Simulate a delayed local
            # handoff while worker renewal stays live. No source, journal or
            # phase timeout is enlarged; the coordinator must detect expiry.
            server.emit("checkpoint_committed", checkpoint="live_source_handoff")
            remaining = (phase.deadline_at - datetime.now(UTC)).total_seconds()
            assert remaining > 0
            await asyncio.sleep(remaining + 0.05)
        elif (
            fault == "commercial_target_timeout" and phase.phase == "commercial_target"
        ):
            # Exercise ordinary target HTTP timeout plus delayed completion inside
            # its existing thirty-second reserve. No clocks or guards are changed.
            server.emit("checkpoint_committed", checkpoint="target_timeout_completion")
            remaining = (phase.deadline_at - datetime.now(UTC)).total_seconds() - 15
            assert remaining > 0
            await asyncio.sleep(remaining)
        return result

    async def pause_after_seal(self, claim, progress, **kwargs):
        current = progress.checkpoint.current
        if (
            fault == "commercial_unstarted"
            and current is not None
            and current.phase == "commercial_comparisons"
        ):
            server.emit("checkpoint_committed", checkpoint="untouched_commercial_phase")
            await asyncio.sleep(120)
            raise AssertionError("Unreleased untouched commercial boundary.")
        result = await execute(self, claim, progress, **kwargs)
        phase = result.binding.preview.phase.phase
        if fault == "saved_" + phase:
            server.emit("checkpoint_committed", checkpoint=phase)
            await asyncio.sleep(120)
            raise AssertionError("Unreleased commercial process-death boundary.")
        return result

    with (
        patch.object(server, "Sources", Sources),
        patch.object(server, "ProductWire", NewsWire),
        patch.object(
            commercial, "collect_owned_gamalytic_phase", late_collection_handoff
        ),
        patch.object(OwnedCommercialPhase, "execute", pause_after_seal),
    ):
        server.serve(path, "none")


class CommercialRestart(Fixture):
    def snapshot(self, request):
        parameters = dict(o=self.owners[1], r=request)
        with self.admin.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            job = dict(
                c.execute(
                    text(
                        "SELECT state,fence,execution_started_at::text,"
                        "execution_deadline::text,lease_expires_at::text,"
                        "convert_from(execution_checkpoint_content,'UTF8')::jsonb "
                        "AS checkpoint,command_content IS NULL AS input_purged "
                        "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    parameters,
                )
                .mappings()
                .one()
            )
            raw = c.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o AND attempt_id=:r"
                ),
                parameters,
            )
            rows = c.execute(
                text(
                    "SELECT phase,result_content,result_sha256 "
                    "FROM gmi.gamalytic_collection_phases "
                    "WHERE owner_user_id=:o AND attempt_id=:r ORDER BY phase"
                ),
                parameters,
            ).all()
            quota = c.execute(
                text(
                    "SELECT state,count(*) FROM gmi.gamalytic_allowance_requests "
                    "WHERE owner_user_id=:o AND attempt_id=:r GROUP BY state"
                ),
                parameters,
            ).all()
            active_reports = c.scalar(
                text(
                    "SELECT count(*) FROM gmi.automatic_reports "
                    "WHERE owner_user_id=:o AND lifecycle_state='active'"
                ),
                dict(o=self.owners[1]),
            )
        attempt = ProductAttempt.model_validate_json(json.dumps(raw))
        seals = {}
        for phase, content, digest in rows:
            assert content is not None
            result = GamalyticPhaseResult.model_validate_json(bytes(content))
            assert result.sha256 == digest and result.binding.attempt_id == request
            assert result.binding.preview.phase.phase == phase
            seals[phase] = dict(
                sha256=digest,
                result=result.model_dump(mode="json"),
                snapshots=len(result.snapshots),
            )
        return dict(
            job=job,
            attempt=raw,
            seals=seals,
            quota=dict(quota),
            active_reports=active_reports,
            counts=list(self.counts()),
        ), attempt

    def saved_read(self, report):
        path = "/api/v1/reports/" + report
        for endpoint in (path, path + "/strategy", path + "/news"):
            own = self.request("GET", endpoint)
            assert own.status_code == 200
            assert own.headers["cache-control"] == "no-store"
            if endpoint.endswith("/strategy"):
                assert own.json()["data"]["analysis"] is not None
            assert self.request("GET", endpoint, owner=0).status_code == 404

    def run_saved(self, phase, *, fresh_auth=False):
        assert phase in CASES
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
        save(
            self.directory,
            "commercial-request.json",
            dict(request=str(request), phase=phase, before=list(before)),
        )
        accepted = self.request("POST", GENERATE, body=body, request=request)
        assert accepted.status_code == 202
        assert accepted.json()["data"]["state"] == "queued"
        assert self.counts() == before
        self.stop()
        self.start("saved_" + phase)
        self.control(True)
        self.wait_event("checkpoint_committed")
        self.control(False)
        self.stop(kill=True)
        frozen, attempt = self.snapshot(request)
        save(self.directory, "commercial-after-kill.json", frozen)
        expected = {"commercial_target"} if phase == "commercial_target" else set(CASES)
        assert set(frozen["seals"]) == expected
        assert frozen["job"]["checkpoint"]["current"]["phase"] == phase
        assert attempt.closed_at is None and attempt.result is None
        assert not attempt.successful_report
        assert (attempt.original is None) == (phase == "commercial_target")
        assert frozen["quota"] == {"finished": len(expected)}
        assert frozen["active_reports"] == (0 if attempt.original is None else 1)
        # Let the real lease expire; do not advance database timestamps.
        started = time.monotonic()
        expired = False
        while time.monotonic() - started < 35:
            with self.admin.connect() as c:
                expired = c.scalar(
                    text(
                        "SELECT lease_expires_at<=clock_timestamp() "
                        "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    dict(o=self.owners[1], r=request),
                )
            if expired:
                break
            time.sleep(0.5)
        assert expired is True
        waited = time.monotonic() - started
        after_death, _ = self.snapshot(request)
        assert after_death == frozen
        if fresh_auth:
            # Synthetic session revocation only. No job/source clock or saved
            # result is modified; the normal endpoint must bind the fresh session.
            with self.admin.begin() as c:
                old_session = c.scalar(
                    text(
                        "SELECT session_id FROM gmi.product_jobs "
                        "WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    dict(o=self.owners[1], r=request),
                )
                c.execute(
                    text(
                        "UPDATE gmi.application_sessions "
                        "SET revoked_at=clock_timestamp() WHERE session_id=:s"
                    ),
                    dict(s=old_session),
                )
        self.start()
        self.control(True)
        if fresh_auth:
            denied = self.request("GET", "/api/v1/research-products/" + str(request))
            assert denied.status_code == 401
            self.headers[1] = self.reauth_headers
            self.reauthenticate(request, 1)
        states = []
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            final = self.state(request, 1)
            states.append((final["state"], final["phase"]))
            if final["state"] in {"completed", "partial", "failed", "expired"}:
                break
            time.sleep(0.5)
        readback = record(
            self.admin,
            [request],
            self.suffix,
            self.directory / "commercial-readback.json",
        )
        settled, completed = self.snapshot(request)
        save(self.directory, "commercial-after-restart.json", settled)
        save(self.directory, "commercial-states.json", states)
        assert final["state"] == "completed", states
        assert completed.successful_report and completed.closed_at is not None
        assert completed.original is not None
        assert completed.held_units == 0 and settled["counts"][1:3] == [0, 0]
        assert settled["counts"][3:] == [before[3] + 1, before[4] + 1]
        assert settled["active_reports"] == 1
        assert set(settled["seals"]) == set(CASES)
        assert settled["quota"] == {"finished": 2}
        assert all(seal["snapshots"] == 1 for seal in settled["seals"].values())
        for key, seal in frozen["seals"].items():
            assert settled["seals"][key] == seal
        if attempt.original is not None:
            assert completed.original == attempt.original
        for key in ("execution_started_at", "execution_deadline"):
            assert settled["job"][key] == frozen["job"][key]
        assert settled["job"]["fence"] > frozen["job"]["fence"]
        assert settled["job"]["input_purged"]
        if fresh_auth:
            with self.admin.connect() as c:
                c.execute(text("SET TRANSACTION READ ONLY"))
                new_session = c.scalar(
                    text(
                        "SELECT session_id FROM gmi.product_jobs "
                        "WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    dict(o=self.owners[1], r=request),
                )
                actions = list(
                    c.scalars(
                        text(
                            "SELECT action FROM gmi.product_job_events "
                            "WHERE owner_user_id=:o AND request_id=:r ORDER BY revision"
                        ),
                        dict(o=self.owners[1], r=request),
                    )
                )
            assert new_session != old_session
            assert actions.count("reauthorized") == 1
            assert actions.count("completed") == 1
            assert "awaiting_auth" in actions
            save(self.directory, "commercial-auth-events.json", dict(actions=actions))
        self.saved_read(completed.original.report_id)
        private = self.request(
            "GET", "/api/v1/research-products/" + str(request), owner=0
        )
        assert private.status_code == 404
        replay = self.request("POST", GENERATE, body=body, request=request)
        assert replay.status_code == 200
        assert replay.json()["data"] == {
            key: value for key, value in final.items() if key != "reading_outcome"
        }
        assert self.state(request, 1) == final
        assert list(self.counts()) == settled["counts"]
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
        ], stages
        calls = [
            row["app"]
            for path in sorted(self.directory.glob("gmi-queue-app-*.log"))
            for row in event_records(path.read_text(encoding="utf-8"))
            if row["event"] == "commercial_source_boundary"
        ]
        assert calls == [123456, 123457], calls
        result = dict(
            request=str(request),
            phase=phase,
            before=list(before),
            saved=frozen,
            settled=settled,
            readback=readback,
            states=states,
            model_boundaries=stages,
            commercial_source_calls=calls,
            natural_lease_wait_seconds=waited,
            os_kill=True,
            resumed=True,
            fresh_reauthentication=fresh_auth,
            original_deadlines_preserved=True,
            duplicate_dispatch=False,
            live_calls=0,
            production_operations=0,
            in_flight_unknown_or_deadline_expiry_verified=False,
        )
        save(self.directory, "commercial-restart-result.json", result)
        print(json.dumps(dict(commercial_restart="passed", phase=phase)), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--fault", choices=FAULTS, default="none")
    parser.add_argument("--suffix")
    parser.add_argument("--cases", choices=(*CASES, *AUTH_CASES))
    args = parser.parse_args()
    if args.suffix is None:
        assert args.cases is None
        serve(args.fixture, args.fault)
        return
    assert args.cases in (*CASES, *AUTH_CASES) and args.fault == "none"
    fixture = CommercialRestart(args.suffix, args.fixture)
    try:
        fixture.run_saved(
            args.cases.removesuffix("_auth"), fresh_auth=args.cases in AUTH_CASES
        )
    finally:
        fixture.stop()
        fixture.admin.dispose()
        fixture.operator.dispose()


if __name__ == "__main__":
    main()
