"""Native post-C strategy roles, sealed readback and partial-result isolation.

Only the transport is synthetic. Application UoWs, shared model admission,
publication guards, saved readers and daily accounting use the candidate SQL.
"""

import asyncio
import json
from hashlib import sha256
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.daily_product_usage import (
    DailyUsage,
    ProductAttempt,
    ProductExecutionBinding,
)
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.services.owned_competition_collection import CollectedCompetition
from game_market_intel.services.owned_competition_models import OwnedCompetitionModels
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tests.unit.test_strategy_news_generation import Responses
from tests.unit.test_strategy_provider import Ledger, Transport
from tools.verification.c_news_model_cost_cases import COST
from tools.verification.c_news_reservation_cases import no_wait
from tools.verification.c_phase_handoff_cases import ACCOUNTING
from tools.verification.product_job_terminal_cases import write_fixture
from tools.verification.strategy_fixtures import request_for


def verify(c, p, captured, factory, quote, *, reviewed):
    before = c.execute(ACCOUNTING, p).one()
    cost = c.execute(COST, p).one()
    results = []
    for partial in (False, True) if reviewed else (False,):
        assert c.scalar(
            text("SELECT gmi.renew_product_job(:owner,:request,:worker,:fence)"), p
        )
        with c.begin_nested() as case:
            # Root generation is a typed stored fixture, not a provider proof.
            # Bind its settled stages only for this completion case; unrelated
            # recovery cases must not mistake these for actual root executions.
            root = ProductAttempt.model_validate_json(json.dumps(before[0]))
            operation_id = uuid4()
            stages = list(root.stages)
            for position, name in enumerate(("extraction", "synthesis")):
                stage = stages[position]
                execution = ProductExecutionBinding(
                    kind="research",
                    request=ModelRequestBinding(
                        operation_id=operation_id,
                        stage=name,
                        model=stage.cost_policy.model,
                        request_sha256=sha256(
                            ("synthetic-root:" + name).encode()
                        ).hexdigest(),
                    ),
                )
                assert stage.dispatched_at is not None
                stages[position] = stage.model_copy(
                    update={
                        "execution": execution,
                        "claimed_at": stage.dispatched_at,
                    }
                )
            root = ProductAttempt.model_validate(
                {**root.model_dump(), "stages": tuple(stages)}
            )
            write_fixture(c, p, root)
            case_before = c.execute(ACCOUNTING, p).one()
            client = Transport(Ledger())
            client.fake = Responses(invalid_news=partial)
            original_create = client.create
            calls = []

            def create(**request):
                stage = (
                    "extraction"
                    if request["text"]["format"]["name"] == "DraftSynthesis"
                    else "synthesis"
                )
                # Independent SQL confirms dispatch committed before transport.
                stored = c.execute(
                    text(
                        "SELECT synthesis_state,review_state "
                        "FROM gmi.strategy_attempts "
                        "WHERE owner_user_id=:owner AND run_id=:run"
                    ),
                    p | dict(run=captured.run_id),
                ).one()
                assert stored[0 if stage == "extraction" else 1] == "dispatched"
                calls.append(stage)
                client.ledger.events.append("dispatch:" + stage)
                response = original_create(**request)
                response["metadata"] = request["metadata"]
                return response

            client.create = create
            client.closed = False
            client.close = lambda: setattr(client, "closed", True)
            context = ProductExecutionContext(
                p["owner"],
                captured.execution.attempt_id,
                captured.execution.request_sha256,
            )
            operation = ResearchCostOperation(
                captured.run_id,
                p["owner"],
                captured.execution.model_plan.cost,
                authorization=current_authorization(),
                execution=BoundModelExecution(
                    factory,
                    "strategy",
                    captured.run_id,
                    p["owner"],
                    current_authorization(),
                ),
                product=context,
            )
            now = (
                captured.bundle.base.scope.as_of
                if captured.bundle is not None
                else p["strategy_as_of"]
            )
            request = CompetitionRequest.model_validate(
                {
                    **request_for((captured.original_bytes,), now).model_dump(),
                    "maximum_comparisons": (
                        captured.execution.policy.maximum_comparisons
                    ),
                    "history_days": captured.execution.policy.history_days,
                }
            )
            models = OwnedCompetitionModels(
                factory,
                InlineResearchReportExecutor(),
                PostgresqlModelQueue(factory, wait=no_wait),
            )
            original_command = PostgresqlStrategyRepository.command
            refusals = []

            def guarded_command(repository, report_id, run_id, action, **kwargs):
                if action == "complete":
                    altered = json.loads(kwargs["payload"])
                    altered["artifact"]["bundle"]["news"]["request_sha256"] = "f" * 64
                    fees = c.execute(COST, p).one()
                    try:
                        with repository._session.begin_nested():
                            original_command(
                                repository,
                                report_id,
                                run_id,
                                action,
                                **(
                                    kwargs
                                    | {"payload": json.dumps(altered).encode("utf-8")}
                                ),
                            )
                    except DBAPIError as error:
                        assert error.orig.sqlstate == "P0001"
                        assert "Strategic news publication differs from custody" in str(
                            error.orig
                        )
                    else:
                        raise AssertionError("Changed embedded C evidence was accepted")
                    assert c.execute(COST, p).one() == fees
                    refusals.append("embedded news differs")
                return original_command(repository, report_id, run_id, action, **kwargs)

            if captured.collection is None:
                pending = models.execute_original(
                    operation,
                    captured.execution,
                    captured.target,
                    request,
                    client_factory=lambda: client,
                    quote=quote,
                )
            else:
                pending = models.execute(
                    captured.target.original_report_id,
                    operation,
                    request,
                    CollectedCompetition(captured.bundle, captured.collection),
                    client_factory=lambda: client,
                    execution=captured.execution,
                    target=captured.target,
                    quote=quote,
                )
            with patch.object(PostgresqlStrategyRepository, "command", guarded_command):
                result = asyncio.run(pending)
            assert refusals == ["embedded news differs"]
            assert calls == ["extraction", "synthesis"] and client.closed
            assert isinstance(result.saved, SavedSemanticResearch)
            assert result.saved.schema_version == "saved_strategic_research_v4"
            assert result.saved.artifact.partial is partial
            assert result.model_receipt.state == "completed"
            assert result.model_receipt.slot_released
            assert result.model_receipt.synthesis_spent == 440
            assert result.model_receipt.review_spent == 440
            view = OwnedStrategyService(factory).read(
                p["owner"], captured.target.original_report_id, run_id=captured.run_id
            )
            assert view.saved == result.saved
            assert view.saved_receipt == result.model_receipt
            assert view.original == captured.original_bytes
            assert len(calls) == 2  # Reopening does not redispatch.
            after = c.execute(ACCOUNTING, p).one()
            assert after[0]["original"] == before[0]["original"]
            assert after[0]["stages"][:4] == case_before[0]["stages"][:4]
            assert c.execute(COST, p).one() == (cost[0] + 880, cost[1], cost[2])
            from tools.verification.c_strategy_reference_cases import (
                verify as verify_reference,
            )

            results.append(verify_reference(c, p, captured.run_id, partial=partial))
            from tools.verification.c_strategy_handoff_cases import (
                verify as verify_handoff,
            )

            results.append(verify_handoff(c, p, factory, quote, partial=partial))
            completion = OwnedProductCompletionService(factory)
            translation_planned = captured.execution.translation_cost is not None
            native_original = False
            if translation_planned:
                from game_market_intel.research_reports.joint_report import (
                    JointReportExport,
                )
                from tools.verification.c_native_language_cases import (
                    verify as verify_native,
                )
                from tools.verification.c_translation_reference_cases import (
                    verify as verify_translation,
                )

                native_original = original_has_language(
                    JointReportExport.model_validate_json(captured.original_bytes),
                    "zh-CN",
                )
                selected = verify_native if native_original else verify_translation
                results.extend(selected(c, p, factory, context, quote, partial=partial))
            if partial or (translation_planned and not native_original):
                try:
                    completion.finish(context, "zh-CN" if translation_planned else None)
                except PersistenceConflictError:
                    pass
                else:
                    raise AssertionError(
                        "Excluded analysis or unfinished translation counted as success"
                    )
            else:
                completed = completion.finish(
                    context, "zh-CN" if translation_planned else None
                )
                assert completed.successful_report
            final = c.execute(ACCOUNTING, p).one()
            daily = DailyUsage.model_validate_json(json.dumps(final[1]))
            attempts = tuple(
                ProductAttempt.model_validate_json(json.dumps(row))
                for row in c.scalars(
                    text(
                        "SELECT state FROM gmi.daily_product_attempts "
                        "WHERE owner_user_id=:owner"
                    ),
                    p,
                )
            )
            assert daily == DailyUsage.from_attempts(p["owner"], daily.window, attempts)
            assert daily.successful_reports == int(
                not partial and (not translation_planned or native_original)
            )
            assert daily.paid_attempts == before[1]["paid_attempts"]
            assert c.execute(COST, p).one() == (cost[0] + 880, cost[1], cost[2])
            assert (
                OwnedStrategyService(factory)
                .read(
                    p["owner"],
                    captured.target.original_report_id,
                    run_id=captured.run_id,
                )
                .saved
                == result.saved
            )
            case.rollback()
        assert c.execute(ACCOUNTING, p).one() == before
        assert c.execute(COST, p).one() == cost
        results.append(
            f"native post-C strategy reviewed={reviewed} partial={partial}: "
            "two roles, sealed reopen, exact fees and success count"
        )
    return results
