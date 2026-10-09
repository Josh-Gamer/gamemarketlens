"""Internal product-request binding propagated through owned worker execution.

The HTTP coordinator creates this only after durable daily reservation. It is
not a credential, a request parser, a provider permit or a policy fallback.
A worker captures it once; later context changes cannot retarget settlement.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable


@dataclass(frozen=True, slots=True, repr=False)
class ProductExecutionContext:
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: str

    def __post_init__(self) -> None:
        if (
            type(self.owner_user_id) is not UUID
            or not self.owner_user_id.int
            or type(self.attempt_id) is not UUID
            or not self.attempt_id.int
            or type(self.request_sha256) is not str
            or len(self.request_sha256) != 64
            or any(c not in "0123456789abcdef" for c in self.request_sha256)
        ):
            raise ResearchCostUnavailable()


_PRODUCT: ContextVar[ProductExecutionContext | None] = ContextVar(
    "gmi_product_execution", default=None
)


def current_product_execution(owner: UUID) -> ProductExecutionContext | None:
    value = _PRODUCT.get()
    if value is not None and value.owner_user_id != owner:
        raise ResearchCostUnavailable()
    return value


@contextmanager
def product_execution_scope(value: ProductExecutionContext) -> Iterator[None]:
    if type(value) is not ProductExecutionContext:
        raise ResearchCostUnavailable()
    current = _PRODUCT.get()
    if current is not None and current != value:
        raise ResearchCostUnavailable()
    token = _PRODUCT.set(value)
    try:
        yield
    finally:
        _PRODUCT.reset(token)
