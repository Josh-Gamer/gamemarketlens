"""Individual app-grant expiry reviews. Never synthesize a supplier response.

The reviewer authenticates external findings, clock bounds and authority.
Use the independently bounded latest possible issue, otherwise the first
credible UTC anomaly. A request or registration time is not an anomaly.
That rule addresses only internal restrictions. It supplies neither proof
of issuance nor a supplier lifetime, capacity or business authorization.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_incident import Incident, Readback, check_history
from .provider_liability import DiscoveryGap

_NULL = "0" * 64
_TICK = timedelta(microseconds=1)


class Timing(Frozen):
    """Historical pins obtained once from the independent custodian."""

    basis: Literal["latest-issue", "first-anomaly"]
    at: datetime
    source: Hash
    verification: Hash

    @property
    def confidence(self) -> str:
        return "bounded" if self.basis == "latest-issue" else "audit-only"


class Opening(Frozen):
    """Immutable timing and audit references, also for subsequent gaps."""

    kind: Literal["study", "discovery", "issue-gap", "cleanup-gap"]
    timing: Timing
    permit: Hash
    event: Hash
    application: Hash | None
    accounting: Hash
    dispatched: datetime
    recorded: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    @classmethod
    def from_study(
        cls, event: Incident, view: Readback, *, latest: Timing | None = None
    ) -> Opening:
        check_history(event, view)
        if latest and latest.basis != "latest-issue":
            raise ValueError("Expected a verified last issue bound.")
        if view.trace.receipts[-1].call.provider != "igdb":
            raise ValueError("Unexpected provider.")
        return cls(
            kind="study",
            timing=latest
            or Timing(
                basis="first-anomaly",
                at=event.failed,
                source=event.key,
                verification=event.trace,
            ),
            permit=digest(["source-permit", str(event.permit)]),
            event=event.key,
            application=event.application,
            accounting=event.ledger,
            dispatched=event.issued,
            recorded=event.failed,
        )

    @classmethod
    def from_discovery(cls, gap: DiscoveryGap, *, timing: Timing) -> Opening:
        """Require evidence of the first anomaly or a verified issue bound.

        A later recovery receipt alone does not identify the first anomaly.
        """
        if DiscoveryGap.model_validate_json(gap.model_dump_json()) != gap:
            raise ValueError("Invalid discovery evidence.")
        return cls(
            kind="discovery",
            timing=timing,
            permit=gap.permit,
            event=gap.key,
            application=None,
            accounting=gap.accounting,
            dispatched=gap.dispatched,
            recorded=gap.recovery_recorded,
        )


def review_at(original: Opening) -> datetime:
    require_utc(original.dispatched)
    require_utc(original.recorded)
    timing = original.timing
    require_utc(timing.at)
    if (
        original.recorded < original.dispatched
        or timing.at < original.dispatched
        or timing.basis == "first-anomaly"
        and not original.dispatched < timing.at <= original.recorded
        or timing.source == timing.verification
        or _NULL in (timing.source, timing.verification)
        or original.permit in (timing.source, timing.verification)
        or (original.kind == "discovery") != (original.application is None)
        or _NULL in original.model_dump().values()
        or len({original.permit, original.event, original.accounting}) != 3
    ):
        raise ValueError("Inconsistent opening.")
    return timing.at + timedelta(days=60)


class Bound(Frozen):
    """Independent upper bounds on transport/processing and issuer lifetime.

    The applicable rule covers the entire possible grant period. All times
    are UTC. Use integer seconds rounded up by the independent verifier.
    """

    timing: Hash
    rules: Hash
    applies_from: datetime
    applies_until: datetime
    processing: int = Field(gt=0)
    historical_skew: int = Field(ge=0)
    maximum_lifetime: int = Field(gt=0)
    margin: int = Field(gt=0)

    def latest_issue(self, original: Opening) -> datetime:
        return original.dispatched + timedelta(
            seconds=self.processing + self.historical_skew
        )


class Proof(Frozen):
    """Attested for this exact permit, including any unattributed app."""

    opening: Hash
    token: Literal["twitch-client-credentials-app"]
    basis: Literal[
        "issuer-no-grant",
        "independent-no-egress",
        "issuer-invalid",
        "issuer-revoked",
        "issuer-expired",
        "lifetime-bound",
    ]
    reference: Hash
    verified: datetime
    effective: datetime | None = None
    covers_from: datetime | None = None
    covers_until: datetime | None = None
    # Discovery recovery is administrative. An independent finality receipt
    # must exclude a pending issue, even when the history has closed.
    finality: Hash | None = None
    bound: Bound | None = None

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Approval(Frozen):
    """A time-limited independent disposition mandate, never a lookup ticket."""

    proof: Hash
    authority: Hash
    review: Hash
    accountable: Hash
    reviewer: Hash
    executor: Hash
    starts: datetime
    until: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Controls(Frozen):
    """Independent evidence of compensating controls at this opening."""

    opening: Hash
    policy: Hash
    observation: Hash
    checked: datetime
    until: datetime


class Cut(Frozen):
    """A fresh observation from the independent trusted reader.

    The reader rechecks original records, matching authority, revocations and
    contradictory evidence. A missing current approval prevents release.
    """

    original: Hash
    executor: Hash
    at: datetime
    clock: Hash
    uncertainty: int = Field(ge=0)
    conflicts: tuple[Hash, ...] = ()
    proof: Proof | None = None
    approval: Approval | None = None
    current: Hash | None = None
    rule: Approval | None = None
    rule_current: Hash | None = None
    controls: Controls | None = None
    # Only material hazards affecting this disposition suspend the rule.
    major: tuple[Hash, ...] = ()
    # Separate known hazards, restrictions or new incidents never age here.
    restrictions: tuple[Hash, ...] = ()


def rule_pin(original: Opening, policy: Hash) -> Hash:
    """Preapprove a class on one app. Unattributed gaps remain individual."""
    scope = original.application or original.key
    return digest(["gml-internal-historical-60-90-v2", scope, original.kind, policy])


class Assessment(Frozen):
    status: Literal[
        "scheduled",
        "missing-proof",
        "conflict",
        "review-required",
        "missing-bound",
        "coverage",
        "unauthorized",
        "not-yet",
        "contained",
        "not-occurred",
    ]
    next_at: datetime | None = None
    latest_expiry: datetime | None = None
    internal: Literal["unreviewed", "reviewed-60", "retired-90"] = "unreviewed"
    blocked_by: (
        Literal["conflict", "major-risk", "controls", "authority", "reassessment"]
        | None
    ) = None
    restrictions: tuple[Hash, ...] = ()

    @property
    def supplier_resolved(self) -> bool:
        return self.status in ("contained", "not-occurred")

    @property
    def extra_hold(self) -> bool:
        """Only this old unknown's additional restriction, never other gates."""
        return not self.supplier_resolved and self.internal == "unreviewed"

    @property
    def released(self) -> int:
        """Current retirement of this individual internal reservation only."""
        return int(self.supplier_resolved or self.internal == "retired-90")


