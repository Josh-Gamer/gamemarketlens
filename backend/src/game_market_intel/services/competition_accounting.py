"""Short source-accounting transactions, owned through asynchronous cancellation."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionState,
)
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_plan import (
    CollectionCall,
    CompetitionPlan,
)
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.research_reports.strategy_versions import CollectionAction
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


class CompetitionCollectionAccounting:
    """The injected executor must drain its worker before cancellation escapes.

    Source turns remain on the application's event loop; SQL does not. Every
    transition gets its own transaction. This object never owns a connection
    across HTTP or polling, registers a model request, or refunds unknown work.
    """

    def __init__(
        self,
        factory: Callable[[UUID], StrategyUnitOfWork],
        executor: ResearchReportSyncExecutor,
        report_id: str,
        binding: str,
        plan: CompetitionPlan,
        operation: ResearchCostOperation,
        *,
        check: Callable[[], None],
    ) -> None:
        if (
            not plan.supports_collection_lifecycle
            or operation.owner != plan.model_plan.owner_user_id
            or operation.policy != plan.model_plan.cost
            or operation.authorization is None
            or operation.authorization.owner != operation.owner
        ):
            raise ResearchCostUnavailable()
        self._factory, self._executor = factory, executor
        self._report, self._binding, self._plan = report_id, binding, plan
        self._operation, self._check = operation, check

    def provider_binding(self, operation: UUID, plan: CompetitionPlan) -> str:
        """Read the current fixed or durably expanded phase, never an old pin."""
        if operation != self._operation.operation_id or plan != self._plan:
            raise ResearchCostUnavailable()
        self._check()
        return self._binding

    def require_dispatch(self, call: CollectionCall) -> None:
        if call not in self._plan.calls:
            raise ResearchCostUnavailable()
        if call.stage != "revoke":
            self._check()
        # The provider-turn wrapper independently fences cleanup and collection
        # against the exact owner, provider, request and remaining source lease.

    def _command(
        self,
        action: CollectionAction
        | Literal["inspect", "release_unused", "fail", "expire"],
        call: CollectionCall | None = None,
        observation: CollectionObservation | None = None,
    ) -> CompetitionCollectionRun:
        operation = self._operation
        if action == "source_dispatch":
            if call is None:
                raise ResearchCostUnavailable()
            self.require_dispatch(call)
        completing = action != "source_dispatch" or (
            call is not None and call.stage == "revoke"
        )
        commit_attempted = False
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(completing),
                self._factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(
                    required=operation.product is not None
                )
                prior = (
                    uow.strategy.collection_command(
                        self._report,
                        operation.operation_id,
                        "inspect",
                        binding=self._binding,
                        plan=self._plan,
                    )
                    if action in {"release_unused", "fail", "expire"}
                    else None
                )
                receipt = uow.strategy.collection_command(
                    self._report,
                    operation.operation_id,
                    action,
                    binding=self._binding,
                    plan=self._plan,
                    call=call,
                    observation=observation,
                )
                if action == "inspect":
                    uow.rollback()
                elif action in {"release_unused", "fail", "expire"}:
                    if prior is None:
                        raise ResearchCostUnavailable()
                    expected_rows = tuple(
                        row.advance("released") if row.state == "reserved" else row
                        for row in prior.collection_receipts
                    )
                    unchanged = {"collection_receipts", "updated_at"}
                    if action in {"fail", "expire"}:
                        unchanged |= {"state", "closed_at"}
                        expected_state = (
                            "uncertain"
                            if collection_unresolved(expected_rows)
                            else "failed"
                        )
                        if (
                            receipt.state != expected_state
                            or receipt.closed_at is None
                            or (
                                prior.state == "collecting"
                                and receipt.closed_at < prior.updated_at
                            )
                            or (prior.closed_at is not None and receipt != prior)
                        ):
                            raise ResearchCostUncertain()
                    if (
                        receipt.collection_receipts != expected_rows
                        or receipt.updated_at < prior.updated_at
                        or receipt.model_dump(exclude=unchanged)
                        != prior.model_dump(exclude=unchanged)
                    ):
                        raise ResearchCostUncertain()
                    commit_attempted = True
                    uow.commit()
                else:
                    expected = {
                        "source_dispatch": "dispatched",
                        "source_return": "returned",
                        "source_settle": "settled",
                        "source_release": "released",
                        "source_timeout": "transport_timeout",
                        "source_failure": "transport_failure",
                    }[action]
                    row = next(
                        (
                            row
                            for row in receipt.collection_receipts
                            if row.call == call
                        ),
                        None,
                    )
                    if (
                        row is None
                        or row.state != expected
                        or (observation is not None and row.observation != observation)
                    ):
                        raise ResearchCostUncertain()
                    commit_attempted = True
                    uow.commit()
                return receipt
        except Exception:
            if commit_attempted:
                raise ResearchCostUncertain() from None
            raise

    async def transition(
        self,
        call: CollectionCall,
        state: CollectionState,
        observation: CollectionObservation | None = None,
    ) -> None:
        actions: dict[CollectionState, CollectionAction] = {
            "dispatched": "source_dispatch",
            "returned": "source_return",
            "settled": "source_settle",
            "released": "source_release",
            "transport_timeout": "source_timeout",
            "transport_failure": "source_failure",
        }
        if (
            call not in self._plan.calls
            or state not in actions
            or (state == "returned") != (observation is not None)
            or (
                state in {"transport_timeout", "transport_failure"}
                and (
                    call.stage != "history"
                    or self._plan.source_charge
                    != "explicitly-included-no-incremental-charge"
                )
            )
        ):
            raise ResearchCostUnavailable()
        await self._executor.run(
            lambda: self._command(actions[state], call, observation)
        )
        if state == "dispatched":
            self.require_dispatch(call)

    async def require_known(self) -> None:
        receipt = await self._executor.run(lambda: self._command("inspect"))
        if collection_unresolved(receipt.collection_receipts):
            raise ResearchCostUncertain()

    async def close(self, *, expired: bool = False) -> CompetitionCollectionRun:
        """Close without refunding unknown work or starting another request.

        The SQL clock owns expiry. A lost acknowledgement may replay this exact
        closure; any late bound evidence preserves its original closed_at.
        """
        if type(expired) is not bool:
            raise ResearchCostUnavailable()
        return await self._executor.run(
            lambda: self._command("expire" if expired else "fail")
        )

    async def release_reserved(self) -> None:
        # One short transaction for at most30 finite rows. Returned/unknown work
        # is compared with its locked prior state and cannot become zero cost.
        await self._executor.run(lambda: self._command("release_unused"))

    async def publish(
        self,
        bundle: CompetitionBundle,
        *,
        expected_base: StrategyBundle,
        originals: Mapping[str, bytes],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> CompetitionCollectionRun:
        """Persist evidence without admitting or completing the model stage.

        Immutable originals and the expected base belong to the authenticated
        request's detached snapshot. Parsing runs off-loop with no open SQL
        transaction. Publication then rechecks the exact receipt and current
        authorization; no automatic retry or failure-close follows an unknown
        commit or cancellation of the owned committing worker.
        """
        self._check()
        receipt = await self._executor.run(lambda: self._command("inspect"))
        original_bytes = dict(originals)
        payload = await self._executor.run(
            lambda: collection_payload(
                bundle,
                receipt,
                expected_base=expected_base,
                originals=original_bytes,
                now=clock(),
            )
        )
        return await self._executor.run(lambda: self._publish(receipt, payload))

    def _publish(
        self, expected: CompetitionCollectionRun, payload: bytes
    ) -> CompetitionCollectionRun:
        operation = self._operation
        self._check()
        commit_attempted = False
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(False),
                self._factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(
                    required=operation.product is not None
                )
                receipt = uow.strategy.publish_collection(expected, payload)
                self._check()
                commit_attempted = True
                uow.commit()
                return receipt
        except Exception:
            if commit_attempted:
                raise ResearchCostUncertain() from None
            raise
