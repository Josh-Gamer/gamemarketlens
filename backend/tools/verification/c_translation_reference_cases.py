"""Rollback-only C translation through real service, SQL and completion owners."""

import json
from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.report_language import (
    missing_reader_translations,
)
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from tools.verification.c_news_model_cost_cases import COST
from tools.verification.c_news_reservation_cases import no_wait
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ, ROW
from tools.verification.c_strategy_reference_cases import VALIDATE, denied
from tools.verification.report_translation_execution_cases import Wire

REFERENCE = text(
    "SELECT gmi.product_job_translation_reference("
    "jsonb_populate_record(NULL::gmi.product_jobs,"
    "to_jsonb(j)||CAST(:patch AS jsonb)),:at) "
    "FROM gmi.product_jobs j WHERE j.owner_user_id=:owner AND j.request_id=:request"
)


class TranslationWire(Wire):
    def __init__(self, fault):
        super().__init__(None, fault)

    def create(self, **request):
        self.requests.append(request)
        assert request["text"]["format"]["name"] == "JointTranslationContent"
        response = self.response_content(request)
        response["metadata"] = request["metadata"]
        return response


def verify_reference(c, p, result):
    before = c.execute(ACCOUNTING, p).one()
    costs = c.execute(COST, p).one()
    job = c.scalar(ROW, p)
    stamp = c.scalar(text("SELECT clock_timestamp()"))
    args = p | dict(patch="{}", at=stamp)
    reference = c.scalar(REFERENCE, args)
    assert reference == dict(
        kind="translation",
        report_id=result.saved.binding.report_id,
        content_sha256=result.attempt.artifact_sha256,
        operation_id=str(result.attempt.attempt_id),
    )
    historical = c.scalar(
        REFERENCE,
        args | dict(patch=json.dumps(dict(session_deadline="2000-01-01T00:00:00Z"))),
    )
    assert historical == reference
    for patch, message in (
        (dict(owner_user_id=str(uuid4())), "product binding unavailable"),
        (dict(request_id=str(uuid4())), "product binding unavailable"),
        (dict(kind="translation"), "product binding unavailable"),
        (dict(report_id="report-ffffffffffff"), "saved completion"),
        (dict(request_sha256="f" * 64), "saved completion"),
    ):
        denied(c, REFERENCE, args | dict(patch=json.dumps(patch)), message)
    denied(
        c,
        REFERENCE,
        args | dict(at=result.attempt.created_at - timedelta(microseconds=1)),
        "saved completion",
    )
    checkpoint = json.loads(bytes(c.scalar(READ, p)))
    assert checkpoint["current"]["phase"] == "translation"
    candidate = checkpoint | dict(
        completed=[
            *checkpoint["completed"],
            checkpoint["current"]
            | dict(completed_at=stamp.isoformat(), reference=reference),
        ],
        current=None,
    )
    typed = ProductJobCheckpoint.model_validate_json(json.dumps(candidate))
    assert typed.next_phase is None
    assert c.scalar(VALIDATE, p | dict(content=typed.model_dump_json().encode())) == (
        typed.model_dump(mode="json")
    )
    for field, value in (
        ("content_sha256", "f" * 64),
        ("operation_id", str(uuid4())),
        ("operation_id", None),
    ):
        altered = deepcopy(candidate)
        altered["completed"][-1]["reference"][field] = value
        denied(
            c,
            VALIDATE,
            p | dict(content=json.dumps(altered).encode()),
            "translation reference differs",
        )
    assert c.execute(ACCOUNTING, p).one() == before
    assert c.execute(COST, p).one() == costs
    assert c.scalar(ROW, p) == job


def verify(c, p, factory, context, quote, *, partial):
    before = c.execute(ACCOUNTING, p).one()
    costs = c.execute(COST, p).one()
    results = []
    report_id = before[0]["original"]["report_id"]
    for fault in ("", "correspondence"):
        with c.begin_nested() as point:
            assert c.scalar(
                text("SELECT gmi.renew_product_job(:owner,:request,:worker,:fence)"), p
            )
            service = OwnedReportTranslationService(
                factory,
                queue=PostgresqlModelQueue(factory, wait=no_wait),
                execution_factory=lambda operation, owner, proof: BoundModelExecution(
                    factory, "translation", operation, owner, proof
                ),
            )
            original = service.read_language(p["owner"], report_id, "zh-CN")
            client = TranslationWire(fault)
            result = service.execute(
                p["owner"], report_id, client=client, language="zh-CN", mode="add"
            )
            assert len(client.requests) == 1
            assert result.original == original.original
            assert result.saved is not None and result.attempt.progress == "completed"
            assert (
                c.scalar(
                    text(
                        "SELECT slot_released FROM gmi.report_translation_attempts "
                        "WHERE owner_user_id=:owner AND attempt_id=:operation"
                    ),
                    p | dict(operation=result.attempt.attempt_id),
                )
                is True
            )
            missing = tuple(
                unit
                for unit in missing_reader_translations(
                    result.saved.presentation,
                    result.report.report.structured_facts,
                    result.report.report.report_claims,
                    result.report.critic_evidence,
                )
                if unit.model_eligible
            )
            assert bool(missing) is bool(fault)
            assert service.read_language(p["owner"], report_id, "zh-CN") == result
            verify_reference(c, p, result)
            from tools.verification.c_translation_handoff_cases import (
                verify as verify_handoff,
            )

            results.append(verify_handoff(c, p, factory, quote))
            current = ProductAttempt.model_validate_json(
                json.dumps(c.execute(ACCOUNTING, p).one()[0])
            )
            stage = next(s for s in current.stages if s.stage == "language")
            spent = result.attempt.settled_usd_nano
            assert stage.state == "settled" and stage.actual_units == spent > 0
            assert stage.execution.request.operation_id == result.attempt.attempt_id
            assert c.execute(COST, p).one() == (costs[0] + spent, costs[1], costs[2])
            completion = OwnedProductCompletionService(factory)
            if partial or fault:
                try:
                    completion.finish(context, "zh-CN")
                except PersistenceConflictError:
                    pass
                else:
                    raise AssertionError(
                        "Excluded analysis/translation counted success"
                    )
            else:
                assert completion.finish(context, "zh-CN").successful_report
            state, usage, _ = c.execute(ACCOUNTING, p).one()
            daily = DailyUsage.model_validate_json(json.dumps(usage))
            assert daily.successful_reports == int(not partial and not fault)
            assert daily.paid_attempts == before[1]["paid_attempts"]
            assert state["original"] == before[0]["original"]
            assert service.read_language(p["owner"], report_id, "zh-CN") == result
            assert len(client.requests) == 1
            results.append(
                f"native C paid translation strategy_partial={partial} "
                f"translation_partial={bool(fault)}: saved binding, nine refusals, "
                "unchanged root, exact metered fee, canonical success decision"
            )
            point.rollback()
        assert c.execute(ACCOUNTING, p).one() == before
        assert c.execute(COST, p).one() == costs
    return results
