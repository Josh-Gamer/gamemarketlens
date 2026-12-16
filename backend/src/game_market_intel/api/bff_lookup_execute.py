"""Single-use business half. Only the keeper may revoke and dispose."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Protocol

from game_market_intel.identity import service
from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.services.experiment_cleanup_agent import Status
from game_market_intel.services.experiment_turn import Unconfirmed

from .bff_lookup_exchange import Exchange, Grant, discovery, grant, matched, validated
from .bff_provider_query import Projection


class Keeper(Protocol):
    def arm(self, clearance: str) -> None: ...

    def ready(self) -> bool: ...

    def live(self) -> bool: ...

    def accept(self, grant: Grant) -> None: ...

    def complete(self) -> Status: ...


@dataclass(frozen=True, repr=False)
class Business:
    channel: Exchange
    title: str
    active: Callable[[], bool]
    consume: Callable[[], bool] | None = None
    candidates: list[IdentityCandidate] = field(default_factory=list, init=False)
    projections: list[Projection] = field(default_factory=list, init=False)
    declined: list[int] = field(default_factory=list, init=False)

    def _issue(self, secret: str, keeper: Keeper) -> bytes:
        replies: list[IdentityHttpResponse] = []
        confirmed = True
        try:
            self.channel.send(
                "issuing",
                secret,
                active=lambda: self.active() and keeper.ready(),
                receive=replies.append,
            )
        except Exception:
            confirmed = False
        if len(replies) != 1:
            raise Unconfirmed()
        value = grant(replies.pop())
        if self.channel.product is not None and self.channel.product.purpose in (
            "discovery",
            "reference",
        ):
            issue = self.channel.measures.pop("issuing")
            value = replace(value, elapsed_ms=issue.elapsed_ms)
        keeper.accept(value)
        if not confirmed:
            raise Unconfirmed()
        return value.value

    def _query(self, token: bytes, keeper: Keeper) -> None:
        channel = self.channel
        replies: list[IdentityHttpResponse] = []
        channel.send(
            "validating",
            token.decode("ascii"),
            active=lambda: self.active() and keeper.live(),
            receive=replies.append,
        )
        validation = replies.pop()
        lifetime = validated(validation, channel.client)
        head = channel.record("validated", len(validation.body), lifetime)
        channel.send(
            "querying",
            token.decode("ascii"),
            active=lambda: self.active() and keeper.live(),
            receive=replies.append,
        )
        result = replies.pop()
        order = channel.register.store.manifest.order
        if channel.product is not None:
            if channel.product.purpose in ("ordinary", "discovery", "reference") and (
                result.status_code == 429 or 500 <= result.status_code < 600
            ):
                # Only a complete, durably observed Games response qualifies.
                # The failed draw stays failed even if cleanup later succeeds.
                service._validate_response_bytes(result, channel.product.cap)
                channel.record("cleanup", len(result.body))
                self.declined.append(result.status_code)
                return
            try:
                projection = channel.product.project(result, head.at)
            except Exception:
                channel.record("cleanup", len(result.body))
                raise Unconfirmed() from None
            channel.record("observed", len(result.body), projected=projection)
            self.projections.append(projection)
            return
        if order.subject is None:
            if channel.search is None:
                raise Unconfirmed()
            try:
                rows = discovery(result, channel.search, head.at)
            except Exception:
                # A complete bounded reply is billable evidence even on rejection.
                # Lost replies never reach this point and must remain unconfirmed.
                channel.record("cleanup", len(result.body))
                raise Unconfirmed() from None
            channel.record("observed", len(result.body), candidates=rows)
            self.candidates.extend(rows)
            return
        if not matched(result, order.subject, self.title, head.at):
            channel.record("cleanup", len(result.body))
            raise Unconfirmed()
        channel.record("observed", len(result.body))

    def run(self, secret: str, keeper: Keeper) -> Status:
        channel = self.channel
        manifest = channel.register.store.manifest
        before = channel.read()
        if (
            not self.title
            or not self.active()
            or before.journal != manifest.clearance.baseline
        ):
            raise Unconfirmed()
        channel.record("reserved")
        accepted = False
        try:
            keeper.arm(manifest.order.clearance)
            # A one-use parent claim must outlive denial of this draw. Consume
            # only after reservation and sibling readiness, before any I/O.
            if self.consume is not None and (
                not self.active() or not keeper.ready() or self.consume() is not True
            ):
                raise Unconfirmed()
            self._query(self._issue(secret, keeper), keeper)
            accepted = True
        except Exception:
            pass
        try:
            result = keeper.complete()
            view = channel.register.store.current()
            state = manifest.snapshot(view)
            if (
                accepted
                and result.destroyed
                and result.revoked
                and result.scope == manifest.scope(view).key
                and not view.cell_digest
                and state.control.remaining == 0
                and not state.control.enabled
                and state.journal.events[-1].phase == "closed"
                and self.active()
            ):
                return result
        except Exception:
            pass
        # This owner has drained its sender. A missing, invalid or lost issue
        # acknowledgement is never a rejection or permission to try again.
        last = channel.read().journal.events[-1]
        if last.mandate == manifest.order.mandate:
            if last.phase == "reserved":
                channel.record("cancelled")
            elif last.phase == "issuing":
                channel.record("unknown")
        raise Unconfirmed()
