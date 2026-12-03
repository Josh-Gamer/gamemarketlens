"""Run the bounded reader-wording study from the current owner's immutable report."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import cast
from uuid import UUID

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    saved_manifest,
    valley_quote_review_manifest,
    valley_review_manifest,
)
from game_market_intel.research_reports.quality_pair.valley_quote_outcome import (
    public_result,
)
from game_market_intel.research_reports.quality_pair.valley_quote_readings import (
    READER_MATERIAL_SHA256,
)
from game_market_intel.research_reports.quality_pair.valley_quote_trial import (
    QuoteMaterial,
    project,
    require_steam_use,
)
from game_market_intel.research_reports.quality_review_manifest import (
    OWNER_SHA256,
    POSTREVIEW_POLICY,
)
from game_market_intel.storage.postgresql.paired_report_ledger import PairedReportLedger
from game_market_intel.storage.report_history_snapshot import validated_originals

from .owned_report_translation import TranslationUnitOfWork
from .paired_report_study import Flow, PairedReportStudy, ReportData, TrialTransaction


class ValleyQuoteStudy(PairedReportStudy):
    """Per request. No cross-session reading buffer or legacy provider retrieval."""

    nodes = valley_quote_review_manifest.NODES
    followup = True

    def __init__(self, study: PairedReportStudy, material: QuoteMaterial) -> None:
        super().__init__(study.factory, study.client_factory)
        self.material = material

    @staticmethod
    def ledger(tx: TrialTransaction) -> PairedReportLedger:
        return tx.paired_followup

    def initial_flow(
        self,
        owner: UUID,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
        *,
        ordinal: int = 100,
    ) -> Flow:
        return self.material.review(editions)


@validated_originals()
def run_quotes(
    study: PairedReportStudy,
    owner: UUID,
    ordinal: int,
    ticket: UUID | None,
    passages: ReportData,
    authorize: Callable[[], None],
) -> ReportData:
    if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256:
        raise ValueError("Different quote study owner.")
    nodes = {n.ordinal: n for n in valley_quote_review_manifest.NODES}
    if (ordinal == 0 and ticket is not None) or (ordinal != 0 and ordinal not in nodes):
        raise ValueError("Unknown quote study operation.")
    # Preview can read the sealed SC98 report identity before the new window
    # opens. Paid operations can read only their own SC101 history and parents.
    node = nodes[ordinal] if ordinal else valley_review_manifest.NODES[0]
    material: QuoteMaterial | None = None

    def guard() -> None:
        nonlocal material
        authorize()
        now = datetime.now(UTC)
        with study.factory(owner) as tx:
            ledger = tx.paired_followup
            binding = ledger.history(node)
            report = binding.report_id
            if (
                binding.owner != owner
                or not report
                or sha256(report.encode()).hexdigest() != saved_manifest.REPORT_HASH
                or (not ordinal and not binding.stopped)
            ):
                raise ValueError("The study is not bound to this owner's saved report.")
            policy = ledger.fixed_research_policy(39, POSTREVIEW_POLICY)
            grants = policy.model_plan(owner, now).source_grants
            snapshot = cast(
                TranslationUnitOfWork, tx
            ).automatic_reports.read_active_snapshot(report, shared_read=True)
        raw = snapshot.validate().report_json_bytes
        if sha256(raw).hexdigest() != saved_manifest.ORIGINAL:
            raise ValueError("Owned report changed.")
        if material is None:
            original = JointReportExport.model_validate_json(raw)
            require_steam_use(original, grants, now)
            material = project(original, passages)
        else:
            require_steam_use(material.original, grants, now)

    guard()
    if material is None:
        raise ValueError("Owned report unavailable.")
    editions: ReportData = {}
    if ordinal == 0:
        flow = material.review(editions)
        try:
            first = next(flow)
            return {
                "state": "preview",
                "ordinal": 0,
                "next_ordinal": first.ordinal,
                "request_sha256": first.packet.fingerprint,
                "material_sha256": READER_MATERIAL_SHA256,
            }
        finally:
            flow.close()
    service = ValleyQuoteStudy(study, material)
    result = service._run(owner, ordinal, ticket, guard, editions)
    return public_result(ordinal, material, result, editions)
