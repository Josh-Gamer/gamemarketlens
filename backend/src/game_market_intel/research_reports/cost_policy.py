"""Finite internal cost policy; no defaults, activation, or report-schema fields."""

from __future__ import annotations

import hashlib
import json
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.research_reports.strategy_capacity import (
    C_COST_VERSION,
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
)

MAX_MONEY = 9_000_000_000_000_000
LEGACY_REVIEW_V_BYTES = 276 * 1024
MAX_REVIEW_V_BYTES = 512 * 1024
HISTORIC_MODEL = "gpt-5.6-luna"
HISTORIC_PRICING: Literal["openai-direct-luna-standard-2026-09-14"] = (
    "openai-direct-luna-standard-2026-09-14"
)
HISTORIC_SHORT_RATES = (200, 20, 250, 1200)
HISTORIC_LONG_RATES = (400, 40, 500, 1800)
LUNA_MODEL = "gpt-6-luna"
LUNA_CONTEXT = 1_050_000
LUNA_MAX_INPUT = 922_000  # Official model maximum, verified October 7, 2026.
LUNA_INPUT_POLICY_VERSION = "r1r4-gpt6-luna-max-input-v2"
LUNA_INPUT_POLICY_VERSIONS = frozenset(
    {
        LUNA_INPUT_POLICY_VERSION,
        LUNA_INPUT_POLICY_VERSION + ".translation-v1",
        "strategic-core-gpt6-v2",
        C_COST_VERSION,
    }
)
LUNA_MAX_OUTPUT = 128_000
LUNA_LONG_CONTEXT_THRESHOLD = 272_000
LUNA_PRICING: Literal["openai-direct-gpt6-luna-standard-2026-09-23-v1"] = (
    "openai-direct-gpt6-luna-standard-2026-09-23-v1"
)
# Integer usd_nano/token: USD per million tokens multiplied by 1,000.
# ordinary input, cache read, cache write, entire output (including reasoning).
LUNA_SHORT_RATES = (100, 10, 125, 500)
LUNA_LONG_RATES = (200, 20, 250, 750)
STAGES = ("extraction", "synthesis")
# Author-approved October 4 diagnostic retention, until the V1.0 release review.
# Website execution only; frozen cost receipts and ordinary clients are unchanged.
WEBSITE_RESPONSE_STORAGE = True
type CostStage = Literal["extraction", "synthesis", "translation"]


class ResearchCostUnavailable(RuntimeError):
    """Safe admission rejection without revealing another owner's budget."""

    def __init__(
        self,
        reason: Literal[
            "unavailable",
            "busy",
            "recovery_required",
            "disabled",
            "owner_risk_pending",
            "risk_capacity",
            "owner_risk_cooldown",
            "owner_risk_rate_limit",
            "risk_cooldown",
            "risk_budget",
        ] = "unavailable",
    ) -> None:
        self.reason = reason
        super().__init__("Research cost admission is unavailable.")


class ResearchCostUncertain(RuntimeError):
    def __init__(self) -> None:
        super().__init__("The research attempt has an uncertain cost or result.")


