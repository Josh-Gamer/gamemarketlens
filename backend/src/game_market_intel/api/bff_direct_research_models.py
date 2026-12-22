"""Closed direct-research projections and pre-publication response budgets."""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    computed_field,
    model_validator,
)

from game_market_intel.api.bff_delivery_models import DeliveryConfirmed
from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.api.bff_native_binding_models import NativeBindingReview
from game_market_intel.api.bff_profile_models import ProfileReview
from game_market_intel.api.bff_purchase_models import PurchaseReview
from game_market_intel.api.bff_trial_models import TrialSearchData
from game_market_intel.api.igdb_steam_player_feedback_report import (
    LimitedBilingualPlayerFeedbackCoverage,
    SelectedIgdbSteamPlayerFeedbackResearchSources,
)
from game_market_intel.api.igdb_steam_store_report import limited_multi_source_coverage
from game_market_intel.api.research_report_examples import (
    MAX_RESEARCH_REPORT_API_RESPONSE_BYTES,
    projected_success_envelope_size,
)
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveData
from game_market_intel.research_reports.joint_access import JointSteamAccessRequired
from game_market_intel.research_reports.joint_contract import SourceOutcome
from game_market_intel.research_reports.joint_report import (
    JointReportExport,
    JointRunMetadata,
)
from game_market_intel.research_reports.models import (
    AutomaticResearchReportExport,
    ReportId,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportRunMetadata,
)
from game_market_intel.research_reports.selected_igdb_itad_export import (
    SelectedIgdbItadPriceSnapshotExport,
)
from game_market_intel.research_reports.selected_igdb_opencritic_export import (
    SelectedIgdbOpenCriticExport,
)
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    SelectedIgdbWikidataResearchReportJsonExport,
)
from game_market_intel.research_reports.steam_user_review_fact_filtering import (
    ALL_REVIEW_FACTS_FILTERED_WARNING,
    PARTIAL_FILTERING_WARNING,
)
from game_market_intel.services.available_itad_report import PARTIAL_PRICE_MESSAGES
from game_market_intel.services.joint_steam_supplement import (
    JointSupplementCancelled,
    JointSupplementPairing,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchSource,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchSources,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchSource,
)

MAX_GENERATION_RESPONSE_BYTES = 16_777_216
MAX_ERROR_RESPONSE_BYTES = 16_384
type DirectFamily = Literal[
    "igdb",
    "wikidata",
    "combined",
    "steam",
    "feedback",
    "igdb_itad_price_snapshot",
    "igdb_opencritic_critic_evidence",
    "joint_game_evidence",
]
type CaptureStatus = Literal[
    "saved",
    "save_unavailable",
    "commit_uncertain",
    "committed_response_unavailable",
    "conflict",
]
CAPTURE_STATUSES: tuple[CaptureStatus, ...] = (
    "saved",
    "save_unavailable",
    "commit_uncertain",
    "committed_response_unavailable",
    "conflict",
)


class _Closed(BaseModel):
    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", hide_input_in_errors=True
    )

    def __repr__(self) -> str:
        return type(self).__name__ + "()"

    def __str__(self) -> str:
        return repr(self)


class _ReportResult(_Closed):
    rendered_markdown: str = Field(min_length=1, max_length=1_048_576)
    json_export: AutomaticResearchReportExport
    run_metadata: AutomaticReportRunMetadata


class IgdbResult(_ReportResult):
    operation: Literal["research_report_igdb_game_profile_run"]
    research_source: SelectedIgdbResearchSource


class WikidataResult(_ReportResult):
    operation: Literal["research_report_wikidata_game_profile_run"]
    research_source: SelectedWikidataResearchSource


class CombinedResult(_Closed):
    operation: Literal["research_report_igdb_wikidata_game_profile_run"]
    rendered_markdown: str = Field(min_length=1, max_length=1_048_576)
    json_export: SelectedIgdbWikidataResearchReportJsonExport
    run_metadata: AutomaticReportRunMetadata


