"""Run a fixed blinded case or the next node of the authorized paired study."""

import hashlib
from threading import Event
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.responses import JSONResponse, Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_research_observation import (
    BffResearchObservation,
    ReplyInterrupted,
    StudyReplyLost,
)
from game_market_intel.api.bff_strategy import (
    ReportAuthorizationResponse,
    authorize_strategy,
    strategy_failure,
)
from game_market_intel.api.bff_study_reading import (
    ReadingCommand,
    deliver_single_pdf,
    study_reading,
)
from game_market_intel.api.request_diagnostics import refusal, request_reference
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
)
from game_market_intel.research_reports.quality_pair import (
    attribution_finals,
    factorio_comparison,
    factorio_synthesis_finals,
    literal_feedback,
    qualified_feedback,
    save_feedback_final,
    valley_passage_repair,
)
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256
from game_market_intel.services import experiment_request_trace as trace
from game_market_intel.services.experiment_control import Command as ControlledCommand
from game_market_intel.services.experiment_deployment import EnrollmentMismatch
from game_market_intel.services.experiment_publication import (
    Selection as StudySelection,
)
from game_market_intel.services.experiment_timing import monitor
from game_market_intel.services.paired_followup_study import PairedFollowupStudy

_OBSERVATION = BffResearchObservation()