class ResearchCostPolicy(BaseModel):
    """Reserve a versioned model input bound, including instructions and schema.

    Legacy receipts retain their full-context bound. The calibrated policy uses
    the documented maximum input, never a character-count token estimate. Both
    include every input category; disabled truncation rejects oversized inputs
    at the provider. A separate complete JSON byte cap bounds client memory.
    Synthetic rates/limits are fixtures, never quoted OpenAI prices.
    """

    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    version: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,63}$")
    model: str
    currency: Literal["USD"]
    unit: Literal["usd_nano"]
    synthetic: bool
    bound_method: Literal["responses-full-context-v1", "responses-max-input-v1"]
    # Old JSON omits this field; keep frozen receipts byte/shape compatible.
    settlement: (
        Literal[
            "openai-direct-luna-standard-2026-09-14",
            "openai-direct-gpt6-luna-standard-2026-09-23-v1",
        ]
        | None
    ) = Field(default=None, exclude_if=lambda value: value is None)
    input_ceiling: int = Field(gt=0, le=LUNA_CONTEXT)
    extraction_output: int = Field(ge=16, le=32_768)
    synthesis_output: int = Field(ge=16, le=32_768)
    translation_output: int | None = Field(
        default=None, ge=16, le=32_768, exclude_if=lambda value: value is None
    )
    request_bytes: int = Field(ge=1024, le=C_WIRE_BYTES)
    input_rate: int = Field(gt=0, le=1_000_000)
    cached_input_rate: int = Field(ge=0, le=1_000_000)
    output_rate: int = Field(gt=0, le=1_000_000)
    service_tier: Literal["default"]
    source_policy: Literal["existing-free-sources-v1"]

    @model_validator(mode="after")
    def finite_contract(self) -> ResearchCostPolicy:
        bound_supported = (
            self.bound_method == "responses-full-context-v1"
            and self.version not in LUNA_INPUT_POLICY_VERSIONS
        ) or (
            self.bound_method == "responses-max-input-v1"
            and self.model == LUNA_MODEL
            and self.input_ceiling == LUNA_MAX_INPUT
            and self.version in LUNA_INPUT_POLICY_VERSIONS
        )
        supported = (
            self.model == "synthetic-model"
            and self.synthetic
            and self.input_ceiling == 4096
            and max(
                self.extraction_output,
                self.synthesis_output,
                self.translation_output or 0,
            )
            <= 512
        ) or (
            self.model == "gpt-4.1-mini-2025-04-14" and self.input_ceiling == 1_047_576
        )
        if self.model in {HISTORIC_MODEL, LUNA_MODEL}:
            settlement, reservation = (
                (HISTORIC_PRICING, (500, 40, 1800))
                if self.model == HISTORIC_MODEL
                else (LUNA_PRICING, (250, 20, 750))
            )
            supported = (
                self.settlement == settlement
                and self.input_ceiling
                == (
                    LUNA_MAX_INPUT
                    if self.bound_method == "responses-max-input-v1"
                    else LUNA_CONTEXT
                )
                and (self.input_rate, self.cached_input_rate, self.output_rate)
                == reservation
            )
        elif self.settlement is not None:
            supported = False
        expanded_wire = (
            self.version == C_COST_VERSION and self.model == LUNA_MODEL
        ) or (
            self.version == C_SYNTHETIC_COST_VERSION
            and self.model == "synthetic-model"
            and self.synthetic
        )
        if (
            not supported
            or not bound_supported
            or self.cached_input_rate > self.input_rate
            or (self.request_bytes > 4_194_304 and not expanded_wire)
            or (expanded_wire and self.request_bytes != C_WIRE_BYTES)
        ):
            raise ValueError("Unsupported cost policy.")
        if self.translation_output is not None and self.model not in {
            LUNA_MODEL,
            "synthetic-model",
        }:
            raise ValueError("Translation requires a current execution policy.")
        total_reserve = sum(self.reserve(stage) for stage in self.stages)
        if total_reserve > MAX_MONEY:
            raise ValueError("Cost policy exceeds the accounting range.")
        return self

    def check_execution(self) -> None:
        """Old policies remain readable for settlement/close, never new work."""
        if self.model != LUNA_MODEL and not (
            self.synthetic and self.model == "synthetic-model"
        ):
            raise ResearchCostUnavailable()

    @property
    def stages(self) -> tuple[CostStage, ...]:
        """An absent translation ceiling preserves the original two permits."""
        if self.translation_output is None:
            return ("extraction", "synthesis")
        return ("extraction", "synthesis", "translation")

    def output_limit(self, stage: str) -> int:
        """Application stage cap, independently smaller than model capacity."""
        if stage not in self.stages:
            raise ResearchCostUnavailable()
        if stage == "translation":
            assert self.translation_output is not None
            return self.translation_output
        return (
            self.extraction_output if stage == "extraction" else self.synthesis_output
        )

    def reserve(self, stage: str) -> int:
        """Luna input/output rates are reservation maxima, not settlement rates.

        Match the unchanged SQL formula. The frozen input bound times the
        long-context cache-write rate bounds every accepted input mix; long
        output includes reasoning. Actual billing uses the named settlement
        schedule instead. Old records keep their original bound and amount.
        """
        return (
            self.input_ceiling * self.input_rate
            + self.output_limit(stage) * self.output_rate
        )

    def check_request(self, stage: CostStage, request: dict[str, object]) -> None:
        self._check_text_request(stage, request, blind=False)

    def check_blind_request(
        self,
        request: dict[str, object],
        *,
        review_v: bool = False,
        review_sdk: bool = False,
    ) -> None:
        """Separate synchronous review only. No stored or background responses."""
        self._check_review_policy(request)
        self._check_text_request(
            "synthesis", request, blind=True, review_v=review_v, review_sdk=review_sdk
        )

    def _check_review_policy(self, request: dict[str, object]) -> None:
        if (
            self.model != LUNA_MODEL
            or self.bound_method != "responses-max-input-v1"
            or self.synthesis_output != 32_768
            or "metadata" not in request
        ):
            raise ResearchCostUnavailable()

    def quote_review_projection(self, request: dict[str, object], wire: bytes) -> int:
        """Cost ceiling only. No execution permit or ledger operation."""
        self._check_review_policy(request)
        if (
            self.synthetic is not False
            or self.version != LUNA_INPUT_POLICY_VERSION
            or type(wire) is not bytes
            or not wire
        ):
            raise ResearchCostUnavailable()
        self._check_text_request("synthesis", request, blind=True, projection=wire)
        return self.reserve("synthesis")

    def _check_text_request(
        self,
        stage: CostStage,
        request: dict[str, object],
        *,
        blind: bool,
        review_v: bool = False,
        review_sdk: bool = False,
        projection: bytes | None = None,
    ) -> None:
        self.check_execution()
        correlation = {"metadata"} if "metadata" in request else set()
        if correlation:
            metadata = request["metadata"]
            if not isinstance(metadata, dict) or metadata.keys() != {
                "gml_operation_id",
                "gml_stage",
                "gml_request_sha256",
            }:
                raise ResearchCostUnavailable()
            try:
                operation = UUID(metadata["gml_operation_id"])
                digest = hashlib.sha256(
                    json.dumps(
                        {k: v for k, v in request.items() if k != "metadata"},
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=True,
                        allow_nan=False,
                    ).encode("utf-8")
                ).hexdigest()
            except (TypeError, ValueError, AttributeError):
                raise ResearchCostUnavailable() from None
            if (
                not operation.int
                or str(operation) != metadata["gml_operation_id"]
                or metadata["gml_stage"] != stage
                or metadata["gml_request_sha256"] != digest
            ):
                raise ResearchCostUnavailable()
        expected_reasoning = {"reasoning"} if self.model == LUNA_MODEL else set()
        if expected_reasoning and request.get("reasoning") != {
            "effort": "medium",
            "mode": "standard",
        }:
            raise ResearchCostUnavailable()
        text_value = request.get("text")
        if not isinstance(text_value, dict) or text_value.keys() != {"format"}:
            raise ResearchCostUnavailable()
        format_value = text_value["format"]
        if (
            not isinstance(format_value, dict)
            or format_value.keys() != {"type", "name", "schema", "strict"}
            or format_value["type"] != "json_schema"
            or format_value["strict"] is not True
            or not isinstance(format_value["schema"], dict)
        ):
            raise ResearchCostUnavailable()
        if (
            request.keys()
            != {
                "model",
                "instructions",
                "input",
                "text",
                "store",
                "stream",
                "background",
                "truncation",
                "service_tier",
                "max_output_tokens",
                "tools",
                "tool_choice",
            }
            | expected_reasoning
            | correlation
            or request["model"] != self.model
            or request["store"] is not (False if blind else WEBSITE_RESPONSE_STORAGE)
            or request["stream"] is not False
            or request["background"] is not (not blind)
            or request["truncation"] != "disabled"
            or request["service_tier"] != "default"
            or request["tools"] != []
            or request["tool_choice"] != "none"
            or type(request["max_output_tokens"]) is not int
            or request["max_output_tokens"] != self.output_limit(stage)
            or type(request["instructions"]) is not str
            or type(request["input"]) is not str
        ):
            raise ResearchCostUnavailable()
        # Canonical ASCII still binds metadata and legacy plans. A measured
        # review uses the exact SDK body, without opening either dispatch path.
        if blind:
            from . import blind_wire

            example = format_value["name"] in (
                "SourceDiscoveryExample",
                "ScopedCheckExample",
                "IssueReviewExample",
            )
            if projection is not None:
                if self.synthetic or not example or review_sdk or review_v:
                    raise ResearchCostUnavailable()
            elif example and not self.synthetic:
                raise ResearchCostUnavailable()
            if review_v and (
                review_v is not True
                or not self.synthetic
                or format_value["name"] != "IssueReviewExample"
            ):
                raise ResearchCostUnavailable()
            if review_sdk and (
                review_sdk is not True or review_v or not self.synthetic or not example
            ):
                raise ResearchCostUnavailable()
            sdk_check = projection is not None or review_sdk or review_v
            if sdk_check or blind_wire.citation_request(request):
                if self.version != LUNA_INPUT_POLICY_VERSION:
                    raise ResearchCostUnavailable()
                try:
                    body = blind_wire.request_body(request)
                    if projection is not None:
                        blind_wire.require_body(body, projection)
                except blind_wire.BlindWireError as error:
                    raise ResearchCostUnavailable() from error
                if sdk_check:
                    cap = (
                        LEGACY_REVIEW_V_BYTES
                        if review_v
                        else MAX_REVIEW_V_BYTES
                        if format_value["name"] == "IssueReviewExample"
                        else 262_144
                    )
                    if len(body) > min(self.request_bytes, cap):
                        raise ResearchCostUnavailable()
                elif self.request_bytes != 262_144 and len(body) > self.request_bytes:
                    raise ResearchCostUnavailable()
                return
        try:
            size = len(
                json.dumps(request, ensure_ascii=True, allow_nan=False).encode("utf-8")
            )
        except (TypeError, ValueError, UnicodeError):
            raise ResearchCostUnavailable() from None
        if size > self.request_bytes:
            raise ResearchCostUnavailable()

    def usage_cost(self, stage: CostStage, response: object) -> int | None:
        """Reject missing, coerced, contradictory or new billing categories."""
        if not isinstance(response, dict):
            return None
        if (
            response.get("model") != self.model
            or response.get("service_tier") != "default"
        ):
            return None
        usage = response.get("usage")
        if not isinstance(usage, dict) or usage.keys() != {
            "input_tokens",
            "output_tokens",
            "total_tokens",
            "input_tokens_details",
            "output_tokens_details",
        }:
            return None
        incoming, outgoing, total = (
            usage.get(k) for k in ("input_tokens", "output_tokens", "total_tokens")
        )
        details, output_details = (
            usage["input_tokens_details"],
            usage["output_tokens_details"],
        )
        if not isinstance(details, dict) or not isinstance(output_details, dict):
            return None
        if details.keys() not in (
            {"cached_tokens"},
            {"cached_tokens", "cache_write_tokens"},
            {"cached_tokens", "cache_write_tokens", "cache_write_tokens_details"},
        ):
            return None
        if output_details.keys() != {"reasoning_tokens"}:
            return None
        # Luna requires explicit cache-write usage; missing/null is unknown.
        # Frozen legacy receipts retain their original missing-as-zero contract.
        if (
            self.model in {HISTORIC_MODEL, LUNA_MODEL}
            and "cache_write_tokens" not in details
        ):
            return None
        cached, written, reasoning = (
            details["cached_tokens"],
            details.get("cache_write_tokens", 0),
            output_details.get("reasoning_tokens"),
        )
        if any(
            type(value) is not int or value < 0
            for value in (incoming, outgoing, total, cached, written, reasoning)
        ):
            return None
        assert (
            isinstance(incoming, int)
            and isinstance(outgoing, int)
            and isinstance(total, int)
        )
        assert isinstance(cached, int) and isinstance(written, int)
        assert isinstance(reasoning, int)
        if (
            total != incoming + outgoing
            or incoming > self.input_ceiling
            or outgoing > self.output_limit(stage)
            or cached + written > incoming
            or reasoning > outgoing
        ):
            return None
        if "cache_write_tokens_details" in details:
            lifetime = details["cache_write_tokens_details"]
            # The frozen schedules cover default 30-minute writes only.
            # A known split is not permission to adopt the 12-hour tariff.
            if (
                self.model not in {HISTORIC_MODEL, LUNA_MODEL}
                or not isinstance(lifetime, dict)
                or lifetime.keys() != {"ttl_30m_tokens", "ttl_12h_tokens"}
                or any(
                    type(value) is not int or value < 0 for value in lifetime.values()
                )
                or lifetime["ttl_30m_tokens"] != written
                or lifetime["ttl_12h_tokens"] != 0
            ):
                return None
        if self.model in {HISTORIC_MODEL, LUNA_MODEL}:
            # Both old and newly detailed receipts retain the same bound/rates.
            if incoming > LUNA_MAX_INPUT or total > LUNA_CONTEXT:
                return None
            rates = (
                (HISTORIC_SHORT_RATES, HISTORIC_LONG_RATES)
                if self.model == HISTORIC_MODEL
                else (LUNA_SHORT_RATES, LUNA_LONG_RATES)
            )
            ordinary_rate, cached_rate, write_rate, output_rate = (
                rates[1] if incoming > LUNA_LONG_CONTEXT_THRESHOLD else rates[0]
            )
            return (
                (incoming - cached - written) * ordinary_rate
                + cached * cached_rate
                + written * write_rate
                + outgoing * output_rate
            )
        # Preserve the original settlement meaning for frozen legacy operations.
        if written != 0 or reasoning != 0:
            return None
        return (
            (incoming - cached) * self.input_rate
            + cached * self.cached_input_rate
            + outgoing * self.output_rate
        )