class SteamCoverage(_Closed):
    report_label: Literal["Limited multi-source research report"]
    source_count: Literal[2]
    collected_dimensions: tuple[str, ...]
    not_collected_dimensions: tuple[str, ...]
    independent_triangulation: Literal[False]

    @model_validator(mode="after")
    def exact_coverage(self) -> Self:
        if self.model_dump(mode="json") != limited_multi_source_coverage():
            raise ValueError("Report coverage is invalid.")
        return self


class SteamResult(_ReportResult):
    operation: Literal["research_report_igdb_steam_store_profile_run"]
    research_sources: SelectedIgdbSteamResearchSources
    coverage: SteamCoverage


class FeedbackResult(_ReportResult):
    operation: Literal["research_report_igdb_steam_store_player_feedback_run"]
    research_sources: SelectedIgdbSteamPlayerFeedbackResearchSources
    coverage: LimitedBilingualPlayerFeedbackCoverage


class BrowserHandoff(_Closed):
    method: Literal["webextension_active_tab"]
    capture_protocol: Literal["steam_store_browser_parser_capsule_v1"]
    explicit_user_action: Literal["send_current_steam_page"]
    user_completion_attestation: Literal["manual_provider_access_outside_gmi"]
    backend_fetched_accepted_page: Literal[False]
    challenge_automation_performed: Literal[False]
    cookie_or_account_state_imported: Literal[False]
    raw_capture_retained: Literal[False]


class SteamBrowserResult(_ReportResult):
    operation: Literal["research_report_igdb_steam_store_browser_page_run"]
    research_sources: SelectedIgdbSteamResearchSources
    coverage: SteamCoverage
    source_handoff: BrowserHandoff


class FeedbackBrowserResult(_ReportResult):
    operation: Literal[
        "research_report_igdb_steam_store_player_feedback_browser_page_run"
    ]
    research_sources: SelectedIgdbSteamPlayerFeedbackResearchSources
    coverage: LimitedBilingualPlayerFeedbackCoverage
    source_handoff: BrowserHandoff


type ReportFamily = DirectFamily | Literal["steam_browser", "feedback_browser"]


class ItadResult(_Closed):
    operation: Literal["research_report_igdb_itad_price_snapshot_run"]
    rendered_markdown: str = Field(min_length=1, max_length=1_048_576)
    json_export: SelectedIgdbItadPriceSnapshotExport
    run_metadata: AutomaticReportRunMetadata


class OpenCriticResult(_Closed):
    operation: Literal["research_report_igdb_opencritic_critic_evidence_run"]
    rendered_markdown: str = Field(min_length=1, max_length=1_048_576)
    json_export: SelectedIgdbOpenCriticExport
    run_metadata: AutomaticReportRunMetadata


class JointResult(_Closed):
    operation: Literal["research_report_joint_game_evidence_run"]
    rendered_markdown: str = Field(min_length=1, max_length=1_048_576)
    json_export: JointReportExport
    run_metadata: JointRunMetadata


class JointInsufficientData(_Closed):
    operation: Literal["research_report_joint_game_evidence_run"] = (
        "research_report_joint_game_evidence_run"
    )
    status: Literal["insufficient_evidence"] = "insufficient_evidence"
    outcomes: tuple[SourceOutcome, ...] = Field(min_length=6, max_length=6)
    provider_call_count: Literal[0] = 0


type DirectResult = Annotated[
    IgdbResult
    | JointResult
    | ItadResult
    | OpenCriticResult
    | WikidataResult
    | CombinedResult
    | SteamResult
    | FeedbackResult
    | SteamBrowserResult
    | FeedbackBrowserResult,
    Field(discriminator="operation"),
]
_RESULT: TypeAdapter[DirectResult] = TypeAdapter(DirectResult)
RESULT_MODELS: dict[ReportFamily, type[BaseModel]] = {
    "igdb": IgdbResult,
    "joint_game_evidence": JointResult,
    "igdb_itad_price_snapshot": ItadResult,
    "igdb_opencritic_critic_evidence": OpenCriticResult,
    "wikidata": WikidataResult,
    "combined": CombinedResult,
    "steam": SteamResult,
    "feedback": FeedbackResult,
    "steam_browser": SteamBrowserResult,
    "feedback_browser": FeedbackBrowserResult,
}


