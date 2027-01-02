"""Compile one standing offer from the independent observer's current cuts.

The registered operator process obtains the risk review, monitoring and
application drain independently. A Render cut identifies the sole deployment.
It cannot establish clearance or stand in for a previous product receipt.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from game_market_intel.api.bff_standing_lanes import LANES, Use
from game_market_intel.api.bff_standing_name import Observation, _Evidence
from game_market_intel.api.bff_standing_observer import Trigger
from game_market_intel.api.bff_standing_watch import Work
from game_market_intel.api.bff_trial_identity import IGDB_SOURCE_SECONDS
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_quiescence as drain
from game_market_intel.services.experiment_archive_grant import ArchivedGrant
from game_market_intel.services.experiment_authentication import (
    Event,
    Mandate,
    transition,
)
from game_market_intel.services.experiment_availability import (
    Capacity,
    Measurement,
    Review,
)
from game_market_intel.services.experiment_lookup import Decision, Release, impact
from game_market_intel.services.experiment_slot_evidence import Interval
from game_market_intel.services.experiment_turn import Assignment
from game_market_intel.services.lookup_snapshot import Manifest, Order
from game_market_intel.services.provider_liability import JointRisk
from game_market_intel.services.research_risk import Exposure
from game_market_intel.storage.postgresql.standing_history import MAX_CYCLE

from . import standing_tasks
from .standing_control import verify_cut
from .standing_inventory import Evidence, Unobserved, _pin
from .standing_observation import budget
from .standing_session import EventTask


@dataclass(frozen=True, slots=True, repr=False)
class Survey:
    """Only the independent risk and drain reader may produce this input."""

    parent: str
    original: ArchivedGrant
    joint: JointRisk
    exposure: Exposure
    history: tuple[Measurement, ...]
    population: drain.Population
    observation: drain.Observation
    interval: Interval
    case: drain.Alternative
    reviewed: str
    template: int
    identity: str
    executor: str
    custodian: str
    custody: str
    monitoring: str
    until: datetime


def _packet(
    event: EventTask, cut: Evidence, facts: Survey, at: datetime, until: datetime
) -> _Evidence:
    b = event.monitor.watch.binding
    fence = b.check()
    case, fleet, sample = facts.case, facts.population, facts.observation
    interval = facts.interval
    prior = facts.original.opening()
    intent = event.intent
    key = intent.key(b)
    verify_cut(b, cut, fleet, sample)
    if (
        facts.parent != key
        or case.key != facts.reviewed
        or not all(
            _pin(v)
            for v in (
                facts.executor,
                facts.custodian,
                facts.custody,
                facts.monitoring,
                facts.identity,
            )
        )
        or not sample.through
        <= at
        < cut.sampled + timedelta(seconds=budget(b.cycle).sample)
        or facts.original.evidence.incident != b.study
        or facts.joint.discovery.accounting != b.gap
        or interval.in_flight != 0
        or interval.reservations != 0
        or type(facts.template) is not int
    ):
        raise Unobserved()
    result = drain.alternative(
        fleet,
        prior,
        sample,
        interval,
        case,
        expected=case.request.key,
        current=facts.reviewed,
        deployments=fleet.key,
        exclusive=fence,
        head=prior.key,
        at=at,
    )
    if result.possible_invalidations != 25 or result.additional_unknown != 1:
        raise Unobserved()
    review = Review(
        version="provider-observations-v1",
        history=facts.history,
        exposures=(facts.exposure, facts.joint.exposure(fence)),
        authority=b.window.permission,
        separation=None,
        expires=until,
        capacity=Capacity(
            application=b.application,
            inventory=interval.key,
            verified=interval.through,
            expires=interval.until,
            maximum=25,
            active=None,
            pending=interval.in_flight,
            unknown=2,
            reserved=interval.reservations,
        ),
    )
    mandate = Mandate(
        binding=case.request,
        admission=b.window.permission,
        review=review.key,
        ticket=digest(["standing-mandate-v1", key, cut.proof, facts.reviewed]),
        quota=digest(["standing-budget-v1", key, intent.ledger, b.intake]),
        opens=at,
        until=until,
        cleanup_seconds=10,
    )
    assignment = Assignment(
        account=b.owner,
        fleet=fleet.key,
        generation=fence,
        consumer=fleet.members[0],
        ticket=mandate,
    )
    decision = Decision(
        purpose="exact-windows-base-lookup-v1",
        game=facts.template,
        identity_proof=facts.identity,
        account=b.owner,
        assignment=assignment.key,
        generation=fence,
        mandate=mandate.key,
        impact=impact(result, facts.joint),
        executor=case.request.worker,
        owner=facts.joint.owner,
        acceptance=b.acceptance,
        permission=b.window.permission,
        custody=facts.custody,
        monitoring=facts.monitoring,
        approved=at,
        until=until,
        withdrawn=case.withdrawn,
        old_grants_at_risk=25,
        additional_unknown=1,
        max_http=result.maximum_http,
        maximum_nano=0,
    )
    release = Release(
        decision=decision,
        population=fleet,
        baseline=prior,
        original=facts.original,
        observation=sample,
        interval=interval,
        case=case,
        joint=facts.joint,
    )
    order = Order(
        request=uuid4(),
        origin=b.origin,
        owner_id=b.owner,
        application=b.application,
        assignment=assignment.key,
        clearance=release.key,
        history=prior.key,
        operation=case.request.operation,
        mandate=mandate.key,
        executor=facts.executor,
        custodian=facts.custodian,
        deployment=b.build,
        subject=facts.template,
        authorized=at,
        deadline=until,
        cleanup_seconds=mandate.cleanup_seconds,
    )
    transition(
        prior,
        mandate,
        Event(
            operation=order.operation,
            mandate=mandate.key,
            phase="reserved",
            at=at,
            receipt=digest(["standing-proposal-v1", key, cut.proof]),
        ),
        previous=prior.key,
        expected=mandate.key,
        review=review,
        ceiling=25,
        remaining=4,
        release=release,
    )
    return _Evidence(
        manifest=Manifest(order, assignment, release, uuid4()), review=review
    )


@dataclass(frozen=True, slots=True, repr=False)
class Composer:
    """Scheduler.compose hook. The host supplies an independent control reader."""

    survey: Callable[[EventTask, Evidence], Survey]

    def __call__(self, event: EventTask, cut: Evidence) -> Work:
        try:
            return self._assemble(event, cut)
        except Exception:
            pass
        raise Unobserved()

    def _assemble(self, event: EventTask, cut: Evidence) -> Work:
        watch = event.monitor.watch
        b = watch.binding
        intent = event.intent
        n = intent.ordinal
        if (
            b.intake is None
            or event.work is not None
            or b.cycle not in range(2, MAX_CYCLE + 1)
            or b.cycle >= 4
            and not b.pair_cycle
        ):
            raise Unobserved()
        intent.key(b)
        facts = self.survey(event, cut)
        require_utc(facts.until)
        with watch.reader() as c:
            view = b.read(c)
            task = standing_tasks.read(c, b, n)
        if (
            task is None
            or task.parent != intent.parent
            or task.login != intent.login
            or task.intent != intent.intent
            or task.lane != intent.lane
            or task.received is not None
            or task.submitted > cut.sampled
            or view.commitment != intent.ledger
        ):
            raise Unobserved()
        if n == 1:
            prior = watch._check_prior_cycle(n, view)
            if event.previous is not None or prior is None:
                raise Unobserved()
        else:
            if event.previous is None:
                raise Unobserved()
            prior = event.previous.result.receipt
            if prior.ordinal != n - 1 or prior.stopped:
                raise Unobserved()
        at = watch.now()
        maximum = min(
            task.deadline,
            facts.until,
            b.window.lease_end(cut.sampled),
            facts.case.expires,
            facts.observation.until,
            facts.interval.until,
            facts.original.evidence.until,
            facts.joint.expires,
        )
        # The receiving product needs a complete turn before it can claim.
        # Do not issue an unusable witness at the end of a shorter period.
        if at + timedelta(seconds=IGDB_SOURCE_SECONDS) >= maximum or prior.withdrawn:
            raise Unobserved()
        evidence = _packet(event, cut, facts, at, maximum)
        purposes: tuple[Use, ...] = ("name", "identity", "profile", "image")
        (purpose,) = (p for p in purposes if p == LANES[intent.lane])
        item = Observation(
            window=b.window,
            purpose=purpose,
            ordinal=n,
            previous=prior.request,
            result=prior.proof,
            lane=intent.lane,
            intent=intent.intent,
            recovery=None,
            evidence=evidence,
        )
        observation = facts.observation
        trigger = Trigger(
            uuid4(),
            intent.lane,
            intent.intent,
            intent.ledger,
            prior.request,
            prior.proof,
            prior.closed,
            maximum,
            facts.population.key,
            observation.reviewer,
            observation.key,
        )
        work = Work(trigger, item, intent.parent)
        if event.previous is not None and not event.previous.result.matches(work):
            raise Unobserved()
        trigger.validate(b, view, item, watch.now())
        if watch.current(trigger, view) is not True:
            raise Unobserved()
        return work
