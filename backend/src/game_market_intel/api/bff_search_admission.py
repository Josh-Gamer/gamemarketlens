"""Admit an ordered, reviewed name search before either source can dispatch.

The ordinary unrestricted-by-title discovery path stays separate. A controller
provides a fresh, committed observation per draw. Request data can only select
an already reviewed name, including its language and all selection hints.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid5

from pydantic import Field

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    current_authorization,
)
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.product_observation_catalog import (
    CONTRACT as PRODUCT,
)
from game_market_intel.storage.postgresql.search_catalog import (
    CONTRACT as CONTRACT,
)

from .bff_lookup_exchange import name_pin
from .bff_lookup_host import Host, Packet, Search
from .bff_lookup_store import Store
from .bff_provider_window import Discovery, Window


class Sequence(Frozen):
    """The two name commitments are data, not provider IDs or a daily quota."""

    decision: Hash
    names: tuple[Hash, Hash]

    @property
    def key(self) -> str:
        if "0" * 64 in (*self.names, self.decision) or len(set(self.names)) != 2:
            raise Unconfirmed()
        return digest(["serial-name-pair-v1", self.decision, *self.names])


class Offer(Frozen):
    window: Window
    sequence: Sequence
    ordinal: int = Field(strict=True, ge=1, le=2)
    evidence: Packet = Field(repr=False)

    def check(
        self,
        host: Host,
        proof: BusinessSessionAuthorization,
        name: str,
        at: datetime,
    ) -> None:
        item = self.evidence
        scope = self.window
        order = item.manifest.order
        approval = item.manifest.clearance
        policy = approval.decision
        item.check(host.trial, at, scoped=True)
        if (
            scope.scope_code != "name"
            or scope.identities
            or scope.turns != 2
            or scope.period_seconds != 600
            or scope.ends - scope.starts > timedelta(minutes=30)
            or scope.authorization != self.sequence.key
            or self.sequence.decision != policy.acceptance
            or self.sequence.names[self.ordinal - 1] != name
            or item.search is None
            or name_pin(item.search) != name
            or scope.pin != item.scope_pin(host.trial)
            or policy.permission != scope.permission
            or order.owner_id != proof.owner
            or order.deployment != host.build
            or order.deadline != policy.until
            or order.deadline > proof.admission_deadline
            or not scope.starts <= policy.approved <= at < policy.until
            or policy.until > scope.lease_end(policy.approved)
            or (self.ordinal == 2 and at <= scope.starts + timedelta(minutes=10))
        ):
            raise Unconfirmed()


@dataclass(frozen=True, repr=False)
class Key:
    proof: BusinessSessionAuthorization
    trial: UUID
    build: str
    operation: UUID
    search: Search

    @property
    def name(self) -> str:
        return name_pin(self.search)

    @property
    def draw(self) -> UUID:
        return search_draw(self.operation)


def search_draw(operation: UUID) -> UUID:
    return uuid5(operation, "reviewed-igdb-search-v1")


@dataclass(frozen=True, repr=False)
class Gate:
    host: Host
    take: Callable[[Key], Offer]
    current: Callable[[Key], bool]
    audience: str
    barrier: Callable[[Key], AbstractContextManager[None]]

    def covers(self, owner: UUID) -> bool:
        return self.audience == digest(
            ["serial-name-owner-v1", self.host.build, str(self.host.trial), str(owner)]
        )

    def admit(
        self,
        owner: UUID,
        trial: UUID,
        operation: UUID,
        request: GameIdentityMatchResolveRequest,
    ) -> tuple[Discovery, Callable[[], AbstractContextManager[Callable[[], bool]]]]:
        proof = current_authorization()
        if (
            proof is None
            or proof.owner != owner
            or not self.covers(owner)
            or not operation.int
            or trial != self.host.trial
            or self.host.contract not in (CONTRACT, PRODUCT)
            or datetime.now(UTC) >= proof.admission_deadline
        ):
            raise Unconfirmed()
        search = Search(mode="name", **request.model_dump())
        key = Key(proof, trial, self.host.build, operation, search)
        # The store commits the unique claim before returning. A lost commit
        # acknowledgement cannot trigger either source or be retried here.
        offer = self.take(key)
        offer.check(self.host, proof, key.name, datetime.now(UTC))

        def active() -> bool:
            return (
                current_authorization() == proof
                and datetime.now(UTC) < offer.evidence.manifest.order.deadline
            )

        @contextmanager
        def permitted() -> Iterator[Callable[[], bool]]:
            with self.barrier(key):
                if not active():
                    raise Unconfirmed()
                yield active

        worker = Discovery(offer.window, self.host, lambda: offer.evidence, active)
        executor = worker._worker()
        packet = offer.window.bind(
            executor, offer.evidence, search, key.draw, datetime.now(UTC)
        )
        Store(executor.engine, proof, packet.manifest, executor.contract).enroll()
        if not (active() and self.current(key) is True and active()):
            raise Unconfirmed()
        # The IGDB executor already checks withdrawal inside its own database
        # fence. The paired Wikidata transport must check it at dispatch too.
        return (
            Discovery(
                offer.window,
                executor,
                lambda: packet,
                active,
                reserved=(key.draw, proof.session),
            ),
            permitted,
        )
