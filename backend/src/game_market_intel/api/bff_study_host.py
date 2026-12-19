"""Protected study adapter. The ordinary product never calls this service."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar, copy_context
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from openai import OpenAI

from game_market_intel.api.bff_study_config import Deployment
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services.experiment_bridge import Factory
from game_market_intel.services.experiment_control import Command, Control, View
from game_market_intel.services.experiment_deployment import Identity, Runtime, Study
from game_market_intel.services.experiment_permissions import REQUIRED
from game_market_intel.services.experiment_transmission import Responses
from game_market_intel.services.joint_game_evidence import JointCollectorResources

PROFILE = "gml-security-v127-source-checkpoints"
LOOKUP_PROFILE = "gml-security-v128-application-lookup"
PROVIDER_PROFILE = "gml-security-v129-provider-turns"
SEARCH_PROFILE = "gml-security-v130-search-observation"
PRODUCT_PROFILE = "gml-security-v131-product-observation"
STANDING_PROFILE = "gml-security-v132-provider-intervals"
DISPOSITION_PROFILE = "gml-security-v133-provider-disposition"
INTAKE_PROFILE = "gml-security-v134-provider-intake"
CONTINUATION_PROFILE = "gml-security-v135-study-continuation"
CITED_PROFILE = "gml-security-v136-cited-custody"
_CHECKS: ContextVar[ThreadPoolExecutor | None] = ContextVar(
    "study_password_checks", default=None
)


def _study_checks(action: str) -> ExitStack:
    """Preserve immutable source exceptions while joining the password worker."""
    stack = ExitStack()
    if action in {"advance", "inventory"}:
        pool = stack.enter_context(
            ThreadPoolExecutor(max_workers=1, thread_name_prefix="study-check")
        )
        stack.callback(_CHECKS.reset, _CHECKS.set(pool))
    return stack


def study_revalidation(check: Callable[[UUID], None]) -> Callable[[UUID], None]:
    """Join each synchronous password check before the supervisor can proceed."""

    def validate(owner: UUID) -> None:
        pool = _CHECKS.get()
        if pool is None:
            return check(owner)
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return check(owner)
        # The gateway owns a separate Runner. Preserve this call's exact session
        # and deadline, without propagating the executor into its own worker.
        context = copy_context()
        context.run(_CHECKS.set, None)
        pool.submit(context.run, check, owner).result()

    return validate


@dataclass(frozen=True, repr=False)
class Host:
    config: Deployment
    trial: UUID
    factory: Factory
    clock: Callable[[], datetime]
    resources: JointCollectorResources
    client: Callable[[], OpenAIClient]
    control: Control = field(default_factory=Control, init=False)

    @contextmanager
    def _open(self) -> Iterator[Responses]:
        client = self.client()
        try:
            if not isinstance(client, OpenAI) or client.max_retries != 0:
                raise PermissionError("Unapproved model transport.")
            yield Responses(client)
        finally:
            close = getattr(client, "close", None)
            if not callable(close):
                raise RuntimeError("Cannot close model transport.")
            close()

    def bind(
        self,
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> Study:
        config = self.config
        if (
            not owner.int
            or not session.int
            or not self.trial.int
            or cancelled()
            or self.resources.synthetic
            or self.resources.transport_factory is not None
        ):
            raise PermissionError("No protected study.")

        def identity() -> Identity:
            authorize()
            return Identity(owner, session, self.trial, config.release)

        runtime = Runtime(
            identity,
            lambda: None if cancelled() else config.pin,
            None,
            self.factory,
            calibrated_cost_policy(),
            self.clock,
            False,
        )
        return runtime.bind(config.manifest, config.registration)

    def handle(
        self,
        command: Command,
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> dict[str, object]:
        study = self.bind(owner, session, authorize, cancelled)
        with _study_checks(command.action):
            result = self.control.execute(
                study, command, resources=self.resources, client=self._open
            )
        authorize()
        if cancelled():
            raise PermissionError("Request disconnected.")
        if isinstance(result, View):
            progress: dict[str, object] = dict(
                status=result.phase,
                lane=result.lane,
                ticket=str(result.ticket) if result.ticket else None,
                cursor=result.cursor,
                head=result.head,
                contacts=result.contacts,
            )
            if result.phase == "complete":
                progress["subjects"] = len(study.bridge.registration.targets)
            return progress
        return {"status": result}


def host_if_adopted(
    config: Deployment | None,
    *,
    profiles: set[str],
    trial: UUID,
    factory: Factory,
    clock: Callable[[], datetime],
    resources: JointCollectorResources,
    client: Callable[[], OpenAIClient],
) -> Host | None:
    if (
        profiles
        not in (
            {PROFILE},
            {LOOKUP_PROFILE},
            {PROVIDER_PROFILE},
            {SEARCH_PROFILE},
            {PRODUCT_PROFILE},
            {STANDING_PROFILE},
            {DISPOSITION_PROFILE},
            {INTAKE_PROFILE},
            {CONTINUATION_PROFILE},
            {CITED_PROFILE},
        )
        or config is None
        or not trial.int
        or resources.synthetic
        or resources.transport_factory is not None
        or resources.configured_streams != REQUIRED
        or resources.igdb_credentials is None
        or resources.itad_key is None
    ):
        return None
    return Host(config, trial, factory, clock, resources, client)
