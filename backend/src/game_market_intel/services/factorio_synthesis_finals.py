"""Replay the saved Factorio wording and run one scoped final per language."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import cast
from uuid import UUID

from openai import OpenAI

from game_market_intel.publication.factorio_synthesis_reading import edition
from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.quality_pair import (
    factorio_comparison as comparison,
)
from game_market_intel.research_reports.quality_pair import (
    factorio_synthesis_finals as scope,
)
from game_market_intel.research_reports.quality_pair.core import Answer, Packet
from game_market_intel.research_reports.quality_pair.scoped_passage_finals import Final
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.research_reports.quality_review_manifest import (
    OWNER_SHA256,
    POSTREVIEW_POLICY,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    build_bundle,
)
from game_market_intel.storage.report_history_snapshot import validated_originals

from . import cohort_study
from .owned_report_translation import TranslationUnitOfWork
from .paired_followup_study import PairedFollowupStudy
from .paired_report_study import Flow, PairedReportStudy, ReportData, advance


@dataclass(frozen=True, repr=False)
class OriginalEdition:
    material: cohort_study.ValleyReadings
    revision: Packet
    correction: Answer


def replay(
    study: PairedFollowupStudy,
    owner: UUID,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
) -> OriginalEdition:
    """Only retrieve bound responses. Historical steps cannot submit to a provider."""
    authorize()
    if (
        sha256(str(owner).encode()).hexdigest() != OWNER_SHA256
        or datetime.now(UTC) >= deadline
    ):
        raise ValueError("Wrong owner or expired Factorio review.")
    sample = scope.SAMPLE
    with study.factory(owner) as tx:
        history = tx.paired_followup.history(sample.nodes[-1])
    if (
        history.owner != owner
        or history.report_id != scope.REPORT
        or not history.stopped
        or not history.response_bound
        or history.settled_self is None
    ):
        raise ValueError("The settled first edition is unavailable.")
    rows = (*history.parents, history.settled_self)
    work = cohort_study.ValleyWork()
    flow = cohort_study.resume(
        study,
        sample,
        owner,
        deadline,
        lookup,
        authorize,
        work,
        sample.nodes[-1].ordinal,
        preview=True,
    )
    revision = None
    correction = None
    try:
        pending: Awaiting | None = next(flow)
        for node, row in zip(sample.nodes, rows, strict=True):
            authorize()
            if (
                pending is None
                or pending.ordinal != row.ordinal
                or node.ordinal != row.ordinal
                or node.operation != row.operation
                or pending.packet.fingerprint != row.request
                or (row.request, row.observation, row.parsed)
                != scope.RECEIPTS[node.ordinal]
                or row.verdict != "usable"
            ):
                raise ValueError("The closed Factorio receipt chain differs.")
            answer = study.receipt_answer(node, row, deadline, lookup, authorize)
            if node.ordinal == 158:
                revision, correction = pending.packet, answer
            verdict, pending, result = advance(flow, pending, answer, followup=True)
            if verdict != row.verdict or row.next_ordinal != (
                pending.ordinal if pending else None
            ):
                raise ValueError("The original Factorio transition differs.")
        if pending is not None or revision is None or correction is None:
            raise ValueError("Incomplete Factorio edition replay.")
        return OriginalEdition(work.readings(result), revision, correction)
    finally:
        flow.close()


def review_material(
    study: PairedFollowupStudy,
    owner: UUID,
    final: Final,
    original: OriginalEdition,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
    rationale: str,
) -> tuple[Flow, ReportData, ReportData]:
    language = cast(ReportLanguage, final.node.language)
    if final.node.ordinal not in comparison.FINALS:
        if rationale:
            raise ValueError("Unexpected comparison wording.")
        selected, _ = scope.select(language, original.revision, original.correction)
        return scope.ballot(final, original.revision, original.correction), selected, {}

    selected, evidence = comparison.select(
        final, original.revision, original.correction, rationale
    )
    parent = scope.FINALS[final.previous]
    authorize()
    with study.factory(owner) as tx:
        history = tx.paired_followup.history(parent.node)
    row = history.settled_self
    if (
        history.owner != owner
        or history.report_id != scope.REPORT
        or not history.stopped
        or not history.response_bound
        or row is None
        or row.verdict != "usable"
        or row.ordinal != final.previous
        or row.operation != parent.node.operation
        or (row.request, row.observation, row.parsed)
        != comparison.RECEIPTS[final.previous]
    ):
        raise ValueError("The previous language review has no matching closed receipt.")
    previous = scope.ballot(parent, original.revision, original.correction)
    try:
        pending = next(previous)
        if pending.packet.fingerprint != row.request:
            raise ValueError("The old ballot does not match the original findings.")
        answer = study.receipt_answer(parent.node, row, deadline, lookup, authorize)
        verdict, following, result = advance(previous, pending, answer, followup=True)
        prior = result["review"]
        if (
            following is not None
            or verdict != row.verdict
            or comparison.CORE not in prior["retained"]
            or prior["retained"][comparison.CORE]["text"]
            != selected[comparison.CORE]["draft"]
        ):
            raise ValueError(
                "The unchanged core finding has no accepted prior wording."
            )
    finally:
        previous.close()
    return (
        comparison.ballot(final, selected, evidence),
        selected,
        {comparison.CORE: prior["decisions"][comparison.CORE]},
    )


class SynthesisFinal(PairedReportStudy):
    nodes = (*scope.NODES, *comparison.NODES)
    followup = True
    ledger = staticmethod(PairedFollowupStudy.ledger)

    def __init__(self, study: PairedFollowupStudy, rationale: str):
        super().__init__(study.factory, study.client_factory)
        self.study = study
        self.rationale = rationale

    def initial_flow(
        self,
        owner: UUID,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
        *,
        ordinal: int = 176,
    ) -> Flow:
        final = {**scope.FINALS, **comparison.FINALS}[ordinal]
        old = replay(self.study, owner, deadline, lookup, authorize)
        flow, _, _ = review_material(
            self.study, owner, final, old, deadline, lookup, authorize, self.rationale
        )
        return flow


def verify_sources(
    study: PairedFollowupStudy, owner: UUID, authorize: Callable[[], None]
) -> datetime | None:
    authorize()
    if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256:
        raise ValueError("Different study owner.")
    now = datetime.now(UTC)
    with study.factory(owner) as tx:
        snapshot = cast(
            TranslationUnitOfWork, tx
        ).automatic_reports.read_active_snapshot(scope.REPORT, shared_read=True)
        grants = (
            tx.paired_followup.fixed_research_policy(39, POSTREVIEW_POLICY)
            .model_plan(owner, now)
            .source_grants
        )
    canonical = snapshot.validate().report_json_bytes
    if sha256(canonical).hexdigest() != scope.SAMPLE.original:
        raise ValueError("Different Factorio original.")
    from game_market_intel.research_reports.joint_report import JointReportExport

    original = JointReportExport.model_validate_json(canonical)
    request = StrategyRequest(
        purpose="Review the two revised Factorio findings",
        platform="Windows",
        region="US",
        as_of=original.report.generated_at,
        selections=(
            StrategySelection(
                report_id=scope.REPORT,
                original_sha256=scope.SAMPLE.original,
                role="target",
                selection_reason="Use the same saved evidence",
            ),
        ),
    )
    sources = build_bundle(request, {scope.REPORT: canonical}, tuple(grants), now=now)
    allowed = {
        e.evidence_id
        for e in sources.evidence
        if e.model_allowed and e.web_allowed and e.pdf_allowed
    }
    if any(not allowed.issuperset(refs) for _, refs in scope.TARGETS.values()):
        raise ValueError("A finding no longer has the required source permissions.")
    uses = original.descriptor.scope.use_versions
    versions = {(u.stream, u.version) for u in uses}
    return min(
        [u.retention_until for u in uses if u.retention_until is not None]
        + [
            g.expires_at
            for g in grants
            if (g.stream, g.original_use_version) in versions
        ],
        default=None,
    )


@validated_originals()
def inspect_final(
    study: PairedFollowupStudy,
    owner: UUID,
    final: Final,
    authorize: Callable[[], None],
    *,
    settled: bool,
    rationale: str = "",
) -> ReportData:
    retention = verify_sources(study, owner, authorize)
    now = datetime.now(UTC)
    deadline = now + timedelta(minutes=3)
    row = None
    if settled:
        with study.factory(owner) as tx:
            current = tx.paired_followup.history(final.node)
        row = current.settled_self
        if (
            current.owner != owner
            or current.report_id != scope.REPORT
            or current.stopped
            or row is None
            or row.ordinal != final.node.ordinal
            or row.verdict != "usable"
            or not current.response_bound
            or row.next_ordinal is not None
        ):
            raise ValueError("The language ballot has no usable settled response.")
        deadline = min(deadline, current.deadline)

    with cast(OpenAI, study.client_factory()) as client:
        lookup = OpenAIResponseLookup(client)
        old = replay(study, owner, deadline, lookup, authorize)
        flow, units, carried = review_material(
            study, owner, final, old, deadline, lookup, authorize, rationale
        )
        width = len(comparison.NODES) if carried else len(scope.NODES)
        try:
            pending = next(flow)
            req = pending.packet.fingerprint
            if row is None:
                authorize()
                if datetime.now(UTC) >= deadline:
                    raise ValueError("Factorio preview exceeded its deadline.")
                return dict(
                    state="prepared",
                    ordinal=final.node.ordinal + width,
                    operation=str(final.node.operation),
                    request_sha256=req,
                    parent_sha256=comparison.ROOT if carried else scope.ROOT,
                )
            if row.request != req:
                raise ValueError("Settled ballot and reconstructed wording differ.")
            response = study.receipt_answer(
                final.node, row, deadline, lookup, authorize
            )
            verdict, following, result = advance(flow, pending, response, followup=True)
            if verdict != row.verdict or following:
                raise ValueError("The language verdict does not match settlement.")
            review = result["review"]
            if review["retained"].keys() != scope.TARGETS.keys() - carried.keys():
                return dict(
                    state="prepared",
                    ordinal=final.node.ordinal + 2 * width,
                    operation=str(final.node.operation),
                    accepted=False,
                    reasons={k: v["reason"] for k, v in review["decisions"].items()},
                )
            language = cast(ReportLanguage, final.node.language)
            if language not in ("en", "zh-CN", "zh-TW"):
                raise ValueError("Wrong final language.")
            m = old.material
            reading = edition(
                m.canonical,
                language,
                m.editions,
                m.proof,
                m.units,
                m.evidence,
                units,
                {**carried, **review["decisions"]},
                row.parsed,
                now=datetime.now(UTC),
            )
        finally:
            flow.close()
    retention = verify_sources(study, owner, authorize)
    if datetime.now(UTC) >= deadline:
        raise ValueError("Edition recovery exceeded the review window.")
    body = reading.model_dump_json(exclude_none=True)
    if len(body.encode("utf-8")) > 65536:
        raise ValueError("The reviewed edition exceeds the saved reader limit.")
    return dict(
        state="prepared",
        accepted=True,
        operation=str(final.node.operation),
        report=scope.REPORT,
        ordinal=final.node.ordinal + 2 * width,
        content=body,
        content_sha256=sha256(body.encode("utf-8")).hexdigest(),
        edition_sha256=reading.edition_sha256,
        review_sha256=reading.review_sha256,
        retain_until=retention.isoformat() if retention else None,
    )


@validated_originals()
def run(
    study: PairedFollowupStudy,
    owner: UUID,
    final: Final,
    ticket: UUID | None,
    authorize: Callable[[], None],
    rationale: str = "",
) -> ReportData:
    if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256:
        raise ValueError("Different study owner.")

    def guard() -> None:
        verify_sources(study, owner, authorize)

    result = SynthesisFinal(study, rationale).run(
        owner, final.node.ordinal, ticket, guard
    )
    if (
        result.get("state") == "closed"
        and ticket is None
        and final == comparison.FINALS[186]
    ):
        from .factorio_bound_receipt import reconcile

        result = reconcile(study, owner, guard, rationale) or result
    result.pop("partial_editions", None)
    result.pop("editions", None)
    outcome = result.pop("review", None)
    if outcome is not None:
        result["accepted"] = sorted(outcome["retained"])
    return result
