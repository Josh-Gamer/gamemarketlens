"""Run one fixed reviewer challenge or retrieve its previously bound response."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from typing import Any, Protocol, cast
from uuid import UUID

from openai import OpenAI

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
    read_bounded_response,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_HTTP_SECONDS,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.quality_review_manifest import CASES
from game_market_intel.research_reports.quality_study_packets import (
    ReviewRequest,
    prepare_review,
    read_decisions,
)
from game_market_intel.storage.postgresql.quality_study import PostgresqlQualityStudy


class _StudyTransaction(Protocol):
    @property
    def quality_study(self) -> PostgresqlQualityStudy: ...
    def commit(self) -> None: ...


class OwnedQualityStudy:
    def __init__(
        self,
        factory: Callable[[UUID], AbstractContextManager[_StudyTransaction]],
        client_factory: Callable[[], OpenAIClient],
    ) -> None:
        self._factory = factory
        self._client = client_factory

    def run(
        self,
        owner: UUID,
        ordinal: int,
        confirmation: UUID | None,
        authorize: Callable[[], None],
    ) -> dict[str, Any]:
        if not 1 <= ordinal <= len(CASES):
            raise ValueError("Unknown quality study case.")
        case = CASES[ordinal - 1]
        authorize()
        with self._factory(owner) as uow:
            policy = uow.quality_study.policy()
            packet = prepare_review(ordinal, policy)
            claim = uow.quality_study.claim(case, None)
            uow.commit()

        summary: dict[str, Any] = {"ordinal": ordinal, "operation": str(case.operation)}
        if claim.state in {"closed", "unknown_dispatch"} or (
            claim.state == "reserved" and confirmation is None
        ):
            return {**summary, "state": claim.state}
        if claim.state not in {"reserved", "bound", "settled"}:
            raise ValueError("Unexpected quality study state.")
        # Construct and validate the transport before consuming the one-use dispatch.
        client = cast(OpenAI, self._client())
        try:
            lookup = OpenAIResponseLookup(client)
            authorize()
            remaining = (claim.deadline - datetime.now(UTC)).total_seconds()
            if remaining <= 0:
                return {**summary, "state": "closed"}
            if claim.state == "reserved":
                with self._factory(owner) as uow:
                    permit = uow.quality_study.claim(case, confirmation)
                    uow.commit()
                if permit.state != "dispatch":
                    return {**summary, "state": permit.state}
                remaining = (permit.deadline - datetime.now(UTC)).total_seconds()
                if remaining <= 0:
                    return {**summary, "state": "unknown_dispatch"}
                raw = _submit(client, packet.wire, min(30.0, remaining), case.operation)
            else:
                if claim.response_id is None:
                    raise ValueError("Missing quality study response binding.")
                raw = lookup.retrieve(
                    claim.response_id,
                    f"gml-recovery-{case.operation}",
                    min(remaining, float(RECOVERY_HTTP_SECONDS)),
                )
            return self._record(
                owner, packet, raw, claim.response_id, policy, summary, authorize
            )
        finally:
            try:
                client.close()
            except Exception:
                logging.getLogger(__name__).warning(
                    "Quality study client close failed."
                )

    def _record(
        self,
        owner: UUID,
        packet: ReviewRequest,
        raw: object,
        response_id: str | None,
        policy: ResearchCostPolicy,
        summary: dict[str, Any],
        authorize: Callable[[], None],
    ) -> dict[str, Any]:
        case = packet.case
        binding = ModelRequestBinding(
            operation_id=case.operation,
            stage="synthesis",
            model=policy.model,
            request_sha256=case.request_sha256,
        )
        obs = bound_observation(binding, raw, response_id=response_id)
        if obs is None or not isinstance(raw, dict):
            return {**summary, "state": "unattributed_response"}
        with self._factory(owner) as uow:
            uow.quality_study.record(obs, None)
            uow.commit()
        if not obs.terminal:
            return {**summary, "state": "bound", "provider_status": obs.status}
        amount = policy.usage_cost("synthesis", raw)
        if amount is None:
            return {**summary, "state": "usage_unknown"}
        billing = {k: raw[k] for k in ("model", "service_tier", "usage")}
        with self._factory(owner) as uow:
            uow.quality_study.record(obs, billing)
            uow.commit()
        status, votes = read_decisions(packet, raw)
        authorize()
        return {
            **summary,
            "state": "settled",
            "provider_status": obs.status,
            "review_status": status,
            "actual_nano_usd": amount,
            "response_sha256": obs.response_sha256,
            "edition_sha256": case.edition_sha256,
            "decisions": votes,
        }


def _submit(
    client: OpenAI, wire: dict[str, Any], timeout: float, operation: UUID
) -> object:
    # Only a background creation with the frozen envelope can enter here.
    end = time.monotonic() + timeout
    with client.responses.with_streaming_response.create(
        **wire,
        timeout=timeout,
        extra_headers={"X-Client-Request-Id": f"gml-study-{operation}"},
    ) as response:
        return read_bounded_response(response.iter_bytes(chunk_size=16384), end)
