"""Resume only C's closed Clockwork Orchard trial from its eight bound receipts."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from openai import OpenAI

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.quality_pair import postreview
from game_market_intel.research_reports.quality_pair.followup import (
    FOLLOWUP,
    continuation,
)
from game_market_intel.research_reports.quality_pair.graph import NODES
from game_market_intel.services.paired_report_study import (
    Flow,
    PairedReportStudy,
    ReportData,
    TrialTransaction,
)
from game_market_intel.storage.postgresql.paired_report_ledger import PairedReportLedger

PARENT_LINEAGE = "18bb245b4c6078c0835526350e689067f8a7811262d70c222d5c2644ca8ae387"


class PairedFollowupStudy(PairedReportStudy):
    nodes = (*FOLLOWUP, *postreview.NODES)
    followup = True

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
        ordinal: int = 1,
    ) -> Flow:
        authorize()
        if ordinal in (9, 10):
            return postreview.run()
        with self.factory(owner) as tx:
            # The ninth original study row exposes its eight settled predecessors.
            prior = tx.paired_report.history(NODES[8])
        if (
            prior.owner != owner
            or not prior.stopped
            or prior.lineage != PARENT_LINEAGE
            or tuple(p.ordinal for p in prior.parents) != tuple(range(1, 9))
            or tuple(p.verdict for p in prior.parents) != ("usable",) * 7 + ("invalid",)
        ):
            raise ValueError("Expected the verified closed report-trial receipts.")
        history = [
            self.receipt_answer(n, p, deadline, lookup, authorize)
            for n, p in zip(NODES[:8], prior.parents, strict=True)
        ]
        return continuation(history, editions=editions)

    def run(
        self,
        owner: UUID,
        ordinal: int,
        ticket: UUID | None,
        authorize: Callable[[], None],
    ) -> ReportData:
        if ordinal:
            return super().run(owner, ordinal, ticket, authorize)
        if ticket is not None:
            raise ValueError("Preview does not accept a dispatch confirmation.")
        authorize()
        client = cast(OpenAI, self.client_factory())
        try:
            flow = self.initial_flow(
                owner,
                datetime.now(UTC) + timedelta(seconds=90),
                OpenAIResponseLookup(client),
                authorize,
                {},
            )
            try:
                step = next(flow)
                if step.ordinal != 1:
                    raise ValueError("Unexpected first continuation node.")
                authorize()
                return dict(
                    state="prepared",
                    ordinal=0,
                    operation=str(FOLLOWUP[0].operation),
                    request_sha256=step.packet.fingerprint,
                    parent_sha256=PARENT_LINEAGE,
                )
            finally:
                flow.close()
        finally:
            client.close()