class HistoryCapture(_Closed):
    status: CaptureStatus
    report_id: ReportId
    detail_path: str | None

    @model_validator(mode="after")
    def exact_path(self) -> Self:
        expected = (
            "/api/v1/reports/" + self.report_id if self.status == "saved" else None
        )
        if self.detail_path != expected:
            raise ValueError("Report capture is invalid.")
        return self


type WarningCode = Literal[
    "partial_price_source",
    "identity_no_matches",
    "identity_partial",
    "identity_provider_failure_count",
    "identity_provider_unavailable_count",
    "cross_source_relation_unverified",
    "steam_review_item_contract_omission",
    "steam_review_pair_unavailable",
    "review_fact_trust_filtering",
    "save_unavailable",
    "commit_uncertain",
    "committed_response_unavailable",
    "conflict",
    "report_capacity_full",
]
CAPACITY_CONFLICT_MESSAGE = (
    "The report was generated, but was not saved because saved report capacity "
    "is full. Completed research usage still applies. Delete a saved report "
    "before creating another report."
)
_CAPTURE_MESSAGES = {
    "save_unavailable": (
        "The report was generated successfully, but saving was not confirmed."
    ),
    "commit_uncertain": (
        "The report was generated successfully. The save commit outcome is uncertain."
    ),
    "committed_response_unavailable": (
        "The report was generated successfully. Saving "
        "committed, but clean completion was unavailable."
    ),
    "conflict": (
        "The report was generated successfully, but saving encountered a conflict."
    ),
}
_SAFE_WARNINGS: dict[str, set[str]] = {
    "partial_price_source": set(PARTIAL_PRICE_MESSAGES.values()),
    "report_capacity_full": {CAPACITY_CONFLICT_MESSAGE},
    "identity_no_matches": {"No provider-neutral game identity matches are available."},
    "identity_partial": {"The result contains partial provider identity coverage."},
    "identity_provider_failure_count": {
        f"{n} provider identity attempt(s) failed or canceled." for n in (1, 2)
    },
    "identity_provider_unavailable_count": {
        f"{n} provider identity attempt(s) were unavailable." for n in (1, 2)
    },
    "cross_source_relation_unverified": {
        "The fresh cross-source relation could not be revalidated; "
        "source-local report coverage remains explicit."
    },
    "review_fact_trust_filtering": {
        PARTIAL_FILTERING_WARNING,
        ALL_REVIEW_FACTS_FILTERED_WARNING,
    },
    **{code: {message} for code, message in _CAPTURE_MESSAGES.items()},
}
_SAFE_WARNINGS["steam_review_item_contract_omission"] = {
    f"The {language} {polarity} Steam review stratum omitted {n} returned "
    f"{'item' if n == 1 else 'items'} because "
    f"{'its' if n == 1 else 'their'} language or recommendation polarity did not match "
    "the requested stratum. Only matching items remained eligible for projection."
    for language in ("English", "Simplified Chinese")
    for polarity in ("positive", "negative")
    for n in range(1, 21)
}
_SAFE_WARNINGS["steam_review_pair_unavailable"] = {
    f"The {language} Steam review pair was unavailable because its {polarity} stratum "
    f"{reason}. The pair was omitted atomically."
    for language in ("English", "Simplified Chinese")
    for polarity in ("positive", "negative")
    for reason in (
        "request timed out",
        "request did not complete safely",
        "upstream response was unsuccessful",
        "response did not satisfy the bounded projection contract",
        *(
            f"did not satisfy the bounded {label}"
            for label in (
                "response-header requirements",
                "response-body limits",
                "JSON-envelope requirements",
                "review-item shape requirements",
                "review language-or-polarity requirements",
                "review-timestamp requirements",
                "review-text limits",
            )
        ),
    )
}


class ResearchWarning(_Closed):
    code: WarningCode
    message: str

    @model_validator(mode="after")
    def safe_message(self) -> Self:
        if self.message not in _SAFE_WARNINGS[self.code]:
            raise ValueError("Research warning is invalid.")
        return self


