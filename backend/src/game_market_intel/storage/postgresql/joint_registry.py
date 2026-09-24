"""Explicit operator configuration and owner-scoped reads of joint admission."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.joint_contract import (
    Digest,
    JointIdentityManifest,
    JointStop,
    Reference,
    Stream,
    utc,
)
from game_market_intel.sources.itad_projection import Closed

Provider = Literal["igdb", "wikidata", "steam", "opencritic", "itad"]


class JointPermissionSnapshot(Closed):
    entitlement: Literal["public_no_account", "free_allowance", "prepaid_allowance"]
    plan: Reference
    approval_reference: Reference
    incremental_spend_ceiling: Literal[0]
    overage_exposure: Literal[False]
    use_versions: dict[Stream, Reference] = Field(min_length=1, max_length=2)


class JointSourceGrant(Closed):
    grant_id: UUID
    owner_user_id: UUID
    provider: Provider
    account_reference: Reference
    window_reference: UUID
    starts_at: datetime
    ends_at: datetime
    scope_sha256: Digest
    permission_snapshot: JointPermissionSnapshot
    request_limit: int = Field(ge=0, le=100000)
    byte_limit: int = Field(ge=0, le=10737418240)

    _utc = field_validator("starts_at", "ends_at")(utc)

    @model_validator(mode="after")
    def finite(self) -> Self:
        if self.starts_at >= self.ends_at:
            raise ValueError("Invalid source window.")
        permissions = self.permission_snapshot
        allowed = (
            {"steam_store", "steam_reviews"}
            if self.provider == "steam"
            else {self.provider}
        )
        if not set(permissions.use_versions).issubset(allowed):
            raise ValueError("Source use belongs to another provider.")
        if self.provider in ("wikidata", "steam") and (
            permissions.entitlement != "public_no_account"
            or self.account_reference != "not_applicable"
            or permissions.plan != "not_applicable"
        ):
            raise ValueError("Public endpoints have no supplier account or plan.")
        return self


class JointRegistryConfiguration(Closed):
    owner_user_id: UUID
    manifest: JointIdentityManifest
    grants: tuple[JointSourceGrant, ...] = Field(max_length=5)

    @model_validator(mode="after")
    def one_scope(self) -> Self:
        if len({grant.provider for grant in self.grants}) != len(self.grants):
            raise ValueError("Duplicate shared provider grant.")
        scope = self.manifest.scope
        versions = {use.stream: use.version for use in scope.use_versions}
        for grant in self.grants:
            use_versions = grant.permission_snapshot.use_versions
            if (
                grant.owner_user_id != self.owner_user_id
                or grant.scope_sha256 != scope.sha256
                or any(
                    versions.get(stream) != version
                    for stream, version in use_versions.items()
                )
            ):
                raise ValueError("Joint grant scope mismatch.")
        return self


class JointRegistryRead(Closed):
    manifest: JointIdentityManifest
    grants: dict[Provider, UUID] = Field(max_length=5)


def configure_joint_registry(
    session: Session, configuration: JointRegistryConfiguration
) -> None:
    """Operator transaction only; callers own commit and may never retry unknown."""
    checked = JointRegistryConfiguration.model_validate_json(
        configuration.model_dump_json()
    )
    payload = {
        **checked.model_dump(mode="json"),
        "scope_sha256": checked.manifest.scope.sha256,
    }
    result = session.execute(
        text("SELECT gmi.configure_joint_sources(CAST(:document AS jsonb))"),
        {"document": json.dumps(payload, allow_nan=False)},
    ).scalar_one()
    if result != {"outcome": "configured"}:
        raise JointStop("use_policy")


def read_joint_registry(
    session: Session,
    owner: UUID,
    manifest_id: UUID,
    scope_sha256: str,
    active: Callable[[], None],
) -> JointRegistryRead:
    active()
    result = session.execute(
        text("SELECT gmi.read_joint_sources(:owner,:manifest,:scope)"),
        {"owner": owner, "manifest": manifest_id, "scope": scope_sha256},
    ).scalar_one()
    if result == {"outcome": "authentication_required"}:
        raise SessionAuthorizationRequired()
    if type(result) is not dict or result.get("outcome") != "available":
        raise JointStop("identity_admission")
    return JointRegistryRead.model_validate_json(json.dumps(result["registry"]))
