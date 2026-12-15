"""Adapt standing IGDB authorization inside an already admitted report turn."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Event
from uuid import UUID

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.research_reports.joint_contract import (
    JointMissing,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceError,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.joint_transport import JointSourceTransport
from game_market_intel.storage.postgresql.joint_sources import JointRun

from .bff_http_common import await_worker
from .bff_provider_query import GameRead
from .bff_provider_window import Discovery, NoProductObservation


@dataclass(frozen=True, repr=False)
class ReviewedJoint:
    discovery: Discovery

    def available(self) -> bool:
        return (
            self.discovery.window.purpose == "product"
            and "ordinary" in self.discovery.window.uses
            and self.discovery.active()
        )

    async def collect(
        self,
        run: JointRun,
        grant: UUID,
        scope: JointScope,
        transport: JointSourceTransport,
        execution: JointExecution,
        auxiliary: bool,
    ) -> ProjectedIgdbGameProfile:
        execution.check()
        auth = current_authorization()
        if (
            not self.available()
            or auth is None
            or auth.owner != run.owner
            or scope.sha256 != run.scope_sha256
            or transport.receipt.attempts
        ):
            raise JointStop("source_permission")
        (binding,) = (b for b in scope.bindings if b.stream == "igdb")
        (use,) = (u for u in scope.use_versions if u.stream == "igdb")
        until = min(
            execution.deadline,
            auth.admission_deadline,
            use.retention_until or execution.deadline,
        )
        item = GameRead(
            purpose="ordinary",
            trial=self.discovery.controller.trial,
            owner=run.owner,
            parent=run.run_id,
            grant=grant,
            slot=0,
            game=int(binding.provider_id),
            target=int(binding.provider_id),
            rights=digest([str(run.manifest_id), str(grant), scope.sha256]),
            scope=scope,
            until=until,
            auxiliary=auxiliary,
            sites=transport.official_site_metadata,
            http_sites=transport.include_http_candidates,
        )
        stop = Event()

        def current(value: GameRead) -> bool:
            return (
                value == item
                and not stop.is_set()
                and not execution.cancelled.is_set()
                and datetime.now(UTC) < until
                and value.report_turn() is not None
            )

        try:
            transport.require_reviewed_turn()
            result = await await_worker(
                lambda: self.discovery.read(item, auth.session, current),
                on_cancel=stop.set,
            )
            execution.check()
            if not isinstance(result, ProjectedIgdbGameProfile) or not current(item):
                raise Unconfirmed()
        except asyncio.CancelledError:
            stop.set()
            raise
        except IgdbGameProfileSourceError:
            # A known refusal still consumed all four original permits.
            receipt = transport.receipt
            receipt.attempts = receipt.dispatches = receipt.responses = 4
            raise
        except NoProductObservation:
            execution.check()
            if transport.receipt.attempts:
                raise JointStop("dispatch_unknown") from None
            raise JointMissing("provider_permission") from None
        except Unconfirmed:
            # An incomplete handoff cannot certify zero calls or partial evidence.
            raise JointStop("dispatch_unknown") from None
        # Host returns only after the four mirrored receipts and independent
        # cleanup are closed. Do not send or reserve through the legacy transport.
        receipt = transport.receipt
        receipt.attempts = receipt.dispatches = receipt.responses = 4
        return result