type ResearchErrorCode = Literal[
    "invalid_request",
    "forbidden",
    "authentication_required",
    "service_unavailable",
    "research_rate_limited",
    "research_entry_account_busy",
    "research_entry_account_rate_limited",
    "identity_queue_full",
    "identity_queue_duplicate",
    "identity_queue_expired",
    "source_age_gate_required",
    "source_identity_mismatch",
    "selection_not_supported",
    "source_timeout",
    "source_queue_busy",
    "source_wait_expired",
    "source_rate_limited",
    "source_unavailable",
    "research_busy",
    "report_result_unavailable",
    "report_publication_response_unavailable",
    "continuation_unavailable",
    "research_cost_unavailable",
    "research_cost_recovery_required",
    "research_execution_busy",
    "research_owner_risk_pending",
    "research_queue_full",
    "research_queue_duplicate",
    "research_queue_expired",
    "research_risk_capacity",
    "research_owner_risk_cooldown",
    "research_owner_risk_rate_limit",
    "research_risk_cooldown",
    "research_risk_budget",
    "research_execution_paused",
    "research_attempt_uncertain",
    "research_product_unavailable",
    "search_recovery_required",
    "report_capacity_full",
    "itad_identity_mismatch",
    "itad_unavailable",
    "itad_permission",
    "itad_rate_limited",
    "itad_timeout",
    "itad_upstream",
    "itad_response_invalid",
    "opencritic_identity_mismatch",
    "opencritic_unavailable",
    "opencritic_permission",
    "opencritic_rate_limited",
    "opencritic_timeout",
    "opencritic_upstream",
    "opencritic_response_invalid",
]
_ERROR_MESSAGES: dict[ResearchErrorCode, str] = {
    "research_product_unavailable": "This research request is unavailable.",
    "opencritic_identity_mismatch": "The selected OpenCritic game identity conflicts.",
    "opencritic_unavailable": "Professional critic evidence is unavailable.",
    "opencritic_permission": "OpenCritic did not authorize this request.",
    "opencritic_rate_limited": (
        "OpenCritic rate limited this request. No retry occurred."
    ),
    "opencritic_timeout": "The bounded OpenCritic request timed out.",
    "opencritic_upstream": "OpenCritic is temporarily unavailable.",
    "opencritic_response_invalid": "OpenCritic returned an unsupported response.",
    "itad_identity_mismatch": "The verified game mapping changed or is inconsistent.",
    "itad_unavailable": "No valid ITAD price observations are available.",
    "itad_permission": "ITAD did not authorize this request.",
    "itad_rate_limited": "ITAD rate limited this request. No automatic retry occurred.",
    "itad_timeout": "The bounded ITAD request timed out.",
    "itad_upstream": "ITAD is temporarily unavailable.",
    "itad_response_invalid": "ITAD returned an unsupported or invalid response.",
    "report_capacity_full": (
        "Saved reports: 5/5. Delete a saved report before creating a new one."
    ),
    "invalid_request": ("The research request is invalid."),
    "continuation_unavailable": "The continuation is unavailable or stale.",
    "forbidden": "The research request was not authorized.",
    "authentication_required": "An active application session is required.",
    "service_unavailable": "The research service is unavailable.",
    "source_queue_busy": (
        "A source lookup could not enter the bounded queue. "
        "This step sent no request. Other sources may still be available."
    ),
    "source_wait_expired": (
        "A source lookup could not start within the remaining time. "
        "This step sent no request. Other sources may still be available."
    ),
    "search_recovery_required": (
        "A source request did not finish safely. Game search requires operator "
        "recovery; repeated searches will not resolve this. Share the diagnostic "
        "ID with the site operator."
    ),
    "research_cost_unavailable": (
        "The service could not verify the model execution allowance. "
        "Share the diagnostic ID with the site operator. "
        "Do not repeatedly submit this request."
    ),
    "research_cost_recovery_required": (
        "A previous model task has unconfirmed usage "
        "and is holding the execution slot. "
        "The site operator must reconcile it before research can resume. "
        "Repeated clicks will not clear it. Share the diagnostic ID."
    ),
    "research_queue_full": (
        "The waiting queue is full; this stage was not queued and did not start "
        "a model call. Check the research or translation status before submitting "
        "again; earlier results and charges are unchanged."
    ),
    "research_queue_duplicate": (
        "Your account already has a waiting research request. "
        "Keep its tab open or cancel it before submitting another."
    ),
    "research_queue_expired": (
        "This stage could not obtain execution capacity before its waiting "
        "deadline, or was cancelled while waiting. It did not start a model call. "
        "Check the research or translation status before submitting again; "
        "earlier results and charges are unchanged."
    ),
    "research_owner_risk_cooldown": (
        "A previous model request had an unknown outcome. New model tasks have a "
        "60-second cooldown from local isolation, then may be submitted within the "
        "cost limits. This submission did not start a model call; no automatic "
        "retry will occur. Saved reports and PDFs remain available."
    ),
    "research_owner_risk_rate_limit": (
        "Three distinct model requests for this account had uncertain outcomes "
        "within one hour, triggering a 3-hour cooldown. Repeated submissions do "
        "not extend it. No model call started for this submission. Saved reports "
        "and PDFs remain available."
    ),
    "research_risk_cooldown": (
        "Recent uncertain model requests have temporarily reached the shared "
        "safety limit. Try again after 60 seconds. No model call started for "
        "this submission. Previous requests are not retried automatically; saved "
        "reports and PDFs remain available."
    ),
    "research_risk_budget": (
        "The reserved model-cost budget cannot cover this new task, including "
        "previous unconfirmed charges. This submission was rejected and is not "
        "waiting in the queue. Waiting alone does not release those funds. Ask "
        "the site operator to reconcile charges or review the budget. Saved "
        "reports and PDFs remain available."
    ),
    "research_owner_risk_pending": (
        "A previous model request for your account has an unknown "
        "outcome and is "
        "isolated for review. New research for this account is paused. Saved reports "
        "and PDFs remain available. Share the diagnostic ID with the site operator."
    ),
    "research_risk_capacity": (
        "The shared limit for unresolved model requests or reserved costs has been "
        "reached. New research is paused until the site operator reconciles the "
        "pending tasks. Saved reports and PDFs remain available."
    ),
    "research_execution_busy": (
        "A model task is already using the execution slot. Wait for it to finish. "
        "If this persists, share the diagnostic ID with the site operator."
    ),
    "research_execution_paused": (
        "Model execution is paused for this service or account. "
        "Ask the site operator to review admission; repeated clicks will not enable it."
    ),
    "research_attempt_uncertain": (
        "The research attempt started, but its result or cost is uncertain. "
        "A new attempt may incur additional cost."
    ),
    "research_rate_limited": "The local research admission limit was reached.",
    "research_entry_account_busy": (
        "This account already has a report request in progress. "
        "Check its status in the report library before starting another."
    ),
    "research_entry_account_rate_limited": (
        "This account submitted three new report requests within one minute. "
        "Wait before submitting another. This submission did not start research; "
        "saved reports remain available."
    ),
    "identity_queue_full": (
        "Game search and identity checks are busy. "
        "The waiting queue is full; no source request or model call was started."
    ),
    "identity_queue_duplicate": (
        "This account already has a game search or identity check in progress. "
        "Wait for it to finish before starting another."
    ),
    "identity_queue_expired": (
        "The game search or identity check waited 10 seconds without a slot. "
        "No source request or model call was started; try again later."
    ),
    "source_age_gate_required": (
        "Steam requires an age-gate action. This authenticated "
        "entry does not yet support browser continuation."
    ),
    "source_identity_mismatch": (
        "The selected game no longer matches the source. Search and select it again."
    ),
    "selection_not_supported": (
        "This game type or edition is not supported by the current research scope. "
        "You can inspect the search result, but cannot generate a report for it."
    ),
    "source_timeout": (
        "A required source did not complete within its existing deadline."
    ),
    "source_rate_limited": "A required source is rate limited.",
    "source_unavailable": "A required source is unavailable.",
    "research_busy": "Another request is using a required research service.",
    "report_result_unavailable": (
        "The generated report could not be validated for publication."
    ),
    "report_publication_response_unavailable": (
        "Publication was attempted, but its response is "
        "unavailable. Saving is not confirmed by this response."
    ),
}


