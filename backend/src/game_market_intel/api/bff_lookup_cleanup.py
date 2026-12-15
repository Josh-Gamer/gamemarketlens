"""Cleanup side of one protected lookup. No credential for new grants."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import text

from game_market_intel.identity.service import confirmed_revocation
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_cleanup_agent import Agent, Status
from game_market_intel.services.experiment_token_custody import (
    CustodyUnavailable,
    Scope,
)

from .bff_lookup_exchange import Exchange, Grant
from .bff_lookup_vault import Vault


@dataclass(repr=False)
class Cleaner:
    channel: Exchange
    receiver: bytes
    successor: bytes
    _agent: Agent | None = field(default=None, init=False)
    _size: int | None = field(default=None, init=False)
    _attempted: bool = field(default=False, init=False)
    _granted: bool = field(default=False, init=False)
    _handoff_lost: bool = field(default=False, init=False)

    def revoke(self, scope: Scope, token: bytes, until: datetime) -> str:
        store = self.channel.register.store
        current = store.current()
        if (
            self._attempted
            or store.manifest.scope(current) != scope
            or current.at >= until
        ):
            raise CustodyUnavailable()
        self._attempted = True
        result: list[IdentityHttpResponse] = []
        try:
            self.channel.send(
                "revoking",
                token.decode("ascii"),
                active=lambda: True,
                receive=result.append,
            )
        except Exception:
            self._handoff_lost = True
            last = self.channel.read().journal.events[-1]
            if last.phase != "revoking" or last.receipt != self.channel.proof(
                "revoking"
            ):
                raise CustodyUnavailable() from None
        (reply,) = result
        if not confirmed_revocation(reply):
            raise CustodyUnavailable()
        self._size = len(reply.body)
        return self._confirmation(self._size)

    def _confirmation(self, size: int) -> str:
        return digest(
            [
                "lookup-revocation-v1",
                self.channel.proof("revoking", size),
                self._handoff_lost,
            ]
        )

    def _permit(self) -> None:
        if self.channel.read().journal.events[-1].phase != "cleanup":
            self.channel.record("cleanup")

    def accept(self, grant: Grant) -> None:
        """Only the initial recipient can register a new value. Never resend."""
        if self._granted:
            raise CustodyUnavailable()
        self._granted = True
        channel = self.channel
        store = channel.register.store
        order = store.manifest.order
        issued = channel.read().journal
        if issued.events[-1].phase != "issuing":
            raise CustodyUnavailable()
        confirmed = True
        try:
            if grant.elapsed_ms is not None:
                # grant() only hands off a complete HTTP 200 after validation.
                channel.measures["issuing"] = CollectionObservation(
                    status_code=200,
                    received_bytes=grant.received,
                    body_complete=True,
                    elapsed_ms=grant.elapsed_ms,
                )
            channel.record("granted", grant.received, grant.lifetime)
        except Exception:
            # Read back an uncertain commit for cleanup only. No second write.
            confirmed = False
        state = store.current()
        snapshot = store.manifest.snapshot(state)
        last = snapshot.journal.events[-1]
        expiry = snapshot.control.source_end
        if (
            not expiry
            or snapshot.journal.events[:-1] != issued.events
            or last.phase != "granted"
            or last.receipt != channel.proof("granted", grant.received)
        ):
            raise CustodyUnavailable()
        scope = store.manifest.scope(state)
        agent = Agent(
            scope,
            issued,
            expiry,
            Vault(store, self.receiver, self.successor, self._permit),
            self,
            order.executor,
            order.custodian,
            lambda: store.current().at,
        )
        self._agent = agent
        status = agent.receive(grant.value)
        if not confirmed or status.stage != "sealed":
            raise CustodyUnavailable()

    def complete(self) -> Status:
        """Take over on a finished query, interrupted issuer or channel EOF."""
        if not self._agent:
            raise CustodyUnavailable()
        channel = self.channel
        # Drain a sender that is leaving its final handoff. No transition or
        # supplier call has been attempted by this successor while waiting.
        with channel.register.store.transaction() as s:
            s.execute(text("SET LOCAL lock_timeout = '750ms'"))
            s.execute(text("SELECT pg_advisory_xact_lock(18413,15)"))
        phase = channel.read().journal.events[-1].phase
        if phase in ("granted", "validating", "validated", "querying"):
            self._permit()
        elif phase not in ("cleanup", "observed", "revoking"):
            raise CustodyUnavailable()
        if self._attempted:
            result = self._agent.status()
        else:
            result = self._agent.cleanup()
        if not result.destroyed or not result.revoked or self._size is None:
            if channel.read().journal.events[-1].phase in (
                "cleanup",
                "observed",
                "revoking",
            ):
                channel.record("unknown")
            raise CustodyUnavailable()
        if result.revoked != self._confirmation(self._size):
            raise CustodyUnavailable()
        channel.record("closed", self._size)
        if self._handoff_lost:
            raise CustodyUnavailable()
        return result

    def expire(self) -> Status:
        if not self._agent:
            raise CustodyUnavailable()
        return self._agent.retire()
