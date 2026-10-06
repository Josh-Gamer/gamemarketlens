"""Real service completion hooks with synthetic missing-usage terminal responses."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
    TranslationExecutionFailed,
)
from game_market_intel.services.owned_strategy import (
    OwnedStrategyService,
    StrategyExecutionFailed,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)


class TerminalWire:
    def __init__(self):
        self.requests = []

    @property
    def responses(self):
        return self

    def parse(self, **_request):
        raise AssertionError("Unaccounted model transport was used.")

    def create(self, **request):
        self.requests.append(request)
        assert request["store"] is True
        return {
            "id": "resp_service_"
            + request["metadata"]["gml_operation_id"].replace("-", ""),
            "model": request["model"],
            "status": "completed",
            "metadata": request["metadata"],
            "usage": None,
        }


def verify(resources, uow, proof, original, translation_policy, plan, request, prior):
    admin, runtime, *_ = resources
    owner = proof.owner
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            dict(p=translation_policy.model_dump_json()),
        )
        assert c.scalar(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
            dict(o=owner, p=plan.model_dump_json()),
        )
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))

    def execution_factory(kind):
        return lambda identifier, target, authorization: BoundModelExecution(
            uow, kind, identifier, target, authorization
        )

    translation = OwnedReportTranslationService(
        uow, execution_factory=execution_factory("translation")
    )
    strategy = OwnedStrategyService(
        uow, execution_factory=execution_factory("strategy")
    )
    report_id = TranslationBinding.for_original(owner, original).report_id
    for service, call, failure, table, key, stage_reserve in (
        (
            translation,
            lambda model: translation.execute(owner, report_id, client=model),
            TranslationExecutionFailed,
            "report_translation_attempts",
            "attempt_id",
            translation_policy.reserve("translation"),
        ),
        (
            strategy,
            lambda model: strategy.execute(
                owner,
                request.selections[0].report_id,
                request,
                client=model,
                prior=prior,
            ),
            StrategyExecutionFailed,
            "strategy_attempts",
            "run_id",
            plan.cost.reserve("extraction"),
        ),
    ):
        with admin.connect() as c:
            held_before = c.scalar(
                text(
                    "SELECT held_units FROM gmi.research_cost_control WHERE singleton=1"
                )
            )
        wire = TerminalWire()
        with authorization_scope(proof):
            try:
                call(wire)
            except failure:
                pass
            else:
                raise AssertionError("A terminal response without usage was published.")
            assert len(wire.requests) == 1
            operation = wire.requests[0]["metadata"]["gml_operation_id"]
            with admin.connect() as c:
                row = c.execute(
                    text(f"SELECT slot_released FROM gmi.{table} WHERE {key}=:id"),
                    dict(id=operation),
                ).one()
                assert row.slot_released is True
                assert c.execute(
                    text(
                        "SELECT held_units,active_count FROM gmi.research_cost_control "
                        "WHERE singleton=1"
                    )
                ).one() == (held_before + stage_reserve, 0)
            try:
                call(wire)
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001"
            else:
                raise AssertionError("An unresolved operation gained another POST.")
            assert len(wire.requests) == 1
    with authorization_scope(proof):
        reopened = translation.read(owner, report_id)
        assert reopened.saved is None and reopened.original == original
        assert reopened.attempt.progress == "uncertain"
    print("Translation/strategy services: terminal release, cost hold, no replay PASS")