class ResearchError(_Closed):
    code: ResearchErrorCode

    @computed_field
    def message(self) -> str:
        return _ERROR_MESSAGES[self.code]


class GenerationData(_Closed):
    result: DirectResult
    history_capture: HistoryCapture

    @model_validator(mode="after")
    def report_binding(self) -> Self:
        if self.history_capture.report_id != self.result.run_metadata.report_id:
            raise ValueError("Report response is invalid.")
        return self


class ResearchEnvelope(_Closed):
    """Bounded data for search, preparation and report publication."""

    data: (
        GenerationData
        | GameIdentityMatchResolveData
        | TrialSearchData
        | JointIdentityData
        | NativeBindingReview
        | ProfileReview
        | DeliveryConfirmed
        | PurchaseReview
        | JointInsufficientData
        | JointSteamAccessRequired
        | JointSupplementPairing
        | JointSupplementCancelled
        | None
    )
    warnings: tuple[ResearchWarning, ...] = Field(default=(), max_length=16)
    errors: tuple[ResearchError, ...] = Field(default=(), max_length=1)

    @model_validator(mode="after")
    def shape(self) -> Self:
        if (self.data is None) != (len(self.errors) == 1):
            raise ValueError("Research envelope is invalid.")
        if self.errors and self.warnings:
            raise ValueError("Research envelope is invalid.")
        return self


