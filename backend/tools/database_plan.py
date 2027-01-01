"""Typed authority for trusted, digest-pinned database preflights.

The digest pins reviewed bytes. It is not a signature or a source of authority.
Only the operator's trusted foreground launcher supplies the initial pin.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from tools.database_archive import BATCH, Inventory, checked
from tools.database_diagnostics import Denied, Outcome, Role

if TYPE_CHECKING:
    from sqlalchemy import Connection

    from tools.database_migration import (
        ObservationValidityUpgrade,
        ObservationValidityWrite,
        PositionZeroUpgrade,
        PositionZeroWrite,
        ReviewPreparationUpgrade,
        ReviewPreparationWrite,
        StandingContinuationUpgrade,
        StandingContinuationWrite,
        StandingEleventhUpgrade,
        StandingEleventhWrite,
        StandingExpiredUpgrade,
        StandingExpiredWrite,
        StandingFinalUpgrade,
        StandingFinalWrite,
        StandingReentryUpgrade,
        StandingReentryWrite,
        StandingReplacementUpgrade,
        StandingReplacementWrite,
        StandingResumeUpgrade,
        StandingResumeWrite,
        StandingReturnUpgrade,
        StandingReturnWrite,
        StandingSuccessionsUpgrade,
        StandingSuccessionsWrite,
        StandingSuccessorUpgrade,
        StandingSuccessorWrite,
        StandingTenthUpgrade,
        StandingTenthWrite,
        StandingTwelfthUpgrade,
        StandingTwelfthWrite,
    )
    from tools.database_session import Target
    from tools.database_suspension import RecoveryEvidence
    from tools.standing_extension import Extension
    from tools.standing_followon import FollowOn, FollowOnRecord

    type _HistoryWrite = (
        ReviewPreparationWrite
        | ObservationValidityWrite
        | StandingFinalWrite
        | StandingContinuationWrite
        | StandingSuccessorWrite
        | StandingResumeWrite
        | StandingReentryWrite
        | StandingReturnWrite
        | PositionZeroWrite
        | StandingTenthWrite
        | StandingEleventhWrite
        | StandingTwelfthWrite
        | StandingSuccessionsWrite
        | StandingExpiredWrite
        | StandingReplacementWrite
    )
    type _HistoryPlan = (
        ReviewPreparationUpgrade
        | ObservationValidityUpgrade
        | StandingFinalUpgrade
        | StandingContinuationUpgrade
        | StandingSuccessorUpgrade
        | StandingResumeUpgrade
        | StandingReentryUpgrade
        | StandingReturnUpgrade
        | PositionZeroUpgrade
        | StandingTenthUpgrade
        | StandingEleventhUpgrade
        | StandingTwelfthUpgrade
        | StandingSuccessionsUpgrade
        | StandingExpiredUpgrade
        | StandingReplacementUpgrade
    )


class Purpose(StrEnum):
    """Supported operations require code review."""

    READ = "independent-readback"
    ARCHIVE = "paired-receipts-v1"
    ORIGIN = "paired-origin-v1"
    MIGRATE = "compatible-upgrade"


PAIRED = {Purpose.ARCHIVE: "archive", Purpose.ORIGIN: "origin"}


UPGRADE_ROLES = {
    "baseline": Role.OWNER,
    "precheck": Role.MIGRATION,
    "controls": Role.OPERATOR,
    "pause": Role.OPERATOR,
    "drain": Role.OWNER,
    "suspend": Role.OPERATOR,
    "quiescent": Role.OWNER,
    "upgrade": Role.MIGRATION,
    "postcheck": Role.MIGRATION,
    "conservation": Role.OWNER,
    "resume": Role.OPERATOR,
    "readiness": Role.OWNER,
    "restore": Role.OPERATOR,
    "switches": Role.OPERATOR,
    "final": Role.OWNER,
    "reconcile": Role.OWNER,
}

RENEWAL_CHECKS = frozenset({"conservation", "readiness", "final"})
PREPARATION_CHECKS = frozenset({"conservation", "readiness", "final"})

_SUPPORT_READS = {
    "catalog_read": Role.MIGRATION,
    "audit_read": Role.OWNER,
}


def digest(value: object) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def checksum(value: str) -> bool:
    return bool(re.fullmatch("[0-9a-f]{64}", value)) and len(set(value)) > 1


@dataclass(frozen=True, repr=False)
class Scope:
    goal: str
    environment: str
    target_hash: str
    purpose: Purpose
    revision: str
    contract: str
    roles: tuple[Role, ...]
    mapping_receipt: str
    safety_receipt: str
    fee_receipt: str
    valid_from: datetime
    valid_until: datetime
    batch_sha256: str | None = None

    @property
    def successor(self) -> str | None:
        from game_market_intel.storage.postgresql import (
            acquisition_catalog,
            choice_panel_catalog,
            citation_panel_catalog,
            citation_recovery_catalog,
            cited_catalog,
            combined_panel_catalog,
            comparison_resume_catalog,
            continuation_catalog,
            coverage_editions_catalog,
            dispatch_recovery_catalog,
            disposition_catalog,
            draft_catalog,
            evaluation_catalog,
            frozen_segments_catalog,
            independent_panel_catalog,
            intake_catalog,
            inventory_transfer_catalog,
            key_order_catalog,
            lookup_catalog,
            lookup_retry_catalog,
            observation_validity_catalog,
            observer_retry_catalog,
            operator_recovery_catalog,
            ordered_panel_catalog,
            panel_blocks_catalog,
            panel_execution_catalog,
            panel_inline_catalog,
            panel_recovery_catalog,
            panel_renewal_catalog,
            panel_retirement_catalog,
            position_zero_catalog,
            product_observation_catalog,
            provider_catalog,
            recheck_catalog,
            recheck_transfer_catalog,
            registered_recovery_catalog,
            replacement_panel_catalog,
            resume_catalog,
            review_preparation_catalog,
            review_transfer_catalog,
            reviewed_catalog,
            revisit_catalog,
            seal_recovery_catalog,
            sealed_pair_catalog,
            search_catalog,
            source_checkpoint_catalog,
            source_lease_catalog,
            standing_catalog,
            standing_continuation_catalog,
            standing_delivery_catalog,
            standing_eleventh_catalog,
            standing_expired_catalog,
            standing_extension_catalog,
            standing_final_catalog,
            standing_followon_catalog,
            standing_reentry_catalog,
            standing_replacement_catalog,
            standing_resume_catalog,
            standing_return_catalog,
            standing_successions_catalog,
            standing_successor_catalog,
            standing_tenth_catalog,
            standing_twelfth_catalog,
            third_recovery_catalog,
            transfer_catalog,
        )

        coverage = coverage_editions_catalog
        controlled = evaluation_catalog
        return {
            (coverage.REVISION, coverage.CONTRACT): controlled.REVISION,
            (
                controlled.REVISION,
                controlled.CONTRACT,
            ): source_checkpoint_catalog.REVISION,
            (
                source_checkpoint_catalog.REVISION,
                source_checkpoint_catalog.CONTRACT,
            ): lookup_catalog.REVISION,
            (
                lookup_catalog.REVISION,
                lookup_catalog.CONTRACT,
            ): provider_catalog.REVISION,
            (
                provider_catalog.REVISION,
                provider_catalog.CONTRACT,
            ): search_catalog.REVISION,
            (
                search_catalog.REVISION,
                search_catalog.CONTRACT,
            ): product_observation_catalog.REVISION,
            (
                product_observation_catalog.REVISION,
                product_observation_catalog.CONTRACT,
            ): standing_catalog.REVISION,
            (
                standing_catalog.REVISION,
                standing_catalog.CONTRACT,
            ): disposition_catalog.REVISION,
            (
                disposition_catalog.REVISION,
                disposition_catalog.CONTRACT,
            ): intake_catalog.REVISION,
            (
                intake_catalog.REVISION,
                intake_catalog.CONTRACT,
            ): continuation_catalog.REVISION,
            (
                continuation_catalog.REVISION,
                continuation_catalog.CONTRACT,
            ): cited_catalog.REVISION,
            (
                cited_catalog.REVISION,
                cited_catalog.CONTRACT,
            ): reviewed_catalog.REVISION,
            (
                reviewed_catalog.REVISION,
                reviewed_catalog.CONTRACT,
            ): transfer_catalog.REVISION,
            (
                transfer_catalog.REVISION,
                transfer_catalog.CONTRACT,
            ): acquisition_catalog.REVISION,
            (
                acquisition_catalog.REVISION,
                acquisition_catalog.CONTRACT,
            ): draft_catalog.REVISION,
            (
                draft_catalog.REVISION,
                draft_catalog.CONTRACT,
            ): recheck_catalog.REVISION,
            (
                recheck_catalog.REVISION,
                recheck_catalog.CONTRACT,
            ): resume_catalog.REVISION,
            (
                resume_catalog.REVISION,
                resume_catalog.CONTRACT,
            ): revisit_catalog.REVISION,
            (
                revisit_catalog.REVISION,
                revisit_catalog.CONTRACT,
            ): inventory_transfer_catalog.REVISION,
            (
                inventory_transfer_catalog.REVISION,
                inventory_transfer_catalog.CONTRACT,
            ): review_transfer_catalog.REVISION,
            (
                review_transfer_catalog.REVISION,
                review_transfer_catalog.CONTRACT,
            ): key_order_catalog.REVISION,
            (
                key_order_catalog.REVISION,
                key_order_catalog.CONTRACT,
            ): recheck_transfer_catalog.REVISION,
            (
                recheck_transfer_catalog.REVISION,
                recheck_transfer_catalog.CONTRACT,
            ): standing_delivery_catalog.REVISION,
            (
                standing_delivery_catalog.REVISION,
                standing_delivery_catalog.CONTRACT,
            ): sealed_pair_catalog.REVISION,
            (
                sealed_pair_catalog.REVISION,
                sealed_pair_catalog.CONTRACT,
            ): lookup_retry_catalog.REVISION,
            (
                lookup_retry_catalog.REVISION,
                lookup_retry_catalog.CONTRACT,
            ): source_lease_catalog.REVISION,
            (
                source_lease_catalog.REVISION,
                source_lease_catalog.CONTRACT,
            ): observer_retry_catalog.REVISION,
            (
                observer_retry_catalog.REVISION,
                observer_retry_catalog.CONTRACT,
            ): comparison_resume_catalog.REVISION,
            (
                comparison_resume_catalog.REVISION,
                comparison_resume_catalog.CONTRACT,
            ): citation_recovery_catalog.REVISION,
            (
                citation_recovery_catalog.REVISION,
                citation_recovery_catalog.CONTRACT,
            ): dispatch_recovery_catalog.REVISION,
            (
                dispatch_recovery_catalog.REVISION,
                dispatch_recovery_catalog.CONTRACT,
            ): registered_recovery_catalog.REVISION,
            (
                registered_recovery_catalog.REVISION,
                registered_recovery_catalog.CONTRACT,
            ): standing_extension_catalog.REVISION,
            (
                standing_extension_catalog.REVISION,
                standing_extension_catalog.CONTRACT,
            ): operator_recovery_catalog.REVISION,
            (
                operator_recovery_catalog.REVISION,
                operator_recovery_catalog.CONTRACT,
            ): seal_recovery_catalog.REVISION,
            (
                seal_recovery_catalog.REVISION,
                seal_recovery_catalog.CONTRACT,
            ): third_recovery_catalog.REVISION,
            (
                third_recovery_catalog.REVISION,
                third_recovery_catalog.CONTRACT,
            ): frozen_segments_catalog.REVISION,
            (
                frozen_segments_catalog.REVISION,
                frozen_segments_catalog.CONTRACT,
            ): independent_panel_catalog.REVISION,
            (
                independent_panel_catalog.REVISION,
                independent_panel_catalog.CONTRACT,
            ): combined_panel_catalog.REVISION,
            (
                combined_panel_catalog.REVISION,
                combined_panel_catalog.CONTRACT,
            ): ordered_panel_catalog.REVISION,
            (
                ordered_panel_catalog.REVISION,
                ordered_panel_catalog.CONTRACT,
            ): citation_panel_catalog.REVISION,
            (
                citation_panel_catalog.REVISION,
                citation_panel_catalog.CONTRACT,
            ): replacement_panel_catalog.REVISION,
            (
                replacement_panel_catalog.REVISION,
                replacement_panel_catalog.CONTRACT,
            ): choice_panel_catalog.REVISION,
            (
                choice_panel_catalog.REVISION,
                choice_panel_catalog.CONTRACT,
            ): panel_execution_catalog.REVISION,
            (
                panel_execution_catalog.REVISION,
                panel_execution_catalog.CONTRACT,
            ): panel_recovery_catalog.REVISION,
            (
                panel_recovery_catalog.REVISION,
                panel_recovery_catalog.CONTRACT,
            ): panel_inline_catalog.REVISION,
            (
                panel_inline_catalog.REVISION,
                panel_inline_catalog.CONTRACT,
            ): panel_blocks_catalog.REVISION,
            (
                panel_blocks_catalog.REVISION,
                panel_blocks_catalog.CONTRACT,
            ): panel_renewal_catalog.REVISION,
            (
                panel_renewal_catalog.REVISION,
                panel_renewal_catalog.CONTRACT,
            ): panel_retirement_catalog.REVISION,
            (
                panel_retirement_catalog.REVISION,
                panel_retirement_catalog.CONTRACT,
            ): standing_followon_catalog.REVISION,
            (
                standing_followon_catalog.REVISION,
                standing_followon_catalog.CONTRACT,
            ): review_preparation_catalog.REVISION,
            (
                review_preparation_catalog.REVISION,
                review_preparation_catalog.CONTRACT,
            ): observation_validity_catalog.REVISION,
            (
                observation_validity_catalog.REVISION,
                observation_validity_catalog.CONTRACT,
            ): standing_final_catalog.REVISION,
            (
                standing_final_catalog.REVISION,
                standing_final_catalog.CONTRACT,
            ): standing_continuation_catalog.REVISION,
            (
                standing_continuation_catalog.REVISION,
                standing_continuation_catalog.CONTRACT,
            ): standing_successor_catalog.REVISION,
            (
                standing_successor_catalog.REVISION,
                standing_successor_catalog.CONTRACT,
            ): standing_resume_catalog.REVISION,
            (
                standing_resume_catalog.REVISION,
                standing_resume_catalog.CONTRACT,
            ): standing_reentry_catalog.REVISION,
            (
                standing_reentry_catalog.REVISION,
                standing_reentry_catalog.CONTRACT,
            ): standing_return_catalog.REVISION,
            (
                standing_return_catalog.REVISION,
                standing_return_catalog.CONTRACT,
            ): position_zero_catalog.REVISION,
            (
                position_zero_catalog.REVISION,
                position_zero_catalog.CONTRACT,
            ): standing_tenth_catalog.REVISION,
            (
                standing_tenth_catalog.REVISION,
                standing_tenth_catalog.CONTRACT,
            ): standing_eleventh_catalog.REVISION,
            (
                standing_eleventh_catalog.REVISION,
                standing_eleventh_catalog.CONTRACT,
            ): standing_twelfth_catalog.REVISION,
            (
                standing_twelfth_catalog.REVISION,
                standing_twelfth_catalog.CONTRACT,
            ): standing_successions_catalog.REVISION,
            (
                standing_successions_catalog.REVISION,
                standing_successions_catalog.CONTRACT,
            ): standing_expired_catalog.REVISION,
            (
                standing_expired_catalog.REVISION,
                standing_expired_catalog.CONTRACT,
            ): standing_replacement_catalog.REVISION,
        }.get((self.revision, self.contract))

    @property
    def controlled_upgrade(self) -> bool:
        return (
            self.goal == "GameMarketLens/Goal-3"
            and self.environment == "neon-production"
            and self.purpose is Purpose.MIGRATE
            and self.successor is not None
            and self.roles == tuple(Role)
            and self.batch_sha256 is None
        )

    @property
    def key(self) -> str:
        return digest(
            {
                **vars(self),
                "valid_from": self.valid_from.isoformat(),
                "valid_until": self.valid_until.isoformat(),
            }
        )

    def check(
        self, target: Target, role: Role, purpose: Purpose, until: datetime
    ) -> None:
        now = datetime.now(UTC)
        proofs = (self.mapping_receipt, self.safety_receipt, self.fee_receipt)
        if (
            not (
                (
                    self.goal == "GameMarketLens/Goal-2"
                    and purpose in (Purpose.READ, Purpose.MIGRATE)
                )
                or self.controlled_upgrade
                or (self.goal == "GameMarketLens/Goal-3" and purpose is Purpose.READ)
                or (
                    self.goal == "GameMarketLens/Goal-3"
                    and purpose in PAIRED
                    and self.roles == (Role.OWNER,)
                )
            )
            or not isinstance(purpose, Purpose)
            or self.batch_sha256 != (BATCH if purpose in PAIRED else None)
            or self.environment not in ("neon-production", "isolated")
            or self.target_hash != digest(vars(target))
            or not isinstance(role, Role)
            or role not in self.roles
            or len(set(self.roles)) != len(self.roles)
            or not all(isinstance(r, Role) for r in self.roles)
            or self.purpose is not purpose
            or len(set(proofs)) != 3
            or not all(map(checksum, proofs))
            or any(
                t.tzinfo is not UTC for t in (self.valid_from, self.valid_until, until)
            )
            or not self.valid_from <= now < until <= self.valid_until
        ):
            raise Denied


@dataclass(frozen=True)
class Event:
    ticket: UUID
    role: Role
    action: str
    outcome: Outcome | None
    at: datetime
    inventory: Inventory | None = None


class Authority:
    """Issuance and consumption happen together immediately before dispatch."""

    def __init__(self, scope: Scope, journal: Path | None = None) -> None:
        self.scope = scope
        self._key = scope.key
        self._pid = os.getpid()
        self._revoked = False
        self._journal = journal
        self._registered = False
        self._reconciliation: RecoveryEvidence | None = None
        self._claimed = False
        self._upgrade_data: str | None = None
        self._preparation_write: _HistoryWrite | None = None
        self._preparation_checked: UUID | None = None
        self._preparation_attempt: UUID | None = None
        self._preparation_read: tuple[UUID, str, str, str] | None = None
        self._preparation_sessions: set[int] = set()
        self._assessment_ticket: UUID | None = None
        self._assessment_applied = False
        self._followon_checked: UUID | None = None
        self._followon_observation: UUID | None = None
        self._followon_record: FollowOnRecord | None = None
        self._renewal_read: tuple[UUID, str, str, str] | None = None
        self._progress: list[str] = []
        self._failed = False
        self.events: list[Event] = []
        self._open: dict[UUID, tuple[Role, str, datetime]] = {}
        if journal is not None:
            with journal.open("xb"):
                pass
        elif scope.environment != "isolated":
            raise Denied

    @property
    def revoked(self) -> bool:
        return self._revoked

    def successor(self, target: Target, pin: str) -> Authority:
        """Adopt only an independently pinned successor from this directory."""
        if (
            self._revoked
            or self._pid != os.getpid()
            or self.scope.key != self._key
            or self.scope.target_hash != digest(vars(target))
            or self.scope.purpose not in (Purpose.READ, *PAIRED)
            or self._open
            or not self._journal
            or not checksum(pin)
        ):
            raise Denied
        path = self._journal.with_name(f"{pin}.json")
        _, following = launch(path, pin, prior=self.scope)
        self.revoke()
        return following

    def next_rehearsal(self, target: Target, scope: Scope, pin: str) -> Authority:
        """Accept a reviewed replacement time window before any operational change."""
        from dataclasses import replace

        if (
            self._revoked
            or self._pid != os.getpid()
            or not self._journal
            or self._open
            or self.scope.key != self._key
            or self.scope.environment != "isolated"
            or self.scope.purpose is not Purpose.MIGRATE
            or any(
                e.action
                not in {
                    "baseline",
                    "precheck",
                    "controls",
                    "catalog_read",
                    "audit_read",
                }
                for e in self.events
            )
            or type(scope) is not Scope
            or scope.key != pin
            or scope.valid_from <= self.scope.valid_from
            or scope.valid_until <= self.scope.valid_until
            or replace(
                scope,
                valid_from=self.scope.valid_from,
                valid_until=self.scope.valid_until,
            )
            != self.scope
        ):
            raise Denied
        for role in Role:
            scope.check(target, role, Purpose.MIGRATE, scope.valid_until)
        successor = Authority(scope, self._journal.with_name(f"{pin}.jsonl"))
        self.revoke()
        return successor

    def revoke(self) -> None:
        """Preserve open evidence while refusing every new operation."""
        self._revoked = True

    def _register_controlled(
        self, target: Target, pin: str, reconciliation: RecoveryEvidence | None = None
    ) -> None:
        """Called only by the fixed coordinator after checking code and plan pins."""
        self.scope.check(target, Role.OWNER, Purpose.MIGRATE, self.scope.valid_until)
        if (
            self._registered
            or self.events
            or self._open
            or self._revoked
            or not self._journal
            or self._pid != os.getpid()
            or not self.scope.controlled_upgrade
            or self._key != self.scope.key
            or self._key != pin
        ):
            raise Denied
        self._reconciliation = reconciliation
        self._registered = True

    @property
    def upgrade_roles(self) -> dict[str, Role]:
        """SC172 alone requires a second writer and an independent Owner read."""
        if self.scope.controlled_upgrade:
            from game_market_intel.storage.postgresql import panel_renewal_catalog

            if self.scope.successor == panel_renewal_catalog.REVISION:
                roles = {}
                for step, role in UPGRADE_ROLES.items():
                    roles[step] = role
                    if step == "conservation":
                        roles.update(assess=Role.MIGRATION, assessed=Role.OWNER)
                return roles
        return UPGRADE_ROLES.copy()

    def _controlled_step(self, action: str) -> None:
        """Check the action against this contract's ordered ticket sequence."""
        if not self._registered:
            raise Denied
        if action in _SUPPORT_READS:
            # The enclosing observation, role and deadline are checked by issue.
            return
        if self._open:
            raise Denied
        if action == "reconcile":
            if not self.events or self.events[-1].outcome is not Outcome.UNKNOWN:
                raise Denied
            return
        ordered = tuple(step for step in self.upgrade_roles if step != "reconcile")
        position = len(self._progress)
        if (
            self._failed
            or position >= len(ordered)
            or ordered[position] != action
            or self._claimed != (position >= ordered.index("pause"))
        ):
            raise Denied

    def claim_upgrade(self, target: Target, revision: str) -> None:
        """Reserve once per target and revision across plans and process restarts."""
        if (
            self._revoked
            or (
                self.scope.goal != "GameMarketLens/Goal-2"
                and not self.scope.controlled_upgrade
            )
            or self.scope.purpose is not Purpose.MIGRATE
            or not self._journal
            or self._pid != os.getpid()
            or self.scope.key != self._key
        ):
            raise Denied
        if self.scope.controlled_upgrade:
            self.scope.check(
                target, Role.MIGRATION, Purpose.MIGRATE, self.scope.valid_until
            )
            if (
                revision != self.scope.successor
                or not self._registered
                or self._claimed
                or self._open
                or self._failed
                or self._progress != ["baseline", "precheck", "controls"]
            ):
                raise Denied
        if digest(vars(target)) != self.scope.target_hash:
            raise Denied
        key = digest(
            [
                self.scope.environment,
                target.project,
                target.branch,
                target.database,
                revision,
            ]
        )
        path = self._journal.with_name(f"{key}.upgrade")
        if self._reconciliation is not None:
            from tools.database_panel_quiescence import PanelQuiescenceReturn
            from tools.database_suspension import ConnectRecovery, ReleaseRecovery

            self._reconciliation.verify(path, self.scope)
            if type(self._reconciliation) is PanelQuiescenceReturn:
                path = self._reconciliation.after(path)
            elif type(self._reconciliation) is ConnectRecovery:
                path = self._reconciliation.after(path)
            elif type(self._reconciliation) is ReleaseRecovery:
                path = path.with_suffix(".release-upgrade")
            else:
                path = path.with_suffix(".reconciled-upgrade")
        try:
            with path.open("xb", buffering=0) as stream:
                if stream.write(self._key.encode("ascii")) != len(self._key):
                    raise Denied
                os.fsync(stream.fileno())
        except FileExistsError:
            raise Denied from None
        self._claimed = True

    def _record(self, event: Event) -> None:
        self.events.append(event)
        if self._journal:
            data = json.dumps(
                {
                    "scope": self._key,
                    "ticket": event.ticket.hex,
                    "role": event.role,
                    "operation": event.action,
                    "result": event.outcome or "issued",
                    "utc": event.at.isoformat(),
                    **(
                        {"inventory": event.inventory}
                        if event.inventory is not None
                        else {}
                    ),
                },
                sort_keys=True,
            )
            with self._journal.open("ab", buffering=0) as stream:
                raw = (data + "\n").encode("ascii")
                if stream.write(raw) != len(raw):
                    raise Denied
                os.fsync(stream.fileno())

    def issue(
        self, target: Target, role: Role, purpose: Purpose, until: datetime, action: str
    ) -> UUID:
        if (
            self._revoked
            or self._pid != os.getpid()
            or self._key != self.scope.key
            or not re.fullmatch("[a-z_]{3,30}", action)
        ):
            raise Denied
        self.scope.check(target, role, purpose, until)
        if self.scope.controlled_upgrade:
            self._controlled_step(action)
        if (
            purpose is Purpose.READ
            and action != "readback"
            or purpose in PAIRED
            and (action != PAIRED[purpose] or role is not Role.OWNER)
            or purpose is Purpose.MIGRATE
            and self.upgrade_roles.get(action) is not role
            and not (
                (self.scope.environment == "isolated" or self.scope.controlled_upgrade)
                and _SUPPORT_READS.get(action) is role
                and len(self._open) == 1
                and next(iter(self._open.values()))[1]
                in {
                    "baseline",
                    "precheck",
                    "controls",
                    "drain",
                    "quiescent",
                    "postcheck",
                    "conservation",
                    "assessed",
                    "readiness",
                    "switches",
                    "final",
                    "reconcile",
                }
                and until == next(iter(self._open.values()))[2]
            )
        ):
            raise Denied
        ticket = uuid4()
        self._record(Event(ticket, role, action, None, datetime.now(UTC)))
        self._open[ticket] = (role, action, until)
        return ticket

    def in_flight(
        self, target: Target, role: Role, until: datetime
    ) -> tuple[UUID, str]:
        """Bound context for the reviewed in-process migration adapter only."""
        self.scope.check(target, role, Purpose.MIGRATE, until)
        if (
            self._revoked
            or self._pid != os.getpid()
            or self.scope.key != self._key
            or not (
                self.scope.environment == "isolated"
                or (self.scope.controlled_upgrade and self._registered)
            )
            or not self._open
        ):
            raise Denied
        ticket = next(reversed(self._open))
        bound, action, deadline = self._open[ticket]
        if bound is not role or until != deadline:
            raise Denied
        return ticket, action

    @property
    def dispatch_bound(self) -> bool:
        return self._upgrade_data == "closeout"

    @property
    def renewal_bound(self) -> bool:
        return self._upgrade_data == "renewal"

    def _bind_data(
        self, target: Target, ticket: UUID, until: datetime, action: str
    ) -> None:
        """At most one plan-specific data handoff on the claimed upgrade."""
        if (
            self._upgrade_data is not None
            or not self._claimed
            or not self.scope.controlled_upgrade
            or self.in_flight(target, Role.MIGRATION, until) != (ticket, "upgrade")
        ):
            raise Denied
        self._upgrade_data = action

    def bind_dispatch(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import dispatch_recovery_catalog

        if self.scope.successor != dispatch_recovery_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "closeout")

    @property
    def panel_bound(self) -> bool:
        return self._upgrade_data == "panel"

    def bind_panel(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import independent_panel_catalog

        if self.scope.successor != independent_panel_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "panel")

    @property
    def combined_bound(self) -> bool:
        return self._upgrade_data == "combined"

    def bind_combined(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import combined_panel_catalog

        if self.scope.successor != combined_panel_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "combined")

    @property
    def ordered_bound(self) -> bool:
        return self._upgrade_data == "ordered"

    def bind_ordered(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import ordered_panel_catalog

        if self.scope.successor != ordered_panel_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "ordered")

    @property
    def citation_bound(self) -> bool:
        return self._upgrade_data == "citation"

    def bind_citation(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import citation_panel_catalog

        if self.scope.successor != citation_panel_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "citation")

    @property
    def replacement_bound(self) -> bool:
        return self._upgrade_data == "replacement"

    def bind_replacement(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import replacement_panel_catalog

        if self.scope.successor != replacement_panel_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "replacement")

    @property
    def choice_bound(self) -> bool:
        return self._upgrade_data == "choice"

    def bind_choice(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import choice_panel_catalog

        if self.scope.successor != choice_panel_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "choice")

    @property
    def execution_bound(self) -> bool:
        return self._upgrade_data == "execution"

    def bind_execution(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import panel_execution_catalog

        if self.scope.successor != panel_execution_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "execution")

    @property
    def panel_recovery_bound(self) -> bool:
        return self._upgrade_data == "panel_recovery"

    def bind_panel_recovery(
        self, target: Target, ticket: UUID, until: datetime
    ) -> None:
        from game_market_intel.storage.postgresql import panel_recovery_catalog

        if self.scope.successor != panel_recovery_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "panel_recovery")

    @property
    def panel_inline_bound(self) -> bool:
        return self._upgrade_data == "panel_inline"

    def bind_panel_inline(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import panel_inline_catalog

        if self.scope.successor != panel_inline_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "panel_inline")

    @property
    def panel_blocks_bound(self) -> bool:
        return self._upgrade_data == "panel_blocks"

    def bind_panel_blocks(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import panel_blocks_catalog

        if self.scope.successor != panel_blocks_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "panel_blocks")

    @property
    def panel_renewal_bound(self) -> bool:
        return self._upgrade_data == "panel_renewal"

    def bind_panel_renewal(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import panel_renewal_catalog

        if self.scope.successor != panel_renewal_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "panel_renewal")

    @property
    def panel_retirement_bound(self) -> bool:
        return self._upgrade_data == "panel_retirement"

    def bind_panel_retirement(
        self, target: Target, ticket: UUID, until: datetime
    ) -> None:
        from game_market_intel.storage.postgresql import panel_retirement_catalog

        if self.scope.successor != panel_retirement_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "panel_retirement")

    @property
    def followon_bound(self) -> bool:
        return self._upgrade_data == "standing_followon"

    @contextmanager
    def _followon(
        self, target: Target, ticket: UUID, until: datetime
    ) -> Iterator[None]:
        """Consume before DDL. A failed or ambiguous write cannot use it again."""
        from game_market_intel.storage.postgresql import standing_followon_catalog

        if self.scope.successor != standing_followon_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "standing_followon")
        yield
        if self.in_flight(target, Role.MIGRATION, until) != (ticket, "upgrade"):
            raise Denied
        self._followon_checked = ticket

    def followon_checked(self, ticket: UUID) -> bool:
        """Precommit evidence only. The writer owns commit and acknowledgement."""
        return self.followon_bound and self._followon_checked == ticket

    @property
    def review_preparation_bound(self) -> bool:
        return self._upgrade_data == "review_preparation"

    @property
    def observation_validity_bound(self) -> bool:
        return self._upgrade_data == "observation_validity"

    @property
    def standing_final_bound(self) -> bool:
        return self._upgrade_data == "standing_final"

    @property
    def standing_continuation_bound(self) -> bool:
        return self._upgrade_data == "standing_continuation"

    @property
    def standing_successor_bound(self) -> bool:
        return self._upgrade_data == "standing_successor"

    @property
    def standing_resume_bound(self) -> bool:
        return self._upgrade_data == "standing_resume"

    @property
    def standing_reentry_bound(self) -> bool:
        return self._upgrade_data == "standing_reentry"

    @property
    def standing_return_bound(self) -> bool:
        return self._upgrade_data == "standing_return"

    @property
    def position_zero_bound(self) -> bool:
        return self._upgrade_data == "position_zero"

    @property
    def standing_tenth_bound(self) -> bool:
        return self._upgrade_data == "standing_tenth"

    @property
    def standing_eleventh_bound(self) -> bool:
        return self._upgrade_data == "standing_eleventh"

    @property
    def standing_twelfth_bound(self) -> bool:
        return self._upgrade_data == "standing_twelfth"

    @property
    def standing_successions_bound(self) -> bool:
        return self._upgrade_data == "standing_successions"

    @property
    def standing_expired_bound(self) -> bool:
        return self._upgrade_data == "standing_expired"

    @property
    def standing_replacement_bound(self) -> bool:
        return self._upgrade_data == "standing_replacement"

    @contextmanager
    def _review_preparation(self, change: ReviewPreparationWrite) -> Iterator[None]:
        from tools.database_migration import ReviewPreparationWrite

        if type(change) is not ReviewPreparationWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _observation_validity(self, change: ObservationValidityWrite) -> Iterator[None]:
        from tools.database_migration import ObservationValidityWrite

        if type(change) is not ObservationValidityWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_final(self, change: StandingFinalWrite) -> Iterator[None]:
        from tools.database_migration import StandingFinalWrite

        if type(change) is not StandingFinalWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_continuation(
        self, change: StandingContinuationWrite
    ) -> Iterator[None]:
        from tools.database_migration import StandingContinuationWrite

        if type(change) is not StandingContinuationWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_successor(self, change: StandingSuccessorWrite) -> Iterator[None]:
        from tools.database_migration import StandingSuccessorWrite

        if type(change) is not StandingSuccessorWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_resume(self, change: StandingResumeWrite) -> Iterator[None]:
        from tools.database_migration import StandingResumeWrite

        if type(change) is not StandingResumeWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_reentry(self, change: StandingReentryWrite) -> Iterator[None]:
        from tools.database_migration import StandingReentryWrite

        if type(change) is not StandingReentryWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_return(self, change: StandingReturnWrite) -> Iterator[None]:
        from tools.database_migration import StandingReturnWrite

        if type(change) is not StandingReturnWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _position_zero(self, change: PositionZeroWrite) -> Iterator[None]:
        from tools.database_migration import PositionZeroWrite

        if type(change) is not PositionZeroWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_tenth(self, change: StandingTenthWrite) -> Iterator[None]:
        from tools.database_migration import StandingTenthWrite

        if type(change) is not StandingTenthWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_eleventh(self, change: StandingEleventhWrite) -> Iterator[None]:
        from tools.database_migration import StandingEleventhWrite

        if type(change) is not StandingEleventhWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_twelfth(self, change: StandingTwelfthWrite) -> Iterator[None]:
        from tools.database_migration import StandingTwelfthWrite

        if type(change) is not StandingTwelfthWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_successions(self, change: StandingSuccessionsWrite) -> Iterator[None]:
        from tools.database_migration import StandingSuccessionsWrite

        if type(change) is not StandingSuccessionsWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_expired(self, change: StandingExpiredWrite) -> Iterator[None]:
        from tools.database_migration import StandingExpiredWrite

        if type(change) is not StandingExpiredWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _standing_replacement(self, change: StandingReplacementWrite) -> Iterator[None]:
        from tools.database_migration import StandingReplacementWrite

        if type(change) is not StandingReplacementWrite:
            raise Denied
        with self._install_history(change):
            yield

    @contextmanager
    def _install_history(self, change: _HistoryWrite) -> Iterator[None]:
        """Consume one revision-specific installation, even on rollback."""
        from tools.database_migration import (
            ObservationValidityUpgrade,
            ObservationValidityWrite,
            PositionZeroUpgrade,
            PositionZeroWrite,
            ReviewPreparationUpgrade,
            ReviewPreparationWrite,
            StandingContinuationUpgrade,
            StandingContinuationWrite,
            StandingEleventhUpgrade,
            StandingEleventhWrite,
            StandingExpiredUpgrade,
            StandingExpiredWrite,
            StandingFinalUpgrade,
            StandingFinalWrite,
            StandingReentryUpgrade,
            StandingReentryWrite,
            StandingReplacementUpgrade,
            StandingReplacementWrite,
            StandingResumeUpgrade,
            StandingResumeWrite,
            StandingReturnUpgrade,
            StandingReturnWrite,
            StandingSuccessionsUpgrade,
            StandingSuccessionsWrite,
            StandingSuccessorUpgrade,
            StandingSuccessorWrite,
            StandingTenthUpgrade,
            StandingTenthWrite,
            StandingTwelfthUpgrade,
            StandingTwelfthWrite,
        )

        if (
            type(change) is ReviewPreparationWrite
            and type(change.plan) is ReviewPreparationUpgrade
        ):
            action = "review_preparation"
        elif (
            type(change) is ObservationValidityWrite
            and type(change.plan) is ObservationValidityUpgrade
        ):
            action = "observation_validity"
        elif (
            type(change) is StandingFinalWrite
            and type(change.plan) is StandingFinalUpgrade
        ):
            action = "standing_final"
        elif (
            type(change) is StandingContinuationWrite
            and type(change.plan) is StandingContinuationUpgrade
        ):
            action = "standing_continuation"
        elif (
            type(change) is StandingSuccessorWrite
            and type(change.plan) is StandingSuccessorUpgrade
        ):
            action = "standing_successor"
        elif (
            type(change) is StandingResumeWrite
            and type(change.plan) is StandingResumeUpgrade
        ):
            action = "standing_resume"
        elif (
            type(change) is StandingReentryWrite
            and type(change.plan) is StandingReentryUpgrade
        ):
            action = "standing_reentry"
        elif (
            type(change) is StandingReturnWrite
            and type(change.plan) is StandingReturnUpgrade
        ):
            action = "standing_return"
        elif (
            type(change) is PositionZeroWrite
            and type(change.plan) is PositionZeroUpgrade
        ):
            action = "position_zero"
        elif (
            type(change) is StandingTenthWrite
            and type(change.plan) is StandingTenthUpgrade
        ):
            action = "standing_tenth"
        elif (
            type(change) is StandingEleventhWrite
            and type(change.plan) is StandingEleventhUpgrade
        ):
            action = "standing_eleventh"
        elif (
            type(change) is StandingTwelfthWrite
            and type(change.plan) is StandingTwelfthUpgrade
        ):
            action = "standing_twelfth"
        elif (
            type(change) is StandingSuccessionsWrite
            and type(change.plan) is StandingSuccessionsUpgrade
        ):
            action = "standing_successions"
        elif (
            type(change) is StandingExpiredWrite
            and type(change.plan) is StandingExpiredUpgrade
        ):
            action = "standing_expired"
        elif (
            type(change) is StandingReplacementWrite
            and type(change.plan) is StandingReplacementUpgrade
        ):
            action = "standing_replacement"
        else:
            raise Denied
        if self._reconciliation is not None:
            from dataclasses import asdict

            from tools.database_succession_return import SuccessionReturn

            if (
                type(change) is not StandingSuccessionsWrite
                or type(self._reconciliation) is not SuccessionReturn
                or not self._claimed
                or change.plan.recovery != digest(asdict(self._reconciliation))
            ):
                raise Denied
        if (
            change.authority is not self
            or change.used
            or self.scope.successor != change.plan.after.revision
        ):
            raise Denied
        change.plan.validate(self)
        target, ticket, until = change.target, change.ticket, change.until
        self._bind_data(target, ticket, until, action)
        self._preparation_write = change
        try:
            yield
            if not change.used or self.in_flight(target, Role.MIGRATION, until) != (
                ticket,
                "upgrade",
            ):
                raise Denied
            # Consumption alone cannot establish the stamp or the preserved history.
            change.verify_installed()
            self._preparation_checked = ticket
        finally:
            self._preparation_write = None

    def review_preparation_checked(self, ticket: UUID) -> bool:
        return self.review_preparation_bound and self._preparation_checked == ticket

    def observation_validity_checked(self, ticket: UUID) -> bool:
        return self.observation_validity_bound and self._preparation_checked == ticket

    def standing_final_checked(self, ticket: UUID) -> bool:
        return self.standing_final_bound and self._preparation_checked == ticket

    def standing_continuation_checked(self, ticket: UUID) -> bool:
        return self.standing_continuation_bound and self._preparation_checked == ticket

    def standing_successor_checked(self, ticket: UUID) -> bool:
        return self.standing_successor_bound and self._preparation_checked == ticket

    def standing_resume_checked(self, ticket: UUID) -> bool:
        return self.standing_resume_bound and self._preparation_checked == ticket

    def standing_reentry_checked(self, ticket: UUID) -> bool:
        return self.standing_reentry_bound and self._preparation_checked == ticket

    def standing_return_checked(self, ticket: UUID) -> bool:
        return self.standing_return_bound and self._preparation_checked == ticket

    def position_zero_checked(self, ticket: UUID) -> bool:
        return self.position_zero_bound and self._preparation_checked == ticket

    def standing_tenth_checked(self, ticket: UUID) -> bool:
        return self.standing_tenth_bound and self._preparation_checked == ticket

    def standing_eleventh_checked(self, ticket: UUID) -> bool:
        return self.standing_eleventh_bound and self._preparation_checked == ticket

    def standing_twelfth_checked(self, ticket: UUID) -> bool:
        return self.standing_twelfth_bound and self._preparation_checked == ticket

    def standing_successions_checked(self, ticket: UUID) -> bool:
        return self.standing_successions_bound and self._preparation_checked == ticket

    def standing_expired_checked(self, ticket: UUID) -> bool:
        return self.standing_expired_bound and self._preparation_checked == ticket

    def standing_replacement_checked(self, ticket: UUID) -> bool:
        return self.standing_replacement_bound and self._preparation_checked == ticket

    def observe_review_preparation(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: ReviewPreparationUpgrade,
    ) -> str:
        if not self.review_preparation_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_observation_validity(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: ObservationValidityUpgrade,
    ) -> str:
        if not self.observation_validity_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_final(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingFinalUpgrade,
    ) -> str:
        if not self.standing_final_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_continuation(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingContinuationUpgrade,
    ) -> str:
        if not self.standing_continuation_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_successor(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingSuccessorUpgrade,
    ) -> str:
        if not self.standing_successor_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_resume(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingResumeUpgrade,
    ) -> str:
        if not self.standing_resume_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_reentry(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingReentryUpgrade,
    ) -> str:
        if not self.standing_reentry_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_return(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingReturnUpgrade,
    ) -> str:
        if not self.standing_return_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_position_zero(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: PositionZeroUpgrade,
    ) -> str:
        if not self.position_zero_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_tenth(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingTenthUpgrade,
    ) -> str:
        if not self.standing_tenth_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_eleventh(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingEleventhUpgrade,
    ) -> str:
        if not self.standing_eleventh_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_twelfth(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingTwelfthUpgrade,
    ) -> str:
        if not self.standing_twelfth_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_successions(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingSuccessionsUpgrade,
    ) -> str:
        if not self.standing_successions_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_expired(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingExpiredUpgrade,
    ) -> str:
        if not self.standing_expired_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def observe_standing_replacement(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: StandingReplacementUpgrade,
    ) -> str:
        if not self.standing_replacement_bound:
            raise Denied
        return self._observe_history(c, target, until, plan)

    def _observe_history(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        plan: _HistoryPlan,
    ) -> str:
        """Consume this Owner read once, even if the history check fails."""
        from sqlalchemy import Connection

        from game_market_intel.storage.postgresql import (
            observation_validity_upgrade,
            position_zero_upgrade,
            review_preparation_upgrade,
            standing_continuation_upgrade,
            standing_eleventh_upgrade,
            standing_expired_upgrade,
            standing_final_upgrade,
            standing_reentry_upgrade,
            standing_replacement_upgrade,
            standing_resume_upgrade,
            standing_return_upgrade,
            standing_successions_upgrade,
            standing_successor_upgrade,
            standing_tenth_upgrade,
            standing_twelfth_upgrade,
        )
        from tools.database_migration import (
            ObservationValidityUpgrade,
            PositionZeroUpgrade,
            ReviewPreparationUpgrade,
            StandingContinuationUpgrade,
            StandingEleventhUpgrade,
            StandingExpiredUpgrade,
            StandingFinalUpgrade,
            StandingReentryUpgrade,
            StandingReplacementUpgrade,
            StandingResumeUpgrade,
            StandingReturnUpgrade,
            StandingSuccessionsUpgrade,
            StandingSuccessorUpgrade,
            StandingTenthUpgrade,
            StandingTwelfthUpgrade,
        )

        if type(plan) is ReviewPreparationUpgrade and self.review_preparation_bound:
            verify_readback = review_preparation_upgrade.verify_readback
        elif (
            type(plan) is ObservationValidityUpgrade and self.observation_validity_bound
        ):
            verify_readback = observation_validity_upgrade.verify_readback
        elif type(plan) is StandingFinalUpgrade and self.standing_final_bound:
            verify_readback = standing_final_upgrade.verify_readback
        elif (
            type(plan) is StandingContinuationUpgrade
            and self.standing_continuation_bound
        ):
            verify_readback = standing_continuation_upgrade.verify_readback
        elif type(plan) is StandingSuccessorUpgrade and self.standing_successor_bound:
            verify_readback = standing_successor_upgrade.verify_readback
        elif type(plan) is StandingResumeUpgrade and self.standing_resume_bound:
            verify_readback = standing_resume_upgrade.verify_readback
        elif type(plan) is StandingReentryUpgrade and self.standing_reentry_bound:
            verify_readback = standing_reentry_upgrade.verify_readback
        elif type(plan) is StandingReturnUpgrade and self.standing_return_bound:
            verify_readback = standing_return_upgrade.verify_readback
        elif type(plan) is PositionZeroUpgrade and self.position_zero_bound:
            verify_readback = position_zero_upgrade.verify_readback
        elif type(plan) is StandingTenthUpgrade and self.standing_tenth_bound:
            verify_readback = standing_tenth_upgrade.verify_readback
        elif type(plan) is StandingEleventhUpgrade and self.standing_eleventh_bound:
            verify_readback = standing_eleventh_upgrade.verify_readback
        elif type(plan) is StandingTwelfthUpgrade and self.standing_twelfth_bound:
            verify_readback = standing_twelfth_upgrade.verify_readback
        elif (
            type(plan) is StandingSuccessionsUpgrade and self.standing_successions_bound
        ):
            verify_readback = standing_successions_upgrade.verify_readback
        elif type(plan) is StandingExpiredUpgrade and self.standing_expired_bound:
            verify_readback = None
        elif (
            type(plan) is StandingReplacementUpgrade and self.standing_replacement_bound
        ):
            verify_readback = None
        else:
            raise Denied
        ticket, step = self.in_flight(target, Role.OWNER, until)
        if (
            self._preparation_checked is None
            or step not in PREPARATION_CHECKS
            or self._preparation_attempt == ticket
            or self._preparation_read is not None
            or not isinstance(c, Connection)
        ):
            raise Denied
        plan.validate(self)
        self._preparation_attempt = ticket
        tx = c.get_transaction()

        def active() -> None:
            if (
                tx is None
                or c.closed
                or c.invalidated
                or not c.in_transaction()
                or c.in_nested_transaction()
                or c.get_transaction() is not tx
                or self.in_flight(target, Role.OWNER, until) != (ticket, step)
            ):
                raise Denied

        def session() -> int:
            active()
            row = c.exec_driver_sql(
                "SELECT current_database(),session_user,current_user=session_user "
                "AND NOT pg_is_in_recovery(),current_setting('transaction_isolation'),"
                "current_setting('transaction_read_only'),pg_backend_pid(),"
                "(SELECT version_num FROM public.gmi_alembic_version)"
            ).one()
            active()
            database, owner, valid, isolation, mode, pid, revision = row
            if (
                revision != plan.after.revision
                or database != target.database
                or owner != target.owner
                or valid is not True
                or isolation != "repeatable read"
                or mode != "on"
                or type(pid) is not int
                or pid <= 0
            ):
                raise Denied
            return pid

        pid = session()
        if pid in self._preparation_sessions:
            raise Denied
        self._preparation_sessions.add(pid)
        if type(plan) is StandingExpiredUpgrade:
            standing_expired_upgrade.verify_readback(c, plan.history, until, step)
        elif type(plan) is StandingReplacementUpgrade:
            standing_replacement_upgrade.verify_readback(c, plan.history, until, step)
        elif verify_readback is not None:
            verify_readback(c, plan.history, until, step)
        else:
            raise Denied
        if session() != pid:
            raise Denied
        plan.validate(self)
        reviewed = plan.receipt()
        proof = digest([ticket.hex, step, reviewed, pid, uuid4().hex])
        self._preparation_read = (ticket, step, reviewed, proof)
        return proof

    def observed_preparation(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.review_preparation_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_validity(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.observation_validity_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_final(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_final_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_continuation(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_continuation_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_successor(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_successor_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_resume(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_resume_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_reentry(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_reentry_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_return(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_return_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_position_zero(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.position_zero_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_tenth(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_tenth_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_eleventh(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_eleventh_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_twelfth(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_twelfth_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_successions(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_successions_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_expired(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_expired_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    def observed_standing_replacement(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        expected = (ticket, step, reviewed, proof)
        return (
            self.standing_replacement_bound
            and type(proof) is str
            and self._preparation_read == expected
        )

    @contextmanager
    def _assessment(
        self, target: Target, ticket: UUID, until: datetime
    ) -> Iterator[None]:
        """Consume before entering SQL. A failure never reopens this ticket."""
        if (
            not self.panel_renewal_bound
            or self._assessment_ticket is not None
            or self.in_flight(target, Role.MIGRATION, until) != (ticket, "assess")
        ):
            raise Denied
        self._assessment_ticket = ticket
        yield
        if self.in_flight(target, Role.MIGRATION, until) != (ticket, "assess"):
            raise Denied
        self._assessment_applied = True

    def assessment_applied(self, ticket: UUID) -> bool:
        """The handler returned. Commit acknowledgement and readback are separate."""
        return self._assessment_applied and self._assessment_ticket == ticket

    def bind_renewal(self, target: Target, ticket: UUID, until: datetime) -> None:
        from game_market_intel.storage.postgresql import standing_extension_catalog

        if self.scope.successor != standing_extension_catalog.REVISION:
            raise Denied
        self._bind_data(target, ticket, until, "renewal")

    def observe_renewal(
        self,
        c: Connection,
        target: Target,
        until: datetime,
        decision: Extension | FollowOn,
        reviewed: str,
    ) -> str:
        """Issue evidence only after this Owner ticket reads back the renewal."""
        from sqlalchemy import Connection

        from tools.standing_extension import Extension, Renewal
        from tools.standing_followon import FollowOn

        ticket, step = self.in_flight(target, Role.OWNER, until)
        if (
            not (
                (self.renewal_bound and type(decision) is Extension)
                or (
                    self.followon_bound
                    and self._followon_checked is not None
                    and type(decision) is FollowOn
                )
            )
            or self._renewal_read is not None
            or step not in RENEWAL_CHECKS
            or not isinstance(c, Connection)
            or c.closed
            or c.invalidated
            or not c.in_transaction()
            or c.in_nested_transaction()
        ):
            raise Denied
        if self.followon_bound:
            if self._followon_observation == ticket:
                raise Denied
            self._followon_observation = ticket
        tx = c.get_transaction()
        row = c.exec_driver_sql(
            "SELECT current_database(),session_user,current_user=session_user "
            "AND NOT pg_is_in_recovery() "
            "AND current_setting('transaction_isolation')='repeatable read',"
            "(SELECT version_num FROM public.gmi_alembic_version)"
        ).one()
        if tuple(row) != (target.database, target.owner, True, self.scope.successor):
            raise Denied
        if type(decision) is FollowOn:
            from tools.database_standing_followon import readback

            if c.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on":
                raise Denied
            record: Renewal = readback(c, decision, reviewed=reviewed)
            decision.readback(record, datetime.now(UTC))
            if self._followon_record is not None and self._followon_record != record:
                raise Denied
            restored = c.exec_driver_sql("SELECT current_user=session_user")
            if restored.scalar_one() is not True:
                raise Denied
        elif type(decision) is Extension:
            from tools.database_standing_extension import read_renewal

            record = read_renewal(c, decision, reviewed=reviewed)
        else:
            raise Denied
        if (
            record.evidence != reviewed
            or tx is None
            or c.get_transaction() is not tx
            or c.invalidated
            or self.in_flight(target, Role.OWNER, until) != (ticket, step)
        ):
            raise Denied
        if type(decision) is FollowOn:
            from tools.standing_followon import FollowOnRecord

            if type(record) is not FollowOnRecord:
                raise Denied
            self._followon_record = record
        proof = digest([ticket.hex, step, reviewed, uuid4().hex])
        self._renewal_read = (ticket, step, reviewed, proof)
        return proof

    def followon_record(
        self, target: Target, until: datetime, decision: FollowOn, proof: str
    ) -> FollowOnRecord:
        """Hand off the verified row within this Owner read, before closing it."""
        from tools.standing_followon import FollowOn

        ticket, step = self.in_flight(target, Role.OWNER, until)
        row = self._followon_record
        if (
            type(decision) is not FollowOn
            or type(proof) is not str
            or not self.followon_bound
            or row is None
            or self._followon_observation != ticket
            or step not in RENEWAL_CHECKS
            or not self.observed_renewal(ticket, step, decision.evidence, proof)
        ):
            raise Denied
        decision.readback(row, datetime.now(UTC))
        return row

    def observed_renewal(
        self, ticket: UUID, step: str, reviewed: str, proof: str
    ) -> bool:
        return self._renewal_read == (ticket, step, reviewed, proof)

    def finish(
        self, ticket: UUID, outcome: Outcome, *, inventory: Inventory | None = None
    ) -> None:
        if ticket not in self._open or not isinstance(outcome, Outcome):
            raise Denied
        role, action, _ = self._open[ticket]
        if action == "upgrade" and outcome is Outcome.ACK:
            from game_market_intel.storage.postgresql import (
                observation_validity_catalog,
                position_zero_catalog,
                review_preparation_catalog,
                standing_continuation_catalog,
                standing_eleventh_catalog,
                standing_expired_catalog,
                standing_final_catalog,
                standing_reentry_catalog,
                standing_replacement_catalog,
                standing_resume_catalog,
                standing_return_catalog,
                standing_successions_catalog,
                standing_successor_catalog,
                standing_tenth_catalog,
                standing_twelfth_catalog,
            )

            if self.followon_bound and not self.followon_checked(ticket):
                raise Denied
            if self.scope.controlled_upgrade:
                successor = self.scope.successor
                if (
                    (
                        successor == review_preparation_catalog.REVISION
                        and not self.review_preparation_checked(ticket)
                    )
                    or (
                        successor == observation_validity_catalog.REVISION
                        and not self.observation_validity_checked(ticket)
                    )
                    or (
                        successor == standing_final_catalog.REVISION
                        and not self.standing_final_checked(ticket)
                    )
                    or (
                        successor == standing_continuation_catalog.REVISION
                        and not self.standing_continuation_checked(ticket)
                    )
                    or (
                        successor == standing_successor_catalog.REVISION
                        and not self.standing_successor_checked(ticket)
                    )
                    or (
                        successor == standing_resume_catalog.REVISION
                        and not self.standing_resume_checked(ticket)
                    )
                    or (
                        successor == standing_reentry_catalog.REVISION
                        and not self.standing_reentry_checked(ticket)
                    )
                    or (
                        successor == standing_return_catalog.REVISION
                        and not self.standing_return_checked(ticket)
                    )
                    or (
                        successor == position_zero_catalog.REVISION
                        and not self.position_zero_checked(ticket)
                    )
                    or (
                        successor == standing_tenth_catalog.REVISION
                        and not self.standing_tenth_checked(ticket)
                    )
                    or (
                        successor == standing_eleventh_catalog.REVISION
                        and not self.standing_eleventh_checked(ticket)
                    )
                    or (
                        successor == standing_twelfth_catalog.REVISION
                        and not self.standing_twelfth_checked(ticket)
                    )
                    or (
                        successor == standing_successions_catalog.REVISION
                        and not self.standing_successions_checked(ticket)
                    )
                    or (
                        successor == standing_expired_catalog.REVISION
                        and not self.standing_expired_checked(ticket)
                    )
                    or (
                        successor == standing_replacement_catalog.REVISION
                        and not self.standing_replacement_checked(ticket)
                    )
                ):
                    raise Denied
        if action == "assess" and outcome is Outcome.ACK:
            if not self.assessment_applied(ticket):
                raise Denied
        if inventory is not None:
            if action != PAIRED.get(self.scope.purpose) or role is not Role.OWNER:
                raise Denied
            complete = all(map(all, checked(inventory, action)))
            if outcome is not (Outcome.OK if complete else Outcome.INCOMPLETE):
                raise Denied
        elif outcome is Outcome.INCOMPLETE or (
            action in PAIRED.values() and outcome is Outcome.OK
        ):
            raise Denied
        if self.scope.controlled_upgrade and ticket != next(reversed(self._open)):
            raise Denied
        if self._renewal_read is not None and self._renewal_read[0] == ticket:
            self._renewal_read = None
        if (
            (
                self.review_preparation_bound
                or self.observation_validity_bound
                or self.standing_final_bound
                or self.standing_continuation_bound
                or self.standing_successor_bound
                or self.standing_resume_bound
                or self.standing_reentry_bound
                or self.standing_return_bound
                or self.position_zero_bound
                or self.standing_tenth_bound
                or self.standing_eleventh_bound
                or self.standing_twelfth_bound
                or self.standing_successions_bound
                or self.standing_expired_bound
                or self.standing_replacement_bound
            )
            and action in PREPARATION_CHECKS
            and outcome is Outcome.OK
            and (
                self._preparation_read is None
                or self._preparation_read[:2] != (ticket, action)
            )
        ):
            raise Denied
        if self._preparation_read is not None and self._preparation_read[0] == ticket:
            self._preparation_read = None
        del self._open[ticket]
        event = Event(ticket, role, action, outcome, datetime.now(UTC), inventory)
        self._record(event)
        if self.scope.controlled_upgrade:
            expected = (
                Outcome.ACK
                if action
                in {"pause", "suspend", "upgrade", "assess", "resume", "restore"}
                else Outcome.OK
            )
            if outcome is not expected or action == "reconcile":
                self._failed = True
            elif action not in _SUPPORT_READS:
                self._progress.append(action)


def _unique(items: list[tuple[str, object]]) -> dict[str, object]:
    data = dict(items)
    if len(items) != len(data):
        raise Denied
    return data


def launch(
    path: Path, pin: str, *, prior: Scope | None = None
) -> tuple[Target, Authority]:
    """Consume one pinned read plan. Never poll files or accept secret inputs."""
    from game_market_intel.storage.postgresql.coverage_editions_catalog import (
        CONTRACT,
        REVISION,
    )
    from tools.database_session import Target

    if (
        not path.is_absolute()
        or path.is_symlink()
        or not path.is_file()
        or path.suffix != ".json"
        or path.stat().st_size > 8192
        or not checksum(pin)
    ):
        raise Denied
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise Denied
    plan = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    fields = {
        "target",
        "goal",
        "environment",
        "purpose",
        "roles",
        "revision",
        "contract",
        "mapping_receipt",
        "safety_receipt",
        "fee_receipt",
        "from_utc",
        "until_utc",
        "provider_calls",
        "mutations",
    }
    if plan.get("purpose") in PAIRED:
        fields.add("batch_sha256")
    # A fresh origin review must name the exact metadata authority. A new
    # timestamp, a different purpose string or the old evidence alone never
    # authorizes access to protected bytes. No other transition is registered.
    if prior is not None and prior.purpose != plan.get("purpose"):
        fields.add("from_scope_sha256")
        if (
            prior.purpose is not Purpose.ARCHIVE
            or plan.get("purpose") != Purpose.ORIGIN
            or prior.goal != "GameMarketLens/Goal-3"
            or prior.roles != (Role.OWNER,)
            or prior.batch_sha256 != BATCH
            or plan.get("from_scope_sha256") != prior.key
            or plan.get("safety_receipt")
            in (prior.safety_receipt, prior.mapping_receipt, prior.fee_receipt)
        ):
            raise Denied
    if (
        set(plan) != fields
        or plan["environment"] != "neon-production"
        or plan["purpose"] not in (Purpose.READ, *PAIRED)
        or plan["revision"] != REVISION
        or plan["contract"] != CONTRACT
        or any(
            type(plan[k]) is not int or plan[k] != 0
            for k in ("provider_calls", "mutations")
        )
    ):
        raise Denied
    target = Target(**plan["target"])
    scope = Scope(
        plan["goal"],
        plan["environment"],
        digest(vars(target)),
        Purpose(plan["purpose"]),
        plan["revision"],
        plan["contract"],
        tuple(Role(r) for r in plan["roles"]),
        plan["mapping_receipt"],
        plan["safety_receipt"],
        plan["fee_receipt"],
        datetime.fromisoformat(plan["from_utc"]),
        datetime.fromisoformat(plan["until_utc"]),
        plan.get("batch_sha256"),
    )
    if not scope.roles or (
        prior is not None
        and (
            prior.environment != scope.environment
            or prior.target_hash != scope.target_hash
            or prior.goal != scope.goal
            or prior.batch_sha256 != scope.batch_sha256
            or prior.roles != scope.roles
            or prior.revision != scope.revision
            or prior.contract != scope.contract
            or prior.valid_from >= scope.valid_from
            or prior.key == scope.key
        )
    ):
        raise Denied
    scope.check(target, scope.roles[0], scope.purpose, scope.valid_until)
    return target, Authority(scope, path.with_name(f"{pin}.audit.jsonl"))
