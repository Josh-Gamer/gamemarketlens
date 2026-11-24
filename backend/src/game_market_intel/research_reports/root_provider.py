"""Root roles share the original running permit clock; usage settles first."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel

from game_market_intel.product_job_commands import StoredProductCommand
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.cost_provider import (
    MODEL_DISPATCH_MINIMUM_SECONDS,
    MODEL_POLL_SECONDS,
    CostBoundOpenAIClient,
    ModelCostAdmission,
    ModelResponseWaitLimits,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_synthesis import (
    JointExtractionContent,
    JointSynthesisContent,
    extract_joint_facts,
    synthesize_joint,
)
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAIParsedResponse,
)
from game_market_intel.research_reports.root_extraction_material import (
    StoredRootExtraction,
)
from game_market_intel.research_reports.root_response_replay import RootResponseReplay
from game_market_intel.research_reports.root_wait_budget import (
    ROOT_AFTER_SYNTHESIS_SECONDS,
    ROOT_EXTRACTION_SECONDS,
    ROOT_OPERATION_SECONDS,
    ROOT_SYNTHESIS_HEADROOM_SECONDS,
    ROOT_SYNTHESIS_SECONDS,
    RootExecutionWindow,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail


class RootCostClient(CostBoundOpenAIClient):
    """Only a verified reservation may select longer root waits.

    The service binds its existing cancellation guard once, before any model
    work. Recreating an adapter never renews the original running permit clock.
    """

    def __init__(
        self,
        client: OpenAIClient,
        admission: ModelCostAdmission,
        operation: ResearchCostOperation,
        *,
        on_settlement: Callable[[CostStage, dict[str, Any], int], None] | None = None,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
    ) -> None:
        if operation.root_window is None:
            raise ResearchCostUnavailable()
        self.window = operation.root_window
        self._check: Callable[[], None] | None = None
        self._next_role = 0
        self._replay: RootResponseReplay | None = None
        self._observations: dict[CostStage, ModelExecutionObservation] = {}
        self.last_boundary = "before_extraction"
        now = datetime.now(UTC)
        if now < self.window.started_at:
            raise ResearchCostUnavailable()
        remaining = (self.window.deadline_at - now).total_seconds()
        super().__init__(
            client,
            admission,
            operation,
            on_settlement=on_settlement,
            on_response=on_response,
            execution_deadline=time.monotonic() + remaining,
        )

    def bind_execution(
        self,
        window: RootExecutionWindow,
        check: Callable[[], None],
        *,
        replay: RootResponseReplay | None = None,
    ) -> None:
        if replay is not None and replay.window != window:
            raise ResearchCostUnavailable()
        if window != self.window or self._check is not None or not callable(check):
            raise ResearchCostUnavailable()
        self._check, self._replay = check, replay
        self._check_observation()

    def recover_extraction(
        self,
        command: StoredProductCommand,
        saved: StoredRootExtraction,
        *,
        require_source_authority: Callable[[], None],
        parent: OwnedAutomaticReportDetail | None = None,
    ) -> JointExtractionContent:
        if self._replay is None or self._next_role != 0:
            raise ResearchCostUnavailable()
        lease = self._replay.leases[0]
        observed = saved.observation
        if saved.window != self.window or (observed.binding, observed.response_id) != (
            lease.binding,
            lease.response_id,
        ):
            raise ResearchCostUnavailable()
        material = saved.material
        self._check_observation()
        command.require_identity_current(datetime.now(UTC))
        descriptor, eligible = material.resolve(
            command,
            deadline=self.window.deadline_at,
            owner=self.window.owner_user_id,
            parent=parent,
        )
        self._observations["extraction"] = observed
        # The replay client compares the regenerated provider hash (including
        # the response schema) to the original binding before any lookup.
        parsed = extract_joint_facts(
            descriptor,
            eligible,
            {"high": material.critic_high, "low": material.critic_low},
            material.outcomes,
            client=self,
            model=self._operation.policy.model,
            before_stage=require_source_authority,
        )
        require_source_authority()
        return parsed

    def recover_publication(
        self,
        command: StoredProductCommand,
        saved: StoredRootExtraction,
        *,
        parent: OwnedAutomaticReportDetail | None,
        synthetic_sources: bool,
        require_source_authority: Callable[[], None],
    ) -> JointReportExport:
        replay = self._replay
        if replay is None or self._next_role != 0 or saved.window != self.window:
            raise ResearchCostUnavailable()
        observations = (
            (saved.observation,)
            if saved.funded_handoff and saved.synthesis_observation is None
            else (saved.observation, saved.synthesis_observation)
        )
        if len(replay.leases) != len(observations):
            raise ResearchCostUnavailable()
        for lease, observed in zip(replay.leases, observations, strict=True):
            if (
                observed is None
                or (
                    observed.status != "completed"
                    and not (
                        saved.funded_handoff
                        and lease.binding.stage == "extraction"
                        and observed.status in {"queued", "in_progress"}
                    )
                )
                or (observed.binding, observed.response_id)
                != (lease.binding, lease.response_id)
                or lease.policy != self._operation.policy
            ):
                raise ResearchCostUnavailable()
            self._observations[lease.binding.stage] = observed
        self._check_observation()
        now = datetime.now(UTC)
        command.require_identity_current(now)
        require_source_authority()
        if not saved.funded_handoff:
            replay.require_settled(now)
        descriptor, sources = saved.material.resolve_publication(
            command,
            owner=self.window.owner_user_id,
            parent=parent,
            synthetic=synthetic_sources,
            deadline=self.window.deadline_at,
        )
        report = synthesize_joint(
            descriptor,
            sources,
            saved.material.outcomes,
            run_id=self.window.operation_id,
            generated_at=now,
            client=self,
            model=self._operation.policy.model,
            provider="mock" if synthetic_sources else "openai",
            before_stage=require_source_authority,
        )
        self._check_observation()
        require_source_authority()
        return report

    @property
    def _operation_seconds(self) -> float:
        return ROOT_OPERATION_SECONDS

    def _response_wait_limits(self, stage: CostStage) -> ModelResponseWaitLimits:
        if stage == "extraction":
            observation = ROOT_EXTRACTION_SECONDS
            protected = ROOT_SYNTHESIS_HEADROOM_SECONDS
            minimum = MODEL_DISPATCH_MINIMUM_SECONDS + protected
        elif stage == "synthesis":
            observation = ROOT_SYNTHESIS_SECONDS
            protected = ROOT_AFTER_SYNTHESIS_SECONDS
            minimum = observation + protected
        else:
            raise ResearchCostUnavailable()
        return ModelResponseWaitLimits(
            observation_seconds=observation,
            protected_after_seconds=protected,
            minimum_dispatch_seconds=minimum,
            maximum_polls=int(observation / MODEL_POLL_SECONDS) + 15,
        )

    def _check_observation(self) -> None:
        if self._check is None or time.monotonic() >= self._deadline:
            raise ResearchCostUnavailable()
        self._check()

    def _parse_settled_result(
        self, raw: dict[str, Any], text_format: type[BaseModel]
    ) -> OpenAIParsedResponse:
        # Cancellation must not erase usage already returned by the provider.
        self._check_observation()
        role = self._stage(text_format)
        self.last_boundary = f"{role}_schema_validation"
        result = super()._parse_settled_result(raw, text_format)
        self.last_boundary = f"{role}_schema_accepted"
        return result

    def _parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> OpenAIParsedResponse:
        self._check_observation()
        formats = (JointExtractionContent, JointSynthesisContent)
        if self._next_role >= len(formats) or not issubclass(
            text_format, formats[self._next_role]
        ):
            raise ResearchCostUnavailable()
        self._next_role += 1
        stage = self._stage(text_format)
        self.last_boundary = f"{stage}_requested"
        if self._replay is not None and any(
            lease.binding.stage == stage for lease in self._replay.leases
        ):
            _, binding = self._bound_request(
                model=model,
                instructions=instructions,
                input=input,
                text_format=text_format,
                store=store,
            )
            raw = self._replay.read(
                binding,
                self._operation.policy,
                clock=lambda: datetime.now(UTC),
                check=self._check_observation,
                observed=self._observations.get(stage),
            )
            return self._parse_settled_result(raw, text_format)
        return super()._parse(
            model=model,
            instructions=instructions,
            input=input,
            text_format=text_format,
            store=store,
        )
