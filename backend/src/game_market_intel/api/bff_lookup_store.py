"""Runtime side of independently enrolled, version-pinned discovery."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import Connection, Engine, text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.services.experiment_authentication import is_request
from game_market_intel.services.experiment_turn import Snapshot, Unconfirmed
from game_market_intel.services.lookup_snapshot import Inspection, Manifest
from game_market_intel.storage.postgresql.disposition_catalog import (
    CONTRACT as DISPOSITION,
)
from game_market_intel.storage.postgresql.lookup_catalog import CONTRACT
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_observation_catalog import (
    CONTRACT as PRODUCT,
)
from game_market_intel.storage.postgresql.provider_catalog import CONTRACT as PROVIDER
from game_market_intel.storage.postgresql.search_catalog import (
    CONTRACT as OBSERVED,
)
from game_market_intel.storage.postgresql.standing_catalog import (
    CONTRACT as STANDING,
)

from .bff_standing_lanes import USES

if TYPE_CHECKING:
    from .bff_provider_query import GameRead

_ARGS = ":request,:assignment,:clearance"
_STANDING = (STANDING, DISPOSITION)
_TURNS = (PROVIDER, OBSERVED, PRODUCT, *_STANDING)


def bind_report(s: Session, product: GameRead) -> None:
    """Bind the original grant identically for claim and subsequent enrollment."""
    s.execute(
        text(
            "SELECT set_config('app.provider_parent',:parent,true),"
            "set_config('app.provider_grant',:grant_id,true),"
            "set_config('app.provider_target',:target,true),"
            "set_config('app.provider_binding',:binding,true),"
            "set_config('app.provider_sites',:sites,true),"
            "set_config('app.provider_http_sites',:http_sites,true)"
        ),
        {
            "parent": str(product.parent),
            "target": str(product.target),
            "grant_id": str(product.grant) if product.grant else "",
            "binding": product.scope.sha256 if product.scope else product.rights,
            "sites": str(product.sites).lower(),
            "http_sites": str(product.http_sites).lower(),
        },
    )


@dataclass(frozen=True, repr=False)
class Store:
    """One authenticated order and its original permission."""

    engine: Engine
    proof: BusinessSessionAuthorization
    manifest: Manifest
    contract: str = CONTRACT

    def __post_init__(self) -> None:
        self.manifest.verify()
        if (
            self.contract not in (CONTRACT, *_TURNS)
            or (self.manifest.clearance.joint is not None)
            != (self.contract in _STANDING)
            or (
                self.contract == STANDING
                and self.manifest.clearance.decision.use not in ("name", "profile")
            )
            or (
                self.contract == DISPOSITION
                and self.manifest.clearance.decision.use not in USES
            )
            or self.engine.dialect.name != "postgresql"
            or "-pooler" in (self.engine.url.host or "")
            or self.engine.echo
            or not self.engine.hide_parameters
            or self.proof.owner != self.manifest.order.owner_id
            or self.proof.admission_deadline < self.manifest.order.deadline
        ):
            raise PermissionError("Direct scoped session required.")

    @contextmanager
    def transaction(self, connection: Connection | None = None) -> Iterator[Session]:
        try:
            with (
                authorization_scope(self.proof),
                Session(connection if connection is not None else self.engine) as s,
                s.begin(),
            ):
                bind_transaction_authorization(s, self.proof.owner)
                case = self.manifest.clearance.case
                decision = self.manifest.clearance.decision
                reviews = (
                    case.security or "",
                    case.compatibility or "",
                    decision.acceptance,
                    decision.permission,
                    decision.generation,
                )
                s.execute(
                    text(
                        "SELECT set_config('app.source_turn_id',:turn,true),"
                        "set_config('app.provider_turn_review',:reviews,true),"
                        "set_config('app.provider_use',:use_case,true)"
                    ),
                    {
                        "turn": str(self.manifest.turn),
                        "reviews": ":".join(reviews),
                        "use_case": decision.use,
                    },
                )
                yield s
            return
        except Exception:
            pass
        raise Unconfirmed("Lookup transaction unconfirmed.")

    def query(self, s: Session, action: str, **args: object) -> object:
        order = self.manifest.order
        # Only trusted SQL literals are selected here. No version fallback.
        if self.contract in _TURNS:
            action = action.replace("gmi.lookup_", "gmi.provider_turn_")
        return s.scalar(
            text(action),
            dict(
                request=order.request,
                assignment=order.assignment,
                clearance=order.clearance,
                **args,
            ),
        )

    @property
    def report_owned(self) -> bool:
        return self.manifest.clearance.decision.use in (
            "ordinary",
            "discovery",
            "reference",
        )

    def enroll(self, product: GameRead | None = None) -> None:
        """Separate committed draw against an operator-installed scope."""
        if self.contract not in _TURNS:
            raise Unconfirmed()
        release = self.manifest.clearance
        decision = release.decision
        with self.transaction() as s:
            if self.contract in (PRODUCT, *_STANDING) and decision.use != "name":
                if (
                    product is None
                    or product.request != self.manifest.order.request
                    or product.key != decision.identity_proof
                    or product.purpose != decision.use
                    or product.until < self.manifest.order.deadline
                ):
                    raise Unconfirmed()
                s.execute(
                    text(
                        "SELECT set_config('app.product_parent',:parent,true),"
                        "set_config('app.product_rights',:rights,true),"
                        "set_config('app.product_binding',:binding,true),"
                        "set_config('app.product_target',:target,true),"
                        "set_config('app.product_slot',:slot,true)"
                    ),
                    {
                        "parent": str(product.parent),
                        "rights": product.rights,
                        "binding": product.key,
                        "target": str(product.target),
                        "slot": str(product.slot),
                    },
                )
            if (
                self.contract in (OBSERVED, PRODUCT, *_STANDING)
                and decision.use == "name"
            ):
                s.execute(
                    text("SELECT set_config('app.search_name_pin',:pin,true)"),
                    {"pin": decision.identity_proof},
                )
            if self.report_owned:
                if (
                    product is None
                    or product.report_turn() != self.manifest.turn
                    or product.key != decision.identity_proof
                    or product.purpose != decision.use
                ):
                    raise Unconfirmed()
                bind_report(s, product)
            accepted = s.scalar(
                text(
                    "SELECT gmi.provider_turn_authorize("
                    ":request,:origin,:owner_id,:application,:assignment,:clearance,"
                    ":history,:operation,:mandate,:deployment,:executor,:custodian,"
                    ":subject,:authorized,:deadline,:cleanup_seconds,"
                    ":security,:compatibility,:risk,:execution,:isolation)"
                ),
                dict(
                    **self.manifest.order.model_dump(),
                    security=release.case.security,
                    compatibility=release.case.compatibility,
                    risk=decision.acceptance,
                    execution=decision.permission,
                    isolation=decision.generation,
                ),
            )
            if accepted is not True:
                raise Unconfirmed()

    def inspect(self, s: Session) -> Inspection:
        raw = self.query(s, f"SELECT CAST(gmi.lookup_read({_ARGS}) AS text)")
        if not isinstance(raw, str):
            raise Unconfirmed()
        return self.manifest.inspect(raw)

    def current(self) -> Inspection:
        with self.transaction() as s:
            return self.inspect(s)

    def commit(
        self,
        decide: Callable[[Snapshot], Snapshot],
        received: int | None,
        observation: CollectionObservation | None = None,
    ) -> Snapshot:
        """SQL rechecks the ordinal and permission under the withdrawal lock."""
        with self.transaction() as s:
            view = self.inspect(s)
            before = self.manifest.snapshot(view)
            after = decide(before)
            event = after.journal.events[-1]
            sent = is_request(event.phase)
            if observation is not None:
                if sent or observation.received_bytes != received:
                    raise Unconfirmed()
                s.execute(
                    text("SELECT set_config('app.provider_measurement',:value,true)"),
                    {"value": observation.model_dump_json()},
                )
            if (
                after.journal.events[:-1] != before.journal.events
                or after.journal.application != before.journal.application
                or event.at != before.at
                or event.operation != self.manifest.order.operation
                or event.mandate != self.manifest.order.mandate
                or (received is not None and type(received) is not int)
                or self.query(
                    s,
                    f"SELECT gmi.lookup_record({_ARGS},:n,:phase,:receipt,"
                    ":stamp,:until,:permit,:received)",
                    n=len(view.facts),
                    phase=event.phase,
                    receipt=event.receipt,
                    stamp=event.at,
                    until=event.valid_until,
                    permit=uuid4() if sent else None,
                    received=received,
                )
                is not True
            ):
                raise Unconfirmed()
            return after

    @contextmanager
    def fence(self) -> Iterator[Snapshot]:
        """One unpooled backend. Commit the inspection before any provider I/O."""
        with self.engine.connect() as c:
            # Never return a session carrying a session lock to the pool.
            c.detach()
            with self.transaction(c) as s:
                if s.scalar(text("SELECT pg_try_advisory_lock(18413,15)")) is not True:
                    raise Unconfirmed()
                snapshot = self.manifest.snapshot(self.inspect(s))
            if c.in_transaction():
                raise Unconfirmed()
            yield snapshot

    def finish(self) -> bool:
        """Record the parent outcome. The caller still owns source turn release."""
        with self.transaction() as s:
            view = self.inspect(s)
            result = self.query(
                s, f"SELECT gmi.lookup_finish({_ARGS},:n)", n=len(view.facts)
            )
            if type(result) is not bool:
                raise Unconfirmed()
        parent = self.current().parent
        if not parent.closed or parent.failed is not (not result):
            raise Unconfirmed()
        return result
