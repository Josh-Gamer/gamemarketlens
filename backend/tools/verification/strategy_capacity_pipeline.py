"""Actual C worker with large synthetic language and numeric evidence; no live IO."""

import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from hashlib import sha256
from threading import Event, Thread
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from sqlalchemy import text

from game_market_intel.research_reports.strategy_versions import parse_saved
from tests.unit.test_igdb_language_support import row as language_row
from tests.unit.test_strategy_capacity_candidates import proposed_draft
from tools.verification import commercial_product_pipeline as pipeline
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.capacity_sql_observation import observe_sql
from tools.verification.commercial_product_pipeline_fixture import (
    CommercialSources,
    activate_commercial,
)
from tools.verification.product_queue_load import LoadFixture
from tools.verification.strategy_capacity_lease import observe_renewals
from tools.verification.strategy_capacity_status import status_read_conflict


class CapacitySources(CommercialSources):
    def transport(self, stream):
        original = super().transport(stream)
        if stream != "igdb":
            return original

        async def language(request):
            response = await original.handle_async_request(request)
            if (
                request.url.host == "api.igdb.com"
                and b"language_supports.language" in request.content
            ):
                rows = response.json()
                for profile in rows:
                    relations = []
                    for index in range(192):
                        item = language_row(index)
                        item["game"] = profile["id"]
                        name = "語" * 70 + str(index)
                        item["language"].update(name=name, native_name=name)
                        relations.append(item)
                    profile["language_supports"] = relations
                return httpx.Response(200, json=rows)
            return response

        return httpx.MockTransport(language)


class CapacityWire(NewsWire):
    draft_mode = "numeric"

    def create(self, **request):
        response = super().create(**request)
        name = request["text"]["format"]["name"]
        if name == "DraftSynthesis":
            content = proposed_draft(json.loads(request["input"]), mode=self.draft_mode)
            response["output"][0]["content"][0]["text"] = content.model_dump_json()
        return response


