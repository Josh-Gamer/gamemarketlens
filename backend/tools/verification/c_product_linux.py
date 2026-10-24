"""SC43 saved-C restart proof on the existing isolated Linux queue harness."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import time
from pathlib import Path
from threading import Event
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.saved_news import SavedNewsOutcome
from game_market_intel.services.owned_news_phase import OwnedNewsPhase
from tools.verification import product_queue_server as server
from tools.verification.c_product_pipeline_fixture import NewsSources, NewsWire
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_queue_events import event_records
from tools.verification.product_queue_linux import Fixture
from tools.verification.product_queue_readback import record


def serve(path, fault):
    assert fault in {"none", "saved_news", "news_dispatched"}

    class Sources(NewsSources):
        def __init__(self):
            super().__init__()
            self.mode = "first-timeout"

        def transport(self, stream):
            transport = super().transport(stream)

            async def observed(request):
                if stream == "steam_news":
                    server.emit(
                        "news_source_boundary", app=int(request.url.params["appid"])
                    )
                return await transport.handle_async_request(request)

            return httpx.MockTransport(observed)

    class Wire(NewsWire):
        def create(self, **request):
            if (
                fault == "news_dispatched"
                and request["text"]["format"]["name"] == "NewsEventDraft"
            ):
                self._assert_database_available()
                server.emit("checkpoint_committed", checkpoint="news_model_dispatched")
                Event().wait(120)
                raise AssertionError("Unreleased in-flight C process-death boundary.")
            return super().create(**request)

    execute = OwnedNewsPhase.execute

    async def pause_after_save(self, *args, **kwargs):
        saved = await execute(self, *args, **kwargs)
        if fault == "saved_news":
            server.emit("checkpoint_committed", checkpoint="news")
            await asyncio.sleep(120)
            raise AssertionError("Unreleased saved-C process-death boundary.")
        return saved

    with (
        patch.object(server, "Sources", Sources),
        patch.object(server, "ProductWire", Wire),
        patch.object(OwnedNewsPhase, "execute", pause_after_save),
    ):
        server.serve(path, "none")


class SavedNewsRestart(Fixture):
    def snapshot(self, request):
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
                    dict(o=self.owners[1], r=request),
                )
                .mappings()
                .one()
            )
            raw = c.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o AND attempt_id=:r"
                ),
                dict(o=self.owners[1], r=request),
            )
            saved = bytes(
                c.scalar(
                    text(
                        "SELECT content FROM gmi.saved_news_outcomes "
                        "WHERE owner_user_id=:o AND attempt_id=:r"
                    ),
                    dict(o=self.owners[1], r=request),
                )
            )
        attempt = ProductAttempt.model_validate_json(json.dumps(raw))
        news = SavedNewsOutcome.model_validate_json(saved)
        assert news.original == attempt.original
        assert news.sha256 == hashlib.sha256(saved).hexdigest()
        assert news.outcome.kind == "reviewed"
        assert len(news.outcome.artifact.records) == 1
        assert news.collection[0].outcome.kind == "transport_failure"
        assert news.collection[0].outcome.reason == "news_timeout"
        result = dict(
            job=job,
            attempt=raw,
            news_sha256=news.sha256,
            original=attempt.original.model_dump(mode="json"),
            collection=[item.model_dump(mode="json") for item in news.collection],
            counts=list(self.counts()),
        )
        return result, attempt

    def saved_read(self, report, sha256):
        path = "/api/v1/reports/" + report
        assert self.request("GET", path).status_code == 200
        response = self.request("GET", path + "/news")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["data"]["news"]["saved_sha256"] == sha256
        assert self.request("GET", path + "/news", owner=0).status_code == 404

    def run_saved(self):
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
            response = self.request("DELETE", "/api/v1/reports/" + report, body={})
            assert response.status_code == 200
        request = uuid4()
        body, before = self.select(1), self.counts()
        accepted = self.request("POST", GENERATE, body=body, request=request)
        assert accepted.status_code == 202
        assert accepted.json()["data"]["state"] == "queued"
        assert self.counts() == before
        self.stop()
        self.start("saved_news")
        self.control(True)
        self.wait_event("checkpoint_committed")
        self.control(False)
        self.stop(kill=True)
        frozen, attempt = self.snapshot(request)
        assert frozen["job"]["checkpoint"]["completed"][-1]["phase"] == "news"
        assert attempt.closed_at is None and attempt.result is None
        assert not attempt.successful_report
        (self.directory / "news-after-kill.json").write_text(
            json.dumps(frozen, indent=2) + "\n", encoding="utf-8"
        )
        # Observe the actual lease clock; never modify timestamps or timeout limits.
        started = time.monotonic()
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
        self.start()
        self.saved_read(attempt.original.report_id, frozen["news_sha256"])
        self.control(True)
        states = []
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            final = self.state(request, 1)
            states.append((final["state"], final["phase"]))
            if final["state"] in {"completed", "partial", "failed", "expired"}:
                break
            time.sleep(0.5)
        readback = record(
            self.admin, [request], self.suffix, self.directory / "news-readback.json"
        )
        assert final["state"] == "completed", states
        settled, completed = self.snapshot(request)
        assert completed.successful_report and completed.closed_at is not None
        assert completed.held_units == 0 and settled["counts"][1:3] == [0, 0]
        assert settled["counts"][3:] == [before[3] + 1, before[4] + 1]
        for key in ("news_sha256", "original", "collection"):
            assert settled[key] == frozen[key]
        for key in ("execution_started_at", "execution_deadline"):
            assert settled["job"][key] == frozen["job"][key]
        assert settled["job"]["fence"] > frozen["job"]["fence"]
        assert settled["job"]["input_purged"]
        self.saved_read(completed.original.report_id, settled["news_sha256"])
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
        source_calls = [
            row["app"]
            for path in sorted(self.directory.glob("gmi-queue-app-*.log"))
            for row in event_records(path.read_text(encoding="utf-8"))
            if row["event"] == "news_source_boundary"
        ]
        assert len(source_calls) == len(set(source_calls)) == 2, source_calls
        result = dict(
            request=str(request),
            saved=frozen,
            settled=settled,
            readback=readback,
            states=states,
            model_boundaries=stages,
            news_source_calls=source_calls,
            natural_lease_wait_seconds=waited,
            os_kill=True,
            resumed=True,
            duplicate_dispatch=False,
            live_calls=0,
            production_operations=0,
            product_or_model_deadline_expiry_verified=False,
        )
        (self.directory / "news-restart-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(dict(saved_news_restart="passed", request=str(request))),
            flush=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument(
        "--fault", choices=("none", "saved_news", "news_dispatched"), default="none"
    )
    parser.add_argument("--suffix")
    parser.add_argument("--cases", choices=("news_saved",))
    args = parser.parse_args()
    if args.suffix is None:
        assert args.cases is None
        serve(args.fixture, args.fault)
        return
    assert args.cases == "news_saved" and args.fault == "none"
    fixture = SavedNewsRestart(args.suffix, args.fixture)
    try:
        fixture.run_saved()
    finally:
        fixture.stop()
        fixture.admin.dispose()
        fixture.operator.dispose()


if __name__ == "__main__":
    main()
