"""Atomic product-stage dispatch and request registration; no provider IO."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Literal, Protocol
from uuid import UUID

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelRequestBinding,
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
)
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.postgresql.model_execution import (
    PostgresqlModelExecutionRepository,
)

if TYPE_CHECKING:
    from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
    from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


class ProductOperationUnitOfWork(Protocol):
    @property
    def daily_products(self) -> PostgresqlDailyProductRepository: ...
    def __enter__(self) -> ProductOperationUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


def bind_product_operation(
    factory: Callable[[UUID], ProductOperationUnitOfWork],
    owner: UUID,
    kind: ExecutionKind,
    operation: UUID,
) -> ProductExecutionContext | None:
    """A confirmed immutable link is required before any product queue entry."""
    product = current_product_execution(owner)
    if product is None:
        return None
    commit_attempted = False
    try:
        with factory(owner) as uow:
            uow.daily_products.operation(product, kind, operation, bind=True)
            commit_attempted = True
            uow.commit()
    except Exception:
        if commit_attempted:
            raise ResearchCostUncertain() from None
        raise
    return product


class ProductRegistrationUnitOfWork(Protocol):
    @property
    def daily_products(self) -> PostgresqlDailyProductRepository: ...
    @property
    def model_executions(self) -> PostgresqlModelExecutionRepository: ...


def register_product_request(
    uow: ProductRegistrationUnitOfWork,
    operation: ResearchCostOperation,
    kind: ExecutionKind,
    binding: ModelRequestBinding,
) -> None:
    """Enclosing transaction must dispatch the exact fee stage before this call.

    A caller cannot return a transport permit until that same transaction commits.
    A lost commit acknowledgement must not call registration_committed or POST.
    """
    product = operation.product
    if (
        product is None
        or not isinstance(operation.execution, ProductModelExecutionRecorder)
        or binding.operation_id != operation.operation_id
        or binding.model != operation.policy.model
    ):
        raise ResearchCostUnavailable()
    if kind == "research" and binding.stage == "synthesis" and operation.root_window:
        uow.daily_products.operation(
            product,
            kind,
            operation.operation_id,
            synthesis_window=operation.root_window,
        )
    else:
        uow.daily_products.operation(product, kind, operation.operation_id)
    record_product_dispatch(uow, product, kind, binding, operation.policy)


def record_product_dispatch(
    uow: ProductRegistrationUnitOfWork,
    product: ProductExecutionContext,
    kind: ExecutionKind,
    binding: ModelRequestBinding,
    policy: ResearchCostPolicy,
) -> None:
    """Journal the bound execution and product charge in the caller's transaction."""
    uow.model_executions.record(kind, binding, None)
    uow.daily_products.claim_bound(product, kind, binding, policy)


def confirm_product_registration(
    operation: ResearchCostOperation, binding: ModelRequestBinding
) -> None:
    """The successful committing worker alone receives the local no-call proof."""
    execution = operation.execution
    if not isinstance(execution, ProductModelExecutionRecorder):
        raise ResearchCostUnavailable()
    execution.registration_committed(binding)