def _authorized(
    cut: Cut,
    auth: Approval | None,
    pin: Hash | None,
    subject: Hash,
    reference: Hash,
    since: datetime | None,
) -> bool:
    if not auth:
        return False
    require_utc(auth.starts)
    require_utc(auth.until)
    actors = {auth.executor, auth.reviewer, auth.accountable}
    refs = {auth.authority, auth.review, reference, cut.clock}
    skew = timedelta(seconds=cut.uncertainty)
    return (
        auth.key == pin
        and auth.executor == cut.executor
        and subject == auth.proof
        and len(actors) == 3
        and len(refs) == 4
        and _NULL not in actors | refs
        and (since is None or since <= auth.starts)
        and auth.starts <= cut.at - skew
        and cut.at + skew < auth.until
    )


def evaluate(original: Opening, cut: Cut) -> Assessment:
    """Apply an independently approved rule without inferring supplier facts."""
    facts = _facts(original, cut)
    limits = tuple(dict.fromkeys((*cut.restrictions, *cut.major)))
    result = facts.model_copy(update={"restrictions": limits})
    if result.supplier_resolved:
        return result
    skew = timedelta(seconds=cut.uncertainty)
    elapsed = cut.at - skew - original.timing.at
    if elapsed < timedelta(days=60):
        return result
    if cut.conflicts:
        return result.model_copy(update={"blocked_by": "conflict"})
    if cut.major:
        return result.model_copy(update={"blocked_by": "major-risk"})
    controls = cut.controls
    if not controls or not _controlled(controls, original, cut):
        return result.model_copy(update={"blocked_by": "controls"})
    if not _authorized(
        cut,
        cut.rule,
        cut.rule_current,
        rule_pin(original, controls.policy),
        controls.observation,
        None,
    ):
        return result.model_copy(update={"blocked_by": "authority"})
    if elapsed >= timedelta(days=90):
        return result.model_copy(update={"internal": "retired-90"})
    return result.model_copy(update={"internal": "reviewed-60"})


