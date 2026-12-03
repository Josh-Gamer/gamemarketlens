"""Owner-scoped continuation from settled receipts; no browser text transfer."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import cast
from uuid import UUID

from openai import OpenAI

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import saved_manifest
from game_market_intel.research_reports.quality_pair import (
    valley_quote_review_manifest as old,
)
from game_market_intel.research_reports.quality_pair import (
    valley_returned_manifest as manifest,
)
from game_market_intel.research_reports.quality_pair import (
    valley_returned_trial as trial,
)
from game_market_intel.research_reports.quality_pair.valley_quote_outcome import (
    public_result,
)
from game_market_intel.research_reports.quality_pair.valley_quote_trial import (
    QuoteMaterial,
    require_steam_use,
)
from game_market_intel.research_reports.quality_review_manifest import (
    OWNER_SHA256,
    POSTREVIEW_POLICY,
)
from game_market_intel.storage.postgresql.paired_report_ledger import Parent
from game_market_intel.storage.report_history_snapshot import validated_originals

from .owned_report_translation import TranslationUnitOfWork
from .paired_report_study import Flow, PairedReportStudy, ReportData
from .valley_quote_study import ValleyQuoteStudy


class ReturnedQuoteStudy(PairedReportStudy):
    nodes = manifest.NODES
    followup = True
    ledger = staticmethod(ValleyQuoteStudy.ledger)

    def __init__(
        self,
        study: PairedReportStudy,
        original: JointReportExport,
        parents: tuple[Parent, ...],
    ) -> None:
        super().__init__(study.factory, study.client_factory)
        self.original = original
        self.parents = parents
        self.material: QuoteMaterial | None = None

    def initial_flow(
        self,
        owner: UUID,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
        *,
        ordinal: int = 106,
    ) -> Flow:
        rows = self.parents
        if [p.ordinal for p in rows] != list(range(100, 105)):
            raise ValueError("Different closed predecessor history.")
        answers = []
        for node, row, digest in zip(
            old.NODES[:2],
            rows[:2],
            (manifest.FIRST_REVIEW, manifest.OLD_REVISION),
            strict=True,
        ):
            if row.verdict != "usable" or row.parsed != digest:
                raise ValueError("Different historical quote receipt.")
            answers.append(
                self.receipt_answer(node, row, deadline, lookup, authorize).value
            )
        self.material, votes = trial.returned_material(self.original, *answers)
        return trial.review(self.material, votes, editions)


@validated_originals()
def run_returned(
    study: PairedReportStudy,
    owner: UUID,
    ordinal: int,
    ticket: UUID | None,
    authorize: Callable[[], None],
) -> ReportData:
    if (
        sha256(str(owner).encode()).hexdigest() != OWNER_SHA256
        or ordinal not in {0, *(n.ordinal for n in manifest.NODES)}
        or (ordinal == 0 and ticket is not None)
    ):
        raise ValueError("Unknown owner or returned-reading operation.")
    original: JointReportExport | None = None
    parents: tuple[Parent, ...] = ()

    def guard() -> None:
        nonlocal original, parents
        authorize()
        now = datetime.now(UTC)
        with study.factory(owner) as tx:
            ledger = tx.paired_followup
            past = ledger.history(old.NODES[-1])
            report = past.report_id
            if (
                past.owner != owner
                or not past.stopped
                or not past.response_bound
                or not report
                or sha256(report.encode()).hexdigest() != saved_manifest.REPORT_HASH
            ):
                raise ValueError("The closed quote review differs.")
            policy = ledger.fixed_research_policy(39, POSTREVIEW_POLICY)
            grants = policy.model_plan(owner, now).source_grants
            snapshot = cast(
                TranslationUnitOfWork, tx
            ).automatic_reports.read_active_snapshot(report, shared_read=True)
        raw = snapshot.validate().report_json_bytes
        if sha256(raw).hexdigest() != saved_manifest.ORIGINAL:
            raise ValueError("Owned report changed.")
        if original is None:
            original = JointReportExport.model_validate_json(raw)
            parents = past.parents
        require_steam_use(original, grants, now)

    guard()
    if original is None:
        raise ValueError("Original evidence unavailable.")
    service = ReturnedQuoteStudy(study, original, parents)
    editions: ReportData = {}
    if ordinal == 0:
        with cast(OpenAI, study.client_factory()) as client:
            flow = service.initial_flow(
                owner,
                datetime.now(UTC) + timedelta(minutes=2),
                OpenAIResponseLookup(client),
                guard,
                editions,
            )
            try:
                step = next(flow)
                if step.ordinal != manifest.NODES[0].ordinal:
                    raise ValueError("Unexpected first paid operation.")
                return {
                    "state": "preview",
                    "ordinal": 0,
                    "next_ordinal": step.ordinal,
                    "request_sha256": step.packet.fingerprint,
                    "material_sha256": manifest.ROOT,
                }
            finally:
                flow.close()
    result = service._run(owner, ordinal, ticket, guard, editions)
    if service.material is None:
        if result["state"] != "closed":
            raise ValueError("No checked repair material.")
        return result
    return public_result(ordinal - 5, service.material, result, editions)
