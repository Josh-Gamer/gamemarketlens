"""One precommitted discovery during a deployment-wide IGDB issuance hold.

The submitted packet is a witness. Only the independently committed operator
order, exact boot and existing authenticated discovery admission confer access.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from threading import Lock
from uuid import UUID

from pydantic import ConfigDict, Field, SecretStr
from sqlalchemy import Engine

from game_market_intel import igdb_maintenance
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity.models import IdentityCandidate, NameIdentityRequest
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.services.experiment_availability import Review
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.services.lookup_snapshot import Manifest
from game_market_intel.sources.igdb_game_profile import _raise_http_failure
from game_market_intel.storage.postgresql.intake_catalog import DUAL_RISK
from game_market_intel.storage.postgresql.lookup_catalog import CONTRACT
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

from .bff_joint_config import IGDB_KEYS, JointKeySource
from .bff_lookup_exchange import Exchange, name_pin, result_pin
from .bff_lookup_execute import Business
from .bff_lookup_keeper import check_admission, launch
from .bff_lookup_register import Register
from .bff_lookup_store import Store
from .bff_provider_query import GameRead, Projection
from .bff_standing_lanes import LANES, read_lane
from .bff_study_config import RELEASE


class Search(NameIdentityRequest):
    """Copy all hints before binding or ranking any returned candidates."""

    model_config = ConfigDict(frozen=True)


def reviewed_scope_pin(
    trial: UUID,
    build: str,
    owner: UUID,
    origin: UUID,
    application: str,
    permission: str,
    acceptance: str,
    security: str | None,
    compatibility: str | None,
) -> str:
    """Bind the reviewed scope identically before enrolment and at each draw."""
    return digest(
        [
            "reviewed-discovery-scope-v1",
            str(trial),
            build,
            str(owner),
            str(origin),
            application,
            permission,
            acceptance,
            security,
            compatibility,
        ]
    )


class Packet(Frozen):
    search: Search | None = Field(default=None, repr=False)
    product: GameRead | None = Field(default=None, repr=False)
    manifest: Manifest
    review: Review
    title: str = Field(min_length=1, max_length=160, pattern=r"^[^\x00-\x1f\x7f]+$")

    def pin(self, trial: UUID) -> str:
        """All these public commitments can be fixed before the held boot."""
        o = self.manifest.order
        return digest(
            [
                "exact-lookup-boot-v1",
                str(trial),
                o.deployment,
                str(o.owner_id),
                str(o.origin),
                str(o.request),
                str(self.manifest.turn),
                o.application,
                o.subject,
                self.title,
                self.manifest.clearance.decision.identity_proof,
            ]
        )

    def scope_pin(self, trial: UUID) -> str:
        """Stable across turns under one independently registered scope."""
        o = self.manifest.order
        r = self.manifest.clearance
        return reviewed_scope_pin(
            trial,
            o.deployment,
            o.owner_id,
            o.origin,
            o.application,
            r.decision.permission,
            r.decision.acceptance,
            r.case.security,
            r.case.compatibility,
        )

    def check(
        self, trial: UUID, at: datetime, *, scoped: bool = False, standing: bool = False
    ) -> None:
        spec = self.manifest
        spec.verify()
        joint = spec.clearance.joint
        # A standing exact subject is only a template, never a dispatch.
        if standing:
            if (
                not scoped
                or joint is None
                or joint.discovery.trial != digest(str(trial))
                or (
                    self.product is not None
                    and self.title != LANES[read_lane(self.product)]
                )
                or (
                    self.search is None
                    and self.product is None
                    and self.title not in LANES
                )
            ):
                raise Unconfirmed()
        elif joint is not None:
            raise Unconfirmed()
        pin = self.scope_pin(trial) if scoped else self.pin(trial)
        hold = sha256(b"igdb-hold-v1:" + pin.encode("ascii")).hexdigest()
        ticket = spec.assignment.ticket
        decision = spec.clearance.decision
        if self.product is not None:
            item = self.product
            if (
                not scoped
                or self.search is not None
                or item.owner != spec.order.owner_id
                or item.trial != trial
                or item.request != spec.order.request
                or item.game != spec.order.subject
                or item.purpose != decision.purpose
                or item.key != decision.identity_proof
                or at >= item.until
            ):
                raise Unconfirmed()
        elif decision.feature != "lookup":
            raise Unconfirmed()
        elif spec.order.subject is None:
            if (
                not scoped
                or self.search is None
                or self.search.game_name != self.title
                or decision.purpose != "ordinary-name-search-v1"
                or name_pin(self.search) != decision.identity_proof
            ):
                raise Unconfirmed()
        elif self.search is not None:
            raise Unconfirmed()
        if (
            spec.assignment.generation != hold
            or not igdb_maintenance.issuance.matches(hold)
            or not ticket.opens <= at < ticket.until
            or ticket.review != self.review.key
            or ticket.binding.feature != decision.feature
        ):
            raise Unconfirmed()
        spec.clearance.check(spec.clearance.baseline, ticket, self.review, at, 25, 4)


def _enter(store: Store, trial: UUID) -> None:
    """No queue or partial admission. Roll back both commands on mismatch."""
    spec = store.manifest
    with store.transaction() as s:
        args = dict(owner=store.proof.owner, trial=trial, turn=spec.turn)
        begin = store.query(
            s,
            "SELECT gmi.research_trial_discovery_command(:owner,:trial,"
            ":request,'begin',NULL,NULL,NULL,NULL)",
            **args,
        )
        if not isinstance(begin, dict) or begin.get("outcome") != "admitted":
            raise Unconfirmed()
        if not store.report_owned:
            entered = store.query(
                s,
                "SELECT gmi.source_turn_command(:owner,:turn,:request,"
                "'igdb',:queue,'primary','enter',90000)",
                queue="search"
                if spec.clearance.decision.feature == "lookup"
                else "prepare",
                **args,
            )
            if not isinstance(entered, dict) or entered.get("outcome") != "running":
                raise Unconfirmed()
        view = store.inspect(s)
        if view.facts or not view.enabled or not view.cleanup:
            raise Unconfirmed()


def _finish(store: Store, *, declined: bool = False) -> bool:
    completed = store.finish()
    if not store.report_owned:
        with store.transaction() as s:
            closed = store.query(
                s,
                "SELECT gmi.source_turn_command(:owner,:turn,:request,"
                "'igdb',:queue,'primary','finish',0)",
                queue=(
                    "search"
                    if store.manifest.clearance.decision.feature == "lookup"
                    else "prepare"
                ),
                owner=store.proof.owner,
                turn=store.manifest.turn,
            )
            if not isinstance(closed, dict) or closed.get("outcome") != "closed":
                raise Unconfirmed()
    view = store.current()
    return (
        completed is not declined
        and view.parent.closed
        and view.parent.failed is declined
        and (
            not declined
            or (
                store.report_owned
                and {r.stage for r in view.facts}
                >= {"cleanup", "revoked", "destroyed", "closed"}
                and not any(r.stage in ("unknown", "observed") for r in view.facts)
            )
        )
        and view.parent.turn == ("running" if store.report_owned else "finished")
        and not view.enabled
        and not view.cleanup
        and not view.cell_digest
        and all(row.stage != "withdrawn" for row in view.facts)
    )


@dataclass(frozen=True, repr=False)
class Host:
    trial: UUID
    build: str
    keys: JointKeySource
    engine: Engine
    authenticated: SecretStr
    executor: bytes = field(default_factory=lambda: os.urandom(32))
    custodian: bytes = field(default_factory=lambda: os.urandom(32))
    once: Lock = field(default_factory=Lock, init=False)
    contract: str = CONTRACT

    def commitments(self) -> dict[str, str]:
        return {
            "executor": sha256(self.executor).hexdigest(),
            "custodian": sha256(self.custodian).hexdigest(),
        }

    def run(
        self,
        packet: Packet,
        owner: UUID,
        session: UUID,
        active: Callable[[], bool],
        *,
        output: list[Projection] | None = None,
        consume: Callable[[], bool] | None = None,
    ) -> tuple[IdentityCandidate, ...]:
        spec = packet.manifest
        o = spec.order
        proof = current_authorization()
        if (
            proof is None
            or (packet.product is None) != (output is None)
            or (spec.clearance.decision.feature == "image") != (consume is not None)
            or output
            or proof.owner != owner
            or proof.session != session
            or o.owner_id != owner
            or o.deployment != self.build
            or self.commitments() != dict(executor=o.executor, custodian=o.custodian)
            or not active()
        ):
            raise Unconfirmed()
        standing = self.contract in (STANDING, *DUAL_RISK)
        if standing and packet.search is None and packet.product is None:
            raise Unconfirmed()
        scoped = standing or self.contract in (PROVIDER, OBSERVED, PRODUCT)
        packet.check(self.trial, datetime.now(UTC), scoped=scoped, standing=standing)
        store = Store(self.engine, proof, spec, contract=self.contract)
        if not self.once.acquire(blocking=False):
            raise Unconfirmed()
        # This boot never offers a second attempt, even after lost admission.
        client = self.keys.client_id()
        search = packet.search
        exchange = Exchange(
            Register(store), packet.review, client, search, packet.product
        )
        business = Business(exchange, packet.title, active, consume)
        entered = completed = False
        try:
            with launch(
                exchange, self.executor, self.custodian, self.authenticated
            ) as keeper:
                if not active():
                    raise Unconfirmed()
                # On SC130 a serial name draw was already committed and
                # independently checked before the paired sources split.
                # _enter still requires that exact database order.
                if scoped and not (
                    self.contract in (OBSERVED, PRODUCT, STANDING, *DUAL_RISK)
                    and search is not None
                ):
                    store.enroll(packet.product)
                    if not active():
                        raise Unconfirmed()
                _enter(store, self.trial)
                entered = True
                current = store.current()
                if not current.enabled or not current.cleanup or current.facts:
                    raise Unconfirmed()
                packet.check(self.trial, current.at, scoped=scoped, standing=standing)
                product = packet.product
                if standing and product is not None and product.purpose == "profile":
                    from .bff_standing_wait import profile_admitted

                    profile_admitted(product, session)
                credentials = self.keys.igdb()
                if credentials.client_id != client:
                    raise Unconfirmed()
                business.run(credentials.client_secret, keeper)
        finally:
            if entered:
                completed = _finish(store, declined=bool(business.declined))
        if not completed or not active():
            raise Unconfirmed()
        if business.declined:
            # Reached only after keeper acknowledgement and independent closure.
            (status,) = business.declined
            _raise_http_failure("games", status)
        if packet.product is not None:
            if len(business.projections) != 1 or output is None:
                raise Unconfirmed()
            value = business.projections.pop()
            proof_key = packet.product.receipt(o.operation, value)
            observed = [r.proof for r in store.current().facts if r.stage == "observed"]
            if observed != [proof_key] or not active():
                raise Unconfirmed()
            output.append(value)
            return ()
        if search is None:
            return ()
        candidates = tuple(business.candidates)
        expected = result_pin(o.operation, name_pin(search), candidates)
        observed = [r.proof for r in store.current().facts if r.stage == "observed"]
        if observed != [expected] or not active():
            raise Unconfirmed()
        return candidates


def for_boot(
    profiles: set[str],
    trial: UUID,
    keys: JointKeySource,
    engine: Engine,
    authenticated: SecretStr,
) -> Host | None:
    build = keys.source.get(RELEASE, "")
    if (
        profiles != {CONTRACT}
        or not igdb_maintenance.issuance.held()
        or type(build) is not str
        or re.fullmatch("[0-9a-f]{40}", build) is None
        or not all(k in keys.source for k in IGDB_KEYS)
    ):
        return None
    try:
        if engine.echo or not engine.hide_parameters:
            raise Unconfirmed()
        check_admission(authenticated)
    except Exception:
        print('{"event":"lookup_boot","admitted":false}', flush=True)
        return None
    ready = Host(trial, build, keys, engine, authenticated)
    print(
        json.dumps(
            dict(
                event="lookup_boot", build=build, admitted=True, **ready.commitments()
            ),
            separators=(",", ":"),
        ),
        flush=True,
    )
    return ready
