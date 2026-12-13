"""Versioned sample registration and independent, exact execution decisions.

The declaration is public to its authorized owner. The corresponding retained
material comes only from server custody. Neither a declaration nor its
registration receipt is a worker lease, billing permit or grant.
"""

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from typing import Literal, Self
from uuid import UUID, uuid5

from pydantic import model_validator

from game_market_intel.daily_product_usage import require_utc

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..quality_review_manifest import POSTREVIEW_POLICY
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_protocol import MAXIMUM, PLAN, SLOTS, Grant, Spec
from .experiment_replay import FixedMaterial
from .experiment_stream import Inputs


class Declaration(Frozen):
    version: Literal["experiment-sample-v1"]
    subject_sha256: Hash
    material_sha256: Hash
    plan_sha256: Hash
    spec: Spec

    @classmethod
    def parse(cls, wire: bytes) -> Self:
        if not 0 < len(wire) <= 4096:
            raise ValueError("Invalid declaration size.")
        item = cls.model_validate_json(wire)
        if item.model_dump_json().encode() != wire or item.plan_sha256 != PLAN:
            raise ValueError("Expected canonical fixed-input declaration.")
        return item

    @classmethod
    def for_execution(cls, inputs: Inputs) -> Self:
        """Only trusted fixed inputs. No output, verdict, candidate or grant."""
        wire = inputs.model_dump_json().encode()
        checksum = sha256(wire).hexdigest()
        Inputs.restore(wire, checksum, inputs.spec)
        original = JointReportExport.model_validate_json(inputs.canonical)
        if original.report.report_id != inputs.spec.report_id:
            raise ValueError("Different original.")
        return cls(
            version="experiment-sample-v1",
            subject_sha256=digest(
                [
                    original.report.research_object.model_dump(mode="json"),
                    original.descriptor.model_dump(mode="json"),
                ]
            ),
            material_sha256=checksum,
            plan_sha256=PLAN,
            spec=inputs.spec,
        )

    @classmethod
    def from_custody(cls, saved: FixedMaterial) -> Self:
        """Register a previously completed fixed replay only."""
        if (
            saved.result.spec.executor != "restricted-replay-v1"
            or saved.result.audit is None
        ):
            raise ValueError("A new execution requires input-only inventory.")
        wire = saved.model_dump_json().encode()
        spec = saved.result.spec
        checksum = sha256(wire).hexdigest()
        FixedMaterial.restore(wire, checksum, spec)
        original = JointReportExport.model_validate_json(saved.canonical)
        report = original.report
        delivery = saved.result.delivery.first_visible
        if (
            report.report_id != spec.report_id
            or not delivery
            or delivery.state not in ("complete", "partial")
            or len(delivery.readings) != 3
            or len(saved.result.editions) != 6
        ):
            raise ValueError("Different original or unsupported fixed replay.")
        for row, edition in zip(
            (*saved.baseline, *delivery.readings), saved.result.editions, strict=True
        ):
            if (
                row.report_id != spec.report_id
                or row.arm != edition.arm
                or row.language != edition.language
                or edition.version != "first"
                or digest(row.model_dump(mode="json")) != edition.digest
            ):
                raise ValueError("Unbound reading edition.")
        return cls(
            version="experiment-sample-v1",
            subject_sha256=digest(
                [
                    report.research_object.model_dump(mode="json"),
                    original.descriptor.model_dump(mode="json"),
                ]
            ),
            material_sha256=checksum,
            plan_sha256=PLAN,
            spec=spec,
        )

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


class Registration(Frozen):
    registration_id: UUID
    owner: UUID
    declaration: Declaration
    registered_at: datetime
    expires_at: datetime

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        require_utc(self.registered_at)
        require_utc(self.expires_at)
        if (
            not self.registration_id.int
            or not self.owner.int
            or self.registered_at >= self.expires_at
            or self.declaration.plan_sha256 != PLAN
        ):
            raise ValueError("Invalid sample registration.")
        return self


class Authorization(Frozen):
    """Independent control input. The database checks it against committed scope."""

    registration_id: UUID
    declaration_sha256: Hash
    grant: Grant

    def check(self, record: Registration, at: datetime) -> None:
        self.grant.require_active(at)
        if (
            self.registration_id != record.registration_id
            or self.declaration_sha256 != record.declaration.key
            or self.grant.owner != record.owner
            or self.grant.spec_sha256 != record.declaration.spec.root
            or self.grant.grant_id
            in (
                record.registration_id,
                record.declaration.spec.sample,
                record.declaration.spec.study,
            )
            or self.grant.pricing_sha256 != POSTREVIEW_POLICY
            or self.grant.budget != MAXIMUM
            or not record.registered_at
            <= self.grant.opened
            < self.grant.deadline
            <= record.expires_at
        ):
            raise ValueError("Unapproved experiment scope.")

    @property
    def operations(self) -> tuple[UUID, ...]:
        grant = self.grant
        return tuple(
            uuid5(grant.grant_id, f"{grant.binding}/{s.ordinal}") for s in SLOTS
        )