class LocateComparison(BaseModel):
    """Find the current account's accepted collection after a page reload."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    experiment: Literal["controlled-pair-v1"]
    action: Literal["locate"]


class StudyCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ordinal: str = Field(
        pattern=r"^(?:[0-9]|[1-9][0-9]|100|11[1-9]|12[0-9]|13[0-9]|14[0-9]|15[0-57-9]|16[0-9]|17[0-26-9]|1[89][0-9]|20[0-9]|21[0-9]|2[23][0-9]|2[4567][0-9]|28[0-6])$"
    )
    wording: str | None = Field(default=None, min_length=1, max_length=512)
    experiment: Literal["paired", "followup"] | None = None
    confirmation: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    )


class QuoteConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    confirmation: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    )


class ReturnedQuoteCommand(QuoteConfirmation):
    experiment: Literal["returned_quotes"]
    ordinal: Literal["0", "106", "107", "108", "110"]


class QuoteCommand(QuoteConfirmation):
    experiment: Literal["valley_quotes"]
    ordinal: Literal["0", "100", "101", "102", "103", "104", "105"]
    passages: dict[
        str,
        dict[
            Literal["en", "zh-CN", "zh-TW"],
            Annotated[str, Field(min_length=1, max_length=4000)],
        ],
    ] = Field(min_length=3, max_length=3)


def _wording(ordinal: int, text: str) -> dict[str, str]:
    if ordinal in (
        qualified_feedback.FINAL.node.ordinal,
        qualified_feedback.PREVIEW,
        literal_feedback.FINAL.node.ordinal,
        literal_feedback.PREVIEW,
    ):
        return qualified_feedback.approved_wording(text)
    if ordinal in (save_feedback_final.FINAL.node.ordinal, save_feedback_final.PREVIEW):
        return save_feedback_final.approved_wording(text)
    return attribution_finals.approved_wording(ordinal, text)


type _Instruction = (
    ReadingCommand
    | StudyCommand
    | ControlledCommand
    | StudySelection
    | LocateComparison
)


async def _study_command(request: Request, length: int | None) -> _Instruction:
    body = await common.bounded_body(
        request,
        length,
        mutation=True,
        fields=frozenset(
            {
                "ordinal",
                "confirmation",
                "experiment",
                "view",
                "arm",
                "language",
                "edition_sha256",
                "redelivery",
                "wording",
                "action",
                "registration",
                "lane",
                "permission",
                "ticket",
                "expected",
            }
        ),
        true_field="redelivery",
        longer_field="wording",
    )
    try:
        if body.get("experiment") == "controlled-pair-v1":
            if "view" in body:
                return StudySelection.model_validate(body)
            if body.get("action") == "locate":
                return LocateComparison.model_validate(body)
            return ControlledCommand.model_validate(body)
        command: ReadingCommand | StudyCommand
        if "view" in body:
            command = ReadingCommand.model_validate(body)
        else:
            command = StudyCommand.model_validate(body)
            first, last = {None: (1, 17), "paired": (1, 22), "followup": (0, 286)}[
                command.experiment
            ]
            if not first <= int(command.ordinal) <= last or (
                command.ordinal
                in {
                    "0",
                    "100",
                    "115",
                    "116",
                    "117",
                    "118",
                    "123",
                    "124",
                    "125",
                    "126",
                    "145",
                    "146",
                    "147",
                    "151",
                    "152",
                    "153",
                    "155",
                    "169",
                    "170",
                    "172",
                    "179",
                    "180",
                    "181",
                    "182",
                    "183",
                    "184",
                    "187",
                    "188",
                    "189",
                    "190",
                    "192",
                    "194",
                    "209",
                    "210",
                    "219",
                    "220",
                    "221",
                    "222",
                    "227",
                    "228",
                    "247",
                    "248",
                    "251",
                    "254",
                    "257",
                    "260",
                    "261",
                    "286",
                }
                and command.confirmation
            ):
                raise common.RejectedRequest()
        comparison = 185 <= int(command.ordinal or 0) <= 190
        needs_wording = (
            comparison
            or 148 <= int(command.ordinal or 0) <= 155
            or command.ordinal
            in (
                "171",
                "172",
                "191",
                "192",
                "193",
                "194",
            )
        )
        if needs_wording != ("wording" in command.model_fields_set):
            raise common.RejectedRequest()
        if "wording" in command.model_fields_set:
            if comparison:
                language = "zh-CN" if int(command.ordinal or 0) % 2 else "zh-TW"
                if (
                    hashlib.sha256((command.wording or "").encode()).hexdigest()
                    != factorio_comparison.WORDING[language][0]
                ):
                    raise common.RejectedRequest()
            elif command.ordinal in ("171", "172"):
                valley_passage_repair.wordings("zh-CN", command.wording or "")
            elif command.ordinal is not None:
                _wording(int(command.ordinal), command.wording or "")
            else:
                raise common.RejectedRequest()
    except ValueError:
        raise common.RejectedRequest() from None

    return command


async def quality_study_request(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    length: int | None,
    *,
    valley_quotes: bool = False,
) -> Response:
    command: (
        ReadingCommand
        | StudyCommand
        | QuoteCommand
        | ReturnedQuoteCommand
        | ControlledCommand
        | LocateComparison
        | StudySelection
    )
    if valley_quotes:
        from game_market_intel.api.bff_research_http_common import (
            read_body,
            validate_json_object,
        )
        from game_market_intel.research_reports.model_recovery import canonical_sha256
        from game_market_intel.research_reports.quality_pair import (
            valley_quote_readings,
        )

        raw = await read_body(request, length, limit=32_768)
        try:
            body = validate_json_object(raw)
            if body.get("experiment") == "returned_quotes":
                command = ReturnedQuoteCommand.model_validate(body)
            else:
                command = QuoteCommand.model_validate(body)
                if (
                    canonical_sha256(command.passages)
                    != valley_quote_readings.READER_MATERIAL_SHA256
                ):
                    raise common.RejectedRequest()
            if command.ordinal == "0" and command.confirmation is not None:
                raise common.RejectedRequest()
        except ValidationError:
            raise common.RejectedRequest() from None
    else:
        command = await _study_command(request, length)
    delivery_id: str | None = None
    if isinstance(command, ReadingCommand) and command.view == "redelivery_pdf_only":
        headers, _ = common.raw_headers(request)
        label = headers.get(b"x-gml-request-id", "")
        try:
            parsed_id = UUID(label)
            if parsed_id.version != 4 or str(parsed_id) != label:
                raise ValueError
        except ValueError:
            raise common.RejectedRequest() from None
        delivery_id = label
    cancelled = Event()

    def execute() -> Response:
        from game_market_intel.api.bff_report_history_http import safe_report_error

        try:
            automatic = isinstance(command, LocateComparison) or (
                isinstance(command, ControlledCommand)
                and command.action in {"progress", "read"}
            )
            if isinstance(command, ControlledCommand) and command.action == "resume":
                trace.fail("binding")
                return safe_report_error(403, "forbidden")
            with trace.step("identity"):
                context = authorize_strategy(
                    runtime, metadata, execute=True, activity=not automatic
                )
                if isinstance(context, Response):
                    trace.fail("identity")
                    return context
            if isinstance(
                command, (ControlledCommand, StudySelection, LocateComparison)
            ):
                trace.limit(context.idle_expires_at, context.absolute_expires_at)
            strategy = runtime.strategy
            if strategy is None:
                trace.fail("binding")
                return safe_report_error(403, "forbidden")

            def authorize() -> None:
                with trace.step("authorization"):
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

            if isinstance(
                command, (ControlledCommand, StudySelection, LocateComparison)
            ):
                host = strategy.controlled_study
                if host is None:
                    trace.fail("binding")
                    return safe_report_error(403, "forbidden")
                try:
                    if isinstance(command, StudySelection):
                        from game_market_intel.api.bff_study_publication import deliver
                        from game_market_intel.api.bff_study_release import (
                            Reconciliation,
                        )

                        if isinstance(host, Reconciliation):
                            raise PermissionError("No study delivery.")
                        study_session = host.bind(
                            context.user_id,
                            context.session_id,
                            authorize,
                            cancelled.is_set,
                        )
                        return deliver(
                            runtime,
                            study_session,
                            command,
                            authorize,
                            cancelled,
                            min(context.idle_expires_at, context.absolute_expires_at),
                        )
                    with monitor(_OBSERVATION.study_timing, **request_reference()):
                        from game_market_intel.api.bff_study_collection import (
                            AdvanceConnection,
                        )
                        from game_market_intel.api.bff_study_host import Host

                        if isinstance(command, LocateComparison):
                            if not isinstance(host, Host):
                                trace.fail("binding")
                                return safe_report_error(403, "forbidden")
                            located = host.locate(
                                context.user_id,
                                context.session_id,
                                authorize,
                                cancelled.is_set,
                            )
                            if type(located) is dict:
                                trace.located(located.get("found"))
                            return JSONResponse(
                                {"data": located, "errors": [], "warnings": []},
                                headers=dict(common.SECURITY_HEADERS),
                            )
                        progress = host.handle(
                            command,
                            context.user_id,
                            context.session_id,
                            authorize,
                            AdvanceConnection(cancelled.is_set, host.clock)
                            if isinstance(host, Host) and command.action == "advance"
                            else cancelled.is_set,
                        )
                except (SessionAuthorizationRequired, ReportAuthorizationResponse):
                    raise
                except Exception as error:
                    if isinstance(error, (ReplyInterrupted, StudyReplyLost)):
                        trace.fail("reply", error)
                    else:
                        trace.fail("operation", error)
                    if isinstance(error, EnrollmentMismatch):
                        return refusal(
                            safe_report_error(403, "forbidden"), "enrollment_mismatch"
                        )
                    if isinstance(error, PermissionError):
                        from game_market_intel.api.bff_study_collection import (
                            ComparisonNotReady,
                        )

                        if isinstance(error, ComparisonNotReady):
                            return refusal(
                                safe_report_error(403, "forbidden"),
                                "comparison_not_ready",
                            )
                        return safe_report_error(403, "forbidden")
                    return refusal(
                        safe_report_error(503, "service_unavailable"),
                        "execution_unconfirmed",
                    )
                return JSONResponse(
                    {"data": progress, "errors": [], "warnings": []},
                    headers=dict(common.SECURITY_HEADERS),
                )

            if (
                hashlib.sha256(str(context.user_id).encode()).hexdigest()
                != OWNER_SHA256
            ):
                return safe_report_error(403, "forbidden")
            if isinstance(command, ReadingCommand) and command.ordinal is not None:
                from game_market_intel.api import bff_scoped_reading

                if not strategy.scoped_reading or not isinstance(
                    strategy.paired_followup, PairedFollowupStudy
                ):
                    return safe_report_error(403, "forbidden")
                if (
                    (
                        int(command.ordinal) in valley_passage_repair.READINGS
                        and not strategy.valley_passage_repair
                    )
                    or command.confirmation is None
                    or (int(command.ordinal) >= 119 and not strategy.remaining_finals)
                    or (int(command.ordinal) >= 127 and not strategy.first_editions)
                    or (int(command.ordinal) >= 148 and not strategy.attribution_finals)
                    or (int(command.ordinal) >= 154 and not strategy.save_feedback)
                    or (int(command.ordinal) >= 157 and not strategy.remaining_editions)
                    or (int(command.ordinal) >= 195 and not strategy.blind_editions)
                    or (int(command.ordinal) >= 211 and not strategy.after_final)
                    or (int(command.ordinal) >= 223 and not strategy.edition_scope)
                    or (int(command.ordinal) >= 229 and not strategy.prepublication)
                    or (
                        int(command.ordinal) >= 249
                        and not strategy.saved_reading_amendment
                    )
                    or (
                        int(command.ordinal) >= 252
                        and not strategy.reading_continuation
                    )
                    or (int(command.ordinal) >= 255 and not strategy.verified_reading)
                    or (int(command.ordinal) >= 258 and not strategy.reading_recovery)
                ):
                    raise common.RejectedRequest()
                if int(command.ordinal) >= 261 and not strategy.coverage_editions:
                    return safe_report_error(403, "forbidden")
                return bff_scoped_reading.deliver(
                    runtime,
                    strategy.paired_followup,
                    context.user_id,
                    context.session_id,
                    UUID(command.confirmation),
                    int(command.ordinal),
                    command.arm,
                    command.language,
                    command.view == "pdf",
                    command.edition_sha256,
                    authorize,
                    min(context.idle_expires_at, context.absolute_expires_at),
                    _wording(int(command.ordinal), command.wording)
                    if command.wording
                    else None,
                )
            if isinstance(command, ReadingCommand):
                if (
                    not strategy.valley_review
                    or (command.redelivery and not strategy.valley_redelivery)
                    or (delivery_id is not None and not strategy.valley_pdf_delivery)
                    or not isinstance(strategy.paired_followup, PairedFollowupStudy)
                ):
                    return safe_report_error(403, "forbidden")
                deadline = min(context.idle_expires_at, context.absolute_expires_at)
                if delivery_id is not None:
                    return deliver_single_pdf(
                        runtime,
                        strategy.paired_followup,
                        context.user_id,
                        context.session_id,
                        delivery_id,
                        command,
                        authorize,
                        deadline,
                    )
                return study_reading(
                    runtime,
                    strategy.paired_followup,
                    context.user_id,
                    command,
                    authorize,
                    cancelled,
                    session_deadline=deadline,
                )
            if isinstance(command, (QuoteCommand, ReturnedQuoteCommand)):
                study = strategy.paired_followup
                if not isinstance(study, PairedFollowupStudy):
                    return safe_report_error(403, "forbidden")
                ticket = UUID(command.confirmation) if command.confirmation else None
                if isinstance(command, ReturnedQuoteCommand):
                    from game_market_intel.services.valley_returned_study import (
                        run_returned,
                    )

                    if not strategy.returned_quotes:
                        return safe_report_error(403, "forbidden")
                    data = run_returned(
                        study, context.user_id, int(command.ordinal), ticket, authorize
                    )
                else:
                    from game_market_intel.services.valley_quote_study import run_quotes

                    if not strategy.valley_quotes:
                        return safe_report_error(403, "forbidden")
                    data = run_quotes(
                        study,
                        context.user_id,
                        int(command.ordinal),
                        ticket,
                        command.passages,
                        authorize,
                    )
                return JSONResponse(
                    {"data": data, "errors": [], "warnings": []},
                    headers=dict(common.SECURITY_HEADERS),
                )
            if command.experiment == "followup" and (
                (int(command.ordinal) >= 11 and not strategy.saved_quality_study)
                or (int(command.ordinal) >= 19 and not strategy.reader_quality_study)
                or (int(command.ordinal) >= 22 and not strategy.reader_row_study)
                or (int(command.ordinal) >= 24 and not strategy.second_game_study)
                or (int(command.ordinal) >= 34 and not strategy.corrected_game_study)
                or (int(command.ordinal) >= 38 and not strategy.factorio_study)
                or (int(command.ordinal) >= 49 and not strategy.hollow_knight_study)
                or (int(command.ordinal) >= 60 and not strategy.language_finals)
                or (int(command.ordinal) >= 64 and not strategy.final_repair)
                or (int(command.ordinal) >= 68 and not strategy.traditional_final)
                or (int(command.ordinal) >= 70 and not strategy.simplified_repair)
                or (int(command.ordinal) >= 72 and not strategy.traditional_repair)
                or (int(command.ordinal) >= 73 and not strategy.cohort_study)
                or (int(command.ordinal) >= 94 and not strategy.valley_review)
                or (int(command.ordinal) >= 111 and not strategy.scoped_finals)
                or (int(command.ordinal) >= 119 and not strategy.remaining_finals)
                or (int(command.ordinal) >= 127 and not strategy.first_editions)
                or (int(command.ordinal) >= 148 and not strategy.attribution_finals)
                or (int(command.ordinal) >= 154 and not strategy.save_feedback)
                or (int(command.ordinal) >= 157 and not strategy.remaining_editions)
                or (int(command.ordinal) >= 195 and not strategy.blind_editions)
                or (int(command.ordinal) >= 211 and not strategy.after_final)
                or (int(command.ordinal) >= 223 and not strategy.edition_scope)
                or (int(command.ordinal) >= 229 and not strategy.prepublication)
                or (
                    int(command.ordinal) >= 249 and not strategy.saved_reading_amendment
                )
                or (int(command.ordinal) >= 252 and not strategy.reading_continuation)
                or (int(command.ordinal) >= 255 and not strategy.verified_reading)
                or (int(command.ordinal) >= 258 and not strategy.reading_recovery)
                or (int(command.ordinal) >= 261 and not strategy.coverage_editions)
            ):
                return safe_report_error(403, "forbidden")
            service = (
                strategy.paired_followup
                if command.experiment == "followup"
                else strategy.paired_report
                if command.experiment == "paired"
                else strategy.quality_study
            )
            if service is None:
                return safe_report_error(403, "forbidden")

            ticket = UUID(command.confirmation) if command.confirmation else None
            ordinal = int(command.ordinal)
            if 176 <= ordinal <= 190:
                from game_market_intel.services.factorio_synthesis_finals import (
                    inspect_final,
                )
                from game_market_intel.services.factorio_synthesis_finals import (
                    run as run_synthesis_final,
                )

                if not strategy.factorio_synthesis or not isinstance(
                    service, PairedFollowupStudy
                ):
                    return safe_report_error(403, "forbidden")
                successor = ordinal >= 185
                if successor and not strategy.factorio_comparison:
                    return safe_report_error(403, "forbidden")
                final = (
                    factorio_comparison.FINALS[185 + (ordinal - 185) % 2]
                    if successor
                    else factorio_synthesis_finals.FINALS[176 + (ordinal - 176) % 3]
                )
                if ordinal == final.node.ordinal:
                    result = run_synthesis_final(
                        service,
                        context.user_id,
                        final,
                        ticket,
                        authorize,
                        command.wording or "",
                    )
                else:
                    result = inspect_final(
                        service,
                        context.user_id,
                        final,
                        authorize,
                        settled=ordinal >= (189 if successor else 182),
                        rationale=command.wording or "",
                    )
            elif ordinal in (171, 172):
                from game_market_intel.services.valley_passage_repair import run_farm

                if not strategy.valley_passage_repair or not isinstance(
                    service, PairedFollowupStudy
                ):
                    return safe_report_error(403, "forbidden")
                result = run_farm(
                    service,
                    context.user_id,
                    ordinal,
                    ticket,
                    command.wording or "",
                    authorize,
                )
            elif command.wording is not None:
                from game_market_intel.services.scoped_final_study import run_scoped

                if ordinal in (193, 194) and not strategy.literal_feedback:
                    return safe_report_error(403, "forbidden")
                if ordinal in (191, 192) and not strategy.qualified_feedback:
                    return safe_report_error(403, "forbidden")

                if not isinstance(service, PairedFollowupStudy):
                    return safe_report_error(403, "forbidden")
                result = run_scoped(
                    service,
                    context.user_id,
                    literal_feedback.FINAL.node.ordinal
                    if ordinal == literal_feedback.PREVIEW
                    else qualified_feedback.FINAL.node.ordinal
                    if ordinal == qualified_feedback.PREVIEW
                    else save_feedback_final.FINAL.node.ordinal
                    if ordinal == save_feedback_final.PREVIEW
                    else attribution_finals.PREVIEWS.get(ordinal, ordinal),
                    ticket,
                    authorize,
                    preview=ordinal
                    in (
                        save_feedback_final.PREVIEW,
                        qualified_feedback.PREVIEW,
                        literal_feedback.PREVIEW,
                    )
                    or ordinal in attribution_finals.PREVIEWS,
                    wording=_wording(ordinal, command.wording),
                )
            else:
                result = service.run(context.user_id, ordinal, ticket, authorize)
            return JSONResponse(
                {"data": result, "errors": [], "warnings": []},
                headers=dict(common.SECURITY_HEADERS),
            )
        except Exception as error:
            trace.fail("operation", error)
            return strategy_failure(error)

    if isinstance(command, (ControlledCommand, StudySelection, LocateComparison)):
        action = "selection" if isinstance(command, StudySelection) else command.action
        return await common.await_connected_worker(
            request, cancelled, lambda: _OBSERVATION.study_request(action, execute)
        )
    if (
        isinstance(command, ReadingCommand)
        and delivery_id is None
        and not (command.ordinal is not None and command.view == "pdf")
    ):
        return await common.await_connected_worker(request, cancelled, execute)
    return await common.await_worker(execute)
