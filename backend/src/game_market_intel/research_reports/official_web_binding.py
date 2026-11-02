"""Exact official-web call authority; no runtime admission or supplier access.

This is an internal value derived from a durable product plan, never wire input.
SQL must atomically recheck current lease, rights, quota and monetary reservation.
Provider permission does not grant rights to third-party page content.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_quote import (
    WebSupplierQuote as WebSupplierQuote,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_request import (
    OfficialWebExtract,
    OfficialWebSearch,
)

type WebRequest = OfficialWebSearch | OfficialWebExtract


class WebPagePermission(Closed):
    url: str = Field(min_length=1, max_length=2048)
    permission: CollectionPermission


class OfficialWebCollectionBinding(Closed):
    version: Literal["official-web-collection-binding-v1"] = (
        "official-web-collection-binding-v1"
    )
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    parent_execution_sha256: Hash
    policy_sha256: Hash
    operation_id: UUID
    session_id: UUID
    worker_id: UUID
    fence: int = Field(ge=1, le=9_223_372_036_854_775_807)
    request: WebRequest
    supplier_quote: WebSupplierQuote
    provider_permission: CollectionPermission
    page_permissions: tuple[WebPagePermission, ...] = Field(max_length=3)
    created_at: datetime
    deadline_at: datetime
    _utc = field_validator("created_at", "deadline_at")(utc)

    @model_validator(mode="after")
    def finite_exact_scope(self) -> Self:
        self.context
        if (
            not all(
                value.int
                for value in (self.operation_id, self.session_id, self.worker_id)
            )
            or self.created_at >= self.deadline_at
        ):
            raise ValueError("Web execution requires exact nonempty identities.")
        urls = (
            tuple(page.url for page in self.request.pages)
            if isinstance(self.request, OfficialWebExtract)
            else ()
        )
        if tuple(page.url for page in self.page_permissions) != urls:
            raise ValueError("Web content rights must cover exactly the selected URLs.")
        permissions = (self.provider_permission,) + tuple(
            page.permission for page in self.page_permissions
        )
        for permission in permissions:
            if (
                permission.synthetic != self.supplier_quote.synthetic
                or permission.expires_at is None
                or permission.expires_at < self.deadline_at
                or (
                    permission.retention_until is not None
                    and permission.retention_until <= self.deadline_at
                )
            ):
                raise ValueError("Web use differs from the finite execution grant.")
        return self

    @property
    def context(self) -> ProductExecutionContext:
        return ProductExecutionContext(
            self.owner_user_id, self.attempt_id, self.request_sha256
        )

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    def require_current(
        self,
        worker: ProductJobExecution,
        *,
        request: WebRequest,
        parent_execution_sha256: str,
        policy_sha256: str,
        supplier_quote: WebSupplierQuote,
        provider_permission: CollectionPermission,
        page_permissions: tuple[WebPagePermission, ...],
        now: datetime,
    ) -> None:
        """Local equality is necessary, not a replacement for SQL admission."""
        utc(now)
        if (
            worker.product != self.context
            or worker.worker_id != self.worker_id
            or worker.fence != self.fence
            or worker.authorization.session != self.session_id
            or worker.authorization.owner != self.owner_user_id
            or worker.authorization.admission_deadline < self.deadline_at
        ):
            raise SessionAuthorizationRequired()
        if (
            request != self.request
            or parent_execution_sha256 != self.parent_execution_sha256
            or policy_sha256 != self.policy_sha256
            or supplier_quote != self.supplier_quote
            or provider_permission != self.provider_permission
            or page_permissions != self.page_permissions
            or not self.created_at <= now < self.deadline_at
        ):
            raise ValueError("Web call differs from its current execution authority.")
