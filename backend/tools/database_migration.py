"""Ordered migration coordinator for reviewed, in-process adapters only.

No SQL, secrets, workflow steps or service commands come from a request.
Each adapter owns its independent connection, identity and catalog queries,
transaction timeouts, and durable evidence. No production revision is armed
by installing this module.
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import Protocol
from uuid import UUID

from alembic.config import Config
from sqlalchemy import Connection

from tools.database_diagnostics import (
    Denied,
    Failure,
    Outcome,
    Role,
    Stage,
    capture,
    collect_diagnostics,
    diagnose,
    record_failure,
)
from tools.database_hosting import PlatformBudget, Verified, verify_confirmation
from tools.database_lifecycle import Lifecycle
from tools.database_plan import UPGRADE_ROLES, Authority, Purpose, checksum, digest
from tools.database_reconciliation import Reconciliation
from tools.database_session import Target
from tools.database_suspension import (
    ConnectRecovery,
    RecoveryEvidence,
    ReleaseRecovery,
    SuspensionRecovery,
)


@dataclass(frozen=True)
class Catalog:
    revision: str
    contract: str
    full: str
    compact: str
    access: str

    @property
    def pins(self) -> tuple[str, str, str, str]:
        return self.revision, self.contract, self.full, self.compact


def _admitted(environment: str, before: Catalog, after: Catalog) -> bool:
    """Register the forward pair separately from the older isolated exercise."""
    from game_market_intel.storage.postgresql import (
        coverage_editions_catalog as new,
    )
    from game_market_intel.storage.postgresql import (
        reading_recovery_catalog as old,
    )

    if environment == "neon-production":
        from game_market_intel.storage.postgresql import (
            acquisition_catalog,
            citation_recovery_catalog,
            cited_catalog,
            comparison_resume_catalog,
            continuation_catalog,
            dispatch_recovery_catalog,
            draft_catalog,
            intake_catalog,
            inventory_transfer_catalog,
            key_order_catalog,
            lookup_catalog,
            lookup_retry_catalog,
            observer_retry_catalog,
            product_observation_catalog,
            provider_catalog,
            recheck_catalog,
            recheck_transfer_catalog,
            registered_recovery_catalog,
            resume_catalog,
            review_transfer_catalog,
            reviewed_catalog,
            revisit_catalog,
            sealed_pair_catalog,
            search_catalog,
            source_lease_catalog,
            standing_catalog,
            standing_delivery_catalog,
            transfer_catalog,
        )
        from game_market_intel.storage.postgresql import (
            disposition_catalog as disposition,
        )
        from game_market_intel.storage.postgresql import (
            evaluation_catalog as next_catalog,
        )
        from game_market_intel.storage.postgresql import (
            source_checkpoint_catalog as checkpoint,
        )

        if before.pins == (
            draft_catalog.REVISION,
            draft_catalog.CONTRACT,
            draft_catalog.FULL_SHA256,
            draft_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                recheck_catalog.REVISION,
                recheck_catalog.CONTRACT,
                recheck_catalog.FULL_SHA256,
                recheck_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            recheck_catalog.REVISION,
            recheck_catalog.CONTRACT,
            recheck_catalog.FULL_SHA256,
            recheck_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                resume_catalog.REVISION,
                resume_catalog.CONTRACT,
                resume_catalog.FULL_SHA256,
                resume_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            resume_catalog.REVISION,
            resume_catalog.CONTRACT,
            resume_catalog.FULL_SHA256,
            resume_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                revisit_catalog.REVISION,
                revisit_catalog.CONTRACT,
                revisit_catalog.FULL_SHA256,
                revisit_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            revisit_catalog.REVISION,
            revisit_catalog.CONTRACT,
            revisit_catalog.FULL_SHA256,
            revisit_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                inventory_transfer_catalog.REVISION,
                inventory_transfer_catalog.CONTRACT,
                inventory_transfer_catalog.FULL_SHA256,
                inventory_transfer_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            inventory_transfer_catalog.REVISION,
            inventory_transfer_catalog.CONTRACT,
            inventory_transfer_catalog.FULL_SHA256,
            inventory_transfer_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                review_transfer_catalog.REVISION,
                review_transfer_catalog.CONTRACT,
                review_transfer_catalog.FULL_SHA256,
                review_transfer_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            review_transfer_catalog.REVISION,
            review_transfer_catalog.CONTRACT,
            review_transfer_catalog.FULL_SHA256,
            review_transfer_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                key_order_catalog.REVISION,
                key_order_catalog.CONTRACT,
                key_order_catalog.FULL_SHA256,
                key_order_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            key_order_catalog.REVISION,
            key_order_catalog.CONTRACT,
            key_order_catalog.FULL_SHA256,
            key_order_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                recheck_transfer_catalog.REVISION,
                recheck_transfer_catalog.CONTRACT,
                recheck_transfer_catalog.FULL_SHA256,
                recheck_transfer_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            recheck_transfer_catalog.REVISION,
            recheck_transfer_catalog.CONTRACT,
            recheck_transfer_catalog.FULL_SHA256,
            recheck_transfer_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_delivery_catalog.REVISION,
                standing_delivery_catalog.CONTRACT,
                standing_delivery_catalog.FULL_SHA256,
                standing_delivery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_delivery_catalog.REVISION,
            standing_delivery_catalog.CONTRACT,
            standing_delivery_catalog.FULL_SHA256,
            standing_delivery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                sealed_pair_catalog.REVISION,
                sealed_pair_catalog.CONTRACT,
                sealed_pair_catalog.FULL_SHA256,
                sealed_pair_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            sealed_pair_catalog.REVISION,
            sealed_pair_catalog.CONTRACT,
            sealed_pair_catalog.FULL_SHA256,
            sealed_pair_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                lookup_retry_catalog.REVISION,
                lookup_retry_catalog.CONTRACT,
                lookup_retry_catalog.FULL_SHA256,
                lookup_retry_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            source_lease_catalog.REVISION,
            source_lease_catalog.CONTRACT,
            source_lease_catalog.FULL_SHA256,
            source_lease_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                observer_retry_catalog.REVISION,
                observer_retry_catalog.CONTRACT,
                observer_retry_catalog.FULL_SHA256,
                observer_retry_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            observer_retry_catalog.REVISION,
            observer_retry_catalog.CONTRACT,
            observer_retry_catalog.FULL_SHA256,
            observer_retry_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                comparison_resume_catalog.REVISION,
                comparison_resume_catalog.CONTRACT,
                comparison_resume_catalog.FULL_SHA256,
                comparison_resume_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            comparison_resume_catalog.REVISION,
            comparison_resume_catalog.CONTRACT,
            comparison_resume_catalog.FULL_SHA256,
            comparison_resume_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                citation_recovery_catalog.REVISION,
                citation_recovery_catalog.CONTRACT,
                citation_recovery_catalog.FULL_SHA256,
                citation_recovery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            citation_recovery_catalog.REVISION,
            citation_recovery_catalog.CONTRACT,
            citation_recovery_catalog.FULL_SHA256,
            citation_recovery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                dispatch_recovery_catalog.REVISION,
                dispatch_recovery_catalog.CONTRACT,
                dispatch_recovery_catalog.FULL_SHA256,
                dispatch_recovery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            dispatch_recovery_catalog.REVISION,
            dispatch_recovery_catalog.CONTRACT,
            dispatch_recovery_catalog.FULL_SHA256,
            dispatch_recovery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                registered_recovery_catalog.REVISION,
                registered_recovery_catalog.CONTRACT,
                registered_recovery_catalog.FULL_SHA256,
                registered_recovery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            lookup_retry_catalog.REVISION,
            lookup_retry_catalog.CONTRACT,
            lookup_retry_catalog.FULL_SHA256,
            lookup_retry_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                source_lease_catalog.REVISION,
                source_lease_catalog.CONTRACT,
                source_lease_catalog.FULL_SHA256,
                source_lease_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            acquisition_catalog.REVISION,
            acquisition_catalog.CONTRACT,
            acquisition_catalog.FULL_SHA256,
            acquisition_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                draft_catalog.REVISION,
                draft_catalog.CONTRACT,
                draft_catalog.FULL_SHA256,
                draft_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            transfer_catalog.REVISION,
            transfer_catalog.CONTRACT,
            transfer_catalog.FULL_SHA256,
            transfer_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                acquisition_catalog.REVISION,
                acquisition_catalog.CONTRACT,
                acquisition_catalog.FULL_SHA256,
                acquisition_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            reviewed_catalog.REVISION,
            reviewed_catalog.CONTRACT,
            reviewed_catalog.FULL_SHA256,
            reviewed_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                transfer_catalog.REVISION,
                transfer_catalog.CONTRACT,
                transfer_catalog.FULL_SHA256,
                transfer_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            cited_catalog.REVISION,
            cited_catalog.CONTRACT,
            cited_catalog.FULL_SHA256,
            cited_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                reviewed_catalog.REVISION,
                reviewed_catalog.CONTRACT,
                reviewed_catalog.FULL_SHA256,
                reviewed_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            continuation_catalog.REVISION,
            continuation_catalog.CONTRACT,
            continuation_catalog.FULL_SHA256,
            continuation_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                cited_catalog.REVISION,
                cited_catalog.CONTRACT,
                cited_catalog.FULL_SHA256,
                cited_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            intake_catalog.REVISION,
            intake_catalog.CONTRACT,
            intake_catalog.FULL_SHA256,
            intake_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                continuation_catalog.REVISION,
                continuation_catalog.CONTRACT,
                continuation_catalog.FULL_SHA256,
                continuation_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            disposition.REVISION,
            disposition.CONTRACT,
            disposition.FULL_SHA256,
            disposition.COMPACT_SHA256,
        ):
            return after.pins == (
                intake_catalog.REVISION,
                intake_catalog.CONTRACT,
                intake_catalog.FULL_SHA256,
                intake_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_catalog.REVISION,
            standing_catalog.CONTRACT,
            standing_catalog.FULL_SHA256,
            standing_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                disposition.REVISION,
                disposition.CONTRACT,
                disposition.FULL_SHA256,
                disposition.COMPACT_SHA256,
            )
        if before.pins == (
            product_observation_catalog.REVISION,
            product_observation_catalog.CONTRACT,
            product_observation_catalog.FULL_SHA256,
            product_observation_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_catalog.REVISION,
                standing_catalog.CONTRACT,
                standing_catalog.FULL_SHA256,
                standing_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            search_catalog.REVISION,
            search_catalog.CONTRACT,
            search_catalog.FULL_SHA256,
            search_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                product_observation_catalog.REVISION,
                product_observation_catalog.CONTRACT,
                product_observation_catalog.FULL_SHA256,
                product_observation_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            provider_catalog.REVISION,
            provider_catalog.CONTRACT,
            provider_catalog.FULL_SHA256,
            provider_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                search_catalog.REVISION,
                search_catalog.CONTRACT,
                search_catalog.FULL_SHA256,
                search_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            lookup_catalog.REVISION,
            lookup_catalog.CONTRACT,
            lookup_catalog.FULL_SHA256,
            lookup_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                provider_catalog.REVISION,
                provider_catalog.CONTRACT,
                provider_catalog.FULL_SHA256,
                provider_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            checkpoint.REVISION,
            checkpoint.CONTRACT,
            checkpoint.FULL_SHA256,
            checkpoint.COMPACT_SHA256,
        ):
            return after.pins == (
                lookup_catalog.REVISION,
                lookup_catalog.CONTRACT,
                lookup_catalog.FULL_SHA256,
                lookup_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            next_catalog.REVISION,
            next_catalog.CONTRACT,
            next_catalog.FULL_SHA256,
            next_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                checkpoint.REVISION,
                checkpoint.CONTRACT,
                checkpoint.FULL_SHA256,
                checkpoint.COMPACT_SHA256,
            )
        return before.pins == (
            new.REVISION,
            new.CONTRACT,
            new.FULL_SHA256,
            new.COMPACT_SHA256,
        ) and after.pins == (
            next_catalog.REVISION,
            next_catalog.CONTRACT,
            next_catalog.FULL_SHA256,
            next_catalog.COMPACT_SHA256,
        )

    return (
        environment == "isolated"
        and before.pins
        == (old.REVISION, old.CONTRACT, old.FULL_SHA256, old.COMPACT_SHA256)
        and after.pins
        == (new.REVISION, new.CONTRACT, new.FULL_SHA256, new.COMPACT_SHA256)
    )


@dataclass(frozen=True)
class Upgrade:
    before: Catalog
    after: Catalog
    deployment: str
    recovery: str
    paused_controls: str
    compatibility: str
    plan: str

    def validate(self, authority: Authority) -> None:
        scope = authority.scope
        if (
            not _admitted(scope.environment, self.before, self.after)
            or (scope.environment == "neon-production" and not scope.controlled_upgrade)
            or scope.purpose is not Purpose.MIGRATE
            or set(scope.roles) != set(Role)
            or (scope.revision, scope.contract)
            != (self.before.revision, self.before.contract)
            or self.before.revision == self.after.revision
            or self.before.contract == self.after.contract
            or scope.safety_receipt != digest(asdict(self))
            or not all(
                checksum(s)
                for s in (
                    self.recovery,
                    self.compatibility,
                    self.plan,
                    self.deployment,
                    self.before.full,
                    self.before.compact,
                    self.before.access,
                    self.after.full,
                    self.after.compact,
                    self.after.access,
                )
            )
        ):
            raise Denied


@dataclass(frozen=True)
class HostedUpgrade(Upgrade):
    """New plans pin the hosting budget and sources without rehashing old plans."""

    hosting: PlatformBudget
    lifecycle: Lifecycle

    def validate(self, authority: Authority) -> None:
        super().validate(authority)
        if type(self.hosting) is not PlatformBudget:
            raise Denied
        self.hosting.check()
        if type(self.lifecycle) is not Lifecycle:
            raise Denied
        self.lifecycle.verify(
            self.deployment,
            digest(self.before.pins),
            digest(self.after.pins),
            self.compatibility,
        )


DISPATCH_CLOSEOUT = "gmi_dispatch_closeout_seal"


@dataclass(frozen=True)
class DispatchUpgrade(HostedUpgrade):
    """Bind one approved SC154 closeout without changing any earlier plan digest."""

    closeout_seal: str = field(repr=False)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            citation_recovery_catalog,
            dispatch_recovery_catalog,
        )

        super().validate(authority)
        if (
            type(self) is not DispatchUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != citation_recovery_catalog.REVISION
            or self.after.revision != dispatch_recovery_catalog.REVISION
            or type(self.closeout_seal) is not str
            or not checksum(self.closeout_seal)
        ):
            raise Denied

    def bind_closeout(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        """Recheck the reviewed plan at the writer, immediately before upgrade."""
        self.validate(authority)
        connection = config.attributes.get("connection")
        if (
            DISPATCH_CLOSEOUT in config.attributes
            or not isinstance(connection, Connection)
            or connection.closed
            or connection.invalidated
        ):
            raise Denied
        authority.bind_dispatch(target, ticket, until)
        config.attributes[DISPATCH_CLOSEOUT] = self.closeout_seal


@dataclass(frozen=True)
class Observation:
    connection: UUID
    target_hash: str
    role: Role
    catalog: Catalog
    deployment: str
    controls: str
    protected: str
    fees: str
    history: str
    audit: str
    pending: int
    risk: int
    clients: int
    online: bool
    worker_ready: bool


class Adapter(Protocol):
    """Only reviewed code may implement these ports.

    An observation is a new role-checked, read-only transaction. The hashes
    cover normalized projections with separately verified expected changes.
    The writer must recheck the exact preimage under its own lock and consume
    the durable operation ID. It must return only after commit acknowledgement.
    Service actions require independently verified platform readback.
    """

    async def observe(self, role: Role, until: datetime) -> Observation: ...

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> Verified | None: ...


def adapter_pin(adapter: Adapter) -> str:
    """Bind both methods to one reviewed, regular file in the trusted launcher.

    The caller checks dependencies and pins the source before importing it.
    This extra check detects a different adapter at the time of use.
    """
    cls = type(adapter)
    path = inspect.getsourcefile(cls)
    if not path or not Path(path).is_absolute() or Path(path).is_symlink():
        raise Denied
    for method in (adapter.observe, adapter.change):
        if (
            not inspect.ismethod(method)
            or method.__self__ is not adapter
            or inspect.getsourcefile(method) != path
            or not inspect.iscoroutinefunction(method)
        ):
            raise Denied
    return digest(
        [cls.__qualname__, hashlib.sha256(Path(path).read_bytes()).hexdigest()]
    )


@dataclass(frozen=True)
class Receipt:
    scope: str
    before: str
    after: str
    protected: str
    history: str
    fees: str
    connections: int


class Coordinator:
    """One bounded run, including conservation and restoration of prior controls."""

    def __init__(
        self,
        target: Target,
        authority: Authority,
        plan: Upgrade,
        adapter: Adapter,
        *,
        scope_pin: str | None = None,
        reconciliation: RecoveryEvidence | None = None,
    ) -> None:
        plan.validate(authority)
        if authority.scope.controlled_upgrade:
            if (
                scope_pin is None
                or type(plan) not in (HostedUpgrade, DispatchUpgrade)
                or plan.plan != adapter_pin(adapter)
                or not checksum(plan.paused_controls)
                or len(
                    {
                        plan.recovery,
                        plan.compatibility,
                        plan.deployment,
                        plan.plan,
                        plan.paused_controls,
                        plan.before.access,
                        plan.after.access,
                        authority.scope.mapping_receipt,
                        authority.scope.fee_receipt,
                    }
                )
                != 9
            ):
                raise Denied
            if reconciliation is not None and (
                type(reconciliation)
                not in (
                    Reconciliation,
                    SuspensionRecovery,
                    ReleaseRecovery,
                    ConnectRecovery,
                )
                or plan.recovery != digest(asdict(reconciliation))
            ):
                raise Denied
            authority._register_controlled(target, scope_pin, reconciliation)
        elif scope_pin is not None or reconciliation is not None:
            raise Denied
        self._target = target
        self._auth = authority
        self._plan = plan
        self._adapter = adapter
        self._paused = plan.paused_controls
        self._seen: set[UUID] = set()
        self._started = False
        self.uncertain: str | None = None
        self.last_read: Observation | None = None
        self.failures: tuple[Failure, ...] = ()
        self._stage = Stage.PREFLIGHT
        self._step_start = monotonic()

    def _issue(self, step: str, seconds: int) -> tuple[UUID, datetime]:
        end = datetime.now(UTC) + timedelta(seconds=seconds)
        ticket = self._auth.issue(
            self._target, UPGRADE_ROLES[step], Purpose.MIGRATE, end, step
        )
        return ticket, end

    async def _observe(self, step: str) -> Observation:
        self._step_start = monotonic()
        self._stage = (
            Stage.RECONCILE
            if step == "reconcile"
            else Stage.READ
            if step in ("baseline", "precheck", "controls")
            else Stage.READBACK
        )
        with capture(self._stage):
            return await self._read(step)

    async def _read(self, step: str) -> Observation:
        ticket, until = self._issue(step, 100)
        role = UPGRADE_ROLES[step]
        try:
            with capture(self._stage):
                async with asyncio.timeout_at(
                    asyncio.get_running_loop().time()
                    + (until - datetime.now(UTC)).total_seconds()
                ):
                    row = await self._adapter.observe(role, until)
            if (
                datetime.now(UTC) >= until
                or row.connection in self._seen
                or not isinstance(row.connection, UUID)
                or row.role is not role
                or row.target_hash != self._auth.scope.target_hash
                or row.deployment != self._plan.deployment
                or row.risk != 0
                or min(row.clients, row.pending) < 0
                or not all(
                    checksum(h)
                    for h in (
                        row.protected,
                        row.history,
                        row.fees,
                        row.audit,
                        row.controls,
                    )
                )
            ):
                raise Denied
        except (Exception, asyncio.CancelledError) as exc:
            self._auth.finish(ticket, diagnose(exc, Stage.READ)[0])
            raise Denied from None
        self._seen.add(row.connection)
        self.last_read = row
        self._auth.finish(ticket, Outcome.OK)
        return row

    async def _change(self, step: str, row: Observation) -> None:
        if self.uncertain is not None:
            raise Denied
        self._step_start = monotonic()
        self._stage = {
            "upgrade": Stage.UPGRADE,
            "restore": Stage.RESTORE,
            "resume": Stage.RESTORE,
        }.get(step, Stage.WRITE)
        policy = self._plan.hosting if isinstance(self._plan, HostedUpgrade) else None
        if step in ("suspend", "resume"):
            seconds = (
                policy.seconds("suspend" if step == "suspend" else "resume")
                if policy
                else 180
            )
        else:
            seconds = 100
        with capture(self._stage):
            ticket, until = self._issue(step, seconds)
        self.uncertain = step
        try:
            with capture(self._stage):
                async with asyncio.timeout((until - datetime.now(UTC)).total_seconds()):
                    proof = await self._adapter.change(step, ticket, row, until)
                if step == "upgrade" and self._auth.dispatch_bound != (
                    type(self._plan) is DispatchUpgrade
                ):
                    raise Denied
                if policy and step in ("suspend", "resume"):
                    verify_confirmation(
                        proof,
                        policy,
                        step,
                        ticket,
                        until,
                        self._plan.deployment,
                        datetime.now(UTC),
                    )
                if datetime.now(UTC) >= until:
                    raise Denied
        except (Exception, asyncio.CancelledError):
            self._auth.finish(ticket, Outcome.UNKNOWN)
            # Independent inspection only. Do not infer commit or reissue.
            await self._observe("reconcile")
            raise Denied from None
        self._auth.finish(ticket, Outcome.ACK)
        self.uncertain = None

    async def _require(
        self,
        step: str,
        baseline: Observation,
        catalog: Catalog,
        controls: str,
        online: bool,
    ) -> Observation:
        row = await self._observe(step)
        if (
            row.catalog != catalog
            or row.controls != controls
            or row.online is not online
            or row.worker_ready is not online
            or row.pending
            or (not online and row.clients)
            or (row.protected, row.history, row.fees)
            != (baseline.protected, baseline.history, baseline.fees)
            or (
                controls == baseline.controls
                and step in ("controls", "precheck")
                and row.audit != baseline.audit
            )
            or (step in ("drain", "switches") and row.audit == baseline.audit)
        ):
            raise Denied
        return row

    async def run(self) -> Receipt:
        if self._started:
            raise Denied
        self._started = True
        with collect_diagnostics() as events:
            try:
                return await self._sequence()
            except (Exception, asyncio.CancelledError) as exc:
                if not events:
                    record_failure(exc, self._stage, self._step_start, frozenset())
                raise
            finally:
                self.failures = tuple(events)
                # Even a successful read may fail its subsequent comparison.
                if self._auth.scope.controlled_upgrade:
                    self._auth.revoke()

    async def _sequence(self) -> Receipt:
        self._plan.validate(self._auth)
        if self._auth.scope.controlled_upgrade and self._plan.plan != adapter_pin(
            self._adapter
        ):
            raise Denied
        old, new = self._plan.before, self._plan.after
        initial = await self._observe("baseline")
        prior = initial.controls
        paused = self._paused
        if (
            initial.catalog != old
            or initial.online is not True
            or initial.worker_ready is not True
            or initial.pending
            or initial.fees != self._auth.scope.fee_receipt
            or prior == paused
            or not checksum(paused)
        ):
            raise Denied
        await self._require("precheck", initial, old, prior, True)
        controls = await self._require("controls", initial, old, prior, True)
        # Reserve sufficient time before changing intake. Never roll this
        # reservation forward on a slow deploy, lost connection or restart.
        reserve = (
            self._plan.hosting.reserve
            if isinstance(self._plan, HostedUpgrade)
            else 1460
        )
        if (self._auth.scope.valid_until - datetime.now(UTC)).total_seconds() < reserve:
            raise Denied
        self._auth.claim_upgrade(self._target, new.revision)
        await self._change("pause", controls)
        drained = await self._require("drain", initial, old, paused, True)
        await self._change("suspend", drained)
        quiet = await self._require("quiescent", initial, old, paused, False)
        if quiet.audit != drained.audit:
            raise Denied
        await self._change("upgrade", quiet)
        check = await self._require("postcheck", initial, new, paused, False)
        verified = await self._require("conservation", initial, new, paused, False)
        if check.audit != quiet.audit or verified.audit != quiet.audit:
            raise Denied
        await self._change("resume", verified)
        ready = await self._require("readiness", initial, new, paused, True)
        if ready.audit != verified.audit:
            raise Denied
        await self._change("restore", ready)
        switches = await self._require("switches", initial, new, prior, True)
        final = await self._require("final", initial, new, prior, True)
        if final.audit != switches.audit or final.audit == ready.audit:
            raise Denied
        return Receipt(
            self._auth.scope.key,
            digest({**asdict(initial), "connection": initial.connection.hex}),
            digest({**asdict(final), "connection": final.connection.hex}),
            final.protected,
            final.history,
            final.fees,
            len(self._seen),
        )
