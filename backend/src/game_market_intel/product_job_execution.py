"""Private worker identity propagated through existing product execution.

This scope is not a lease renewal or a dispatch permit. Every database boundary
still checks the current stored lease, session, permissions and accounting.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
    product_execution_scope,
)


@dataclass(frozen=True, slots=True, repr=False)
class ProductJobExecution:
    product: ProductExecutionContext
    worker_id: UUID
    fence: int
    authorization: BusinessSessionAuthorization

    def __post_init__(self) -> None:
        if (
            type(self.product) is not ProductExecutionContext
            or type(self.worker_id) is not UUID
            or not self.worker_id.int
            or type(self.fence) is not int
            or not 1 <= self.fence <= 9_223_372_036_854_775_807
            or type(self.authorization) is not BusinessSessionAuthorization
            or self.authorization.owner != self.product.owner_user_id
        ):
            raise SessionAuthorizationRequired()


_EXECUTION: ContextVar[ProductJobExecution | None] = ContextVar(
    "gmi_product_job_execution", default=None
)


def current_product_job_execution(owner: UUID) -> ProductJobExecution | None:
    value = _EXECUTION.get()
    if value is not None and (
        value.product.owner_user_id != owner
        or current_product_execution(owner) != value.product
        or current_authorization() != value.authorization
    ):
        raise SessionAuthorizationRequired()
    return value


@contextmanager
def product_job_execution_scope(
    lease: ProductJobLease,
    authorization: BusinessSessionAuthorization,
    *,
    now: datetime,
) -> Iterator[ProductJobExecution]:
    """Enter only the exact claimed job; never inherit a request's other owner.

    The local expiry is checked on entry only. Heartbeats update the database
    lease without mutating copied worker contexts or extending other deadlines.
    SQL validates the latest lease at every protected action. A late worker
    retains its original fence even if another task or worker starts later.
    """
    if type(lease) is not ProductJobLease:
        raise SessionAuthorizationRequired()
    product = ProductExecutionContext(
        lease.owner_user_id, lease.request_id, lease.request_sha256
    )
    value = ProductJobExecution(product, lease.worker_id, lease.fence, authorization)
    lease.require_current(product, lease.worker_id, now)
    if authorization.admission_deadline <= now:
        raise SessionAuthorizationRequired()
    existing = _EXECUTION.get()
    proof = current_authorization()
    if (existing is not None and existing != value) or (
        proof is not None and proof != authorization
    ):
        raise SessionAuthorizationRequired()
    with authorization_scope(authorization), product_execution_scope(product):
        token = _EXECUTION.set(value)
        try:
            yield value
        finally:
            _EXECUTION.reset(token)
