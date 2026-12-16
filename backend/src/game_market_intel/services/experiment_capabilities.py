"""Plan evidence dependencies. No network, credential access or live dispatch.

The trusted host pins the plan and the current append-only register separately.
Source decisions never replace provider, quota, ledger or operation permissions.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import JointStop, OutcomeReason
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.research_reports.strategy_contract import Hash

from .joint_game_evidence import ordinary_source_failure
from .research_risk import Dependency, Exposure, Proposed, classify

type Capability = Literal[
    "identity", "release", "store", "reviews", "price", "history", "comparisons"
]
type Family = Literal["steam", "publisher", "itad", "igdb", "retained"]
type Profile = Literal["joint-profile-v1", "steam-originals-v1"]
type Block = Literal["expired", "permission", "dependency", "risk", "unresolved"]
type Status = Literal["blocked", "ready", "reuse"]

# No fallback order. Each alternative is separately selected and sealed.
REQUIRES: dict[Capability, tuple[Capability, ...]] = {
    "identity": (),
    "release": ("identity",),
    "store": ("identity", "release"),
    # Verified Steam bindings survive a transient storefront outage.
    "reviews": ("identity", "release"),
    "price": ("identity", "release"),
    "history": ("price",),
    "comparisons": ("identity", "release"),
}


def providers(profile: Profile) -> dict[Capability, Family]:
    native = profile == "steam-originals-v1"
    return {
        "identity": "steam" if native else "igdb",
        "release": "publisher" if native else "igdb",
        "store": "steam",
        "reviews": "steam",
        "price": "itad",
        "history": "itad",
        "comparisons": "retained" if native else "igdb",
    }


class Source(Frozen):
    capability: Capability
    provider: Family
    # Opaque custody identities, never secret values or their digests.
    application: Hash | None
    credential: Hash | None
    grant: Hash
    contract: Hash
    separation: Hash
    expires: datetime
    # E.g. extra applications, catalog origins or shared custody domains.
    additional: tuple[Dependency, ...]


class Plan(Frozen):
    version: Profile
    batch: Hash
    study: UUID
    owner: UUID
    run: UUID
    target: Target
    approval: Hash
    opens: datetime
    closes: datetime
    sources: tuple[Source, ...] = Field(min_length=7, max_length=7)

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))

    def operation(self, step: Capability) -> str:
        return digest(["capability-v1", self.key, step])

    def check(self, expected: Hash) -> None:
        require_utc(self.opens)
        require_utc(self.closes)
        ids = {self.owner, self.study, self.run, self.target.sample}
        if (
            self.key != expected
            or Plan.model_validate_json(self.model_dump_json()) != self
            or len(ids) != 4
            or UUID(int=0) in ids
            or "0" * 64 in (self.approval, self.batch)
            or self.opens >= self.closes
            or tuple(s.capability for s in self.sources) != tuple(REQUIRES)
        ):
            raise ValueError("Invalid or unapproved source plan.")
        if self.version == "steam-originals-v1" and (
            not self.target.notice or self.target.notice.page is not None
        ):
            # An IGDB-linked page check cannot supply an independent path.
            raise ValueError("Independent release evidence required.")
        Target.parse(self.target.model_dump_json().encode())
        self.target.check_notice(
            self.owner, self.study, self.approval, self.opens, self.closes
        )
        expected_sources = providers(self.version)
        if self.target.notice:
            expected_sources["release"] = "publisher"
        for source in self.sources:
            require_utc(source.expires)
            if (
                expected_sources[source.capability] != source.provider
                or (source.credential is None) != (source.application is None)
                or (source.provider in ("igdb", "itad") and not source.credential)
                or "0" * 64
                in (
                    source.grant,
                    source.contract,
                    source.application,
                    source.credential,
                    source.separation,
                    *(d.identity for d in source.additional),
                )
            ):
                raise ValueError("Missing source binding or implicit substitution.")

    def dependencies(self, step: Capability) -> tuple[Dependency, ...]:
        source = next(s for s in self.sources if s.capability == step)
        edges = [
            Dependency(resource="operation", identity=self.operation(step)),
            Dependency(resource="account", identity=digest(str(self.owner))),
            Dependency(resource="sample", identity=digest(str(self.target.sample))),
            Dependency(resource="batch", identity=self.batch),
            Dependency(resource="provider", identity=digest(source.provider)),
            Dependency(resource="source", identity=source.grant),
            Dependency(resource="source", identity=source.contract),
            *source.additional,
        ]
        if source.provider == "retained":
            # Discovery consumes Steam originals even though storage is local.
            edges.append(Dependency(resource="provider", identity=digest("steam")))
        if source.application is not None and source.credential is not None:
            edges.extend(
                (
                    Dependency(resource="application", identity=source.application),
                    Dependency(resource="credential", identity=source.credential),
                )
            )
        return tuple(dict.fromkeys(edges))


class Entry(Frozen):
    step: Capability
    operation: Hash
    state: Literal["started", "failed", "unknown", "saved"]
    at: datetime
    reason: OutcomeReason | None = None
    # Independent readback of the structured projection, never a status code.
    material: Hash | None


def rejected(plan: Plan, step: Capability, at: datetime, failure: Exception) -> Entry:
    """Only for confirmed source failures. Preserve unknown dispatch or commit."""
    if isinstance(failure, JointStop):
        raise failure
    reason = ordinary_source_failure(
        failure,
        auxiliary=step not in ("identity", "store", "release"),
        provider_failures=True,
    )
    return Entry(
        step=step,
        operation=plan.operation(step),
        at=at,
        state="failed",
        material=None,
        reason=reason,
    )


class Register(Frozen):
    plan: Hash
    active: tuple[Hash, ...]
    risks: tuple[Exposure, ...]
    entries: tuple[Entry, ...] = Field(max_length=14)

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


class Decision(Frozen):
    step: Capability
    status: Status
    block: Block | None
    material: Hash | None


def _unconfirmed(seen: dict[Capability, Entry], register: Register) -> bool:
    for item in seen.values():
        if item.state in ("started", "unknown"):
            operation = Dependency(resource="operation", identity=item.operation)
            if not any(operation in event.impacted for event in register.risks):
                return True
    return False


def evaluate(
    plan: Plan,
    register: Register,
    *,
    approved: Hash,
    current: Hash,
    at: datetime,
) -> tuple[Decision, ...]:
    """Replay a trusted snapshot. A missing acknowledgement never grants a retry."""
    plan.check(approved)
    require_utc(at)
    if (
        register.key != current
        or register.plan != approved
        or Register.model_validate_json(register.model_dump_json()) != register
        or len({e.event for e in register.risks}) != len(register.risks)
        or not plan.opens <= at < plan.closes
    ):
        raise PermissionError("Different register or closed window.")
    previous = plan.opens
    seen: dict[Capability, Entry] = {}
    for item in register.entries:
        require_utc(item.at)
        last = seen.get(item.step)
        if (
            not previous <= item.at <= at
            or item.operation != plan.operation(item.step)
            or (item.material is not None) != (item.state == "saved")
            or item.material == "0" * 64
            or (item.reason is not None) != (item.state == "failed")
            or item.reason
            in ("not_requested", "partial_evidence", "substantive_evidence")
            or item.step in ("identity", "store", "release")
            and item.reason == "identity_conflict"
            or (last is None) != (item.state == "started")
            or last is not None
            and last.state != "started"
            or any(
                p not in seen or seen[p].state != "saved" for p in REQUIRES[item.step]
            )
        ):
            raise ValueError("Unbound, repeated or out-of-order source result.")
        previous = item.at
        seen[item.step] = item
    # A grant or resource can be revoked after a projection was saved.
    permissions = set(register.active)
    decisions: dict[Capability, Decision] = {}
    held = _unconfirmed(seen, register)
    for source in plan.sources:
        step = source.capability
        row = seen.get(step)
        status: Status = "ready"
        block: Block | None = None
        if source.grant not in permissions:
            block = "permission"
        elif source.expires <= plan.closes:
            block = "expired"
        elif any(decisions[p].status != "reuse" for p in REQUIRES[step]):
            block = "dependency"
        elif row and row.state != "saved":
            block = "unresolved"
        elif held:
            block = "unresolved"
        elif _affected(plan, register, source, at, reuse=row is not None):
            block = "risk"
        elif row:
            status = "reuse"
        decisions[step] = Decision(
            step=step,
            status="blocked" if block else status,
            block=block,
            material=row.material if row and block is None else None,
        )

    return tuple(decisions.values())


class Alternatives(Frozen):
    """Preapproved combinations for one subject before any acquisition or spend."""

    version: Literal["study-sources-v1"]
    plans: tuple[Plan, ...] = Field(min_length=1, max_length=2)
    review: Hash
    rubric: Hash
    limits: Hash
    expires: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    def choose(
        self,
        selected: Hash,
        books: tuple[Register, ...],
        *,
        expected: Hash,
        current: tuple[Hash, ...],
        at: datetime,
        prior: Hash | None,
        occupied: int,
    ) -> Plan:
        """Never switch a frozen pair or replay a reservation under another plan."""
        require_utc(at)
        require_utc(self.expires)
        if (
            self.key != expected
            or Alternatives.model_validate_json(self.model_dump_json()) != self
            or "0" * 64 in (self.review, self.rubric, self.limits)
            or self.expires <= at
            or type(occupied) is not int
            or occupied != 0
            or prior is not None
            or any(b.entries for b in books)
            or len(set(p.version for p in self.plans)) != len(self.plans)
        ):
            raise PermissionError("Not authorized to select a source combination.")
        base = self.plans[0]
        result = None
        for plan, book, pin in zip(self.plans, books, current, strict=True):
            if (
                plan.owner != base.owner
                or plan.batch != base.batch
                or plan.study != base.study
                or plan.run != base.run
                or plan.target.sample != base.target.sample
                or plan.target.title != base.target.title
                or plan.target.steam != base.target.steam
                or plan.opens != base.opens
                or plan.closes != base.closes
                or self.expires < plan.closes
                or book.risks != books[0].risks
            ):
                raise ValueError("Different subject, window or incident register.")
            evaluate(plan, book, approved=plan.key, current=pin, at=at)
            if plan.key == selected:
                if any(
                    s.grant not in book.active or s.expires <= plan.closes
                    for s in plan.sources
                ):
                    raise PermissionError("Missing authority for the selected profile.")
                for source in plan.sources:
                    if _affected(plan, book, source, at, reuse=False):
                        raise PermissionError("Shared risk in selected profile.")
                result = plan
        if result is None:
            raise PermissionError("Unapproved source combination.")
        return result


def _affected(
    plan: Plan, book: Register, source: Source, at: datetime, *, reuse: bool
) -> bool:
    proposed = Proposed(
        action=plan.operation(source.capability),
        origin=plan.key,
        mode="process" if reuse else "dispatch",
        dependencies=plan.dependencies(source.capability),
        separation=source.separation,
        authority=plan.approval,
        limits=source.contract,
        monitoring=book.key,
        until=plan.closes,
    )
    return any(classify(r, proposed, at).grade != "independent" for r in book.risks)
