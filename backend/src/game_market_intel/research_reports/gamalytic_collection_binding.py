"""Exact commercial source execution binding, not a supplier or account grant.

The product owner derives and persists this from its automatic plan before I/O.
A separate durable supplier allowance must reserve one request atomically; its
reference is not proof of remaining quota or of the supplier's reset timezone.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import field_validator, model_validator

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.sources.gamalytic_detail import GamalyticDetailRequest
from game_market_intel.sources.itad_projection import Closed


class GamalyticSourceWindowExpired(TimeoutError):
    """This source clock elapsed; never implies authority to continue or replay."""


class GamalyticCollectionBinding(Closed):
    """One detail call within the original product attempt and execution deadline.

    Credentials and session digests are never serialized here. Current admission,
    session revocation, source rights, execution fencing, supplier allowance and
    cost accounting remain mandatory transactional checks at dispatch. Included
    subscription pricing must be independently confirmed, not inferred from HTTP.
    """

    version: Literal["gamalytic-collection-binding-v1"] = (
        "gamalytic-collection-binding-v1"
    )
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    parent_execution_sha256: Hash
    policy_sha256: Hash
    operation_id: UUID
    identity_sha256: Hash
    request: GamalyticDetailRequest
    permission: CollectionPermission
    supplier_allowance_sha256: Hash
    source_charge: Literal["explicitly-included-no-incremental-charge"]
    created_at: datetime
    deadline_at: datetime
    _utc = field_validator("created_at", "deadline_at")(utc)

    @model_validator(mode="after")
    def finite_binding(self) -> Self:
        self.context
        if (
            not self.operation_id.int
            or self.created_at >= self.deadline_at
            or self.permission.expires_at is None
            or self.permission.expires_at < self.deadline_at
            or (
                self.permission.retention_until is not None
                and self.permission.retention_until <= self.deadline_at
            )
        ):
            raise ValueError("Gamalytic collection needs its finite product binding.")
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
        context: ProductExecutionContext,
        *,
        parent_execution_sha256: str,
        policy_sha256: str,
        identity_sha256: str,
        supplier_allowance_sha256: str,
        permission: CollectionPermission,
        authorization: BusinessSessionAuthorization | None,
        now: datetime,
    ) -> None:
        utc(now)
        if (
            context != self.context
            or parent_execution_sha256 != self.parent_execution_sha256
            or policy_sha256 != self.policy_sha256
            or identity_sha256 != self.identity_sha256
            or supplier_allowance_sha256 != self.supplier_allowance_sha256
            or permission != self.permission
            or not self.created_at <= now < self.deadline_at
        ):
            raise ValueError("Gamalytic collection differs from current authority.")
        if (
            authorization is None
            or authorization.owner != self.owner_user_id
            or authorization.admission_deadline < self.deadline_at
        ):
            raise SessionAuthorizationRequired()
