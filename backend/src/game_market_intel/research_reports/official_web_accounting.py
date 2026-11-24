"""Deterministic web-call journal; storage must commit each transition atomically.

HTTP/content outcomes, supplier credit settlement and USD settlement are distinct.
Reported usage never settles either ledger. Missing results keep their original
reservation; this value is not a dispatch permit or a historical-risk closure.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.research_reports.official_web_budget import WebBudgetAssessment
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_request import (
    WEB_EXTRACT_BYTES,
    WEB_SEARCH_BYTES,
    OfficialWebSearch,
)
from game_market_intel.sources.official_web_source import (
    WebFailure,
    WebObservation,
    WebResponseObservation,
    WebSnapshot,
)


class WebMoneyEvidence(Closed):
    binding_sha256: Hash
    evidence_sha256: Hash
    # Produced by a verified accounting owner, not copied from provider usage.
    actual_usd_nano: int = Field(ge=0, le=MAX_MONEY)
    verified_at: datetime
    _utc = field_validator("verified_at")(utc)


class WebCreditEvidence(Closed):
    binding_sha256: Hash
    evidence_sha256: Hash
    charged_credits: Decimal = Field(ge=0, le=1000, allow_inf_nan=False)
    verified_at: datetime
    _utc = field_validator("verified_at")(utc)


type WebReleaseReason = Literal[
    "source_queue_busy", "source_wait_expired", "cancelled_before_dispatch"
]


class OfficialWebCollectionRecord(Closed):
    version: Literal[
        "official-web-collection-record-v1", "official-web-collection-record-v2"
    ] = "official-web-collection-record-v1"
    binding: OfficialWebCollectionBinding
    revision: int = Field(ge=1, le=8)
    state: Literal["reserved", "dispatched", "returned", "finished", "released"]
    updated_at: datetime
    dispatched_at: datetime | None = None
    completed_at: datetime | None = None
    observation: WebResponseObservation | WebObservation | None = None
    snapshot: WebSnapshot | None = None
    failure: WebFailure | None = None
    release_reason: WebReleaseReason | None = None
    money: WebMoneyEvidence | None = None
    credits: WebCreditEvidence | None = None
    budget_assessment: WebBudgetAssessment | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    _utc = field_validator("updated_at")(utc)

    @field_validator("dispatched_at", "completed_at")
    @classmethod
    def event_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def coherent(self) -> Self:
        quote = self.binding.supplier_quote
        if (self.version == "official-web-collection-record-v2") != (
            quote.budget_accounting is not None
        ):
            raise ValueError("Web accounting version differs from its frozen quote.")
        sent = self.state not in {"reserved", "released"}
        events = (
            self.dispatched_at,
            self.completed_at,
            self.observation,
            self.money,
            self.credits,
            self.budget_assessment,
        )
        if self.revision != 1 + sum(event is not None for event in events):
            raise ValueError("Web revision differs from its retained events.")
        if (
            self.updated_at < self.binding.created_at
            or sent != (self.dispatched_at is not None)
            or (self.state == "released") != (self.release_reason is not None)
            or (self.snapshot is not None and self.failure is not None)
            or (self.state == "finished")
            != (self.snapshot is not None or self.failure is not None)
            or (
                self.state in {"reserved", "released", "dispatched"}
                and self.observation is not None
            )
            or (self.state == "returned" and self.observation is None)
            or (not sent and (self.money is not None or self.credits is not None))
            or (self.state in {"finished", "released"})
            != (self.completed_at is not None)
        ):
            raise ValueError("Web journal state and retained outcomes differ.")
        if self.completed_at is not None and not (
            (self.dispatched_at or self.binding.created_at)
            <= self.completed_at
            <= self.updated_at
        ):
            raise ValueError("Web completion differs from its event chronology.")
        if self.dispatched_at is not None and not (
            self.binding.created_at <= self.dispatched_at < self.binding.deadline_at
            and self.dispatched_at <= self.updated_at
        ):
            raise ValueError("Web dispatch is outside its immutable time window.")
        limit = (
            WEB_SEARCH_BYTES
            if isinstance(self.binding.request, OfficialWebSearch)
            else WEB_EXTRACT_BYTES
        )
        if (
            self.observation is not None
            and self.observation.received_bytes > limit + 8192
        ):
            raise ValueError("Web observation exceeds the bound and final chunk.")
        if self.snapshot is not None:
            observation = self.observation
            if (
                observation is None
                or observation.status_code != 200
                or not observation.body_complete
                or observation.received_bytes != self.snapshot.response_bytes
                or (
                    isinstance(observation, WebResponseObservation)
                    and (
                        observation.receipt.response_sha256
                        != self.snapshot.response_sha256
                        or observation.receipt.usage != self.snapshot.usage
                    )
                )
                or self.snapshot.request != self.binding.request
                or self.dispatched_at is None
                or self.completed_at is None
                or not self.dispatched_at
                <= self.snapshot.retrieved_at
                <= self.completed_at
                < self.binding.deadline_at
            ):
                raise ValueError("Web projection differs from its received call.")
        if self.failure is not None:
            status = self.observation.status_code if self.observation else None
            refusals = {
                400: "web_request_rejected",
                401: "web_permission",
                403: "web_permission",
                422: "web_request_rejected",
                429: "web_rate_limited",
                432: "web_allowance",
                433: "web_allowance",
                434: "web_rate_limited",
            }
            expected = refusals.get(status) if status is not None else None
            if status is not None and status >= 500:
                expected = "web_upstream"
            if expected is not None:
                allowed = {expected}
            elif status is None or status == 200:
                allowed = {"web_timeout", "web_upstream"}
                if status == 200:
                    allowed.add("web_response_invalid")
            else:
                allowed = {"web_response_invalid"}
            if self.failure not in allowed:
                raise ValueError(
                    "Web failure classification differs from its response."
                )
        for evidence in (self.money, self.credits):
            if evidence is not None and (
                evidence.binding_sha256 != self.binding.sha256
                or self.dispatched_at is None
                or not self.dispatched_at <= evidence.verified_at <= self.updated_at
            ):
                raise ValueError("Web settlement differs from its original call.")
        assessment = self.budget_assessment
        if assessment is not None and (
            quote.budget_accounting != "matched-log-full-reservation-v1"
            or self.state != "finished"
            or self.completed_at is None
            or assessment.binding_sha256 != self.binding.sha256
            or assessment.quote_sha256 != fingerprint(quote.model_dump(mode="json"))
            or assessment.assessed_usd_nano != quote.reserve_usd_nano
            or not self.completed_at <= assessment.assessed_at <= self.updated_at
        ):
            raise ValueError("Web budget assessment differs from its completed call.")
        if assessment is not None:
            if assessment.version == "historical-single-search-v1":
                if (
                    not isinstance(self.binding.request, OfficialWebSearch)
                    or not self.unusable_event_response
                    or not isinstance(self.observation, WebResponseObservation)
                    or self.observation.receipt.request_id_status != "invalid"
                    or self.credits is not None
                    or assessment.assessed_usd_nano != 8_000_000
                ):
                    raise ValueError(
                        "Historical search disposition differs from receipt."
                    )
            elif (
                self.credits is None
                or self.credits.charged_credits > quote.maximum_credits
                or assessment.request_log_sha256 != self.credits.evidence_sha256
                or assessment.assessed_at < self.credits.verified_at
            ):
                raise ValueError(
                    "Web budget assessment differs from its completed call."
                )
        return self

    @property
    def actual_usd_nano(self) -> int | None:
        if self.state == "released":
            return 0
        return self.money.actual_usd_nano if self.money is not None else None

    @property
    def held_usd_nano(self) -> int:
        return (
            self.binding.supplier_quote.reserve_usd_nano
            if self.state != "released"
            and self.money is None
            and self.budget_assessment is None
            else 0
        )

    @property
    def assessed_usd_nano(self) -> int:
        """Current conservative consumption, never actual spending or a hold."""
        if self.budget_assessment is None or self.money is not None:
            return 0
        return self.budget_assessment.assessed_usd_nano

    @property
    def held_credits(self) -> Decimal:
        return (
            Decimal(self.binding.supplier_quote.maximum_credits)
            if self.state != "released" and self.credits is None
            else Decimal(0)
        )

    @property
    def unusable_event_response(self) -> bool:
        """Complete response with no accepted content and no observed overrun."""
        if (
            self.state != "finished"
            or self.failure != "web_response_invalid"
            or self.snapshot is not None
            or not isinstance(self.observation, WebResponseObservation)
        ):
            return False
        usage = self.observation.receipt.usage
        return not usage.exceeds_credit_bound and (
            usage.reported_credits is None
            or usage.reported_credits <= self.binding.supplier_quote.maximum_credits
        )

    @property
    def uncorrelatable_event_response(self) -> bool:
        return (
            self.unusable_event_response
            and isinstance(self.observation, WebResponseObservation)
            and self.observation.receipt.request_id_status != "reported"
        )

    @property
    def exceeded_quote(self) -> bool:
        quote = self.binding.supplier_quote
        # Record actual overages honestly; the owner must stop new admission.
        return (
            self.money is not None
            and self.money.actual_usd_nano > quote.reserve_usd_nano
        ) or (
            self.credits is not None
            and self.credits.charged_credits > quote.maximum_credits
        )

    def dispatch(self, now: datetime) -> Self:
        self._time(now, active=True)
        if self.state != "reserved":
            raise ValueError("Web dispatch cannot be repeated.")
        return self._changed(now, state="dispatched", dispatched_at=now)

    def observe(self, observation: WebObservation, now: datetime) -> Self:
        self._time(now)
        if self.state != "dispatched":
            raise ValueError("Web response requires one acknowledged dispatch.")
        return self._changed(now, state="returned", observation=observation)

    def project(self, snapshot: WebSnapshot, now: datetime) -> Self:
        self._time(now, active=True)
        if self.state != "returned":
            raise ValueError("Web projection requires an acknowledged response.")
        return self._changed(now, state="finished", snapshot=snapshot, completed_at=now)

    def fail(self, reason: WebFailure, now: datetime) -> Self:
        self._time(now)
        if self.state not in {"dispatched", "returned"}:
            raise ValueError("Web failure requires an unfinished dispatch.")
        return self._changed(now, state="finished", failure=reason, completed_at=now)

    def release(self, reason: WebReleaseReason, now: datetime) -> Self:
        self._time(now)
        if self.state != "reserved":
            raise ValueError("Only a known-undispatched web call may be released.")
        return self._changed(
            now, state="released", release_reason=reason, completed_at=now
        )

    def verify_money(self, evidence: WebMoneyEvidence, now: datetime) -> Self:
        self._time(now)
        if self.money == evidence:
            return self
        if self.money is not None or self.state in {"reserved", "released"}:
            raise ValueError(
                "Web money evidence cannot replace an existing settlement."
            )
        return self._changed(now, money=evidence)

    def verify_credits(self, evidence: WebCreditEvidence, now: datetime) -> Self:
        self._time(now)
        if self.credits == evidence:
            return self
        if self.credits is not None or self.state in {"reserved", "released"}:
            raise ValueError("Web credit evidence cannot replace a settlement.")
        return self._changed(now, credits=evidence)

    def assess_budget(self, assessment: WebBudgetAssessment, now: datetime) -> Self:
        self._time(now)
        if self.budget_assessment == assessment:
            return self
        if assessment.version != "matched-log-full-reservation-v1":
            raise ValueError("Historical search dispositions require financial review.")
        if self.budget_assessment is not None or self.money is not None:
            raise ValueError("A budget assessment cannot replace known accounting.")
        return self._changed(now, budget_assessment=assessment)

    def _time(self, now: datetime, *, active: bool = False) -> None:
        utc(now)
        if now < self.updated_at or (active and now >= self.binding.deadline_at):
            raise ValueError("Web transition is outside its original clock.")

    def _changed(self, now: datetime, **values: object) -> Self:
        return self.model_validate(
            {
                **self.model_dump(),
                **values,
                "updated_at": now,
                "revision": self.revision + 1,
            }
        )
