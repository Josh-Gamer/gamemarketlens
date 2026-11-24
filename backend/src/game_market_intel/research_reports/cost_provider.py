"""Explicit per-operation adapter around the existing two-stage provider owner."""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from math import inf, isfinite
from typing import TYPE_CHECKING, Any, Literal, Protocol, cast, runtime_checkable

from openai import APIStatusError, APITimeoutError, OpenAI
from openai import __version__ as SDK_VERSION
from openai._base_client import SyncAPIClient
from openai.lib._parsing._responses import parse_response, type_to_text_format_param
from openai.types.responses import Response
from pydantic import BaseModel

from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    WEBSITE_RESPONSE_STORAGE,
    CostStage,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.joint_contract import JointResultInvalid
from game_market_intel.research_reports.model_dispatch_scope import (
    mark_model_dispatched,
)
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.provider_timing import ProviderTiming
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAIParsedResponse,
)

if TYPE_CHECKING:
    from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

# Legacy model stages share a budget below their 300-second queue lease.
# Explicit strategic plans override only their own finite role bounds.
# Leave time for validation/publication; GETs never create a replacement response.
MODEL_OPERATION_SECONDS = 270.0
MODEL_RESPONSE_SECONDS = 240.0
# A fresh paid POST needs one complete existing transport window. This is a
# dispatch floor, not a model-latency promise or an extension of the shared cap.
MODEL_DISPATCH_MINIMUM_SECONDS = 30.0
MODEL_POLL_SECONDS = 2.0
MODEL_MAX_POLLS = 135  # Secondary finite bound, not the normal elapsed-time cutoff.


class RootReservationParked(ResearchCostUnavailable):
    """The verified original operation is reserved for a successor worker."""


class ModelResponseWaitExpired(ResearchCostUncertain):
    """Local observation ended; remote termination and usage remain independent."""


class NewsReviewOutputLimit(ResearchCostUnavailable):
    """The exact event review reached its output limit and its usage was settled."""

    def __init__(self, receipt: ModelExecutionObservation, charged_units: int) -> None:
        super().__init__()
        self.receipt = receipt
        self.charged_units = charged_units


@dataclass(frozen=True, slots=True)
class ModelResponseWaitLimits:
    """Internal role bounds selected by the adapter, never caller-supplied times."""

    observation_seconds: float = MODEL_RESPONSE_SECONDS
    protected_after_seconds: float = 0.0
    minimum_dispatch_seconds: float = MODEL_DISPATCH_MINIMUM_SECONDS
    maximum_polls: int = MODEL_MAX_POLLS


_EXTRACTORS = frozenset(
    {
        "OpenAISelectedIgdbProfileFactExtractionContent",
        "OpenAISelectedCriticExtractionContent",
        "JointExtractionContent",
        "OpenAISelectedWikidataProfileFactExtractionContent",
        "OpenAISelectedIgdbWikidataProfileFactExtractionContent",
        "OpenAISelectedIgdbSteamStoreFactExtractionContent",
        "OpenAISelectedPlayerFeedbackFactExtractionContent",
    }
)


@dataclass(frozen=True, slots=True)
class ProviderResponseMetadata:
    """Bounded references and finite failure labels; never private body/header text."""

    stage: CostStage
    response_id: str | None
    provider_request_id: str | None
    storage_requested: bool
    storage_observed: bool | None
    cost_operation_id: str | None = None
    model: str | None = None
    policy_version: str | None = None
    client_request_id: str | None = None
    request_sha256: str | None = None
    started_at: str | None = None
    elapsed_ms: int | None = None
    http_status: int | None = None
    execution_evidence: Literal["recorded", "unverified", "failed"] | None = None
    transport_operation: Literal["create", "retrieve"] = "create"
    poll_count: int = 0
    provider_error_code: str | None = None
    provider_error_type: str | None = None
    remote_status: str | None = None
    transport_outcome: Literal[
        "response", "timeout", "http_error", "unknown", "wait_expired"
    ] = "response"
    invoked_at: str | None = None
    transport_started_at: str | None = None
    transport_finished_at: str | None = None
    transport_elapsed_ms: int | None = None
    transport_total_ms: int | None = None
    response_received_at: str | None = None
    response_received_elapsed_ms: int | None = None


