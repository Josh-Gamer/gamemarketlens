"""Authenticated, fixed-graph financial transactions for C's paired experiment."""

import json
import re
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.quality_pair import (
    after_final_manifest,
    blind_manifest,
    coverage_manifest,
    edition_scope_manifest,
    factorio_comparison,
    factorio_synthesis_finals,
    first_edition_manifest,
    hike_reading_repair,
    literal_feedback,
    prepublication_manifest,
    qualified_feedback,
    remaining_editions,
    valley_passage_repair,
)
from game_market_intel.research_reports.quality_pair.graph import Node
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.storage.postgresql.quality_study import (
    PostgresqlQualityStudy,
    StudyClaim,
)


class Parent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    ordinal: (
        Annotated[int, Field(ge=1, le=122)]
        | Annotated[int, Field(ge=127, le=144)]
        | Annotated[int, Field(ge=148, le=150)]
        | Annotated[int, Field(ge=157, le=168)]
        | Annotated[int, Field(ge=195, le=208)]
        | Annotated[int, Field(ge=211, le=218)]
        | Annotated[int, Field(ge=223, le=226)]
        | Annotated[int, Field(ge=229, le=246)]
        | Literal[154, 171, 176, 177, 178, 185, 186, 191, 193]
        | Literal[249, 250, 252, 253, 255, 256, 258, 259]
        | Annotated[int, Field(ge=262, le=285)]
    )
    operation: UUID
    request: str = Field(pattern=r"^[a-f0-9]{64}$")
    response: str = Field(pattern=r"^resp_[A-Za-z0-9_-]{1,160}$")
    observation: str = Field(pattern=r"^[a-f0-9]{64}$")
    parsed: str = Field(pattern=r"^[a-f0-9]{64}$")
    verdict: Literal["invalid", "usable", "revise", "patched"]
    next_ordinal: (
        Annotated[int, Field(ge=2, le=110)]
        | Annotated[int, Field(ge=128, le=144)]
        | Annotated[int, Field(ge=158, le=168)]
        | Annotated[int, Field(ge=196, le=200)]
        | Annotated[int, Field(ge=202, le=208)]
        | Annotated[int, Field(ge=230, le=237)]
        | Annotated[int, Field(ge=239, le=246)]
        | Literal[212, 214, 216, 218, 224, 226, 250, 253, 256, 259]
        | Annotated[int, Field(ge=263, le=273)]
        | Annotated[int, Field(ge=275, le=285)]
        | None
    ) = None


class ReviewedParent(Parent):
    ordinal: Literal[68]