def encode_envelope(envelope: ResearchEnvelope, limit: int) -> bytes:
    body = json.dumps(
        envelope.model_dump(mode="json"),
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8", "strict")
    if len(body) > limit:
        raise ValueError("Research response budget exceeded.")
    return body


def capture_envelope(
    result: DirectResult,
    warnings: tuple[ResearchWarning, ...],
    status: CaptureStatus,
    *,
    capacity_full: bool = False,
) -> ResearchEnvelope:
    if capacity_full and status != "conflict":
        raise ValueError("Capacity rejection requires a conflict capture.")
    report_id = result.run_metadata.report_id
    added = (
        ()
        if status == "saved"
        else (
            ResearchWarning(
                code="report_capacity_full" if capacity_full else status,
                message=CAPACITY_CONFLICT_MESSAGE
                if capacity_full
                else _CAPTURE_MESSAGES[status],
            ),
        )
    )
    return ResearchEnvelope(
        data=GenerationData(
            result=result,
            history_capture=HistoryCapture(
                status=status,
                report_id=report_id,
                detail_path="/api/v1/reports/" + report_id
                if status == "saved"
                else None,
            ),
        ),
        warnings=warnings + added,
    )


def validate_direct_result(data: dict[str, Any], family: ReportFamily) -> DirectResult:
    if projected_success_envelope_size(data) > MAX_RESEARCH_REPORT_API_RESPONSE_BYTES:
        raise ValueError("Original report response budget exceeded.")
    model = RESULT_MODELS[family]
    if set(data) != set(model.model_fields):
        raise ValueError("Report result fields are invalid.")
    result = _RESULT.validate_json(
        json.dumps(data, ensure_ascii=False, allow_nan=False), strict=True
    )
    if type(result) is not model:
        raise ValueError("Report family is invalid.")
    return result


def validate_capture_budgets(
    result: DirectResult, warnings: tuple[ResearchWarning, ...]
) -> None:
    # Preserve all five captures and the bounded capacity reason within conflict.
    for status in CAPTURE_STATUSES:
        for capacity_full in (False, True) if status == "conflict" else (False,):
            encode_envelope(
                capture_envelope(result, warnings, status, capacity_full=capacity_full),
                MAX_GENERATION_RESPONSE_BYTES,
            )
