"""Normal C worker with unavailable Steam About; synthetic providers only."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from hashlib import sha256
from unittest.mock import patch

from sqlalchemy import text

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_versions import parse_saved
from tools.verification import commercial_product_pipeline as pipeline
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.commercial_product_pipeline_fixture import (
    CommercialSources,
    activate_commercial,
)
from tools.verification.product_queue_readback import record

CASES = ("normal", "all-failed")


class OptionalStoreSources(CommercialSources):
    def __init__(self):
        super().__init__()
        self.store.case = "age"


class OptionalStoreWire(NewsWire):
    """Cite the bounded description only when it is actually permitted input."""

    def create(self, **request):
        response = super().create(**request)
        if request["text"]["format"]["name"] != "DraftSynthesis":
            return response
        visible = json.loads(request["input"])
        descriptions = [
            row
            for row in visible["evidence"]
            if row["original_fact_id"] == "gamalytic-description"
        ]
        if self.mode == "all-failed":
            assert not descriptions
            return response
        assert self.mode == "normal" and len(descriptions) == 2
        evidence = next(row for row in descriptions if row["subject_id"] == "subject-0")
        assert evidence["reading_extent"] == "bounded_excerpt"
        assert evidence["statement"] == "A fictional short product description."
        assert evidence["model_allowed"] is True
        draft = json.loads(response["output"][0]["content"][0]["text"])
        row = draft["findings"][0]
        row.update(
            section="product_positioning",
            subject_ids=[evidence["subject_id"]],
            supports=[evidence["evidence_id"]],
            counterevidence=[],
            confidence="limited",
            text=dict(
                en="The supplier provides a short product description.",
                zh_cn="供应商提供了简短产品描述。",
                zh_tw="供應商提供了簡短產品描述。",
            ),
            rationale=dict(
                en="This adds bounded context alongside retained independent evidence.",
                zh_cn="它为其他已保留的独立证据补充有限背景。",
                zh_tw="它為其他已保留的獨立證據補充有限背景。",
            ),
            limitations=dict(
                en="This is not full Steam About or independent player testimony.",
                zh_cn="这不是完整 Steam 商店介绍，也不是独立玩家证言。",
                zh_tw="這不是完整 Steam 商店介紹，也不是獨立玩家證言。",
            ),
        )
        response["output"][0]["content"][0]["text"] = json.dumps(draft)
        return response


def verify(resources, output):
    fixtures = []
    prepare = pipeline.prepare_queue

    def capture(*args, **kwargs):
        result = prepare(*args, **kwargs)
        fixtures.append(result[2])
        return result

    def activate(resources, *, countries):
        return activate_commercial(
            resources, countries=countries, expanded=True, play=True
        )

    with (
        patch.object(pipeline, "CommercialSources", OptionalStoreSources),
        patch.object(pipeline, "NewsWire", OptionalStoreWire),
        patch.object(pipeline, "activate_commercial", activate),
        patch.object(pipeline, "prepare_queue", capture),
    ):
        pipeline.verify(resources, output, CASES, countries=True)

    assert len(fixtures) == 1 and fixtures[0].store.arrivals == len(CASES)
    admin, *_rest, owners = resources
    requests, results = [], []
    for mode in CASES:
        receipt = json.loads((output / (mode + "-result.json")).read_text("utf-8"))
        identity = receipt["task"]["request_id"]
        requests.append(identity)
        parameters = dict(
            owner=owners[1], request=identity, report=receipt["task"]["report_id"]
        )
        with admin.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            original, original_digest = connection.execute(
                text(
                    "SELECT content,sha256 FROM gmi.automatic_report_artifacts "
                    "WHERE owner_user_id=:owner AND report_id=:report "
                    "AND artifact_kind='json'"
                ),
                parameters,
            ).one()
            content, digest = connection.execute(
                text(
                    "SELECT a.content,a.sha256 FROM gmi.strategy_artifacts a "
                    "JOIN gmi.strategy_attempts s USING(owner_user_id,run_id) "
                    "WHERE s.owner_user_id=:owner AND s.report_id=:report"
                ),
                parameters,
            ).one()
            connection.rollback()
        original_bytes, payload = bytes(original), bytes(content)
        assert sha256(original_bytes).hexdigest() == original_digest
        assert sha256(payload).hexdigest() == digest
        saved = JointReportExport.model_validate_json(original_bytes)
        store = next(row for row in saved.outcomes if row.stream == "steam_store")
        assert store.disposition == "missing" and store.reason == "age_gate"
        assert store.authorized_dispatch_count == 1
        assert saved.descriptor.steam_supplement is None
        assert saved.report.structured_facts
        assert all(f.stream != "steam_store" for f in saved.report.structured_facts)
        analysis = parse_saved(payload)
        analysis.require_readable(datetime.now(UTC))
        assert not analysis.artifact.partial
        assert len(analysis.artifact.accepted) == 2
        descriptions = [
            row
            for row in analysis.artifact.bundle.evidence
            if row.original_fact_id == "gamalytic-description"
        ]
        if mode == "normal":
            assert len(descriptions) == 2
            target = next(row for row in descriptions if row.subject_id == "subject-0")
            assert target.statement == "A fictional short product description."
            assert target.reading_extent == "bounded_excerpt"
            assert any(
                target.evidence_id in row.supports
                and row.section == "product_positioning"
                for row in analysis.artifact.accepted
            )
        else:
            assert not descriptions
            assert all(
                row.original_fact_id != "gamalytic-description"
                for row in analysis.artifact.bundle.evidence
            )
        (output / (mode + "-saved-original.json")).write_bytes(original_bytes)
        (output / (mode + "-saved-analysis.json")).write_bytes(payload)
        results.append(
            dict(
                mode=mode,
                report_id=parameters["report"],
                store_outcome=store.model_dump(mode="json"),
                original_sha256=original_digest,
                analysis_sha256=digest,
                structured_facts=len(saved.report.structured_facts),
                accepted_findings=len(analysis.artifact.accepted),
                short_descriptions=len(descriptions),
                model_stages=receipt["model_stages"],
            )
        )
    # This independently reads stored JSON and derives success from its model.
    from uuid import UUID

    record(
        admin,
        [UUID(value) for value in requests],
        str(admin.url.database).removeprefix("gmi_g16w_"),
        output / "independent-readback.json",
    )
    pipeline.save(
        output,
        "optional-store-readback.json",
        dict(
            cases=results,
            steam_about_requests=fixtures[0].store.arrivals,
            browser_supplement=False,
            real_calls=0,
            production_changes=0,
            browser_pdf=False,
            process_restart=False,
            scope="Age-gated About plus successful/failed commercial fallback.",
        ),
    )
