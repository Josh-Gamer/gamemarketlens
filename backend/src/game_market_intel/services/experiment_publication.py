"""Release only first-visible readings after the independent panel has sealed."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.publication.study_reading import StudyArm, StudyReading
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_control import View
from game_market_intel.services.experiment_deployment import Study
from game_market_intel.services.experiment_panel import Reviewed


class Selection(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, hide_input_in_errors=True
    )
    experiment: Literal["controlled-pair-v1"]
    view: Literal["reading", "pdf"]
    registration: Hash
    expected: Hash
    lane: str = Field(pattern=r"^([1-9]|[1-5][0-9]|6[0-4])$")
    arm: StudyArm
    language: ReportLanguage
    edition_sha256: Hash | None = None

    @model_validator(mode="after")
    def view_pin(self) -> Self:
        if (self.view == "pdf") != (self.edition_sha256 is not None) or (
            self.view == "reading" and "edition_sha256" in self.model_fields_set
        ):
            raise ValueError("Wrong reading scope.")
        return self


@dataclass(frozen=True, repr=False)
class Edition:
    bridge: Bridge
    panel: Journal
    subject: Journal
    canonical: bytes
    reading: StudyReading
    closes: datetime

    def check(self, purpose: Literal["view", "claim", "confirm"]) -> datetime:
        panel = self.panel.ticket
        end = self.bridge.apply(
            "delivery",
            panel.ticket,
            panel.binding,
            self.panel.head,
            self.subject.ticket.ticket,
            self.subject.head,
            self.reading.arm,
            self.reading.language,
            self.reading.edition_sha256,
            purpose,
        )
        if not isinstance(end, datetime):
            raise PermissionError("Missing reading permission.")
        require_utc(end)
        if end != self.closes or self.bridge.clock() >= end:
            raise PermissionError("Reading window closed.")
        return end


def select(study: Study, request: Selection) -> Edition:
    if (
        request.registration != study.bridge.approval.scope.seal
        or Selection.model_validate_json(request.model_dump_json(exclude_unset=True))
        != request
    ):
        raise PermissionError("Different registration.")
    snapshot, state = study.read()
    view = View.current(snapshot, state)
    index = int(request.lane) - 1
    reg = state.registration
    if (
        not isinstance(state.next_step, Reviewed)
        or view.phase != "complete"
        or view.cursor != request.expected
        or not state.totals.complete
        or not state.panel
        or state.panel.cases != state.cases
        or len(state.cases) != len(reg.targets)
        or index >= len(reg.targets)
        or len(state.journals) != len(state.cases) + 1
    ):
        raise PermissionError("No reviewed edition.")
    case = state.cases[index]
    item = state.journals[index]
    last = state.journals[-1]
    if (
        case.inputs.spec.sample != reg.targets[index].sample
        or case.custody.owner != reg.order.owner
        or item.ticket.lane != index + 1
        or item.ticket.stopped is None
        or last.ticket.lane != 0
        or last.ticket.stopped is None
        or case.plan.deadline != reg.order.closes
        or item.checkpoints[-1].evidence != case.key
        or last.checkpoints[-1].evidence != state.next_step.assessment.root
    ):
        raise PermissionError("Changed delivery.")
    saved = case.restore(study.bridge.clock())
    visible = saved.result.delivery.first_visible
    readings: tuple[StudyReading, ...]
    if request.arm == "baseline":
        readings = saved.baseline
    elif visible and visible.state in ("complete", "partial"):
        readings = visible.readings
    else:
        raise PermissionError("Candidate was never released.")
    (reading,) = (
        r for r in readings if r.arm == request.arm and r.language == request.language
    )
    if reading.report_id != case.inputs.spec.report_id or (
        request.view == "pdf" and request.edition_sha256 != reading.edition_sha256
    ):
        raise PermissionError("Edition differs.")
    return Edition(study.bridge, last, item, saved.canonical, reading, reg.order.closes)
