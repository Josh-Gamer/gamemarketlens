"""Run a fixed blinded case or the next node of the authorized paired study."""

import hashlib
from typing import Literal
from uuid import UUID

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.responses import JSONResponse, Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy import (
    ReportAuthorizationResponse,
    authorize_strategy,
    strategy_failure,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
)
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256


class StudyCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ordinal: str = Field(pattern=r"^(?:[0-9]|[1-8][0-9]|9[0-3])$")
    experiment: Literal["paired", "followup"] | None = None
    confirmation: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    )


async def quality_study_request(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    length: int | None,
) -> Response:
    body = await common.bounded_body(
        request,
        length,
        mutation=True,
        fields=frozenset({"ordinal", "confirmation", "experiment"}),
    )
    try:
        command = StudyCommand.model_validate(body)
        first, last = {None: (1, 17), "paired": (1, 22), "followup": (0, 93)}[
            command.experiment
        ]
        if not first <= int(command.ordinal) <= last or (
            command.ordinal == "0" and command.confirmation
        ):
            raise common.RejectedRequest()
    except ValidationError:
        raise common.RejectedRequest() from None

    def execute() -> Response:
        from game_market_intel.api.bff_report_history_http import safe_report_error

        try:
            context = authorize_strategy(runtime, metadata, execute=True, activity=True)
            if isinstance(context, Response):
                return context
            strategy = runtime.strategy
            if strategy is None or (
                command.experiment == "followup"
                and (
                    (int(command.ordinal) >= 11 and not strategy.saved_quality_study)
                    or (
                        int(command.ordinal) >= 19 and not strategy.reader_quality_study
                    )
                    or (int(command.ordinal) >= 22 and not strategy.reader_row_study)
                    or (int(command.ordinal) >= 24 and not strategy.second_game_study)
                    or (
                        int(command.ordinal) >= 34 and not strategy.corrected_game_study
                    )
                    or (int(command.ordinal) >= 38 and not strategy.factorio_study)
                    or (int(command.ordinal) >= 49 and not strategy.hollow_knight_study)
                    or (int(command.ordinal) >= 60 and not strategy.language_finals)
                    or (int(command.ordinal) >= 64 and not strategy.final_repair)
                    or (int(command.ordinal) >= 68 and not strategy.traditional_final)
                    or (int(command.ordinal) >= 70 and not strategy.simplified_repair)
                    or (int(command.ordinal) >= 72 and not strategy.traditional_repair)
                    or (int(command.ordinal) >= 73 and not strategy.cohort_study)
                )
            ):
                return safe_report_error(403, "forbidden")
            service = (
                strategy.paired_followup
                if command.experiment == "followup"
                else strategy.paired_report
                if command.experiment == "paired"
                else strategy.quality_study
            )
            if (
                service is None
                or hashlib.sha256(str(context.user_id).encode()).hexdigest()
                != OWNER_SHA256
            ):
                return safe_report_error(403, "forbidden")

            def authorize() -> None:
                fresh = authorize_strategy(
                    runtime, metadata, execute=True, activity=False
                )
                if isinstance(fresh, Response):
                    raise ReportAuthorizationResponse(fresh)
                if (
                    fresh.user_id != context.user_id
                    or fresh.session_id != context.session_id
                    or fresh.credential_digest != context.credential_digest
                    or fresh.policy_version != context.policy_version
                ):
                    raise SessionAuthorizationRequired()

            result = service.run(
                context.user_id,
                int(command.ordinal),
                UUID(command.confirmation) if command.confirmation else None,
                authorize,
            )
            return JSONResponse(
                {"data": result, "errors": [], "warnings": []},
                headers=dict(common.SECURITY_HEADERS),
            )
        except Exception as error:
            return strategy_failure(error)

    return await common.await_worker(execute)
