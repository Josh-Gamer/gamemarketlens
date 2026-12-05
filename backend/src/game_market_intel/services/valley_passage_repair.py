"""One metered store translation and three receipt-backed corrected editions."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import cast
from uuid import UUID

from game_market_intel.publication.study_reading import (
    Paragraph,
    StudyReading,
    project_reading,
)
from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    remaining_editions,
    saved_manifest,
    valley_returned_manifest,
)
from game_market_intel.research_reports.quality_pair import (
    valley_passage_repair as repair,
)
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.graph import Node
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
from game_market_intel.storage.postgresql.paired_report_ledger import Parent
from game_market_intel.storage.report_history_snapshot import validated_originals

from . import cohort_study
from .owned_report_translation import TranslationUnitOfWork
from .paired_followup_study import PairedFollowupStudy
from .paired_report_study import Flow, PairedReportStudy, ReportData, advance
from .scoped_reading_cache import Pair

FIRST_EDITION = {
    "en": "ac99a4d5539013492fd70ef2bcd60e1ea4126a9e7593a404517c8c319f9d841c",
    "zh-CN": "544b874bb12eb4f7cb6d74a8d381cf99dadef7661edf8688637edccd8beee553",
    "zh-TW": "ecc3592c6859f8d4def0ff06c990636d0e0971d15811ddcff2b5b8ffd4598887",
}


class FarmReview(PairedReportStudy):
    nodes = (repair.FINAL.node,)
    followup = True
    ledger = staticmethod(PairedFollowupStudy.ledger)

    def __init__(
        self, previous: PairedFollowupStudy, original: JointReportExport, wording: str
    ):
        super().__init__(previous.factory, previous.client_factory)
        self.original = original
        self.wording = wording

    def initial_flow(
        self,
        owner: UUID,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
        *,
        ordinal: int = 171,
    ) -> Flow:
        authorize()
        if ordinal != repair.FINAL.node.ordinal or datetime.now(UTC) >= deadline:
            raise ValueError("Different or expired farm review.")
        return repair.farm_ballot(self.original, self.wording)


@validated_originals()
def run_farm(
    study: PairedFollowupStudy,
    owner: UUID,
    ordinal: int,
    ticket: UUID | None,
    wording: str,
    authorize: Callable[[], None],
) -> ReportData:
    if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256 or ordinal not in (
        171,
        172,
    ):
        raise ValueError("Different owner or farm review.")

    def check() -> bytes:
        authorize()
        now = datetime.now(UTC)
        with study.factory(owner) as tx:
            raw = (
                cast(TranslationUnitOfWork, tx)
                .automatic_reports.read_active_snapshot(repair.REPORT, shared_read=True)
                .validate()
                .report_json_bytes
            )
            grants = (
                tx.paired_followup.fixed_research_policy(39, POSTREVIEW_POLICY)
                .model_plan(owner, now)
                .source_grants
            )
        if sha256(raw).hexdigest() != saved_manifest.ORIGINAL:
            raise ValueError("Different original report.")
        original = JointReportExport.model_validate_json(raw)
        request = StrategyRequest(
            purpose="Verify the source of the revised farm description",
            platform="Windows",
            region="US",
            as_of=original.report.generated_at,
            selections=(
                StrategySelection(
                    report_id=repair.REPORT,
                    original_sha256=saved_manifest.ORIGINAL,
                    role="target",
                    selection_reason="Compare with the saved Steam description",
                ),
            ),
        )
        if not any(
            e.evidence_id == "e-0-" + repair.FARM[1]
            and e.model_allowed
            and e.web_allowed
            and e.pdf_allowed
            for e in build_bundle(
                request, {repair.REPORT: raw}, tuple(grants), now=now
            ).evidence
        ):
            raise ValueError("Farm description permission has expired.")
        return raw

    def guard() -> None:
        check()

    original = JointReportExport.model_validate_json(check())
    if ordinal == repair.PREVIEW:
        if ticket is not None:
            raise ValueError("Preview cannot dispatch.")
        flow = repair.farm_ballot(original, wording)
        try:
            step = next(flow)
            return dict(
                state="prepared",
                ordinal=ordinal,
                operation=str(repair.FINAL.node.operation),
                request_sha256=step.packet.fingerprint,
                parent_sha256=repair.ROOT,
            )
        finally:
            flow.close()
    result = FarmReview(study, original, wording)._run(
        owner, ordinal, ticket, guard, {}
    )
    result.pop("partial_editions", None)
    review = result.pop("review", None)
    result.pop("editions", None)
    if review and "retained" in review:
        result["retained"] = repair.FARM[0] in review["retained"]
    return result


def bound_answer(
    study: PairedFollowupStudy,
    node: Node,
    row: Parent,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    guard: Callable[[], None],
) -> Answer:
    if (
        row.ordinal != node.ordinal
        or row.operation != node.operation
        or (row.request, row.observation, row.parsed) != repair.CASES[node.ordinal]
        or row.verdict != "usable"
    ):
        raise ValueError("Different settled predecessor.")
    return study.receipt_answer(node, row, deadline, lookup, guard)


def previous_comments(
    study: PairedFollowupStudy,
    owner: UUID,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    guard: Callable[[], None],
    language: ReportLanguage,
) -> tuple[str, ReportData]:
    nodes = valley_returned_manifest.NODES
    with study.factory(owner) as tx:
        history = tx.paired_followup.history(nodes[-1])
    if (
        history.owner != owner
        or history.report_id != repair.REPORT
        or not history.stopped
        or not history.response_bound
        or history.settled_self is None
    ):
        raise ValueError("Closed comment final unavailable.")
    rows = {r.ordinal: r for r in (*history.parents, history.settled_self)}

    def answer(node: Node) -> ReportData:
        return bound_answer(
            study, node, rows[node.ordinal], deadline, lookup, guard
        ).value

    changes = {r["unit_id"]: r["corrected"] for r in answer(nodes[0])["items"]}
    independent = answer(nodes[1])["decisions"]
    final = answer(nodes[2] if language == "en" else nodes[3])["decisions"]
    lines, votes = [], {}
    for (key, ref), _ in repair.TARGETS[language]:
        last = final[key]
        if any(
            v["verdict"] != "accept_supported" or v["e"] != [ref]
            for v in (independent[f"{key}/{language}"], last)
        ):
            raise ValueError(
                "Earlier independent decisions do not support this reading."
            )
        lines.append(changes[key][language])
        votes[key] = dict(
            action="accept",
            reason="supported",
            evidence_ids=[ref],
            explanation=last["x"],
            duplicate_of=None,
        )
    return "\n".join(lines), votes


def verify_revised(
    first: StudyReading, revised: StudyReading, selected: ReportData
) -> None:
    """Keep every other reader-visible passage in its original section and order."""

    def unchanged(edition: StudyReading) -> list[tuple[str, Paragraph]]:
        return [
            (section.key, p)
            for section in edition.sections
            for p in section.paragraphs
            if p.unit_id not in selected
        ]

    if unchanged(first) != unchanged(revised):
        raise ValueError("An unrelated paragraph or citation changed.")
    found = set()
    for section in revised.sections:
        for p in section.paragraphs:
            if p.unit_id not in selected:
                continue
            unit = selected[p.unit_id]
            if (
                p.unit_id in found
                or section.key != unit["section"]
                or p.text != unit["draft"]
                or p.supporting != tuple(unit["support"])
                or p.opposing
                or p.credit != unit["reader_visible_source_credit"]
            ):
                raise ValueError(
                    "The revised paragraph differs from the reviewed passage."
                )
            found.add(p.unit_id)
    if found != selected.keys():
        raise ValueError("A reviewed passage is missing from the final edition.")


@validated_originals()
def rebuild(
    study: PairedFollowupStudy,
    owner: UUID,
    ordinal: int,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
) -> Pair:
    language = repair.READINGS[ordinal]
    sample = remaining_editions.SAMPLES[1]
    last = sample.nodes[-1]

    def guard() -> None:
        authorize()
        if (
            sha256(str(owner).encode()).hexdigest() != OWNER_SHA256
            or datetime.now(UTC) >= deadline
        ):
            raise ValueError("Expired or different reading owner.")

    guard()
    with study.factory(owner) as tx:
        old = tx.paired_followup.history(last)
    if (
        old.owner != owner
        or old.report_id != repair.REPORT
        or not old.stopped
        or not old.response_bound
        or old.settled_self is None
        or old.settled_self.next_ordinal is not None
    ):
        raise ValueError("Original edition history unavailable.")
    work = cohort_study.ValleyWork()
    flow = cohort_study.resume(
        study, sample, owner, deadline, lookup, guard, work, 168, preview=True
    )
    try:
        pending: Awaiting | None = next(flow)
        for row in (*old.parents, old.settled_self):
            if (
                pending is None
                or pending.ordinal != row.ordinal
                or pending.packet.fingerprint != row.request
            ):
                raise ValueError("Original study ballot changed.")
            node = study.node_for(row.ordinal)
            answer = (
                bound_answer(study, node, row, deadline, lookup, guard)
                if row.ordinal in repair.CASES
                else study.receipt_answer(node, row, deadline, lookup, guard)
            )
            verdict, pending, result = advance(flow, pending, answer, followup=True)
            if row.verdict != verdict or row.next_ordinal != (
                pending.ordinal if pending else None
            ):
                raise ValueError("Original study transition changed.")
        if pending is not None:
            raise ValueError("Incomplete first edition.")
        material = work.readings(result)
    finally:
        flow.close()
    original = JointReportExport.model_validate_json(material.canonical)
    editions, proof = material.editions, material.proof
    original_root = canonical_sha256(
        [
            remaining_editions.ROOT,
            sample.original,
            [
                [r.request, r.observation, r.parsed]
                for r in (*old.parents, old.settled_self)
            ],
        ]
    )

    def project(root: str) -> StudyReading:
        return project_reading(
            original,
            sample.original,
            "candidate",
            language,
            editions,
            proof,
            material.units,
            material.evidence,
            study_root=root,
        )

    first = project(original_root)
    if first.edition_sha256 != FIRST_EDITION[language]:
        raise ValueError(
            "First reader edition differs from the downloaded predecessor."
        )
    if language == "zh-CN":
        (row_text,) = [
            u["reading"]
            for u in editions["baseline"][language]["units"]
            if u["unit_id"] == repair.FARM[0]
        ]
        if row_text.count("祖传的工具") != 1:
            raise ValueError("Different Simplified Chinese predecessor.")
        text = row_text.replace("祖传的工具", "旧工具")
        with study.factory(owner) as tx:
            new = tx.paired_followup.history(repair.FINAL.node)
        farm_receipt = new.settled_self
        if (
            new.owner != owner
            or farm_receipt is None
            or farm_receipt.verdict != "usable"
            or farm_receipt.next_ordinal is not None
        ):
            raise ValueError("No settled farm ballot.")
        flow = repair.farm_ballot(original, text)
        try:
            step = next(flow)
            if step.packet.fingerprint != farm_receipt.request:
                raise ValueError("Different farm ballot request.")
            response = study.receipt_answer(
                repair.FINAL.node, farm_receipt, deadline, lookup, guard
            )
            verdict, following, output = advance(flow, step, response, followup=True)
            review = output["review"]
            if (
                following
                or verdict != farm_receipt.verdict
                or set(review["retained"]) != {repair.FARM[0]}
            ):
                raise ValueError("The farm wording was not accepted.")
            votes = review["decisions"]
        finally:
            flow.close()
    else:
        text, votes = previous_comments(study, owner, deadline, lookup, guard, language)
    selected, _ = repair.select(original, language, text)
    final = proof["final"][language]
    published = editions["candidate"][language]
    for key, unit in selected.items():
        if (
            key not in material.units
            or unit["support"] != material.units[key]["support"]
            or unit["contrary"]
        ):
            raise ValueError("Original evidence binding differs.")
        final["decisions"][key] = votes[key]
        final["locations"][key] = {"action": "retain", "section": unit["section"]}
        published[key] = unit
    revised = project(canonical_sha256([repair.ROOT, first.edition_sha256, votes]))
    verify_revised(first, revised, selected)
    guard()
    end = min(material.retain_until or deadline, deadline)
    if end <= datetime.now(UTC):
        raise ValueError("Source permissions expired during replay.")
    return material.canonical, first, revised, end
