"""Rebuild sealed comparison material from independent source grants.

Isolated protocol adapter. No production registration, provider or model client.
The host supplies independently pinned source and license snapshots at each use.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from hashlib import sha256
from typing import Literal

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.competition_bindings import history_subject
from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    SubjectHistory,
)
from game_market_intel.research_reports.joint_contract import (
    ACQUISITION_SECONDS,
    STREAM_SECONDS,
    JointScope,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import core
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import (
    Collection,
    StrategyCustody,
)
from game_market_intel.research_reports.quality_pair.experiment_frozen_prefix import (
    FrozenTransfer,
)
from game_market_intel.research_reports.quality_pair.experiment_input import (
    strategy_request,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    StrategySourceGrant,
    _assemble_bundle,
)
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
    HistoryUse,
)
from game_market_intel.sources.joint_native_bindings import NativePriceBinding

from .experiment_capabilities import Capability, Plan, Register, evaluate
from .experiment_directory import rank
from .experiment_native_capacity import Report

STEAM: tuple[Stream, ...] = ("steam_store", "steam_reviews")
# The frozen Steam-to-ITAD mapping skips the lookup. Detail and prices remain.
_COUNTS: dict[Stream, int] = {"steam_store": 1, "steam_reviews": 4, "itad": 2}
REQUIRED: tuple[Stream, ...] = tuple(_COUNTS)


def _scope(scope: JointScope, streams: tuple[Stream, ...], deadline: datetime) -> str:
    obj = scope.research_object
    if (
        obj.canonical_source != "Steam"
        or scope.requested_streams != streams
        or tuple(b.stream for b in scope.bindings) != streams
        or scope.binding_exclusions
        or any(
            b.evidence_references
            != (
                f"steam:{obj.canonical_source_id}/itad:{b.provider_id}"
                if b.stream == "itad"
                else f"steam:{obj.canonical_source_id}",
            )
            for b in scope.bindings
        )
        or scope.edition_base
        or scope.steam_edition
        or scope.review_strata
        != "english_schinese_positive_negative_first20_keep4_web_api_v1"
        or any(
            b.stream in STEAM and b.provider_id != obj.canonical_source_id
            for b in scope.bindings
        )
        or tuple(u.stream for u in scope.use_versions) != streams
        or any(
            not (u.storage and u.display and u.export)
            or u.retention_until is not None
            and u.retention_until <= deadline
            for u in scope.use_versions
        )
    ):
        raise ValueError("Incomplete or mixed native provenance.")
    return obj.canonical_source_id


def projections(plan: Plan, data: Collection) -> dict[Capability, Hash]:
    """Require the exact substantive streams before even the first shared packet."""
    scope = data.descriptor.scope
    target = plan.target
    notice = target.notice
    if (
        plan.version != "steam-originals-v1"
        or notice is None
        or (plan.owner, plan.study, plan.run, target.sample)
        != (data.owner, data.study, data.run, data.sample)
        or _scope(scope, REQUIRED, plan.closes) != str(target.steam)
        or scope.research_object.title != target.title
        or not plan.opens <= data.generated < plan.closes
    ):
        raise ValueError("Different native target.")
    rows = data.resolve(expected=data.key, deadline=plan.closes, synthetic=True)
    outcomes = tuple(o for o in data.outcomes if o.requested)
    if (
        tuple(row.source.stream for row in rows) != REQUIRED
        or tuple(o.stream for o in outcomes) != REQUIRED
        or any(
            not r.has_substantive_evidence or r.source.retrieved_at < plan.opens
            for r in rows
        )
        or any(
            o.started_at is None
            or not plan.opens <= o.started_at <= data.generated
            or o.ended_at is None
            or o.ended_at > data.generated
            or o.authorized_dispatch_count != _COUNTS[o.stream]
            or o.attempt_count != o.authorized_dispatch_count
            or (o.ended_at - o.started_at).total_seconds() > STREAM_SECONDS[o.stream]
            or o.observed_response_count != o.authorized_dispatch_count
            or not o.use_grant_reference
            for o in outcomes
        )
        or any(o.authorized_dispatch_count for o in data.outcomes if not o.requested)
    ):
        raise ValueError("Insufficient or unresolved native collection.")
    price = rows[-1].prices
    if (
        not price
        or not isinstance(price.binding, NativePriceBinding)
        or price.binding.native_identity != "steam"
        or price.binding.steam_app_id != target.steam
    ):
        raise ValueError("Price evidence requires the native Steam identity.")
    material: dict[Capability, Hash] = {
        "identity": digest([plan.key, scope.sha256]),
        "release": notice.receipt,
    }
    steps: tuple[Capability, ...] = ("store", "reviews", "price")
    for step, source, outcome in zip(steps, data.sources, outcomes, strict=True):
        material[step] = digest(
            [data.key, source.model_dump(mode="json"), outcome.model_dump(mode="json")]
        )
    return material


class Reference(Frozen):
    """A screened index entry. Features are reviewed codes anchored to Steam facts."""

    steam: int = Field(strict=True, gt=0, le=4294967295)
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    original: Hash
    review: Hash
    features: tuple[Hash, ...] = Field(min_length=1, max_length=12)
    anchors: tuple[str, ...] = Field(min_length=1, max_length=12)


class Originals(Frozen):
    version: Literal["native-originals-v1"]
    plan: Hash
    grants: tuple[StrategySourceGrant, ...] = Field(min_length=3, max_length=3)
    history: HistorySnapshot = Field(repr=False)
    target_features: tuple[Hash, ...] = Field(min_length=1, max_length=12)
    target_anchors: tuple[str, ...] = Field(min_length=1, max_length=12)
    pool: tuple[Reference, ...] = Field(min_length=1, max_length=12)
    reports: tuple[JointReportExport, ...] = Field(max_length=3, repr=False)

    @property
    def catalog(self) -> str:
        return digest(self.model_dump(mode="json", exclude={"history"}))

    def rank(self, plan: Plan) -> tuple[tuple[str, int, bool], ...]:
        """Screen authorized metadata before opening up to three originals."""
        ids = {str(plan.target.steam)}
        scores: dict[str, int] = {}
        wanted = set(self.target_features)
        if (
            plan.key != self.plan
            or plan.version != "steam-originals-v1"
            or len(wanted) != len(self.target_features)
            or "0" * 64 in wanted
            or tuple(g.stream for g in self.grants) != REQUIRED
            or any(
                not (g.synthetic and g.storage and g.display and g.export)
                or g.expires_at <= plan.closes
                for g in self.grants
            )
        ):
            raise ValueError("Invalid catalog or new-purpose rights.")
        for ref in self.pool:
            if (
                str(ref.steam) in ids
                or ref.report_id in scores
                or "0" * 64 in (ref.original, ref.review, *ref.features)
                or len(ref.features) != len(ref.anchors)
                or len(set(ref.features)) != len(ref.features)
            ):
                raise ValueError("Unreviewed or duplicate comparison index.")
            ids.add(str(ref.steam))
            scores[ref.report_id] = len(wanted.intersection(ref.features))
        return rank(scores)

    def select(self, plan: Plan, at: datetime) -> tuple[tuple[str, int, bool], ...]:
        require_utc(at)
        ranking = self.rank(plan)
        chosen = tuple(k for k, _, keep in ranking if keep)
        if (
            not plan.opens <= at < plan.closes
            or tuple(r.report.report_id for r in self.reports) != chosen
        ):
            raise ValueError("Wrong or extra original opened.")
        refs = {r.report_id: r for r in self.pool}
        for original in self.reports:
            ref = refs[original.report.report_id]
            scope = original.descriptor.scope
            facts = {
                f.fact_id
                for f in original.report.structured_facts
                if f.model_eligible and f.stream == "steam_store"
            }
            if (
                _scope(scope, STEAM, plan.closes) != str(ref.steam)
                or sha256(original.model_dump_json().encode()).hexdigest()
                != ref.original
                or original.igdb_projection is not None
                or original.report.generated_at > at
                or tuple(r.stream for r in original.report.source_records) != STEAM
                or any(not r.synthetic for r in original.report.source_records)
                or any(
                    o.authorized_dispatch_count
                    for o in original.outcomes
                    if o.stream not in STEAM
                )
                or any(
                    u.version != g.original_use_version
                    for u, g in zip(scope.use_versions, self.grants[:2], strict=True)
                )
                or not set(ref.anchors) <= facts
            ):
                raise ValueError("Unverified or mismatched reference.")
        return ranking

    def require(
        self,
        plan: Plan,
        data: Collection,
        book: Register,
        *,
        approved: Hash,
        current: Hash,
        at: datetime,
    ) -> None:
        decisions = evaluate(plan, book, approved=approved, current=current, at=at)
        expected = projections(plan, data)
        expected["history"] = self.history.sha256
        expected["comparisons"] = self.catalog
        stamps = {e.step: e.at for e in book.entries if e.state == "saved"}
        anchors = {f.fact_id for f in data.eligible if f.stream == "steam_store"}
        if (
            len(self.target_anchors) != len(self.target_features)
            or not set(self.target_anchors) <= anchors
            or data.evidence == "0" * 64
            or any(
                grant.original_use_version != use.version
                or not (
                    grant.model_metrics if use.stream == "itad" else grant.model_text
                )
                for grant, use in zip(
                    self.grants, data.descriptor.scope.use_versions, strict=True
                )
            )
            or Originals.model_validate_json(self.model_dump_json()) != self
            or not data.generated <= self.history.retrieved_at <= at
            or any(
                d.status != "reuse" or expected[d.step] != d.material for d in decisions
            )
            or stamps["history"] < self.history.retrieved_at
            or at - min(e.at for e in book.entries)
            > timedelta(seconds=ACQUISITION_SECONDS)
            or at - min(r.source.retrieved_at for r in data.sources)
            > timedelta(seconds=ACQUISITION_SECONDS)
        ):
            raise ValueError("Incomplete, expired or changed evidence.")
        self.select(plan, at)
        use = self.history.use
        use.authorize(self.history.request, at)
        if (
            not (use.synthetic and use.model_metrics and use.display and use.export)
            or use.expires_at <= plan.closes
            or not self.history.observations
            or use.retention_until is not None
            and use.retention_until <= plan.closes
            or data.sources[-1].prices is None
            or self.history.request.binding != data.sources[-1].prices.binding
        ):
            raise ValueError("Insufficient price history or authority.")


def _bundle(
    plan: Plan, originals: Originals, original: JointReportExport, at: datetime
) -> CompetitionBundle:
    reports = {r.report.report_id: r for r in originals.reports}
    selected = tuple(
        (reports[key], f"{score} reviewed Steam matches")
        for key, score, keep in originals.select(plan, at)
        if keep
    )
    return comparison_bundle(
        original,
        selected,
        originals.history,
        originals.grants,
        at=at,
        deadline=plan.closes,
        cited=False,
    )


def comparison_bundle(
    original: JointReportExport,
    selected: tuple[tuple[JointReportExport | Collection, str], ...],
    history: HistorySnapshot,
    grants: tuple[StrategySourceGrant, ...],
    *,
    at: datetime,
    deadline: datetime,
    cited: bool,
) -> CompetitionBundle:
    """Both protocols rebuild the original bytes and check the price identity."""
    identifier = original.report.report_id
    raw = original.model_dump_json().encode()
    saved = {identifier: raw}
    picks = [
        StrategySelection(
            report_id=identifier,
            original_sha256=sha256(raw).hexdigest(),
            role="target",
            selection_reason="Approved historical target"
            if cited
            else "Approved native Steam subject",
        )
    ]
    direct: dict[str, Collection] = {}
    for report, reason in selected:
        body = report.model_dump_json().encode()
        if isinstance(report, Collection):
            # Local strategy slot only. No generated comparator or report write.
            key = "report-" + report.key[:12]
            direct[key] = report
        else:
            key = report.report.report_id
            saved[key] = body
        picks.append(
            StrategySelection(
                report_id=key,
                original_sha256=sha256(body).hexdigest(),
                role="experience_reference",
                selection_reason=reason,
            )
        )
    request = StrategyRequest(
        purpose="Compare approved Steam experience references",
        platform="Windows",
        region="US",
        as_of=at,
        recent_days=30,
        history_days=365,
        selections=tuple(picks),
    )
    base = _assemble_bundle(
        request, saved, grants, now=at, direct=direct, deadline=deadline
    )
    if {
        e.subject_id
        for e in base.evidence
        if e.model_allowed and e.web_allowed and e.pdf_allowed
    } != {s.subject_id for s in base.scope.subjects}:
        raise ValueError("Missing common evidence.")
    subject = history_subject(base, history.request, saved)
    bundle = CompetitionBundle(
        base=base,
        collected_at=at,
        discovery=None,
        decisions=(),
        profiles=(),
        histories=(SubjectHistory(subject_id=subject, snapshot=history),),
        collection_limitations=(
            "Reviewed Steam references support experience comparisons only.",
            *(
                (
                    "Later reference snapshots are supplemental. They do not establish "
                    "earlier reviews, prices or commercial competition.",
                    f"Target cutoff {history.request.window_end.isoformat()}.",
                )
                if cited
                else ()
            ),
        ),
    )
    bundle.require_retained(deadline)
    return bundle


def selections(
    reports: tuple[JointReportExport | Collection, ...],
) -> tuple[tuple[JointReportExport | Collection, str], ...]:
    return tuple((r, "Independently reviewed experience reference") for r in reports)


def require_history(
    request: HistoryRequest,
    use: HistoryUse,
    at: datetime,
    deadline: datetime,
    synthetic: bool,
) -> None:
    """One grant check at dispatch, recovery and assembly."""
    use.authorize(request, at)
    if (
        use.synthetic is not synthetic
        or not (use.model_metrics and use.display and use.export)
        or use.expires_at <= deadline
        or use.retention_until is not None
        and use.retention_until <= deadline
    ):
        raise ValueError("Insufficient price history rights.")


def retained_history(
    price: HistorySnapshot,
    use: HistoryUse,
    at: datetime,
    deadline: datetime,
    synthetic: bool,
) -> HistorySnapshot:
    """Apply the independently approved use to a view, never to the signed document."""
    original = price.use
    require_history(
        price.request, original, price.retrieved_at, price.retrieved_at, synthetic
    )
    require_history(price.request, use, at, deadline, synthetic)
    if (
        not price.observations
        or price.retrieved_at > at
        or original.model_dump(exclude={"expires_at"})
        != use.model_dump(exclude={"expires_at"})
    ):
        raise PermissionError("Changed history evidence or rights.")
    return HistorySnapshot.model_validate({**price.model_dump(), "use": use})


def strategy_uses(
    scope: JointScope, used: set[Stream], deadline: datetime
) -> set[tuple[Stream, str]]:
    grants = [g for g in scope.use_versions if g.stream in used]
    if {g.stream for g in grants} != used or any(
        not (g.storage and g.display and g.export)
        or g.retention_until is not None
        and g.retention_until <= deadline
        for g in grants
    ):
        raise ValueError("Different evidence or expired original.")
    return {(g.stream, g.version) for g in grants}


def require_strategy_terms(
    required: set[tuple[Stream, str]],
    grants: tuple[StrategySourceGrant, ...],
    deadline: datetime,
    synthetic: bool,
) -> None:
    if (
        len(grants) != len(required)
        or required != {(g.stream, g.original_use_version) for g in grants}
        or any(
            g.synthetic is not synthetic
            or g.expires_at <= deadline
            or not (g.storage and g.display and g.export)
            for g in grants
        )
    ):
        raise ValueError("Unapproved or changed comparison source.")


class ComparisonCustody(StrategyCustody):
    """Validate selected comparison originals without any supplier request."""

    reports: tuple[JointReportExport | Collection, ...] = Field(
        min_length=1, max_length=3, repr=False
    )
    # Omission preserves the exact serialization of earlier cited packets.
    target_kind: Literal["fresh"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    # The old snapshot digest includes the historical grant end. Restrict
    # it to byte reconstruction. All current checks use the renewed bundle.
    paid_history_expiry: datetime | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    def _historical_bundle(self, end: datetime) -> CompetitionBundle:
        """Reconstruct a pinned digest by changing only the historical use end."""
        require_utc(end)
        (row,) = self.captured.histories
        price = row.snapshot
        if self.target_kind != "fresh" or not self.at < end <= price.use.expires_at:
            raise ValueError("Invalid historical price authorization time.")
        use = price.use.model_copy(update={"expires_at": end})
        use.authorize(price.request, self.at)
        original = price.model_copy(update={"use": use})
        item = row.model_copy(update={"snapshot": original})
        return self.captured.model_copy(update={"histories": (item,)})

    def request(self) -> core.Packet:
        end = self.paid_history_expiry
        if end is None:
            return super().request()
        return strategy_request(self._historical_bundle(end), self.at)

    def frozen_input(self, pin: FrozenTransfer) -> StrategyCustody:
        """Project the original control input only. Keep the live grant intact."""
        if (
            self.paid_history_expiry is None
            or not self.at < self.paid_history_expiry <= pin.history_expiry
            or not self.at < pin.completed < pin.history_expiry
        ):
            raise ValueError("Different historical comparison period.")
        return _FrozenInput(
            version=self.version,
            collection=self.collection,
            proof=self.proof,
            at=self.at,
            captured=self._historical_bundle(pin.history_expiry),
            grants=self.grants,
            live=self,
            pin=pin,
        )

    def verify_acquisitions(
        self,
        report: Report,
        plan: Plan,
        *,
        registration: Registration | None = None,
        synthetic: bool = False,
    ) -> None:
        """Require a one-to-one join to current physical permits before checkpoint."""
        from .experiment_supplement import verify

        picked = report.selected(plan, self.at)
        if (
            len(picked) != len(self.reports)
            or self.proof != report.receipt
            or len({item.run for item in self.reports if isinstance(item, Collection)})
            != len(picked)
        ):
            raise PermissionError("Missing direct comparison or repeated collection.")
        for group, item in enumerate(self.reports, 1):
            if not isinstance(item, Collection):
                raise PermissionError(
                    "Existing report cannot replace a new acquisition."
                )
            verify(
                item,
                report,
                plan,
                group=group,
                at=self.at,
                registration=registration,
                synthetic=synthetic,
            )

    def validate_original(
        self,
        original: JointReportExport,
        *,
        expected: str,
        deadline: datetime,
        synthetic: bool = False,
    ) -> None:
        require_utc(self.at)
        require_utc(deadline)
        bundle = self.captured
        if (
            self.key != expected
            or self.at >= deadline
            or type(synthetic) is not bool
            or bundle.base.synthetic is not synthetic
            or not 1 <= len(self.reports) <= 3
            or len(bundle.histories) != 1
            or not original.report.generated_at <= self.at
        ):
            raise ValueError("Unbound comparison or deadline.")
        history = bundle.histories[0].snapshot
        cutoff = history.request.window_end
        require_history(history.request, history.use, self.at, deadline, synthetic)
        if (
            not cutoff <= history.retrieved_at <= self.at
            or history.request.window_start != cutoff - timedelta(days=365)
            or not history.observations
        ):
            raise ValueError("Missing target price evidence or rights.")
        required: set[tuple[Stream, str]] = set()
        for pos, report in enumerate((original, *self.reports)):
            scope = report.descriptor.scope
            if isinstance(report, Collection):
                sources = tuple(row.source for row in report.sources)
                stamp = report.generated
                has_igdb = any(row.igdb is not None for row in report.sources)
            else:
                if pos and not synthetic:
                    raise ValueError("Live comparisons require direct source records.")
                sources = report.report.source_records
                stamp = report.report.generated_at
                has_igdb = report.igdb_projection is not None
            if pos:
                _scope(scope, STEAM, deadline)
                if (
                    tuple(s.stream for s in sources) != STEAM
                    or has_igdb
                    or not cutoff <= stamp <= self.at
                    or any(s.retrieved_at < cutoff for s in sources)
                    or any(
                        o.authorized_dispatch_count
                        for o in report.outcomes
                        if o.stream not in STEAM
                    )
                ):
                    raise ValueError("Unrelated comparison material.")
            if any(s.synthetic is not synthetic for s in sources):
                raise ValueError("Different evidence or expired original.")
            required.update(strategy_uses(scope, {s.stream for s in sources}, deadline))
        require_strategy_terms(required, self.grants, deadline, synthetic)
        if (
            self.target_kind == "fresh"
            and (
                not original.pricing
                or not isinstance(original.pricing.binding, NativePriceBinding)
            )
        ) or bundle != comparison_bundle(
            original,
            selections(self.reports),
            history,
            self.grants,
            at=self.at,
            deadline=deadline,
            cited=self.target_kind is None,
        ):
            raise ValueError("Unapproved or changed comparison source.")


class _FrozenInput(StrategyCustody):
    """Only the common evidence uses the historical comparison clock."""

    live: ComparisonCustody = Field(repr=False)
    pin: FrozenTransfer = Field(repr=False)

    def request(self) -> core.Packet:
        # The paid draft request has its own, earlier snapshot.
        return self.live.request()

    def validate_original(
        self,
        original: JointReportExport,
        *,
        expected: str,
        deadline: datetime,
        synthetic: bool = False,
    ) -> None:
        if self.key != expected or self != self.live.frozen_input(self.pin):
            raise ValueError("Changed historical comparison view.")
        self.live.validate_original(
            original, expected=self.live.key, deadline=deadline, synthetic=synthetic
        )


class NativeCustody(StrategyCustody):
    """Sealed synthetic strategy inputs for the existing shared and control flows."""

    route: Plan
    snapshot: Register
    data: Collection = Field(repr=False)
    originals: Originals = Field(repr=False)

    def validate_original(
        self,
        original: JointReportExport,
        *,
        expected: str,
        deadline: datetime,
        synthetic: bool = False,
    ) -> None:
        require_utc(deadline)
        if (
            synthetic is not True
            or self.key != expected
            or self.collection != self.data.key
            or self.proof != self.snapshot.key
            or self.grants != self.originals.grants
            or deadline != self.route.closes
            or original.descriptor != self.data.descriptor
            or original.outcomes != self.data.outcomes
            or original.report.source_records
            != tuple(s.source for s in self.data.sources)
            or original.igdb_projection is not None
        ):
            raise ValueError("Unapproved synthetic custody.")
        self.originals.require(
            self.route,
            self.data,
            self.snapshot,
            approved=self.route.key,
            current=self.proof,
            at=self.at,
        )
        if self.captured != _bundle(self.route, self.originals, original, self.at):
            raise ValueError("Different comparison bundle.")


def seal(
    plan: Plan,
    data: Collection,
    book: Register,
    originals: Originals,
    original: JointReportExport,
    *,
    approved: Hash,
    current: Hash,
    at: datetime,
) -> NativeCustody:
    originals.require(plan, data, book, approved=approved, current=current, at=at)
    custody = NativeCustody(
        version="paired-strategy-v1",
        collection=data.key,
        proof=current,
        at=at,
        route=plan,
        snapshot=book,
        data=data,
        originals=originals,
        grants=originals.grants,
        captured=_bundle(plan, originals, original, at),
    )
    custody.validate_original(
        original, expected=custody.key, deadline=plan.closes, synthetic=True
    )
    return custody