def _provider_id(value: object, prefix: str) -> str | None:
    if type(value) is str and re.fullmatch(rf"{prefix}_[A-Za-z0-9_-]{{1,160}}", value):
        return value
    return None


def _provider_error_label(value: object) -> str | None:
    # Exact provider enums only; messages, parameters and unknown codes may
    # contain private request data and must never reach the diagnostic sink.
    allowed = {
        "server_error",
        "internal_error",
        "service_unavailable_error",
        "server_is_overloaded",
        "rate_limit_error",
        "rate_limit_exceeded",
        "slow_down",
        "insufficient_quota",
        "organization_spend_limit_exceeded",
        "project_spend_limit_exceeded",
        "organization_usage_limit_exceeded",
        "invalid_request_error",
        "invalid_api_key",
        "authentication_error",
        "permission_error",
    }
    if value is None:
        return None
    return value if type(value) is str and value in allowed else "unclassified"


class _CreateResponses(Protocol):
    """Transport used by synthetic clients, without any live provider request."""

    def create(self, **kwargs: Any) -> object: ...
    def retrieve(self, response_id: str, **kwargs: Any) -> object: ...


class ModelCostAdmission(Protocol):
    """The selected operation owner must confirm each durable cost transition."""

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None: ...
    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None: ...


@runtime_checkable
class ProductCostAdmission(Protocol):
    def dispatch_product(
        self, operation: ResearchCostOperation, binding: ModelRequestBinding
    ) -> None: ...


