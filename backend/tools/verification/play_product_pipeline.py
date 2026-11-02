"""Actual SC46 worker with explicit play profiles; synthetic sources/models only."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from hashlib import sha256
from unittest.mock import patch

import httpx
from sqlalchemy import text

from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
)
from game_market_intel.research_reports.strategy_versions import parse_saved
from tools.verification import commercial_product_pipeline as pipeline
from tools.verification.commercial_product_pipeline_fixture import activate_commercial
from tools.verification.strategy_capacity_pipeline import CapacitySources, CapacityWire


class PlaySources(CapacitySources):
    def transport(self, stream):
        original = super().transport(stream)
        if stream != "igdb":
            return original

        async def play(request):
            response = await original.handle_async_request(request)
            if (
                request.url.host == "api.igdb.com"
                and b"multiplayer_modes." in request.content
            ):
                rows = response.json()
                for profile in rows:
                    profile["multiplayer_modes"] = [
                        dict(
                            id=profile["id"] * 100 + index,
                            game=profile["id"],
                            platform=dict(id=index + 1, name=f"Platform {index}"),
                            offlinecoop=True,
                            onlinecoop=True,
                            offlinecoopmax=2,
                            offlinemax=4,
                            onlinecoopmax=8,
                            onlinemax=16,
                        )
                        for index in range(64)
                    ]
                return httpx.Response(200, json=rows)
            return response

        return httpx.MockTransport(play)


class PlayWire(CapacityWire):
    def create(self, **request):
        try:
            return self._create_play(**request)
        except Exception as error:
            import traceback

            print(
                json.dumps(
                    {
                        "synthetic_wire_error": type(error).__name__,
                        "frames": [
                            (f.name, f.lineno)
                            for f in traceback.extract_tb(error.__traceback__)
                        ],
                    }
                ),
                flush=True,
            )
            raise

    def _create_play(self, **request):
        response = super().create(**request)
        if request["text"]["format"]["name"] != "DraftSynthesis":
            return response
        visible = json.loads(request["input"])
        draft = json.loads(response["output"][0]["content"][0]["text"])
        facts = visible["numeric_catalog"]["facts"]
        print(
            json.dumps(
                dict(
                    synthetic_play_catalog=visible["numeric_catalog"]["version"],
                    facts=sum(bool(f.get("play_context")) for f in facts),
                    subjects=sorted(
                        {f["subject_id"] for f in facts if f.get("play_context")}
                    ),
                )
            ),
            flush=True,
        )
        assert visible["numeric_catalog"]["version"] == "semantic-numeric-catalog-v4"
        assert len([f for f in facts if f.get("play_context")]) == 512
        for index, subject in enumerate(("subject-0", "igdb-1951")):
            fact = next(
                f
                for f in facts
                if f["subject_id"] == subject
                and f["meaning"] == "offline_coop_player_ceiling"
                and f["play_context"]["source_index"] == 0
            )
            wording = (
                f"The source lists {fact['marker']}. "
                "Current service availability and demand remain unverified."
            )
            row = draft["findings"][index]
            row.update(
                section="core_experience_and_differentiation",
                supports=[fact["evidence_id"]],
                counterevidence=[],
                subject_ids=[subject],
            )
            for field in (
                "text",
                "rationale",
                "limitations",
                "condition",
                "validation_metric",
                "stop_condition",
            ):
                row[field] = dict(en=wording, zh_cn=wording, zh_tw=wording)
        response["output"][0]["content"][0]["text"] = json.dumps(draft)
        return response


def verify(resources, output):
    def activate(resources, *, countries):
        return activate_commercial(
            resources, countries=countries, expanded=True, play=True
        )

    with (
        patch.object(pipeline, "CommercialSources", PlaySources),
        patch.object(pipeline, "NewsWire", PlayWire),
        patch.object(pipeline, "activate_commercial", activate),
    ):
        pipeline.verify(resources, output, ("normal",), countries=True)

    receipt = json.loads((output / "normal-result.json").read_text(encoding="utf-8"))
    admin, *_rest, owners = resources
    parameters = dict(
        owner=owners[1],
        request=receipt["task"]["request_id"],
        report=receipt["task"]["report_id"],
    )
    with admin.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        execution = connection.scalar(
            text(
                "SELECT plan FROM gmi.automatic_research_plans "
                "WHERE owner_user_id=:owner AND attempt_id=:request"
            ),
            parameters,
        )
        content, digest = connection.execute(
            text(
                "SELECT a.content,a.sha256 FROM gmi.strategy_artifacts a "
                "JOIN gmi.strategy_attempts s USING(owner_user_id,run_id) "
                "WHERE s.owner_user_id=:owner AND s.report_id=:report"
            ),
            parameters,
        ).one()
        payload = bytes(content)
        assert sha256(payload).hexdigest() == digest
        saved = parse_saved(payload)
        saved.require_readable(datetime.now(UTC))
        assert execution["policy"]["version"] == "uniform-research-policy-v8"
        assert (
            execution["policy"]["language_profile"]
            == "igdb-language-profile-request-v2"
        )
        assert execution["model_plan"]["version"] == "strategic-plan-v4"
        assert not saved.artifact.partial and len(saved.artifact.accepted) == 16
        base = saved.artifact.bundle.base
        assert len(base.language_profiles) == 2
        for profile in base.language_profiles:
            assert profile.request.version == "igdb-language-profile-request-v2"
            assert len(profile.coverage.rows) == 192
            assert profile.multiplayer is not None
            assert len(profile.multiplayer.rows) == 64
            assert not profile.multiplayer.omissions
            for index, row in enumerate(profile.multiplayer.rows):
                assert row.source_index == index and row.platform.id == index + 1
                assert row.features.offlinecoopmax == 2
                assert row.features.offlinemax == 4
                assert row.features.onlinecoopmax == 8
                assert row.features.onlinemax == 16
        catalog = build_numeric_catalog(
            saved.artifact.bundle, now=saved.artifact.bundle.scope.as_of
        )
        assert catalog.version == "semantic-numeric-catalog-v4"
        play = [fact for fact in catalog.facts if fact.play_context is not None]
        assert len(play) == 512
        # Verify both subjects actually reached accepted, reviewed output.
        for subject in ("subject-0", "igdb-1951"):
            assert any(
                f'"e-play-{subject}-' in row.model_dump_json()
                for row in saved.artifact.accepted
            )
        connection.rollback()
    (output / "synthetic-saved.json").write_bytes(payload)
    pipeline.save(
        output,
        "play-readback.json",
        dict(
            saved_bytes=len(payload),
            saved_sha256=digest,
            accepted_findings=16,
            language_subjects=2,
            language_rows_per_subject=192,
            play_rows_per_subject=64,
            play_numeric_facts=512,
            model_stages=receipt["model_stages"],
            real_calls=0,
            production_adoption=False,
            browser_pdf=False,
            process_restart=False,
            actual_provider_tokens="not measured; simulated usage",
        ),
    )
