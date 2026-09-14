"""Finite internal cost policy; no defaults, activation, or report-schema fields."""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_MONEY = 9_000_000_000_000_000
STAGES = ("extraction", "synthesis")
type CostStage = Literal["extraction", "synthesis"]


class ResearchCostUnavailable(RuntimeError):
    """Safe admission rejection without revealing another owner's budget."""

    def __init__(self) -> None:
        super().__init__("Research cost admission is unavailable.")


class ResearchCostUncertain(RuntimeError):
    def __init__(self) -> None:
        super().__init__("The research attempt has an uncertain cost or result.")


class ResearchCostPolicy(BaseModel):
    """Reserve full model context risk, including instructions and strict schema.

    This deliberately does not estimate token count from character count. The
    named snapshot's entire context capacity is the input ceiling. Disabled
    truncation rejects oversized inputs at the provider. A separate complete
    JSON byte cap bounds client memory and includes every submitted parameter.
    Synthetic rates/limits are fixtures, never quoted OpenAI prices.
    """

    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    version: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,63}$")
    model: str
    currency: Literal["USD"]
    unit: Literal["usd_nano"]
    synthetic: bool
    bound_method: Literal["responses-full-context-v1"]
    input_ceiling: int = Field(gt=0, le=1_047_576)
    extraction_output: int = Field(ge=16, le=32_768)
    synthesis_output: int = Field(ge=16, le=32_768)
    request_bytes: int = Field(ge=1024, le=4_194_304)
    input_rate: int = Field(gt=0, le=1_000_000)
    cached_input_rate: int = Field(ge=0, le=1_000_000)
    output_rate: int = Field(gt=0, le=1_000_000)
    service_tier: Literal["default"]
    source_policy: Literal["existing-free-sources-v1"]

    @model_validator(mode="after")
    def finite_contract(self) -> ResearchCostPolicy:
        supported = (
            self.model == "synthetic-model"
            and self.synthetic
            and self.input_ceiling == 4096
            and max(self.extraction_output, self.synthesis_output) <= 512
        ) or (
            self.model == "gpt-4.1-mini-2025-04-14" and self.input_ceiling == 1_047_576
        )
        if not supported or self.cached_input_rate > self.input_rate:
            raise ValueError("Unsupported cost policy.")
        if sum(self.reserve(stage) for stage in STAGES) > MAX_MONEY:
            raise ValueError("Cost policy exceeds the accounting range.")
        return self

    def output_limit(self, stage: str) -> int:
        if stage not in STAGES:
            raise ResearchCostUnavailable()
        return (
            self.extraction_output if stage == "extraction" else self.synthesis_output
        )

    def reserve(self, stage: str) -> int:
        return (
            self.input_ceiling * self.input_rate
            + self.output_limit(stage) * self.output_rate
        )

    def check_request(self, stage: CostStage, request: dict[str, object]) -> None:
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
            or request["model"] != self.model
            or request["store"] is not False
            or request["stream"] is not False
            or request["background"] is not False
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
        ):
            return None
        if output_details.keys() != {"reasoning_tokens"}:
            return None
        cached, written, reasoning = (
            details.get("cached_tokens"),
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
        assert isinstance(cached, int)
        if (
            total != incoming + outgoing
            or incoming > self.input_ceiling
            or outgoing > self.output_limit(stage)
            or cached > incoming
            or written != 0
            or reasoning != 0
        ):
            return None
        return (
            (incoming - cached) * self.input_rate
            + cached * self.cached_input_rate
            + outgoing * self.output_rate
        )
