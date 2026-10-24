"""Exercise the source-phase coordinator against owned candidate transactions."""

from datetime import UTC, datetime

from sqlalchemy import text

from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import StoredProductCommand
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.services.news_publication import PublishedNewsPhase
from game_market_intel.services.owned_competition_collection import (
    OwnedCompetitionCollection,
)
from game_market_intel.services.owned_competition_models import OwnedCompetitionModels
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_product_phase import OwnedProductPhase
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_product_source_phases import (
    OwnedProductSourcePhases,
    ProductSourcesReady,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from tools.verification.c_news_reservation_cases import no_wait
from tools.verification.c_phase_handoff_cases import ROW
from tools.verification.strategy_fixtures import request_for


async def execute(c, p, captured, quote, factory, proof, gate, news, client, cancelled):
    job = c.scalar(ROW, p)
    command, command_hash = c.execute(
        text(
            "SELECT command_content,command_sha256 FROM gmi.product_jobs "
            "WHERE owner_user_id=:owner AND request_id=:request"
        ),
        p,
    ).one()
    claim = ProductJobClaim(
        ProductJobLease(
            owner_user_id=p["owner"],
            request_id=p["request"],
            request_sha256=p["hash"],
            worker_id=p["worker"],
            fence=p["fence"],
            claimed_at=datetime.fromisoformat(job["claimed_at"]),
            expires_at=datetime.fromisoformat(job["lease_expires_at"]),
        ),
        StoredProductCommand.decode(bytes(command), command_hash),
        quote,
        proof,
    )
    execution = captured.execution
    product = ProductStart(
        captured.attempt,
        False,
        execution.model_plan,
        automatic_plan=execution,
        resumed=True,
        collection_run_id=captured.run_id,
    )
    executor = InlineResearchReportExecutor()
    queue = PostgresqlModelQueue(factory, wait=no_wait)
    competition = OwnedCompetitionProduct(
        factory,
        executor,
        OwnedCompetitionCollection(
            factory, executor, gate, profiles=None, history=None
        ),
        OwnedCompetitionModels(factory, executor, queue),
        lambda run, owner, authorization: BoundModelExecution(
            factory, "strategy", run, owner, authorization
        ),
    )
    coordinator = OwnedProductSourcePhases(
        OwnedProductPhase(factory, clock=lambda: datetime.now(UTC)),
        competition,
        news,
        executor,
    )

    async def no_generation():
        raise AssertionError("The saved root must not regenerate.")

    def request(current, report):
        assert current.context == claim.context
        assert report == captured.target.original_report_id
        cutoff = (
            captured.bundle.base.scope.as_of
            if captured.bundle is not None
            else p["strategy_as_of"]
        )
        return CompetitionRequest.model_validate(
            {
                **request_for((captured.original_bytes,), cutoff).model_dump(),
                "maximum_comparisons": execution.policy.maximum_comparisons,
                "history_days": execution.policy.history_days,
            }
        )

    result = await coordinator.execute(
        claim,
        product,
        generate_original=no_generation,
        request_for=request,
        client_factory=client,
        cancelled=cancelled,
        check=lambda: None,
    )
    assert isinstance(result, ProductSourcesReady)
    assert result.product.collection_run_id == captured.run_id
    assert result.product.context == product.context
    reference = result.progress.checkpoint.completed[-1].reference
    with factory(p["owner"]) as work:
        snapshot = work.news_outcomes.read(
            product.context, reference.report_id, reference.operation_id
        )
    assert snapshot.attempt == result.product.attempt
    assert not snapshot.attempt.successful_report
    return PublishedNewsPhase(snapshot, result.progress)
