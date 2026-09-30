"""Operator-only trial arming; deadlines are attached by the durable start."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointStop,
    Reference,
    SourceUseVersion,
    Stream,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.postgresql.joint_registry import (
    JointPermissionSnapshot,
    Provider,
)


class TrialSourceUse(Closed):
    stream: Stream
    version: Reference
    storage: bool
    model_text: bool
    model_metrics: bool
    display: bool
    export: bool

    def with_deadline(self, deadline: datetime | None) -> SourceUseVersion:
        return SourceUseVersion(**self.model_dump(), retention_until=deadline)


class TrialSourceAllowance(Closed):
    provider: Provider
    account_reference: Reference
    permission_snapshot: JointPermissionSnapshot
    request_limit: int = Field(strict=True, ge=1, le=100000)
    byte_limit: int = Field(strict=True, ge=1, le=10737418240)

    @model_validator(mode="after")
    def source_permission(self) -> Self:
        permission = self.permission_snapshot
        allowed = (
            {"steam_store", "steam_reviews"}
            if self.provider == "steam"
            else {self.provider}
        )
        if not set(permission.use_versions).issubset(allowed):
            raise ValueError("Trial allowance belongs to another provider.")
        if self.provider in ("steam", "wikidata") and (
            self.account_reference != "not_applicable"
            or permission.entitlement != "public_no_account"
            or permission.plan != "not_applicable"
        ):
            raise ValueError("Public sources have no account or plan.")
        return self


class TrialArmDocument(Closed):
    trial_id: UUID
    owner_user_id: UUID
    spend_policy: Literal["unlimited_total"] = "unlimited_total"
    use_versions: tuple[TrialSourceUse, ...] = Field(min_length=1, max_length=6)
    sources: tuple[TrialSourceAllowance, ...] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def consistent_permissions(self) -> Self:
        versions = {use.stream: use for use in self.use_versions}
        providers = {source.provider for source in self.sources}
        if (
            self.trial_id.int == 0
            or self.owner_user_id.int == 0
            or len(providers) != len(self.sources)
            or "igdb" not in providers
            or tuple(versions) != tuple(s for s in STREAMS if s in versions)
            or len(versions) != len(self.use_versions)
        ):
            raise ValueError("Trial source configuration is inconsistent.")
        permitted: set[Stream] = set()
        for source in self.sources:
            for stream, version in source.permission_snapshot.use_versions.items():
                use = versions.get(stream)
                if use is None or use.version != version:
                    raise ValueError("Trial source use version differs.")
                permitted.add(stream)
        identity = versions.get("igdb")
        if (
            set(versions) != permitted
            or identity is None
            or not all((identity.storage, identity.display, identity.export))
        ):
            raise ValueError("Trial discovery requires approved identity use.")
        return self


def arm_research_trial(session: Session, document: TrialArmDocument) -> None:
    checked = TrialArmDocument.model_validate_json(document.model_dump_json())
    result = session.execute(
        text("SELECT gmi.configure_research_trial('arm',CAST(:document AS jsonb))"),
        {"document": checked.model_dump_json()},
    ).scalar_one()
    if result != {"outcome": "armed"}:
        raise JointStop("use_policy")


def close_research_trial(session: Session, trial: UUID) -> None:
    result = session.execute(
        text(
            "SELECT gmi.configure_research_trial('close',"
            "jsonb_build_object('trial_id',CAST(:trial AS text)))"
        ),
        {"trial": str(trial)},
    ).scalar_one()
    if result != {"outcome": "closed"}:
        raise JointStop("use_policy")
