"""Draw a new metered lookup from one independently installed discovery scope.

This is a server-side boundary. No upload or client-supplied review may create
a window. The controller supplies a fresh observation for every request. SQL
owns the scope, remaining draws, predecessor closure and withdrawal fence.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Literal
from uuid import UUID, uuid4

from pydantic import Field, SecretStr
from sqlalchemy import Engine

from game_market_intel import igdb_maintenance
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity.models import IdentityCandidate, NameIdentityRequest
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_quiescence import alternative
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.intake_catalog import DUAL_RISK
from game_market_intel.storage.postgresql.product_observation_catalog import (
    CONTRACT as PRODUCT,
)
from game_market_intel.storage.postgresql.provider_catalog import CONTRACT
from game_market_intel.storage.postgresql.search_catalog import (
    CONTRACT as OBSERVED,
)
from game_market_intel.storage.postgresql.standing_catalog import (
    CONTRACT as STANDING,
)

from .bff_joint_config import JointKeySource
from .bff_lookup_exchange import name_pin
from .bff_lookup_host import Host, Packet, Search
from .bff_lookup_keeper import check_admission
from .bff_provider_query import GameRead, Projection, Purpose
from .bff_report_channel import Channel, Task
from .bff_standing_lanes import CompanionCheck, CompanionLease, read_lane
from .bff_standing_preview import Preview, PreviewReadback
from .bff_standing_selection import Selection
from .bff_study_config import RELEASE

if TYPE_CHECKING:
    from .bff_choice_endpoint import Receiver
    from .bff_standing_handoff import ChoiceRelay
    from .bff_standing_wait import Handoff

_STANDING = (STANDING, *DUAL_RISK)
_DRAWS = (CONTRACT, OBSERVED, PRODUCT, *_STANDING)


class Identity(Frozen):
    game: int = Field(strict=True, gt=0)
    title: str = Field(min_length=1, max_length=160, pattern=r"^[^\x00-\x1f\x7f]+$")
    proof: Hash


class Window(Frozen):
    """Controller-verified projection of the grant, never a service credential."""

    pin: Hash
    authorization: Hash
    starts: datetime
    ends: datetime
    purpose: Literal["name", "exact", "product"]
    uses: tuple[Purpose | Literal["name"], ...] = ()
    identities: tuple[Identity, ...] = Field(max_length=64)
    turns: int = Field(strict=True, ge=1, le=2_147_483_647)
    period_seconds: int = Field(strict=True, ge=1, le=2_147_483_647)
    profile_target: Hash | None = Field(default=None, exclude_if=lambda v: v is None)

    def in_period(self) -> bool:
        return self.starts <= datetime.now(UTC) < self.ends

    def lease_end(self, at: datetime) -> datetime:
        """A fresh draw may cross periods, never extending its predecessor."""
        for stamp in (self.starts, self.ends, at):
            require_utc(stamp)
        if not self.starts <= at < self.ends:
            raise Unconfirmed()
        period = timedelta(seconds=self.period_seconds)
        remaining = period - (at - self.starts) % period
        return at + min(self.ends - at, remaining, timedelta(minutes=10))

    def permits_target(self, query: GameRead) -> bool:
        """An exact profile restriction narrows a product grant before claim."""
        return self.profile_target is None or (
            query.purpose == "profile"
            and self.profile_target
            == digest(["profile-target-v1", query.game, query.rights])
        )

    @property
    def names(self) -> bool:
        return self.purpose == "name" or (
            self.purpose == "product" and "name" in self.uses
        )

    @property
    def scope_code(self) -> str:
        if self.profile_target is not None and (
            self.purpose != "product"
            or self.uses != ("profile",)
            or self.profile_target == "0" * 64
        ):
            raise Unconfirmed()
        if self.purpose == "product":
            if (
                not self.uses
                or self.identities
                or len(set(self.uses)) != len(self.uses)
            ):
                raise Unconfirmed()
            return "product:" + ",".join(sorted(self.uses))
        if self.uses:
            raise Unconfirmed()
        return self.purpose

    @property
    def permission(self) -> str:
        # The decision must explicitly cover the entire approved list. A
        # historical single-game signature has a different domain.
        base = digest(
            [
                "provider-discovery-permission-v1",
                self.authorization,
                self.starts.isoformat(),
                self.ends.isoformat(),
                self.scope_code,
                self.period_seconds,
                self.turns,
                [item.model_dump(mode="json") for item in self.identities],
            ]
        )
        if self.profile_target is None:
            return base
        return digest(["restricted-profile-v1", base, self.profile_target])

    def bind(
        self,
        host: Host,
        evidence: Packet,
        game: int | str | NameIdentityRequest | GameRead,
        request: UUID,
        at: datetime,
    ) -> Packet:
        """Bind request identity without rewriting any reviewer or authority pin."""
        standing = host.contract in _STANDING
        evidence.check(host.trial, at, scoped=True, standing=standing)
        source = evidence.manifest
        before = source.clearance
        if standing and (
            self.purpose != "product"
            or not self.names
            or evidence.product is not None
            or evidence.search is not None
            or (
                isinstance(game, GameRead)
                and (
                    evidence.title != read_lane(game)
                    or (host.contract not in DUAL_RISK and game.purpose != "profile")
                )
            )
            or (
                not isinstance(game, GameRead)
                and (
                    not isinstance(game, NameIdentityRequest)
                    or evidence.title != "name"
                )
            )
            or before.joint is None
            or before.joint.decision != self.authorization
        ):
            raise Unconfirmed()
        policy = before.decision
        choices = {item.game: item for item in self.identities}
        if (
            host.contract not in _DRAWS
            or host.build != source.order.deployment
            or not request.int
            or request in (source.order.request, source.order.origin)
            or self.authorization == "0" * 64
            or policy.permission != self.permission
            or len(choices) != len(self.identities)
            or self.pin != evidence.scope_pin(host.trial)
            or not self.starts <= policy.approved <= at < policy.until <= self.ends
            or policy.until > self.lease_end(policy.approved)
        ):
            raise Unconfirmed()
        operation = digest(["provider-draw-v1", self.pin, str(request)])
        query = None
        product = None
        title: str
        if self.purpose == "product" and isinstance(game, GameRead):
            if (
                game.purpose not in self.uses
                or not self.permits_target(game)
                or game.owner != source.order.owner_id
                or game.trial != host.trial
                or game.request != request
                or game.until <= at
                or GameRead.model_validate_json(game.model_dump_json()) != game
            ):
                raise Unconfirmed()
            product = game
            title = game.purpose
            decision = policy.model_copy(
                update={
                    "purpose": game.purpose,
                    "game": game.game,
                    "identity_proof": game.key,
                }
            )
        elif self.names:
            if choices:
                raise Unconfirmed()
            if isinstance(game, NameIdentityRequest):
                query = Search.model_validate(game.model_dump())
            elif type(game) is str:
                query = Search(mode="name", game_name=game)
            else:
                raise Unconfirmed()
            title = query.game_name
            decision = policy.model_copy(
                update={
                    "purpose": "ordinary-name-search-v1",
                    "game": None,
                    "identity_proof": name_pin(query),
                }
            )
        else:
            if (
                type(game) is not int
                or game not in choices
                or self.turns > len(choices)
                or choices[game].proof == "0" * 64
            ):
                raise Unconfirmed()
            target = choices[game]
            title = target.title
            decision = policy.model_copy(
                update={
                    "purpose": "exact-windows-base-lookup-v1",
                    "game": game,
                    "identity_proof": target.proof,
                }
            )
        prior = source.assignment.ticket
        binding = prior.binding.model_copy(
            update={
                "operation": operation,
                "subject": decision.subject,
                "feature": decision.feature,
            }
        )
        case = before.case.model_copy(
            update={
                "request": binding,
                "version": "one-product-read-v1" if product else before.case.version,
            }
        )
        impact = alternative(
            before.population,
            before.baseline,
            before.observation,
            before.interval,
            case,
            expected=binding.key,
            current=case.key,
            deployments=before.population.key,
            exclusive=decision.generation,
            head=before.baseline.key,
            at=at,
        )
        ticket = prior.model_copy(
            update={
                "binding": binding,
                "ticket": digest([prior.ticket, operation]),
                "quota": digest([prior.quota, operation]),
            }
        )
        assignment = source.assignment.model_copy(update={"ticket": ticket})
        decision = decision.model_copy(
            update={
                "assignment": assignment.key,
                "mandate": ticket.key,
                "impact": before.impact(impact),
            }
        )
        release = before.model_copy(update={"case": case, "decision": decision})
        order = source.order.model_copy(
            update={
                "subject": decision.game,
                "request": request,
                "assignment": assignment.key,
                "mandate": ticket.key,
                "operation": operation,
                "clearance": release.key,
                **host.commitments(),
            }
        )
        turn = product.report_turn() if product is not None else None
        manifest = replace(
            source,
            order=order,
            assignment=assignment,
            clearance=release,
            turn=turn or uuid4(),
        )
        result = Packet(
            manifest=manifest,
            title=title,
            review=evidence.review,
            search=query,
            product=product,
        )
        result.check(host.trial, at, scoped=True, standing=standing)
        return result


@dataclass(frozen=True, repr=False)
class Controller:
    """No browser input. A separate controller owns fresh observations."""

    window: Window
    observe: Callable[[], Packet]
    active: Callable[[], bool]
    require_product_claim: bool = False
    boot_pin: str | None = None
    intake: bool = False
    receiver: Receiver | None = None

    @classmethod
    def from_product_hold(
        cls, raw: str, *, standing: str | None = None, intake: bool = False
    ) -> Controller:
        """Parse a public scope commitment. Only the SQL channel supplies evidence."""
        from .bff_product_channel import _fence

        try:
            if len(raw.encode()) > 2048 or (intake and standing is None):
                raise Unconfirmed()
            window = Window.model_validate_json(raw)
            if raw != window.model_dump_json() or not window.scope_code:
                raise Unconfirmed()
            window.lease_end(window.starts)
            if standing is not None:
                from .bff_standing_name import name_fence

                if not re.fullmatch("[a-f0-9]{64}", standing) or standing == "0" * 64:
                    raise Unconfirmed()
                expected = name_fence(window)
            else:
                expected = _fence(window)
        except Exception:
            raise ValueError("Invalid product scope.") from None

        def no_local_evidence() -> Packet:
            raise Unconfirmed()

        def active() -> bool:
            return igdb_maintenance.issuance.matches(expected)

        return cls(
            window,
            no_local_evidence,
            active,
            require_product_claim=True,
            boot_pin=standing,
            intake=intake,
        )

    def connect(
        self,
        profiles: set[str],
        trial: UUID,
        keys: JointKeySource,
        engine: Engine,
        authenticated: SecretStr,
    ) -> Discovery | None:
        build = keys.source.get(RELEASE, "")
        expected = sha256(
            b"igdb-hold-v1:" + self.window.pin.encode("ascii")
        ).hexdigest()
        # Serial observations have their own claim and pre-dispatch fence.
        # On SC131 the service must also claim each product observation in SQL.
        restricted = profiles in ({OBSERVED}, {PRODUCT})
        if (
            self.boot_pin is not None
            or (self.require_product_claim and profiles != {PRODUCT})
            or (not restricted and profiles != {CONTRACT})
            or igdb_maintenance.issuance.audience() is not None
            or (restricted and (self.window.purpose != "product" or self.window.names))
            or self.window.purpose not in ("name", "product")
            or not igdb_maintenance.issuance.matches(expected)
            or type(build) is not str
            or re.fullmatch("[0-9a-f]{40}", build) is None
            or not keys.configured("igdb")
            or engine.echo
            or not engine.hide_parameters
        ):
            return None
        try:
            if not self.active() or not self.window.scope_code:
                return None
            check_admission(authenticated)
        except Exception:
            return None
        (contract,) = profiles
        host = Host(trial, build, keys, engine, authenticated, contract=contract)

        def active() -> bool:
            # The hold may be installed before its start and outlive its grant.
            return self.active() and (contract != PRODUCT or self.window.in_period())

        return Discovery(
            self.window,
            host,
            self.observe,
            active,
            product_hold=self.active if contract == PRODUCT else None,
        )


class NoProductObservation(Unconfirmed):
    """An unused claim, never a failed draw or lost confirmation."""


class ImageAccessEnded(Unconfirmed):
    """A reconciled image draw whose metadata may no longer be used."""


@dataclass(frozen=True, repr=False)
class Discovery:
    window: Window
    controller: Host
    observe: Callable[[], Packet]
    active: Callable[[], bool]
    reserved: tuple[UUID, UUID] | None = None
    product_hold: Callable[[], bool] | None = None
    # Supplied only by a server-side parent that fences every companion send
    # (binding sources or image CDN). Neither a witness nor the boot grants it.
    companion_current: CompanionCheck | None = None
    # Process-local delivery of the product commitment, never an independent vote.
    selection_result: Callable[[Selection], None] | None = None
    preview_result: Callable[[Preview], None] | None = None
    report_channel: Channel | None = None
    companion_intake: bool = False
    preview_delivery: Callable[[PreviewReadback], None] | None = None
    # Only supplied by the reviewed second-round host. Ordinary tasks have none.
    choice_relay: ChoiceRelay | None = None

    def stop_choice(self) -> None:
        if self.choice_relay is not None:
            try:
                self.choice_relay.close()
            except Exception:
                # A failed timer cleanup cannot replace a transaction failure.
                pass

    def run(
        self,
        game: int | str | NameIdentityRequest,
        request: UUID,
        owner: UUID,
        session: UUID,
    ) -> tuple[IdentityCandidate, ...]:
        if (
            isinstance(game, GameRead)
            or (self.controller.contract in _STANDING and self.reserved is None)
            or not self.active()
        ):
            raise Unconfirmed()
        evidence = self.observe()
        if self.reserved is not None and (
            self.reserved != (request, session)
            or owner != evidence.manifest.order.owner_id
            or not isinstance(game, NameIdentityRequest)
            or not evidence.search
            or name_pin(game) != name_pin(evidence.search)
        ):
            raise Unconfirmed()
        if self.reserved is not None:
            return self.controller.run(evidence, owner, session, self.active)
        worker = self._worker()
        packet = self.window.bind(worker, evidence, game, request, datetime.now(UTC))
        return worker.run(packet, owner, session, self.active)

    def read(
        self,
        query: GameRead,
        session: UUID,
        permitted: Callable[[GameRead], bool],
        *,
        consume: Callable[[], bool] | None = None,
        retain: Callable[[CompanionLease], None] | None = None,
        profile_claim: Callable[[GameRead, str], None] | None = None,
        companion_task: Handoff | None = None,
    ) -> Projection:
        """Retain the original handoff and cutoff across the primary draw."""

        standing = self.controller.contract in _STANDING
        companion = standing and query.purpose != "profile"
        if profile_claim is not None and (not standing or companion):
            raise Unconfirmed()
        if companion != (retain is not None):
            raise Unconfirmed()
        needs_task = companion and self.companion_intake
        if needs_task != (companion_task is not None):
            raise Unconfirmed()
        if companion_task is not None:
            companion_task.claim(self, query, session)

        def parent_active() -> bool:
            if (
                datetime.now(UTC) >= query.until
                or permitted(query) is not True
                or (
                    companion_task is not None
                    and companion_task.task.job.current() is not True
                )
            ):
                return False
            return not companion or (
                self.companion_current is not None
                and self.companion_current(query, session) is True
            )

        def active() -> bool:
            return (
                self.active()
                and parent_active()
                and (
                    (not standing and port is None)
                    or datetime.now(UTC)
                    < min(self.window.ends, packet.manifest.order.deadline)
                )
                and (lease is None or lease.live())
            )

        if (
            (
                standing
                and (
                    self.reserved is not None
                    or (query.purpose == "image") != (consume is not None)
                    or (
                        companion
                        and (
                            self.controller.contract not in DUAL_RISK
                            or query.purpose not in ("identity", "image")
                        )
                    )
                )
            )
            or self.window.purpose != "product"
            or query.purpose not in self.window.uses
            or not self.window.permits_target(query)
            or not parent_active()
        ):
            raise Unconfirmed()
        worker = self._worker()
        port = (
            self.report_channel
            if query.purpose in ("discovery", "reference", "ordinary")
            else None
        )
        note = None
        if port is not None:
            note = port.start(Task.bind(self, query, session, datetime.now(UTC)))
            if not parent_active() or note.task != Task.bind(
                self, query, session, datetime.now(UTC)
            ):
                raise Unconfirmed()
        if worker.contract in (PRODUCT, *_STANDING):
            from .bff_product_channel import Unavailable, take

            try:
                if companion:
                    evidence = take(
                        worker,
                        self.window,
                        query,
                        session,
                        companion_current=self.companion_current,
                        companion_claim=(
                            companion_task.capture
                            if companion_task is not None
                            else None
                        ),
                    )
                elif note is not None:
                    evidence = take(
                        worker,
                        self.window,
                        query,
                        session,
                        report_observation=note.observation,
                    )
                elif profile_claim is not None:
                    evidence = take(
                        worker, self.window, query, session, profile_claim=profile_claim
                    )
                else:
                    evidence = take(worker, self.window, query, session)
            except Unavailable:
                raise NoProductObservation() from None
        else:
            evidence = self.observe()
        packet = self.window.bind(
            worker, evidence, query, query.request, datetime.now(UTC)
        )
        lease = (
            CompanionLease.bind(query, session, packet.manifest.order.deadline)
            if companion
            else None
        )
        # Bind the cutoff before a one-shot picture claim can be consumed.
        if lease is not None and retain is not None:
            retain(lease)
        values: list[Projection] = []
        worker.run(packet, query.owner, session, active, output=values, consume=consume)
        if len(values) != 1:
            raise Unconfirmed()
        try:
            allowed = active() and (lease is None or lease.current(self, query))
        except Exception:
            allowed = False
        if not allowed:
            if query.purpose == "image":
                raise ImageAccessEnded()
            raise Unconfirmed()
        if companion_task is not None:
            if lease is None:
                raise Unconfirmed()
            companion_task.reconciled(lease)
        elif port is not None:
            if note is None or note.task != Task.bind(
                self, query, session, datetime.now(UTC)
            ):
                raise Unconfirmed()
            port.receive(note, self.window.pin, query, values[0])
            if not active() or note.task != Task.bind(
                self, query, session, datetime.now(UTC)
            ):
                raise Unconfirmed()
        return values[0]

    def _worker(self) -> Host:
        if self.controller.contract not in _DRAWS:
            raise Unconfirmed()
        if not self.active():
            # A thread-pool wait can outlive the grant. Only the still-installed
            # product hold can classify this local refusal, strictly before take.
            if (
                self.controller.contract == PRODUCT
                and self.product_hold is not None
                and self.product_hold()
                and datetime.now(UTC) >= self.window.ends
            ):
                raise NoProductObservation()
            raise Unconfirmed()
        # A fresh one-turn executor and custody key for every draw. Cross-
        # process serialization and replay protection live in PostgreSQL.
        template = self.controller
        return Host(
            template.trial,
            template.build,
            template.keys,
            template.engine,
            template.authenticated,
            contract=template.contract,
        )
