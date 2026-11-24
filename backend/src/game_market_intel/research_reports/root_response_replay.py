"""Read one existing root response under its execution and cost bindings."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from game_market_intel.daily_product_usage import ProductAttempt, StageCharge
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    RecoveryLease,
    ResponseLookup,
    retrieve_stored_response,
    review_stored_response,
)
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.cost_provider import MODEL_POLL_SECONDS
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.root_wait_budget import (
    ROOT_AFTER_SYNTHESIS_SECONDS,
    ROOT_EXTRACTION_SECONDS,
    ROOT_SYNTHESIS_SECONDS,
    RootExecutionWindow,
)


def recoverable_root_stages(
    attempt: ProductAttempt,
    stored: StoredProductCommand,
) -> tuple[StageCharge, StageCharge] | None:
    command = stored.command
    if (
        # Source availability is verified against the registered material before replay.
        not isinstance(command, ReportJobCommand)
        or attempt.kind != "report"
        or attempt.closed_at is not None
        or attempt.result is not None
        or attempt.original is not None
        or not isinstance(attempt.execution_budget, AutomaticProductBudget)
        or attempt.execution_budget.root_wait != "root-role-wait-v1"
        or len(attempt.stages) < 2
        or any(s.state != "planned" for s in attempt.stages[2:])
    ):
        return None
    first, second = attempt.stages[:2]
    if (
        (first.stage, second.stage) != ("extraction", "synthesis")
        or first.execution is None
        or first.execution.kind != "research"
        or first.cost_policy is None
        or first.cost_policy != second.cost_policy
    ):
        return None
    if (
        first.state in {"dispatched", "settled"}
        and second.state == "planned"
        and second.execution is None
        and second.actual_units is None
    ):
        return first, second
    if (
        first.state == second.state == "settled"
        and second.execution is not None
        and second.execution.kind == "research"
        and first.execution.request.operation_id
        == second.execution.request.operation_id
    ):
        return first, second
    return None


@dataclass(frozen=True, slots=True, repr=False)
class RootResponseReplay:
    window: RootExecutionWindow
    leases: tuple[RecoveryLease, ...]
    lookup: ResponseLookup
    read_attempt: Callable[[], ProductAttempt]
    # The repository must settle or read back the original charge atomically.
    # Storage receives only the validated counters and digest.
    reconcile: Callable[[RecoveryLease, RecoveryCheck], ProductAttempt]

    # Only a funded successor polls. Each GET uses the worker lease read from
    # storage and the original phase deadline; renewing never extends that phase.
    renewed_lease: Callable[[], datetime] | None = None

    def __post_init__(self) -> None:
        stages = tuple(lease.binding.stage for lease in self.leases)
        if (
            stages not in {("extraction",), ("extraction", "synthesis")}
            or (self.renewed_lease is not None and stages != ("extraction",))
            or any(
                lease.kind != "research"
                or lease.binding.operation_id != self.window.operation_id
                for lease in self.leases
            )
            or len({lease.response_id for lease in self.leases}) != len(self.leases)
        ):
            raise ResearchCostUnavailable()

    def _charge(
        self, attempt: ProductAttempt, lease: RecoveryLease, now: datetime
    ) -> StageCharge:
        window = self.window
        stage = next(
            (s for s in attempt.stages if s.stage == lease.binding.stage), None
        )
        if (
            attempt.kind != "report"
            or attempt.closed_at is not None
            or attempt.original is not None
            or not isinstance(attempt.execution_budget, AutomaticProductBudget)
            or attempt.execution_budget.plan_sha256 != window.plan_sha256
            or (attempt.owner_user_id, attempt.attempt_id, attempt.request_sha256)
            != (window.owner_user_id, window.request_id, window.request_sha256)
            or stage is None
            or stage.execution is None
            or stage.execution.kind != "research"
            or stage.execution.request != lease.binding
            or stage.cost_policy != lease.policy
            or stage.state not in {"claimed", "dispatched", "settled"}
            or now < window.started_at
            or now >= min(attempt.expires_at, window.deadline_at)
        ):
            raise ResearchCostUnavailable()
        return stage

    def require_settled(self, now: datetime) -> None:
        attempt = self.read_attempt()
        if any(
            self._charge(attempt, lease, now).state != "settled"
            for lease in self.leases
        ):
            raise ResearchCostUnavailable()

    def read(
        self,
        binding: ModelRequestBinding,
        policy: ResearchCostPolicy,
        *,
        clock: Callable[[], datetime],
        check: Callable[[], None],
        observed: ModelExecutionObservation | None = None,
    ) -> dict[str, Any]:
        check()
        lease = next((item for item in self.leases if item.binding == binding), None)
        if (
            lease is None
            or lease.policy != policy
            or (
                observed is not None
                and (observed.binding, observed.response_id)
                != (binding, lease.response_id)
            )
            or not self.window.started_at <= clock() < self.window.deadline_at
        ):
            raise ResearchCostUnavailable()
        before = self._charge(self.read_attempt(), lease, clock())
        # The accounting clock cannot extend the original product phase.
        bounded = lease.model_copy(
            update={"deadline": min(lease.deadline, self.window.deadline_at)}
        )
        polls = 0
        while True:
            if self.renewed_lease is not None:
                bounded = lease.model_copy(
                    update={
                        "expires_at": self.renewed_lease(),
                        "deadline": self.window.deadline_at
                        - timedelta(
                            seconds=ROOT_SYNTHESIS_SECONDS
                            + ROOT_AFTER_SYNTHESIS_SECONDS
                        ),
                    }
                )
            raw = retrieve_stored_response(bounded, self.lookup, clock=clock)
            check()
            if not isinstance(raw, dict):
                raise ResearchCostUnavailable()
            receipt = review_stored_response(lease, raw)
            if self.renewed_lease is None or receipt.result != "pending":
                break
            polls += 1
            if (
                polls >= ROOT_EXTRACTION_SECONDS / MODEL_POLL_SECONDS
                or (bounded.deadline - clock()).total_seconds() <= MODEL_POLL_SECONDS
            ):
                raise ResearchCostUnavailable()
            time.sleep(MODEL_POLL_SECONDS)
            check()
        if (
            receipt.result != "terminal_usage"
            or receipt.evidence is None
            or (
                observed is not None
                and observed.terminal
                and receipt.observation != observed
            )
        ):
            raise ResearchCostUnavailable()
        if before.state == "settled":
            attempt = self.read_attempt()
        else:
            attempt = self.reconcile(lease, receipt)
        check()
        current = self._charge(attempt, lease, clock())
        if (
            clock() >= min(bounded.deadline, bounded.expires_at)
            or current.state != "settled"
            or current.actual_units != receipt.evidence.amount_usd_nano
            or receipt.evidence.status != "completed"
        ):
            raise ResearchCostUnavailable()
        return raw