class CostBoundOpenAIClient:
    """Fixed research permits and an optional translation, without owned retries.

    Ordinary local/offline/legacy clients still use their existing parse method.
    Cloud uses create -> usage settlement -> the SDK's same structured parser,
    so a schema parse error cannot erase usage that has already been received.
    """

    _records_event_review = False

    def __init__(
        self,
        client: OpenAIClient,
        admission: ModelCostAdmission,
        operation: ResearchCostOperation,
        *,
        on_settlement: Callable[[CostStage, dict[str, Any], int], None] | None = None,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        execution_deadline: float | None = None,
    ) -> None:
        self._on_settlement, self._on_response = on_settlement, on_response
        operation.policy.check_execution()
        if SDK_VERSION not in ("2.54.0",):
            raise ResearchCostUnavailable()
        if not callable(getattr(client.responses, "create", None)):
            raise ResearchCostUnavailable()
        if isinstance(client, SyncAPIClient) and (
            operation.policy.synthetic
            or client.max_retries != 0
            or client._client.follow_redirects is not False
            or str(client.base_url) != "https://api.openai.com/v1/"
        ):
            raise ResearchCostUnavailable()
        self._client, self._admission, self._operation = client, admission, operation
        self.failure: (
            ResearchCostUnavailable | ResearchCostUncertain | JointResultInvalid | None
        ) = None
        now = time.monotonic()
        if execution_deadline is not None and (
            not isfinite(execution_deadline) or execution_deadline <= now
        ):
            raise ResearchCostUnavailable()
        self._deadline = min(
            now + self._operation_seconds,
            execution_deadline if execution_deadline is not None else inf,
        )

    @property
    def _operation_seconds(self) -> float:
        return MODEL_OPERATION_SECONDS

    def _response_wait_limits(self, stage: CostStage) -> ModelResponseWaitLimits:
        return ModelResponseWaitLimits()

    def _check_observation(self) -> None:
        """Specialized roles may recheck their existing cancellation/fence guard."""

    @property
    def responses(self) -> CostBoundOpenAIClient:
        return self

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> OpenAIParsedResponse:
        try:
            return self._parse(
                model=model,
                instructions=instructions,
                input=input,
                text_format=text_format,
                store=store,
            )
        except (
            ResearchCostUnavailable,
            ResearchCostUncertain,
            JointResultInvalid,
        ) as error:
            # Preserve known result rejection separately from unknown model cost
            # across the report core's provider-error boundary.
            self.failure = error
            raise

    def _stage(self, text_format: type[BaseModel]) -> CostStage:
        name = text_format.__name__
        if name in _EXTRACTORS:
            return "extraction"
        if name in ("ReportFactSelectionPlan", "JointSynthesisContent"):
            return "synthesis"
        if name == "JointTranslationContent":
            return "translation"
        raise ResearchCostUnavailable()

    def _bound_request(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> tuple[dict[str, Any], ModelRequestBinding]:
        stage = self._stage(text_format)
        operation = self._operation
        policy = operation.policy
        if store is not False or model != policy.model:
            raise ResearchCostUnavailable()
        request: dict[str, Any] = {
            "model": model,
            "instructions": instructions,
            "input": input,
            "text": {"format": type_to_text_format_param(text_format)},
            # The website server owns its pre-V1.0 retention override. The core
            # provider keeps its ordinary-client no-storage request unchanged.
            "store": WEBSITE_RESPONSE_STORAGE,
            "stream": False,
            "background": True,
            "truncation": "disabled",
            "service_tier": "default",
            "max_output_tokens": policy.output_limit(stage),
            "tools": [],
            "tool_choice": "none",
        }
        if policy.model == LUNA_MODEL:
            # Pin the documented defaults without disabling reasoning.
            request["reasoning"] = {"effort": "medium", "mode": "standard"}
        binding = ModelRequestBinding(
            operation_id=operation.operation_id,
            stage=stage,
            model=policy.model,
            request_sha256=canonical_sha256(request),
        )
        request["metadata"] = {
            "gml_operation_id": str(operation.operation_id),
            "gml_stage": stage,
            "gml_request_sha256": binding.request_sha256,
        }
        policy.check_request(stage, request)
        return request, binding

    def _parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> OpenAIParsedResponse:
        request, binding = self._bound_request(
            model=model,
            instructions=instructions,
            input=input,
            text_format=text_format,
            store=store,
        )
        stage, request_sha256 = binding.stage, binding.request_sha256
        operation = self._operation
        policy = operation.policy
        client_request_id = f"gml.{operation.operation_id}.{stage}"
        wait = self._response_wait_limits(stage)
        if self._deadline - time.monotonic() < wait.minimum_dispatch_seconds:
            raise ResearchCostUnavailable()
        execution = operation.execution
        if operation.product is not None:
            if not isinstance(self._admission, ProductCostAdmission):
                raise ResearchCostUnavailable()
            self._admission.dispatch_product(operation, binding)
        else:
            self._admission.dispatch(operation, stage)
            if execution is not None:
                execution.register(binding, policy)
        # Recheck after the durable claim: slow registration cannot consume the
        # protected next-role/completion allowance or the fresh POST window.
        if self._deadline - time.monotonic() < wait.minimum_dispatch_seconds:
            if execution is not None:
                execution.abandon_before_invocation(binding)
                raise ResearchCostUnavailable()
            raise ModelResponseWaitExpired()
        mark_model_dispatched()
        provider_request_id: str | None = None
        http_status: int | None = None
        started_at = datetime.now(UTC).isoformat()
        started = time.monotonic()
        response_deadline = min(
            self._deadline - wait.protected_after_seconds,
            started + wait.observation_seconds,
        )
        response_id: str | None = None
        observed_status: str | None = None
        recorded: ModelExecutionObservation | None = None
        execution_evidence: Literal["recorded", "unverified", "failed"] | None = None
        transport_operation: Literal["create", "retrieve"] = "create"
        polls = 0
        reported_in_progress = False
        error_code: str | None = None
        error_type: str | None = None
        timing = ProviderTiming()

        def observe(
            raw: object,
            outcome: Literal[
                "response", "timeout", "http_error", "unknown", "wait_expired"
            ],
        ) -> None:
            nonlocal observed_status, execution_evidence, recorded
            if execution is not None:
                evidence = bound_observation(
                    binding,
                    raw,
                    response_id=response_id,
                    event_review=self._records_event_review,
                )
                if evidence is None:
                    if execution_evidence != "failed":
                        execution_evidence = "unverified"
                elif evidence.status != observed_status:
                    # At most one write per observed state; no receipt-write retry.
                    observed_status = evidence.status
                    try:
                        execution.observe(evidence)
                        recorded = evidence
                        execution_evidence = "recorded"
                    except Exception:
                        # Still settle independently verified usage below. Otherwise
                        # the durable unknown hold stays; report the receipt failure.
                        execution_evidence = "failed"
            if self._on_response is None:
                return
            metadata = ProviderResponseMetadata(
                stage=stage,
                response_id=_provider_id(
                    raw.get("id") if isinstance(raw, dict) else None, "resp"
                ),
                provider_request_id=_provider_id(provider_request_id, "req"),
                storage_requested=WEBSITE_RESPONSE_STORAGE,
                storage_observed=(
                    raw["store"]
                    if isinstance(raw, dict) and type(raw.get("store")) is bool
                    else None
                ),
                cost_operation_id=str(operation.operation_id),
                model=policy.model,
                policy_version=policy.version,
                client_request_id=client_request_id,
                request_sha256=request_sha256,
                started_at=started_at,
                elapsed_ms=max(0, round((time.monotonic() - started) * 1000)),
                http_status=http_status
                if type(http_status) is int and 100 <= http_status <= 599
                else None,
                remote_status=(
                    raw["status"]
                    if isinstance(raw, dict)
                    and raw.get("status")
                    in (
                        "queued",
                        "in_progress",
                        "completed",
                        "failed",
                        "incomplete",
                        "cancelled",
                    )
                    else None
                ),
                transport_outcome=outcome,
                transport_operation=transport_operation,
                execution_evidence=execution_evidence,
                poll_count=polls,
                provider_error_code=error_code,
                provider_error_type=error_type,
                invoked_at=timing.invoked_at,
                transport_started_at=timing.transport_started_at,
                transport_finished_at=timing.transport_finished_at,
                transport_elapsed_ms=timing.transport_elapsed_ms,
                transport_total_ms=timing.transport_total_ms,
                response_received_at=timing.response_received_at,
                response_received_elapsed_ms=timing.response_received_elapsed_ms,
            )
            try:
                self._on_response(metadata)
            except Exception:
                pass

        raw: object = None
        try:
            try:
                with timing.transport():
                    if isinstance(self._client, SyncAPIClient):
                        # Read original JSON, before SDK coercion of usage counters.
                        wire = cast(
                            OpenAI, self._client
                        ).responses.with_raw_response.create(
                            **request,
                            timeout=min(
                                30.0, max(0.1, self._deadline - time.monotonic())
                            ),
                            extra_headers={"X-Client-Request-Id": client_request_id},
                        )
                        provider_request_id = wire.http_response.headers.get(
                            "x-request-id"
                        )
                        http_status = wire.http_response.status_code
                        raw = wire.http_response.json()
                    else:
                        response = cast(
                            _CreateResponses, self._client.responses
                        ).create(**request)
                        raw = (
                            response.model_dump(mode="python")
                            if isinstance(response, BaseModel)
                            else response
                        )
            finally:
                if execution is not None:
                    try:
                        # Only after create was invoked. Registration/deadline
                        # failures above never count as an actual invocation.
                        # This proves neither provider receipt nor billed usage.
                        execution.invoked(binding)
                    except Exception:
                        # Keep the claim/risk. A bound response or verified cost
                        # can establish invocation in its own atomic transaction.
                        execution_evidence = "failed"
            # One creation, then bounded GETs of that same stored response. A GET
            # failure never causes another creation or a zero-cost settlement.
            response_id = _provider_id(
                raw.get("id") if isinstance(raw, dict) else None, "resp"
            )
            if isinstance(raw, dict) and raw.get("status") in {"queued", "in_progress"}:
                reported_in_progress = raw.get("status") == "in_progress"
                observe(raw, "response")
            while isinstance(raw, dict) and raw.get("status") in {
                "queued",
                "in_progress",
            }:
                remaining = response_deadline - time.monotonic()
                if response_id is None:
                    raise ResearchCostUncertain()
                if remaining <= MODEL_POLL_SECONDS or polls >= wait.maximum_polls:
                    raise ModelResponseWaitExpired()
                time.sleep(MODEL_POLL_SECONDS)
                self._check_observation()
                remaining = response_deadline - time.monotonic()
                if remaining <= 0:
                    raise ModelResponseWaitExpired()
                polls += 1
                transport_operation = "retrieve"
                # A failed GET has no successful HTTP receipt. Do not attribute
                # the creation (or previous poll) headers to that attempt.
                provider_request_id = None
                http_status = None
                with timing.transport():
                    if isinstance(self._client, SyncAPIClient):
                        wire = cast(
                            OpenAI, self._client
                        ).responses.with_raw_response.retrieve(
                            response_id,
                            timeout=min(30.0, remaining),
                            extra_headers={
                                "X-Client-Request-Id": (
                                    f"{client_request_id}.get.{polls}"
                                )
                            },
                        )
                        provider_request_id = wire.http_response.headers.get(
                            "x-request-id"
                        )
                        http_status = wire.http_response.status_code
                        next_raw = wire.http_response.json()
                    else:
                        result = cast(
                            _CreateResponses, self._client.responses
                        ).retrieve(response_id)
                        next_raw = (
                            result.model_dump(mode="python")
                            if isinstance(result, BaseModel)
                            else result
                        )
                    if (
                        not isinstance(next_raw, dict)
                        or next_raw.get("id") != response_id
                    ):
                        raise ResearchCostUncertain()
                    raw = next_raw
                if raw.get("status") == "in_progress" and not reported_in_progress:
                    # Preserve the first observed transition, not every poll.
                    # This is an observation time, not the provider's start time.
                    reported_in_progress = True
                    observe(raw, "response")
        except ModelResponseWaitExpired:
            observe(raw, "wait_expired")
            raise
        except APITimeoutError:
            observe(raw, "timeout")
            raise ResearchCostUncertain() from None
        except APIStatusError as error:
            provider_request_id = error.request_id
            http_status = error.status_code
            error_code = _provider_error_label(error.code)
            error_type = _provider_error_label(error.type)
            observe(raw, "http_error")
            raise ResearchCostUncertain() from None
        except Exception:
            observe(raw, "unknown")
            raise ResearchCostUncertain() from None
        # Observe before settlement/structured validation so failed results retain
        # a lookup reference. A sink failure cannot discard usage or trigger retry.
        observe(raw, "response")
        amount = policy.usage_cost(stage, raw)
        if amount is None:
            raise ResearchCostUncertain()
        self._settle_response(stage, amount, raw)
        if self._on_settlement is not None and isinstance(raw, dict):
            self._on_settlement(stage, raw["usage"], amount)
        if not isinstance(raw, dict) or raw.get("status") != "completed":
            if (
                recorded is not None
                and recorded.review_interruption == "max_output_tokens"
            ):
                raise NewsReviewOutputLimit(recorded, amount)
            raise ResearchCostUncertain()
        return self._parse_settled_result(raw, text_format)

    def _settle_response(self, stage: CostStage, amount: int, raw: object) -> None:
        self._admission.settle(self._operation, stage, amount)

    def _parse_settled_result(
        self, raw: dict[str, Any], text_format: type[BaseModel]
    ) -> OpenAIParsedResponse:
        """Use the SDK parser after terminal usage has been settled."""
        try:
            validated = Response.model_validate(raw)
            parsed = parse_response(
                text_format=text_format, input_tools=[], response=validated
            )
            if text_format.__name__ in {
                "JointExtractionContent",
                "JointSynthesisContent",
            } and not isinstance(parsed.output_parsed, text_format):
                raise JointResultInvalid()
        except Exception:
            if text_format.__name__ in {
                "JointExtractionContent",
                "JointSynthesisContent",
            }:
                # This completed response's usage was verified and settled above.
                raise JointResultInvalid() from None
            raise ResearchCostUncertain() from None
        return parsed