def verify(
    resources,
    output,
    *,
    draft_mode="numeric",
    renewal_contention=False,
    status_contention=False,
):
    assert draft_mode in ("numeric", "schema")
    original_lifespan = pipeline.diagnostic_lifespan

    @asynccontextmanager
    async def diagnostic_lifespan(app):
        observer = SimpleNamespace(
            admin=resources[0],
            load_case="capacity",
            lock_samples=[],
            lock_observer_errors=[],
        )
        stop, ready = Event(), Event()
        thread = Thread(
            target=LoadFixture.observe_locks, args=(observer, stop, ready), daemon=True
        )
        thread.start()
        assert ready.wait(5)
        try:
            async with original_lifespan(app):
                yield
        finally:
            stop.set()
            thread.join(5)
            assert not thread.is_alive()
            pipeline.save(output, "lock-samples.json", observer.lock_samples)
            pipeline.save(output, "lock-errors.json", observer.lock_observer_errors)

    def activate(resources, *, countries):
        return activate_commercial(resources, countries=countries, expanded=True)

    with (
        patch.object(pipeline, "CommercialSources", CapacitySources),
        patch.object(pipeline, "NewsWire", CapacityWire),
        patch.object(CapacityWire, "draft_mode", draft_mode),
        patch.object(pipeline, "activate_commercial", activate),
        patch.object(pipeline, "diagnostic_lifespan", diagnostic_lifespan),
        observe_sql(output),
        status_read_conflict(
            resources[0], resources[-1][1], output, enabled=status_contention
        ),
        observe_renewals(resources[0], output, inject=renewal_contention) as renewals,
    ):
        try:
            pipeline.verify(resources, output, ("normal",), countries=True)
        finally:
            with resources[0].connect() as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                statement = text(
                    "SELECT request_id,state,fence,phase,report_id,"
                    "worker_id,lease_expires_at,execution_started_at,closed_at "
                    "FROM gmi.product_jobs ORDER BY accepted_at"
                )
                rows = connection.execute(statement).mappings().all()
                pipeline.save(output, "final-jobs.json", [dict(r) for r in rows])
                statement = text("SELECT state FROM gmi.daily_product_attempts")
                counts = connection.execute(statement).scalars().all()
                pipeline.save(output, "final-attempts.json", counts)
                events = (
                    connection.execute(
                        text(
                            "SELECT request_id,action,state,phase,reason "
                            "FROM gmi.product_job_events ORDER BY occurred_at,event_id"
                        )
                    )
                    .mappings()
                    .all()
                )
                pipeline.save(output, "final-events.json", [dict(r) for r in events])
                timings = (
                    connection.execute(
                        text(
                            "SELECT funcname,calls,total_time,self_time "
                            "FROM pg_stat_user_functions WHERE schemaname='gmi' "
                            "ORDER BY total_time DESC"
                        )
                    )
                    .mappings()
                    .all()
                )
                pipeline.save(
                    output, "function-timing.json", [dict(r) for r in timings]
                )
                connection.rollback()

    # Independently read the exact saved artifact and request after the worker,
    # owner-scoped HTTP reopening, no-store, replay and accounting checks complete.
    admin, *_rest, owners = resources
    receipt = json.loads((output / "normal-result.json").read_text(encoding="utf-8"))
    request = receipt["task"]["request_id"]
    if renewal_contention:
        assert any(r["forced"] and r["event"] == "unavailable" for r in renewals)
        accepted = [r for r in renewals if r["event"] == "returned" and r["accepted"]]
        assert accepted and all(r["fence"] == 1 for r in accepted)
        assert len({r["worker_id"] for r in renewals}) == 1
        confirmed = datetime.fromisoformat(accepted[0]["initial_expires_at"])
        for row in accepted:
            returned_at = datetime.fromisoformat(row["at"])
            renewed_until = datetime.fromisoformat(row["expires_at"])
            assert returned_at < confirmed < renewed_until
            confirmed = renewed_until
        events = json.loads((output / "final-events.json").read_text(encoding="utf-8"))
        actions = [e for e in events if e["request_id"] == request]
        assert sum(e["action"] == "claimed" for e in actions) == 1
        assert not any(e["state"] in {"recovering", "expired"} for e in actions)
        assert receipt["model_stages"] == [
            "JointExtractionContent",
            "JointSynthesisContent",
            "NewsEventDraft",
            "NewsEventReview",
            "DraftSynthesis",
            "DraftReview",
            "JointTranslationContent",
        ]
    with admin.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        execution = connection.scalar(
            text(
                "SELECT plan FROM gmi.automatic_research_plans "
                "WHERE owner_user_id=:owner AND attempt_id=:request"
            ),
            dict(owner=owners[1], request=request),
        )
        content, digest = connection.execute(
            text(
                "SELECT a.content,a.sha256 FROM gmi.strategy_artifacts a "
                "JOIN gmi.strategy_attempts s USING(owner_user_id,run_id) "
                "WHERE s.owner_user_id=:owner AND s.report_id=:report"
            ),
            dict(owner=owners[1], report=receipt["task"]["report_id"]),
        ).one()
        payload = bytes(content)
        assert sha256(payload).hexdigest() == digest
        assert execution["model_plan"]["version"] == "strategic-plan-v4"
        selected_language = execution["policy"]["language_profile"]
        assert selected_language == "igdb-language-profile-request-v1"
        saved = parse_saved(payload)
        saved.require_readable(datetime.now(UTC))
        assert saved.schema_version == "saved_strategic_research_v5"
        if draft_mode == "schema":
            assert len(payload) > 1_048_576
        assert not saved.artifact.partial
        assert len(saved.artifact.accepted) == 16
        base = saved.artifact.bundle.base
        assert len(base.language_profiles) == 2
        assert all(len(p.coverage.rows) == 192 for p in base.language_profiles)
        stages = receipt["attempt"]["stages"]
        assert all(
            s["state"] in ("settled", "no_evidence", "native_language") for s in stages
        )
        connection.rollback()
    result = dict(
        saved_bytes=len(payload),
        saved_sha256=digest,
        accepted_findings=16,
        language_subjects=2,
        language_rows_per_subject=192,
        model_plan_version=execution["model_plan"]["version"],
        real_calls=0,
        draft_mode=draft_mode,
        forced_renewal_contention=renewal_contention,
        actual_provider_tokens="not measured; simulated usage",
        production_adoption=False,
        browser_pdf=False,
        multiple_concurrent_workers=False,
    )
    (output / "capacity-readback.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