class History(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    owner: UUID
    deadline: datetime
    stopped: bool
    response_bound: bool
    report_id: str | None = Field(default=None, pattern=r"^report-[0-9a-f]{12}$")
    lineage: str = Field(pattern=r"^[a-f0-9]{64}$")
    parents: tuple[Parent, ...] = Field(max_length=21)
    reviewed_parent: ReviewedParent | None = None
    settled_self: Parent | None = None


class ValleyPermit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    allowed: bool
    deadline: datetime


class PairedReportLedger(PostgresqlQualityStudy):
    claim_statement = (
        "SELECT gmi.paired_report_claim(:owner,:op,:hash,:lineage,:ticket)"
    )
    receipt_statement = (
        "SELECT gmi.paired_report_receipt(:owner,:op,CAST(:obs AS jsonb),"
        "CAST(:billing AS jsonb),:verdict,:parsed)"
    )

    def policy_for_node(self, node: Node) -> ResearchCostPolicy:
        return self.policy()

    def _invoke(
        self,
        node: Node,
        digest: str | None,
        lineage: str | None,
        ticket: UUID | None,
    ) -> str:
        self._active()
        result = self._session.scalar(
            text(self.claim_statement),
            {
                "owner": self._owner,
                "op": node.operation,
                "hash": digest,
                "lineage": lineage,
                "ticket": ticket,
            },
        )
        return json.dumps(result, allow_nan=False)

    def history(self, node: Node) -> History:
        return History.model_validate_json(self._invoke(node, None, None, None))

    def reserve(
        self, node: Node, digest: str, lineage: str, ticket: UUID | None
    ) -> StudyClaim:
        return StudyClaim.model_validate_json(
            self._invoke(node, digest, lineage, ticket)
        )

    def finish(
        self,
        obs: ModelExecutionObservation,
        billing: dict[str, Any] | None,
        verdict: str | None,
        parsed: str | None,
        next_ordinal: int | None = None,
    ) -> None:
        self._active()
        binding = obs.binding
        observed = dict(
            operation=str(binding.operation_id),
            model=binding.model,
            request_sha256=binding.request_sha256,
            response_id=obs.response_id,
            response_sha256=obs.response_sha256,
            status=obs.status,
        )
        committed = self._session.scalar(
            text(self.receipt_statement),
            dict(
                owner=self._owner,
                op=binding.operation_id,
                obs=json.dumps(observed),
                billing=json.dumps(billing, allow_nan=False)
                if billing is not None
                else None,
                verdict=verdict,
                parsed=parsed,
                next_ordinal=next_ordinal,
            ),
        )
        if type(committed) is not bool:
            raise ValueError("Unconfirmed study receipt.")


class FollowupLedger(PairedReportLedger):
    def scoped_reading_permit(
        self,
        node: Node,
        arm: str,
        action: str,
        edition: str | None,
        delivery: UUID | None,
        file_receipt: tuple[str, int] | None = None,
        *,
        repair_language: str | None = None,
    ) -> ValleyPermit:
        if arm not in ("baseline", "candidate") or action not in (
            "check",
            "web",
            "pdf",
            "finish",
        ):
            raise ValueError("Invalid reading claim.")
        if node == valley_passage_repair.FINAL.node:
            if (
                arm != "candidate"
                or repair_language not in valley_passage_repair.READINGS.values()
            ):
                raise ValueError("Unknown corrected reading.")
            mode = "farm_repair_read"
        elif repair_language is not None:
            raise ValueError("Unexpected language-specific claim.")
        elif 148 <= node.ordinal <= 150 or node.ordinal == 154:
            if arm != "candidate":
                raise ValueError("Only the corrected reading is available.")
            mode = "save_feedback_read" if node.ordinal == 154 else "attribution_read"
        elif node.ordinal in after_final_manifest.FINALS:
            if arm != "candidate":
                raise ValueError("Only the repaired language is available.")
            mode = "after_final_read"
        elif node.ordinal in edition_scope_manifest.FINALS:
            if arm != "candidate":
                raise ValueError("Only the repaired language is available.")
            mode = "edition_scope_read"
        elif node in hike_reading_repair.ALL_NODES:
            if arm != "candidate":
                raise ValueError("Only the amended Chinese reading is available.")
            mode = "hike_amendment_read"
        elif node.ordinal in prepublication_manifest.FINALS:
            if arm != "candidate":
                raise ValueError("Only the new first delivery is available.")
            mode = "prepublication_read"
        elif node.ordinal in blind_manifest.FINALS:
            mode = "blind_edition_read"
        elif node.ordinal in coverage_manifest.FINALS:
            mode = "coverage_read"
        elif node.ordinal in remaining_editions.FINALS:
            if arm != "candidate":
                raise ValueError("Only the newly reviewed edition is available.")
            mode = "remaining_edition_read"
        elif node.ordinal in first_edition_manifest.FINALS:
            mode = "first_edition_read"
        elif 119 <= node.ordinal <= 122:
            mode = "remaining_read"
        else:
            mode = "pair_read"
        lineage = f"{mode}/{action}/{repair_language or arm}"
        if file_receipt is not None:
            lineage += f"/{file_receipt[0]}/{file_receipt[1]}"
        return ValleyPermit.model_validate_json(
            self._invoke(node, edition, lineage, delivery)
        )

    def valley_pdf_delivery(
        self,
        action: Literal["check", "claim", "finalize"],
        binding: str,
        *,
        file_sha256: str | None = None,
        size: int | None = None,
    ) -> ValleyPermit:
        from game_market_intel.publication.model import MAX_PDF_BYTES
        from game_market_intel.research_reports.quality_pair import (
            valley_review_manifest,
        )

        ticket = UUID(binding)
        if str(ticket) != binding or action not in ("check", "claim", "finalize"):
            raise ValueError("Invalid PDF delivery operation.")
        lineage = f"valley_pdf_delivery_{action}"
        if action == "finalize":
            if (
                file_sha256 is None
                or not re.fullmatch(r"[0-9a-f]{64}", file_sha256)
                or type(size) is not int
                or not 1 <= size <= MAX_PDF_BYTES
            ):
                raise ValueError("Invalid PDF delivery receipt.")
            lineage += f"/{file_sha256}/{size}"
        elif file_sha256 is not None or size is not None:
            raise ValueError("Unexpected PDF delivery receipt.")
        return ValleyPermit.model_validate_json(
            self._invoke(
                valley_review_manifest.NODES[-1],
                valley_review_manifest.REDELIVERY_EDITION,
                lineage,
                ticket,
            )
        )

    def valley_read_access(
        self, action: str, edition_sha256: str | None = None
    ) -> ValleyPermit:
        from game_market_intel.research_reports.quality_pair import (
            valley_review_manifest,
        )

        return ValleyPermit.model_validate_json(
            self._invoke(valley_review_manifest.NODES[-1], edition_sha256, action, None)
        )

    def policy_for_node(self, node: Node) -> ResearchCostPolicy:
        if (
            9 <= node.ordinal <= 66
            or node.ordinal in (68, 70, 72)
            or 73 <= node.ordinal <= 90
            or 94 <= node.ordinal <= 108
            or 110 <= node.ordinal <= 114
            or 119 <= node.ordinal <= 122
            or 148 <= node.ordinal <= 150
            or node.ordinal in (154, 171)
            or node in first_edition_manifest.NODES
            or node in remaining_editions.NODES
            or node in factorio_synthesis_finals.NODES
            or node in factorio_comparison.NODES
            or node in qualified_feedback.NODES
            or node in literal_feedback.NODES
            or node in blind_manifest.NODES
            or node in after_final_manifest.NODES
            or node in edition_scope_manifest.NODES
            or node in prepublication_manifest.NODES
            or node in hike_reading_repair.ALL_NODES
            or node in coverage_manifest.NODES
        ):
            return self._fixed_policy(39, POSTREVIEW_POLICY)
        return self.policy()

    claim_statement = (
        "SELECT gmi.paired_followup_claim(:owner,:op,:hash,:lineage,:ticket)"
    )
    receipt_statement = (
        "SELECT gmi.paired_followup_receipt(:owner,:op,CAST(:obs AS jsonb),"
        "CAST(:billing AS jsonb),:verdict,:parsed,CAST(:next_ordinal AS smallint))"
    )