def _controlled(controls: Controls, original: Opening, cut: Cut) -> bool:
    require_utc(controls.checked)
    require_utc(controls.until)
    skew = timedelta(seconds=cut.uncertainty)
    return (
        controls.opening == original.key
        and _NULL not in (controls.observation, controls.policy)
        and controls.observation not in (controls.policy, cut.clock, original.event)
        and original.recorded <= controls.checked <= cut.at - skew
        and cut.at + skew < controls.until
    )


def _facts(original: Opening, cut: Cut) -> Assessment:
    due = review_at(original)
    require_utc(cut.at)
    skew = timedelta(seconds=cut.uncertainty)
    earliest = cut.at - skew
    if (
        Opening.model_validate_json(original.model_dump_json()) != original
        or Cut.model_validate_json(cut.model_dump_json()) != cut
        or cut.original != original.key
        or _NULL in (cut.clock, cut.executor)
        or cut.at < original.recorded
    ):
        raise PermissionError("Untrusted review context.")
    if cut.conflicts:
        return Assessment(status="conflict")
    proof = cut.proof
    if proof is None:
        if cut.at < due:
            return Assessment(status="scheduled", next_at=due)
        return Assessment(status="missing-proof")
    require_utc(proof.verified)
    if (
        proof.opening != original.key
        or proof.reference in (_NULL, proof.opening)
        or not original.recorded <= proof.verified <= earliest
    ):
        return Assessment(status="coverage")
    if not _authorized(
        cut, cut.approval, cut.current, proof.key, proof.reference, proof.verified
    ):
        return Assessment(status="unauthorized")
    bound = proof.bound
    when = proof.effective
    if proof.basis == "lifetime-bound":
        if bound is None:
            return Assessment(status="missing-bound")
        require_utc(bound.applies_from)
        require_utc(bound.applies_until)
        latest = bound.latest_issue(original)
        if (
            when is not None
            or proof.covers_from is not None
            or proof.covers_until is not None
            or proof.finality is not None
            or _NULL in (bound.timing, bound.rules)
            or bound.timing == bound.rules
            or bound.applies_from
            > original.dispatched - timedelta(seconds=bound.historical_skew)
            or latest >= bound.applies_until
        ):
            return Assessment(status="coverage")
        expiry = latest + timedelta(seconds=bound.maximum_lifetime + bound.margin)
        if earliest <= expiry:
            return Assessment(
                status="not-yet", next_at=expiry + skew + _TICK, latest_expiry=expiry
            )
        return Assessment(status="contained", latest_expiry=expiry)
    start, end = proof.covers_from, proof.covers_until
    if bound is not None or when is None or start is None or end is None:
        return Assessment(status="coverage")
    require_utc(when)
    require_utc(start)
    require_utc(end)
    if (
        not start <= original.dispatched <= original.recorded < end <= proof.verified
        or not original.dispatched <= when <= proof.verified
        or original.kind in ("discovery", "cleanup-gap")
        and proof.finality in (None, _NULL, original.event, proof.reference)
    ):
        return Assessment(status="coverage")
    if proof.basis in ("issuer-no-grant", "independent-no-egress"):
        return Assessment(status="not-occurred")
    if original.kind in ("study", "issue-gap") and when < original.recorded:
        return Assessment(status="coverage")
    return Assessment(status="contained")
