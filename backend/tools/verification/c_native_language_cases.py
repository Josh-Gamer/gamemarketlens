"""Native no-model language handoff over synthetic typed-price evidence."""

import json
from copy import deepcopy
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage
from game_market_intel.research_reports.joint_publication import joint_run_metadata
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from tests.unit.test_joint_game_evidence import MANIFEST, RUN, scope
from tests.unit.test_joint_source_matrix import run_fixture
from tools.verification.c_news_model_cost_cases import COST
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ
from tools.verification.c_strategy_reference_cases import VALIDATE, denied
from tools.verification.c_translation_handoff_cases import verify as verify_handoff
from tools.verification.c_translation_reference_cases import REFERENCE, TranslationWire
from tools.verification.joint_fixtures import JointFixtures


def fixture(source, artifacts):
    """Build a real typed-price original, not fabricated prose-language metadata."""

    def continuing(requested):
        original = scope(requested)
        return type(original).model_validate_json(
            original.model_copy(
                update={
                    "use_versions": tuple(
                        use.model_copy(update={"retention_until": None})
                        for use in original.use_versions
                    )
                }
            ).model_dump_json()
        )

    # New synthetic evidence uses the continuing permission from its creation.
    # No saved production report or historical finite permission is extended.
    with patch("tests.unit.test_joint_source_matrix.scope", side_effect=continuing):
        value, _, _ = run_fixture(JointFixtures(), ("itad",))
    assert isinstance(value, JointReportExport) and original_has_language(
        value, "zh-CN"
    )
    prepared = prepare_automatic_report_publication(
        AutomaticReportHistorySaveRequest(
            operation=value.descriptor.operation,
            rendered_markdown=value.markdown,
            json_export=value,
            run_metadata=joint_run_metadata(value),
            operation_metadata=JointOperationMetadata(
                run_id=RUN,
                manifest_id=MANIFEST,
                scope_sha256=value.descriptor.scope.sha256,
            ),
            regeneration_descriptor=value.descriptor,
        )
    )
    row = (
        source
        | json.loads(prepared.projection_json)
        | dict(
            generated_at=prepared.generated_at,
            scope_sha256=prepared.scope_sha256,
            regeneration_descriptor=json.loads(prepared.regeneration_descriptor_json),
        )
    )
    saved = []
    for artifact in artifacts:
        markdown = artifact["artifact_kind"] == "markdown"
        content = (
            prepared.report_markdown_bytes if markdown else prepared.report_json_bytes
        )
        digest = prepared.markdown_sha256 if markdown else prepared.json_sha256
        saved.append(
            artifact | dict(content=content, sha256=digest, byte_count=len(content))
        )
    return row, saved


def verify(c, p, factory, context, quote, *, partial):
    before = c.execute(ACCOUNTING, p).one()
    costs = c.execute(COST, p).one()
    with c.begin_nested() as point:
        report = before[0]["original"]["report_id"]
        reader = OwnedReportTranslationService(factory)
        client = TranslationWire("")
        original = reader.read_language(p["owner"], report, "zh-CN")
        assert original_has_language(original.report, "zh-CN")
        assert (
            reader.execute(
                p["owner"], report, client=client, language="zh-CN", mode="add"
            )
            == original
        )
        assert (
            client.requests == []
            and original.attempt is None
            and original.saved is None
        )
        completion = OwnedProductCompletionService(factory)
        sealed = completion.prepare_original_language(context, "zh-CN")
        assert sealed is not None and sealed.result is None
        assert completion.prepare_original_language(context, "zh-CN") == sealed
        stage = next(s for s in sealed.stages if s.stage == "language")
        assert stage.state == "native_language" and stage.actual_units is None
        assert stage.execution is None
        stamp = c.scalar(text("SELECT clock_timestamp()"))
        args = p | dict(patch="{}", at=stamp)
        reference = c.scalar(REFERENCE, args)
        assert reference == dict(
            kind="translation",
            report_id=report,
            content_sha256=before[0]["original"]["content_sha256"],
            operation_id=None,
        )
        for altered, reason in (
            (dict(kind="translation"), "product binding unavailable"),
            (dict(request_sha256="f" * 64), "frozen plan differs"),
            (dict(report_id="report-ffffffffffff"), "frozen plan differs"),
        ):
            denied(c, REFERENCE, args | dict(patch=json.dumps(altered)), reason)
        denied(
            c,
            REFERENCE,
            args | dict(at=stage.native_language.verified_at.replace(year=2000)),
            "receipt time differs",
        )
        current = json.loads(bytes(c.scalar(READ, p)))
        proposed = current | dict(
            completed=[
                *current["completed"],
                current["current"]
                | dict(completed_at=stamp.isoformat(), reference=reference),
            ],
            current=None,
        )
        for key, value in (
            ("operation_id", str(uuid4())),
            ("content_sha256", "f" * 64),
        ):
            changed = deepcopy(proposed)
            changed["completed"][-1]["reference"][key] = value
            denied(
                c,
                VALIDATE,
                p | dict(content=json.dumps(changed).encode()),
                "translation reference differs",
            )
        handoff = verify_handoff(c, p, factory, quote)
        if partial:
            try:
                completion.finish(context, "zh-CN")
            except PersistenceConflictError:
                pass
            else:
                raise AssertionError("Partial strategy counted full success")
        else:
            assert completion.finish(context, "zh-CN").successful_report
        state, usage, _ = c.execute(ACCOUNTING, p).one()
        assert DailyUsage.model_validate_json(
            json.dumps(usage)
        ).successful_reports == int(not partial)
        assert state["original"] == before[0]["original"]
        assert usage["paid_attempts"] == before[1]["paid_attempts"]
        assert c.execute(COST, p).one() == costs
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.daily_product_operations "
                    "WHERE owner_user_id=:owner AND attempt_id=:request "
                    "AND kind='translation'"
                ),
                p,
            )
            == 0
        )
        assert reader.read_language(p["owner"], report, "zh-CN") == original
        assert client.requests == []
        point.rollback()
    assert c.execute(ACCOUNTING, p).one() == before
    assert c.execute(COST, p).one() == costs
    return [
        handoff.replace("paid translation", "original-language"),
        f"native C original language strategy_partial={partial}: "
        "no model/fee operation, "
        "six changed references refused, saved reuse and canonical success decision",
    ]
