"""Admit an independently observed search on the active standing grant."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import Engine

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_lookup_keeper
from game_market_intel.api import bff_standing_name as names
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_lookup_host import Host, Packet, Search
from game_market_intel.api.bff_lookup_store import Store
from game_market_intel.api.bff_provider_window import Controller, Discovery, Window
from game_market_intel.api.bff_search_admission import Key
from game_market_intel.api.bff_standing_exchange import Job
from game_market_intel.api.bff_standing_instance import (
    INSTANCE_ID,
    SERVICE_ID,
    InvalidIdentity,
    instance_pin,
)
from game_market_intel.api.bff_standing_wait import Handoff, WaitBudget, await_offer
from game_market_intel.api.bff_study_config import RELEASE
from game_market_intel.api.bff_tenth_wait import (
    SC189,
    SELECTION_PROFILES,
    SELECTION_SECONDS,
    WAIT_PROFILES,
)
from game_market_intel.api.bff_trial_identity import _CAPS
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity import transport as igdb
from game_market_intel.identity import wikidata_transport as wiki
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.trial_policy import ResearchTrialWindow
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url
from game_market_intel.storage.postgresql.intake_catalog import (
    DUAL_RISK,
    INTAKE_PROFILES,
)
from game_market_intel.storage.postgresql.research_trial import TrialPermissions
from game_market_intel.storage.postgresql.standing_catalog import CONTRACT
from game_market_intel.storage.postgresql.standing_observation import UNITS

Barrier = Callable[[], AbstractContextManager[Callable[[], bool]]]
Step = Literal["claim", "binding", "registration", "readback"]


class Reconcile(Unconfirmed):
    """Only a lower bound on progress. Never infer a rollback or issue again."""

    def __init__(self, stage: Step) -> None:
        super().__init__("Independent standing admission readback required.")
        self.stage = stage


def _limits() -> None:
    # This is a consistency check. Only original discovery permits debit the
    # source ledger. The standing draw charges one full unit, including cleanup.
    expected = {
        "token": igdb.TOKEN_RESPONSE_BYTES,
        "validate": igdb.VALIDATE_RESPONSE_BYTES,
        "games": igdb.GAMES_RESPONSE_BYTES,
        "revoke": igdb.REVOKE_RESPONSE_BYTES,
        "wikidata:search": wiki.SEARCH_RESPONSE_BYTES,
        "wikidata:alias_search": wiki.SEARCH_RESPONSE_BYTES,
        "wikidata:match_enrichment": wiki.MATCH_ENRICHMENT_RESPONSE_BYTES,
    }
    (unit,) = (row for row in UNITS if row[0] == "name")
    (profile,) = (row for row in UNITS if row[0] == "profile")
    app_bytes = sum(v for k, v in expected.items() if not k.startswith("wikidata:"))
    if (
        any(_CAPS.get(k) != v for k, v in expected.items())
        or {k for k in _CAPS if k.startswith("wikidata:")}
        != {k for k in expected if k.startswith("wikidata:")}
        or unit[1] != "name"
        or profile[1] != "profile"
        or profile[4:] != (4, app_bytes)
        or unit[4:] != (len(expected), sum(expected.values()))
    ):
        raise Unconfirmed()


def _check_parent(
    owner: UUID,
    trial: UUID,
    window: ResearchTrialWindow,
    permissions: TrialPermissions,
) -> None:
    window.require_active(owner, names._now())
    if (
        not window.private_access
        or not {"IGDB", "Wikidata"}.issubset(permissions.canonical_sources)
        or window.trial_id != trial
        or window.retention_until != permissions.retention_until
        or not {"igdb", "wikidata"}.issubset(permissions.providers)
    ):
        raise Unconfirmed()
    for source in ("igdb", "wikidata"):
        use = [v for v in permissions.use_versions if v.stream == source]
        if len(use) != 1 or not use[0].display:
            raise Unconfirmed()


def _bind(worker: Host, window: Window, key: Key, template: Packet) -> Packet:
    # Window.bind owns the original search projection, recomputation of the
    # impact, worker commitments and approval checks. Do not reimplement them.
    packet = window.bind(worker, template, key.search, key.draw, names._now())
    original = template.manifest
    spec = packet.manifest
    policy = spec.clearance.decision
    if (
        packet.search != key.search
        or packet.title != key.search.game_name
        or packet.product is not None
        or packet.review != template.review
        or spec.clearance.joint is None
        or spec.clearance.joint != original.clearance.joint
        or packet.scope_pin(key.trial) != window.pin
        or spec.order.request != key.draw
        or spec.order.owner_id != key.proof.owner
        or spec.order.deployment != key.build
        or spec.order.origin != original.order.origin
        or spec.order.deadline != original.order.deadline
        or spec.order.subject is not None
        or policy.use != "name"
        or policy.identity_proof != key.name
        or policy.permission != window.permission
        or policy.acceptance != original.clearance.decision.acceptance
        or worker.commitments()
        != {
            "executor": spec.order.executor,
            "custodian": spec.order.custodian,
        }
    ):
        raise Unconfirmed()
    return packet


@dataclass(frozen=True, repr=False)
class StandingConnection:
    """One server-installed audience. The database keeps the cross-boot count."""

    controller: Discovery
    audience: str
    intake: bool = False
    pending: Handoff | None = None

    def covers(self, owner: UUID) -> bool:
        # Eligibility is checked inside admit. A stale fence must not return
        # False here and silently route this account to ordinary discovery.
        host = self.controller.controller
        return self.audience == names.owner_pin(host.build, host.trial, owner)

    def tenth_wait(self, owner: UUID, request: GameIdentityMatchResolveRequest) -> bool:
        return self.name_wait_seconds(owner, request) is not None

    def name_wait_seconds(
        self, owner: UUID, request: GameIdentityMatchResolveRequest
    ) -> int | None:
        """Extend only observation time for the installed login and next intent."""
        from .bff_lookup_exchange import name_pin

        relay = self.controller.choice_relay
        host = self.controller.controller
        if relay is None or host.contract not in WAIT_PROFILES:
            return None
        proof = current_authorization()
        if (
            not self.intake
            or self.pending is not None
            or proof is None
            or proof.owner != owner
            or not self.covers(owner)
            or not relay.matches(owner, host.trial, host.build)
        ):
            raise Unconfirmed()
        search = Search(mode="name", **request.model_dump())
        seconds = relay.tenth_name(proof.session, name_pin(search))
        if seconds is None:
            return None
        if search.language != "en" or any(
            v is not None
            for v in (search.platform, search.region, search.release_or_edition)
        ):
            raise Unconfirmed()
        return seconds

    def accompanied(
        self, use: Literal["identity", "image"], *, owner: UUID | None = None
    ) -> Discovery | None:
        """Check installation only. Each read still needs its own SQL witness.

        Image routes are assembled at boot. The authenticated claim later
        checks the owner against this same audience before any consumption.
        """
        base = self.controller
        if (
            base.controller.contract not in DUAL_RISK
            or base.reserved is not None
            or base.companion_current is None
            or base.window.purpose != "product"
            or use not in ("identity", "image")
            or use not in base.window.uses
            or (use == "identity" and owner is None)
            or (owner is not None and not self.covers(owner))
        ):
            return None
        return base

    def stage(
        self,
        owner: UUID,
        trial: UUID,
        operation: UUID,
        request: GameIdentityMatchResolveRequest,
        parent: ResearchTrialWindow,
        permissions: TrialPermissions,
        remaining: Callable[[], float],
        *,
        submitted_at: datetime | None = None,
    ) -> Handoff:
        """Only a short-lived intent. The discovery run has not begun."""
        base = self.controller
        host = base.controller
        proof = current_authorization()
        if (
            not self.intake
            or self.pending is not None
            or not self.covers(owner)
            or proof is None
            or proof.owner != owner
            or host.trial != trial
            or host.contract not in INTAKE_PROFILES
            or host.contract not in bff_lookup_keeper._CATALOGS
            or type(request) is not GameIdentityMatchResolveRequest
            or operation.version != 4
        ):
            raise Unconfirmed()
        _limits()
        _check_parent(owner, trial, parent, permissions)
        original = GameIdentityMatchResolveRequest.model_validate(request.model_dump())
        search = Search(mode="name", **original.model_dump())
        key = Key(proof, trial, host.build, operation, search)
        authority_end = min(
            proof.admission_deadline,
            parent.ends_at,
            permissions.retention_until or parent.ends_at,
            base.window.ends,
        )
        now = names._now()
        deadline = min(now + timedelta(seconds=remaining()), authority_end)
        selection_end = None
        if host.contract in SELECTION_PROFILES and submitted_at is not None:
            if submitted_at > now:
                raise Unconfirmed()
            selection_end = min(
                authority_end,
                base.window.lease_end(submitted_at),
                submitted_at + timedelta(seconds=SELECTION_SECONDS),
            )

        budget = remaining if type(remaining) is WaitBudget else WaitBudget(remaining)

        def active() -> bool:
            return (
                budget() > 0
                and budget.check(current_authorization() is proof, "authorization_lost")
                and budget.check(names._now() < deadline, "task_deadline")
            )

        job = Job(
            base, key, proof.session, deadline, active, selection_end=selection_end
        )
        return await_offer(job, budget)

    def admit(
        self,
        owner: UUID,
        trial: UUID,
        operation: UUID,
        request: GameIdentityMatchResolveRequest,
        *,
        parent: ResearchTrialWindow,
        permissions: TrialPermissions,
        scheduled: bool,
        parent_active: Callable[[], bool],
    ) -> tuple[Discovery, Barrier]:
        """Called in an owned worker with the original login context still set.

        parent_active checks the original monotonic deadline and cancellation.
        It must never perform IO. No dispatcher can see the bound packet until
        a new, detached SQLAlchemy session confirms the committed order.
        """
        stage: Step | None = None
        try:
            base = self.controller
            host = base.controller
            engine = host.engine
            proof = current_authorization()
            if (
                not self.covers(owner)
                or self.intake != (self.pending is not None)
                or proof is None
                or proof.owner != owner
                or host.trial != trial
                or host.contract not in (CONTRACT, *DUAL_RISK)
                or host.contract not in bff_lookup_keeper._CATALOGS
                or base.reserved is not None
                or scheduled is not True
                or not names.direct_session(engine)
                or engine.echo
                or not engine.hide_parameters
            ):
                raise Unconfirmed()
            _limits()
            _check_parent(owner, trial, parent, permissions)

            def active() -> bool:
                return (
                    current_authorization() is proof
                    and base.active() is True
                    and parent_active() is True
                    and (
                        self.pending is None or self.pending.task.job.current() is True
                    )
                    and names._now() < min(parent.ends_at, proof.admission_deadline)
                )

            if not active():
                raise Unconfirmed()
            # A fresh worker per draw. No observation is consumed at boot.
            worker = base._worker()
            if (
                worker is host
                or worker.engine is not engine
                or worker.trial != trial
                or worker.build != host.build
                or worker.contract != host.contract
                or worker.once.locked()
            ):
                raise Unconfirmed()
            registered: list[Packet] = []

            def enrol(window: Window, key: Key, template: Packet) -> None:
                nonlocal stage
                stage = "binding"
                if (
                    registered
                    or window != base.window
                    or key.proof is not proof
                    or key.operation != operation
                    or not active()
                ):
                    raise Unconfirmed()
                bound = _bind(worker, window, key, template)
                order = bound.manifest.order
                if (
                    order.deadline > parent.ends_at
                    or names._now() + timedelta(seconds=order.cleanup_seconds)
                    >= order.deadline
                    or not active()
                ):
                    raise Unconfirmed()
                # Uses the existing provider_turn_authorize transaction, with
                # app.search_name_pin, source turn, review and business session.
                store = Store(engine, key.proof, bound.manifest, host.contract)
                stage = "registration"
                store.enroll()
                stage = "readback"
                registered.append(bound)

            channel = names.NameAdapter(
                engine,
                host.contract,
                trial,
                host.build,
                owner,
                base.window,
                enrol,
                active,
                self.pending.capture if self.pending is not None else None,
            )
            # Local preflight cannot consume an observation. The adapter repeats
            # it immediately before its own draw transaction.
            key = channel._key(owner, trial, operation, request)
            if self.pending is not None:
                job = self.pending.task.job
                if (
                    job.source is not base
                    or job.request != key
                    or job.current() is not True
                    or self.pending.observation is not None
                ):
                    raise Unconfirmed()
            if not active():
                raise Unconfirmed()
            stage = "claim"
            lease = channel.admit(owner, trial, operation, request)
            (packet,) = registered
            if (
                lease.key != key
                or lease.key.proof is not proof
                or lease.until != packet.manifest.order.deadline
            ):
                raise Unconfirmed()

            def current() -> bool:
                return channel._valid(lease.key, lease.until)

            if not current():
                raise Unconfirmed()
            result = Discovery(
                base.window,
                worker,
                lambda: packet,
                current,
                reserved=(key.draw, proof.session),
            )

            # The existing adapter retains pg_try_advisory_lock_shared(18413,16)
            # on a detached connection across each send. No SQL transaction
            # spans the actual handoff. TrialIdentityTransport checks the
            # returned predicate at the final dispatch point on the event loop.
            @contextmanager
            def companion() -> Iterator[Callable[[], bool]]:
                if not current():
                    raise Unconfirmed()
                with lease.companion() as allowed:

                    def live() -> bool:
                        return allowed() and current()

                    if not live():
                        raise Unconfirmed()
                    yield live

            handoff = self.pending
            if type(handoff) is Handoff and handoff.observation is not None:
                from .bff_standing_progress import admitted

                admitted(handoff)
            return result, companion
        except Exception:
            pass
        # No driver message, login proof, request, title or attribute values.
        if stage is None:
            raise Unconfirmed()
        raise Reconcile(stage)


def standing_boot(
    profiles: set[str],
    trial: UUID,
    keys: JointKeySource,
    engine: Engine,
    authenticated: SecretStr,
    controller: Controller,
) -> StandingConnection:
    """The legacy serial and product controllers cannot consume these draws."""
    stage = "configuration"
    try:
        build = keys.source.get(RELEASE, "")
        audience = igdb_maintenance.issuance.audience()
        window = controller.window
        if (
            len(profiles) != 1
            or next(iter(profiles)) not in (CONTRACT, *DUAL_RISK)
            or (controller.intake and next(iter(profiles)) not in INTAKE_PROFILES)
            or audience is None
            or not controller.require_product_claim
            or not controller.active()
            or window.purpose != "product"
            or not window.names
            or not window.scope_code
            or not trial.int
            or type(build) is not str
            or not re.fullmatch("[0-9a-f]{40}", build)
            or not keys.configured("igdb")
            or parse_postgresql_url(authenticated) != engine.url
            or not names.direct_session(engine)
            or engine.echo
            or not engine.hide_parameters
        ):
            raise Unconfirmed()
        # Compare the independent operator's expected target before opening either
        # transport. A stale audience must never silently select ordinary Wikidata.
        stamp = digest(
            [
                "standing-name-boot-v1",
                names.name_fence(window),
                window.permission,
                audience,
                build,
                str(trial),
            ]
        )
        stage = "boot_pin"
        if controller.boot_pin != stamp:
            raise Unconfirmed()
        stage = "limits"
        _limits()
        stage = "database_admission"
        bff_lookup_keeper.check_admission(authenticated)
        stage = "receiver_configuration"
        (contract,) = profiles
        relay = None
        runtime_pin = None
        if controller.receiver is not None:
            from .bff_standing_handoff import ServiceRound

            wait = controller.receiver.wait
            if not controller.intake or (
                wait is not None and contract not in WAIT_PROFILES
            ):
                raise Unconfirmed()
            if contract == SC189 and wait is not None:
                stage = "instance_pin"
                runtime_pin = instance_pin(
                    keys.source.get(SERVICE_ID),
                    build,
                    stamp,
                    keys.source.get(INSTANCE_ID),
                )
            stage = "receiver_binding"
            relay = controller.receiver.bind(
                ServiceRound(
                    window,
                    trial,
                    build,
                    audience,
                    stamp,
                    qualification=True,
                    wait=wait,
                    contract=contract,
                ),
                controller.active,
            )
        event: dict[str, str | bool] = {"event": "standing_name_boot", "pin": stamp}
        if controller.intake:
            event["intake"] = True
        if controller.receiver is not None:
            stage = "choice_receipt"
            receipt = controller.receiver.receipt()
            event["choice_receiver"] = receipt
            if controller.receiver.wait is not None:
                stage = "wait_receipt"
                event["wait_receiver"] = controller.receiver.wait.receipt(receipt)
                if runtime_pin is not None:
                    event["instance_pin"] = runtime_pin
        stage = "publish"
        print(json.dumps(event), flush=True)
    except Exception as exc:
        # The outer lifespan strips exception detail. Emit only fixed labels.
        cause = "rejected"
        if (
            stage == "instance_pin"
            and isinstance(exc, InvalidIdentity)
            and exc.field in ("service", "instance", "build", "boot")
            and exc.reason in ("missing", "format")
        ):
            cause = f"{exc.field}_{exc.reason}"
        if stage == "configuration":
            cause = "invalid_inputs"
        if stage == "boot_pin":
            cause = "binding_mismatch"
        try:
            print(
                json.dumps(
                    {
                        "event": "standing_start_rejected",
                        "stage": stage,
                        "reason": cause,
                    }
                ),
                flush=True,
            )
        except (OSError, ValueError):
            pass
        if isinstance(exc, InvalidIdentity):
            raise Unconfirmed() from None
        raise
    host = Host(trial, build, keys, engine, authenticated, contract=contract)
    return StandingConnection(
        Discovery(
            window,
            host,
            controller.observe,
            controller.active,
            companion_intake=controller.intake,
            choice_relay=relay,
        ),
        audience,
        intake=controller.intake,
    )
