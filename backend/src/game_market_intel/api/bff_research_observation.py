"""Finite R3 transport/settlement receipts, without identity or request content."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from threading import Lock
from typing import Any, get_args
from uuid import uuid4

import httpx
from starlette.responses import Response

from game_market_intel.api.request_diagnostics import _REFUSALS, request_reference
from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.cost_policy import CostStage
from game_market_intel.research_reports.edition_bundle import BUNDLE_DIAGNOSTIC_TYPES
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    OutcomeReason,
    StopReason,
    Stream,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import LAST
from game_market_intel.services import experiment_request_trace, experiment_timing
from game_market_intel.services.experiment_panel_comparison import (
    ReceiptError,
    ReceiptRule,
    Summary,
)
from game_market_intel.services.experiment_timing import (
    SAMPLES_PER_RECEIPT,
    Outcome,
    Phase,
    Sample,
)
from game_market_intel.sources.database_failure_diagnostics import (
    connection_invalidated,
    database_failure_label,
    database_failure_state,
)
from game_market_intel.sources.failure_diagnostics import (
    source_failure_location,
    source_failure_trace,
)
from game_market_intel.sources.itad_projection import ItadOmission
from game_market_intel.sources.steam_user_reviews import (
    SteamReviewLanguage,
    SteamReviewPolarity,
)

_PROJECTION_CODES = frozenset(
    {
        "alternative_name_id",
        "alternative_name_public_cap",
        "alternative_name_shape",
        "alternative_name_text",
        "alternative_names",
        "candidate_id",
        "candidate_model",
        "candidate_shape",
        "canonical_title",
        "entity_class",
        "entity_status",
        "external_games",
        "first_release_date",
        "game_localizations",
        "involved_companies",
        "model_validation",
        "platforms",
        "projected_response_bytes",
        "projection",
        "release_dates",
        "slug",
        "unicode",
        "version_context",
    }
)


def _stderr(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


def _preview_reason(stage: str, cause: BaseException | None) -> str | None:
    """Classify only the explicit refusal at the validated preview boundary."""
    from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
    from game_market_intel.services.experiment_panel_preflight import PanelSchemaError

    if isinstance(cause, TimeoutError):
        return "timeout"
    if isinstance(cause, (TypeError, LookupError)):
        return "internal"
    if type(cause) is ResearchCostUnavailable:
        return "cost_policy"
    if stage == "candidates" and type(cause) is PanelSchemaError:
        return "structure"
    if stage in {"candidates", "projection"} and type(cause) is ValueError:
        return "binding"
    return None


def _panel_failure(error: BaseException) -> dict[str, object]:
    """Only explicit causes can attribute a wire rejection to a preview."""
    from game_market_intel.services.experiment_panel_admission import (
        PanelPreviewError,
        PreviewDenied,
    )
    from game_market_intel.services.experiment_panel_preflight import (
        PanelSchemaError,
        PanelSchemaRule,
    )

    fields: dict[str, object] = {}
    fallback = None
    current: BaseException | None = error
    seen: set[int] = set()
    for _ in range(8):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        if (
            type(current) in (PanelPreviewError, PreviewDenied)
            and "phase" not in fields
        ):
            stage = getattr(current, "stage", None)
            if type(stage) is str and stage in {
                "authority",
                "history",
                "projection",
                "candidates",
                "readback",
                "deadline",
            }:
                fields["phase"] = stage
                if type(current) is PanelPreviewError:
                    fallback = _preview_reason(stage, current.__cause__)
                else:
                    fallback = "permission"
        # A nested trace can capture a unit refusal before preview wraps it.
        if type(current) is ReceiptError and (
            current is error
            or (fields.get("phase") == "readback" and fallback == "permission")
        ):
            rule = getattr(current, "code", None)
            fields["phase"] = "readback"
            fields["reason"] = (
                rule
                if type(rule) is str and rule in get_args(ReceiptRule.__value__)
                else "receipt_invalid"
            )
            break
        # Revalidation before the checkpoint can fail directly. The preview
        # also wraps this error explicitly. Never follow implicit context or
        # attach schema detail to a permission, history or other phase denial.
        if (
            type(current) is PanelSchemaError
            and "reason" not in fields
            and fields.get("phase") in (None, "candidates")
            and fallback != "permission"
        ):
            fields["reason"] = "structure"
            rule = getattr(current, "code", None)
            if type(rule) is str and rule in get_args(PanelSchemaRule.__value__):
                fields["schema_rule"] = rule
            side = getattr(current, "comparison_side", None)
            if type(side) is str and side in ("baseline", "candidate"):
                fields["comparison_side"] = side
                fields["other_side"] = "unchecked" if side == "baseline" else "passed"
                basis = getattr(current, "capacity_basis", None)
                if type(basis) is str and basis in (
                    "published_capacity",
                    "internal_expanded",
                ):
                    fields["capacity_basis"] = basis
            break
        if type(current) is blind_wire.BlindWireError and "reason" not in fields:
            code = getattr(current, "code", None)
            if type(code) is str and code in get_args(blind_wire.WireCode.__value__):
                fields["reason"] = code
                side = getattr(current, "comparison_side", None)
                if type(side) is str and side in ("baseline", "candidate"):
                    fields["comparison_side"] = side
                    fields["other_side"] = (
                        "unchecked" if side == "candidate" else "passed"
                    )
                    if code == "request_size":
                        fields["capacity_basis"] = "internal_wire"
                limit = getattr(current, "limit", None)
                size = getattr(current, "size", None)
                if type(limit) is int and limit == blind_wire.POLICY.limit:
                    fields["limit"] = limit
                # Allow measured overflows, but never serialize unbounded values.
                if type(size) is int and 0 <= size <= 2**31 - 1:
                    fields["request_bytes"] = size
        current = current.__cause__
    # A specific SDK refusal takes precedence over a wrapping cost refusal.
    if fallback is not None:
        fields.setdefault("reason", fallback)
    return fields


class ReplyInterrupted(PermissionError):
    """The existing connection guard refused to release the response."""


class StudyReplyLost(ConnectionError):
    """The response was withheld after a disconnect. No inference of commit."""


class PanelReplyLost(StudyReplyLost):
    """ASGI reported a disconnect after the launch instruction was committed."""


class BffResearchObservation:
    """Process-local evidence only; admission and durable limits live elsewhere."""

    def __init__(self, sink: Callable[[str], None] = _stderr) -> None:
        self._sink = sink
        self._boot = uuid4().hex
        self._sequence = 0
        self._lock = Lock()

    def _emit(self, event: str, values: dict[str, Any]) -> None:
        reference = request_reference()
        if not reference and event in (
            "http_attempt",
            "http_poll",
            "study_turn_ms",
            "study_failure",
            "study_request",
            "study_panel_preview",
        ):
            if worker_ref := experiment_timing.request_reference():
                reference = {"request_id": worker_ref}
        with self._lock:
            self._sequence += 1
            self._sink(
                json.dumps(
                    {
                        "receipt": "r3-research-v1",
                        "boot": self._boot,
                        "sequence": self._sequence,
                        "utc": datetime.now(UTC).isoformat(),
                        "event": event,
                        **reference,
                        **values,
                    },
                    separators=(",", ":"),
                )
            )

    def startup(
        self, mode: str, policy: str | None, end: datetime | None, sdk: str
    ) -> None:
        self._emit(
            "startup",
            {
                "mode": mode,
                "policy": policy,
                "ends_at": end.isoformat() if end is not None else None,
                "sdk": sdk,
            },
        )

    def fixed_input_closed(self) -> None:
        """Separate startup evidence, outside the ordered product event stream."""
        self._sink(
            json.dumps(
                {
                    "receipt": "fixed-input-boundary-v1",
                    "boot": self._boot,
                    "utc": datetime.now(UTC).isoformat(),
                    "catalog": "gml-security-v125-coverage-editions",
                    "principals_checked": 3,
                    "sample_registration": "closed",
                    "experiment_execution": "closed",
                },
                separators=(",", ":"),
            )
        )

    def comparison_adapter(self, *, catalog: str, configured: bool) -> None:
        """Only the application binding. No inference about a database permit."""
        if catalog not in {
            "gml-security-v126-controlled-pairs",
            "gml-security-v127-source-checkpoints",
            "gml-security-v128-application-lookup",
            "gml-security-v129-provider-turns",
            "gml-security-v130-search-observation",
            "gml-security-v131-product-observation",
            "gml-security-v132-provider-intervals",
            "gml-security-v133-provider-disposition",
            "gml-security-v134-provider-intake",
            "gml-security-v135-study-continuation",
            "gml-security-v136-cited-custody",
            "gml-security-v137-source-review",
            "gml-security-v138-study-transfer",
            "gml-security-v139-acquisition-lease",
            "gml-security-v140-retained-draft",
            "gml-security-v141-draft-recheck",
            "gml-security-v142-review-resume",
            "gml-security-v143-review-revisit",
            "gml-security-v144-inventory-transfer",
            "gml-security-v145-review-transfer",
            "gml-security-v146-key-order",
            "gml-security-v147-scoped-review",
            "gml-security-v148-client-delivery",
            "gml-security-v149-sealed-pair",
            "gml-security-v150-lookup-retry",
            "gml-security-v151-source-lease",
            "gml-security-v152-observer-retry",
            "gml-security-v153-comparison-resume",
            "gml-security-v154-citation-recovery",
            "gml-security-v155-dispatch-recovery",
            "gml-security-v156-registered-recovery",
            "gml-security-v157-standing-extension",
            "gml-security-v158-operator-recovery",
            "gml-security-v159-seal-recovery",
            "gml-security-v160-third-recovery",
            "gml-security-v161-frozen-segments",
            "gml-security-v162-independent-panel",
            "gml-security-v163-combined-panel",
            "gml-security-v164-ordered-panel",
            "gml-security-v165-citation-panel",
            "gml-security-v166-replacement-panel",
            "gml-security-v167-choice-panel",
            "gml-security-v168-panel-execution",
            "gml-security-v169-panel-recovery",
            "gml-security-v170-panel-inline",
            "gml-security-v171-panel-blocks",
            "gml-security-v172-panel-renewal",
            "gml-security-v173-panel-assessment",
            "gml-security-v174-standing-followon",
            "gml-security-v175-review-preparation",
            "gml-security-v176-observation-validity",
            "gml-security-v177-standing-final",
            "gml-security-v178-standing-continuation",
            "gml-security-v179-standing-successor",
            "gml-security-v180-standing-resume",
            "gml-security-v181-standing-reentry",
            "gml-security-v182-standing-return",
            "gml-security-v183-position-zero",
            "gml-security-v184-standing-tenth",
            "gml-security-v185-standing-eleventh",
            "gml-security-v186-standing-twelfth",
            "gml-security-v187-standing-successions",
            "gml-security-v188-standing-expired",
            "gml-security-v189-standing-replacement",
        } or (
            configured
            and catalog
            in {
                "gml-security-v126-controlled-pairs",
                "gml-security-v173-panel-assessment",
                "gml-security-v174-standing-followon",
                "gml-security-v175-review-preparation",
                "gml-security-v176-observation-validity",
                "gml-security-v177-standing-final",
                "gml-security-v178-standing-continuation",
                "gml-security-v179-standing-successor",
                "gml-security-v180-standing-resume",
                "gml-security-v181-standing-reentry",
                "gml-security-v182-standing-return",
                "gml-security-v183-position-zero",
                "gml-security-v184-standing-tenth",
                "gml-security-v185-standing-eleventh",
                "gml-security-v186-standing-twelfth",
                "gml-security-v187-standing-successions",
                "gml-security-v188-standing-expired",
                "gml-security-v189-standing-replacement",
            }
        ):
            raise ValueError("Unexpected study capability.")
        self._sink(
            json.dumps(
                {
                    "receipt": "controlled-pair-boundary-v1",
                    "boot": self._boot,
                    "utc": datetime.now(UTC).isoformat(),
                    "catalog": catalog,
                    "principals_checked": 3,
                    "adapter": "configured" if configured else "closed",
                },
                separators=(",", ":"),
            )
        )

    def product_queue_started(self) -> None:
        """Report the product worker separately from admission."""
        self._emit(
            "product_queue_started",
            {"durable_submission": True, "worker_started": True},
        )

    def joint_source_stop(self, stream: Stream, phase: str, reason: StopReason) -> None:
        if (
            stream not in STREAMS
            or phase not in {"admission", "collection", "projection"}
            or reason not in get_args(StopReason)
        ):
            raise ValueError("Invalid joint stop receipt.")
        self._emit(
            "joint_source_stop", {"stream": stream, "phase": phase, "reason": reason}
        )

    def joint_source_failure(
        self, stream: Stream, phase: str, reason: OutcomeReason, error: Exception
    ) -> None:
        if (
            stream not in STREAMS
            or phase not in {"admission", "collection", "projection"}
            or reason not in get_args(OutcomeReason)
        ):
            raise ValueError("Invalid source failure receipt.")
        component, line = source_failure_location(error)
        self._emit(
            "joint_source_failure",
            {
                "stream": stream,
                "phase": phase,
                "reason": reason,
                "component": component,
                "line": line,
                "locations": source_failure_trace(error),
            },
        )

    def study_timing(self, samples: tuple[Sample, ...]) -> None:
        """Only fixed phase labels, slot numbers, monotonic durations and outcomes."""
        if not 0 < len(samples) <= SAMPLES_PER_RECEIPT or any(
            type(slot) is not int
            or not 1 <= slot <= LAST
            or type(ms) is not int
            or not 0 <= ms <= 3600000
            or type(phase) is not str
            or phase not in get_args(Phase.__value__)
            or type(outcome) is not str
            or outcome not in get_args(Outcome.__value__)
            for slot, phase, ms, outcome in samples
        ):
            raise ValueError("Invalid turn timing.")
        self._emit("study_turn_ms", {"samples": samples})

    def panel_preview(
        self,
        candidates: int,
        largest: int,
        limit: int,
        summary: Summary | None = None,
    ) -> None:
        """Aggregate preflight only. This is no evidence of dispatch or voting."""
        if (
            type(candidates) is not int
            or candidates != 33
            or type(limit) is not int
            or limit != blind_wire.POLICY.limit
            or type(largest) is not int
            or not 0 < largest <= limit
        ):
            raise ValueError("Invalid panel preview.")
        fields: dict[str, Any] = {
            "candidates": candidates,
            "largest": largest,
            "limit": limit,
        }
        if summary is not None:
            if (
                type(summary) is not Summary
                or not all(
                    (type(n) is int and 0 <= n < 2**31)
                    or (n is None and key in Summary.nullable_metrics())
                    for key, n in asdict(summary).items()
                )
                or summary.pairs != 66
                or not summary.valid_counts()
                or summary.larger > 66
                or summary.new_depth > 1
                or not summary.min_reduction
            ):
                raise ValueError("Invalid comparison summary.")
            fields["comparison"] = asdict(summary)
            if summary.measured_pairs != summary.pairs:
                fields["comparison_reason"] = "schema_metrics_unavailable"
        self._emit("study_panel_preview", fields)

    def study_request(self, action: str, execute: Callable[[], Response]) -> Response:
        return self._study(action, execute)

    def study_worker[T](self, execute: Callable[[], T]) -> T:
        """Invoke inside the independent worker monitor, outside its transactions."""

        def run() -> T:
            with experiment_request_trace.step("worker"):
                return execute()

        return self._study("worker", run)

    def _study[T](self, action: str, execute: Callable[[], T]) -> T:
        # Freeze finite fields at the fault. Never emit under a SQL lock.
        first: dict[str, object] | None = None
        status: int | None = None
        response_reason: str | None = None

        def capture(error: Exception) -> None:
            nonlocal first
            first = self._study_fields(error)

        def run() -> T:
            nonlocal status, response_reason
            result = execute()
            try:
                if action != "worker" and isinstance(result, Response):
                    code = result.status_code
                    if type(code) is int and 100 <= code <= 599:
                        status = code
                        if code >= 400:
                            experiment_request_trace.fail("operation")
                            response_reason = "http_error"
                            label = result.headers.get("X-GML-Error-Class")
                            for expected, category, _ in _REFUSALS.values():
                                if expected == code and label == category:
                                    response_reason = category
                                    break
            except Exception:
                pass
            return result

        def publish(record: dict[str, object]) -> None:
            stopped = record["first_stop"]
            reason: object = None
            if stopped is not None:
                reason = {
                    "identity": "identity_response",
                    "binding": "binding_refused",
                }.get(str(stopped), "unknown")
            if first is not None:
                reason = first.get("database") or first.get("reason", "unknown")
                try:
                    self._emit("study_failure", first)
                except Exception:
                    pass
            # A local status is independent of the first failure and client receipt.
            self._emit(
                "study_request",
                {
                    **record,
                    "first_reason": reason,
                    "response_status": status,
                    "response_reason": response_reason,
                },
            )

        return experiment_request_trace.observe(action, run, capture, publish)

    def study_failure(self, error: Exception) -> None:
        try:
            if not experiment_request_trace.capture(error):
                self._emit("study_failure", self._study_fields(error))
        except Exception:
            return

    @staticmethod
    def _study_fields(error: Exception) -> dict[str, object]:
        """Never format an exception or include its inputs."""
        try:
            from game_market_intel.api.bff_strategy import ReportAuthorizationResponse
            from game_market_intel.api.bff_study_collection import ComparisonNotReady
            from game_market_intel.authentication.business_session import (
                SessionAuthorizationRequired,
            )
            from game_market_intel.identity.igdb import IgdbProjectionError
            from game_market_intel.identity.models import IdentityErrorCategory
            from game_market_intel.identity.service import IdentityServiceError
            from game_market_intel.research_reports.joint_contract import JointStop
            from game_market_intel.services.experiment_bridge import (
                LeaseElapsed,
                ReviewElapsed,
            )
            from game_market_intel.services.experiment_deployment import (
                EnrollmentMismatch,
            )
            from game_market_intel.sources.igdb_game_profile import (
                IgdbGameProfileErrorCategory,
                IgdbGameProfileSourceError,
            )
            from game_market_intel.sources.itad_prices import (
                ItadErrorCategory,
                ItadSourceError,
            )

            reason = "unknown"
            projection: str | None = None
            if isinstance(error, ItadSourceError):
                if type(error.category) is str and error.category in get_args(
                    ItadErrorCategory.__value__
                ):
                    reason = error.category
            elif isinstance(error, IdentityServiceError):
                category = error.category
                if type(category) is str and category in get_args(
                    IdentityErrorCategory
                ):
                    reason = category
                cause = error.__cause__
                if isinstance(cause, IgdbProjectionError):
                    code = cause.code
                    projection = (
                        code
                        if type(code) is str and code in _PROJECTION_CODES
                        else "projection"
                    )
            elif isinstance(error, IgdbGameProfileSourceError):
                if type(error.category) is str and error.category in get_args(
                    IgdbGameProfileErrorCategory
                ):
                    reason = error.category
            elif isinstance(error, JointStop):
                if type(error.reason) is str and error.reason in get_args(StopReason):
                    reason = error.reason
            elif isinstance(error, ReviewElapsed):
                reason = "review_expired"
            elif isinstance(error, LeaseElapsed):
                reason = "lease_expired"
            elif isinstance(error, ReplyInterrupted):
                reason = "reply_interrupted"
            elif isinstance(error, ReportAuthorizationResponse):
                reason = "authorization_response"
            elif isinstance(error, SessionAuthorizationRequired):
                reason = "session_required"
            elif isinstance(error, EnrollmentMismatch):
                reason = "binding_mismatch"
            elif isinstance(error, ComparisonNotReady):
                reason = "comparison_not_ready"
            elif isinstance(error, PermissionError):
                reason = "permission"
            elif isinstance(error, PanelReplyLost):
                reason = "launch_disconnected"
            elif isinstance(error, StudyReplyLost):
                reason = "response_disconnected"
            elif isinstance(error, TimeoutError):
                reason = "timeout"
            elif isinstance(error, ValueError):
                reason = "validation"
            fields: dict[str, object] = {"reason": reason, "projection": projection}
            for name, read in (
                ("database", database_failure_label),
                ("sqlstate", database_failure_state),
                ("connection_invalidated", connection_invalidated),
                ("locations", source_failure_trace),
            ):
                try:
                    fields[name] = read(error)
                except Exception:
                    fields[name] = None
            fields.update(_panel_failure(error))
            return fields
        except Exception:
            return {"reason": "unknown"}

    def trial_preparation_stop(
        self, phase: str, reason: StopReason, *, check: str | None = None
    ) -> None:
        if phase not in {
            "admission",
            "identity",
            "scope",
            "bindings",
            "manifest",
        } or reason not in get_args(StopReason):
            raise ValueError("Invalid trial preparation receipt.")
        if check not in {None, "game_type", "edition_context"}:
            raise ValueError("Invalid trial preparation check.")
        self._emit(
            "trial_preparation_stop",
            {
                "phase": phase,
                "reason": reason,
                **({"check": check} if check is not None else {}),
            },
        )

    def bundle_edition_failure(self, stage: str, member_types: tuple[str, ...]) -> None:
        if (
            stage not in {"membership", "candidate_projection", "edition_proof"}
            or len(member_types) > 6
            or any(kind not in BUNDLE_DIAGNOSTIC_TYPES for kind in member_types)
        ):
            raise ValueError("Invalid bundle edition diagnostic.")
        self._emit(
            "bundle_edition_failure", {"stage": stage, "member_types": member_types}
        )

    async def source_request(self, request: httpx.Request) -> None:
        # Only finite categories are recorded; URL/query/header values are omitted.
        category = {
            ("id.twitch.tv", "/oauth2/token"): "twitch.token",
            ("id.twitch.tv", "/oauth2/validate"): "twitch.validate",
            ("id.twitch.tv", "/oauth2/revoke"): "twitch.revoke",
            ("api.igdb.com", "/v4/games"): "igdb.games",
        }.get((request.url.host, request.url.path), "source.unclassified")
        if request.url.host == "www.wikidata.org" and request.url.path == "/w/api.php":
            category = {
                "wbsearchentities": "wikidata.search",
                "wbgetentities": "wikidata.enrichment",
            }.get(request.url.params.get("action", ""), "source.unclassified")
            if (
                request.url.params.get("action") == "query"
                and request.url.params.get("list") == "search"
            ):
                category = "wikidata.search"
        self._emit("http_attempt", {"category": category})

    async def opencritic_request(self, request: httpx.Request) -> None:
        parts = request.url.path.split("/")
        category = None
        if len(parts) == 3 and parts[1] == "game" and parts[2].isascii():
            if parts[2].isdecimal():
                category = "opencritic.detail"
        if len(parts) == 4 and parts[1:3] == ["review", "game"]:
            if parts[3].isascii() and parts[3].isdecimal():
                category = "opencritic.reviews"
        if (
            category is None
            or request.method != "GET"
            or request.url.scheme != "https"
            or request.url.host != "opencritic-api.p.rapidapi.com"
            or request.url.port not in (None, 443)
        ):
            raise ValueError("Invalid critic request boundary.")
        self._emit("http_attempt", {"category": category})

    def opencritic_rejected(self, stage: str, code: str, value_kind: str) -> None:
        # Fixed labels only. No response, excerpt, field value, key or exception.
        if (
            stage not in {"search", "detail", "reviews", "projection"}
            or code
            not in {
                "projection",
                "http_status",
                "response_bytes",
                "json",
                "json_encoding",
                "json_syntax",
                "json_number",
                "json_duplicate",
                "json_constant",
                "json_bounds",
                "transport",
                "detail_shape",
                "type",
                "selection_method",
                "review_game_id",
                "steamId",
                "id",
                "name",
                "url",
                "Platforms",
                "updatedAt",
                "topCriticScore",
                "averageScore",
                "percentRecommended",
                "numReviews",
                "numTopCriticReviews",
                "review_page_shape",
                "review_page_size",
                "review_row",
                "review_game",
                "review_outlet",
                "review_outlet_id",
                "review_outlet_name",
                "review_external_url",
                "review_score",
                "review_score_format",
                "review_format_name",
                "review_format_short_name",
                "review_format_numeric",
                "review_format_base",
                "review_format_decimals",
                "review_recommendation",
                "review_published_date",
                "review_platforms",
                "review_snippet",
                "review_language",
                "review_record",
                "review_duplicate",
            }
            or value_kind
            not in {
                "unknown",
                "null",
                "boolean",
                "integer",
                "number",
                "string",
                "array",
                "object",
            }
        ):
            raise ValueError("Invalid critic rejection observation.")
        self._emit(
            "opencritic_rejected",
            {"stage": stage, "code": code, "value_kind": value_kind},
        )

    async def itad_request(self, request: httpx.Request) -> None:
        # Existing finite ITAD request categories remain separate.
        category = {
            ("GET", "/games/lookup/v1"): "itad.lookup",
            ("GET", "/games/info/v2"): "itad.info",
            ("POST", "/games/prices/v3"): "itad.prices",
        }.get((request.method, request.url.path))
        if (
            category is None
            or request.url.scheme != "https"
            or request.url.host != "api.isthereanydeal.com"
            or request.url.port not in (None, 443)
        ):
            raise ValueError("Invalid ITAD request boundary.")
        self._emit("http_attempt", {"category": category})

    def itad_response(self, category: str, byte_count: int, duration_ms: int) -> None:
        if (
            category not in {"itad.lookup", "itad.info", "itad.prices"}
            or type(byte_count) is not int
            or not 0 <= byte_count <= 262144
            or type(duration_ms) is not int
            or not 0 <= duration_ms <= 18000
        ):
            raise ValueError("Invalid ITAD response observation.")
        self._emit(
            "http_response",
            {
                "category": category,
                "decoded_bytes": byte_count,
                "duration_ms": duration_ms,
            },
        )

    def itad_projection(
        self, offer_count: int, omissions: tuple[ItadOmission, ...]
    ) -> None:
        # Preserve finite exclusions even when no snapshot can be published.
        # Do not include identity, quotes, timestamps, URLs or raw response data.
        if (
            type(offer_count) is not int
            or not 0 <= offer_count <= 2
            or type(omissions) is not tuple
            or offer_count + len(omissions) > 2
            or any(
                type(item) is not ItadOmission
                or item.shop_id not in (61, 35)
                or item.reason
                not in {
                    "voucher_condition",
                    "windows_unconfirmed",
                    "expired",
                    "future_timestamp",
                    "stale_timestamp",
                }
                for item in omissions
            )
        ):
            raise ValueError("Invalid ITAD projection observation.")
        self._emit(
            "itad_projection",
            {
                "category": "itad.prices",
                "offer_count": offer_count,
                "omissions": [
                    {"shop_id": item.shop_id, "reason": item.reason}
                    for item in omissions
                ],
            },
        )

    def identity_projection_rejected(self, code: str) -> None:
        safe_code = code if code in _PROJECTION_CODES else "projection"
        self._emit(
            "identity_rejected",
            {"category": "igdb.projection", "code": safe_code},
        )

    async def wikidata_profile_entity_request(self, request: httpx.Request) -> None:
        # These hooks are selected by trusted client call sites, never wire input.
        self._emit("http_attempt", {"category": "wikidata.profile.entity"})

    async def wikidata_profile_labels_request(self, request: httpx.Request) -> None:
        self._emit("http_attempt", {"category": "wikidata.profile.labels"})

    async def steam_store_request(self, request: httpx.Request) -> None:
        self._emit("http_attempt", {"category": "steam.store.page"})

    async def steam_reviews_request(
        self, language: SteamReviewLanguage, polarity: SteamReviewPolarity
    ) -> None:
        if language not in ("english", "schinese") or polarity not in (
            "positive",
            "negative",
        ):
            raise ValueError("Invalid Reviews observation stratum.")
        self._emit("http_attempt", {"category": f"steam.reviews.{language}.{polarity}"})

    def model_request(self, request: httpx.Request) -> None:
        # Observation is never admission: a poll has no JSON request body, and a
        # diagnostic sink failure must not interrupt an already-created task.
        try:
            if request.method == "GET":
                self._emit("http_poll", {"category": "openai.responses"})
                return
            if request.method != "POST":
                return
            from game_market_intel.services.experiment_panel_wire import panel_attempt

            ballot = panel_attempt(request)
            if ballot is not None:
                fields: dict[str, Any] = {
                    "category": "openai.responses",
                    "request_bytes": len(request.content),
                    **ballot,
                }
                if ballot["stage"] in ("panel_initial", "panel_arbitration"):
                    try:
                        from game_market_intel.services import (
                            experiment_panel_comparison as comparison,
                        )

                        metrics = comparison.panel_request_metrics(request.content)
                    except Exception:
                        metrics = {}
                    if metrics:
                        fields["panel_metrics"] = metrics
                    else:
                        fields["panel_metrics_reason"] = "schema_metrics_unavailable"
                self._emit("http_attempt", fields)
                return
            try:
                body = json.loads(request.content)
            except (ValueError, httpx.RequestNotRead):
                body = None
            output_limit = (
                body.get("max_output_tokens") if isinstance(body, dict) else None
            )
            stage = (
                {4096: "extraction", 6144: "synthesis", 8192: "synthesis"}.get(
                    output_limit, "unclassified"
                )
                if type(output_limit) is int
                else "unclassified"
            )
            self._emit(
                "http_attempt",
                {
                    "category": "openai.responses",
                    "stage": stage,
                    "request_bytes": len(request.content),
                },
            )
        except Exception:
            # Cost, transport, timeout and result validation remain independent.
            pass

    def settled(self, stage: CostStage, usage: dict[str, Any], amount: int) -> None:
        # Called only after strict policy usage validation and confirmed COMMIT.
        self._emit(
            "settled",
            {
                "stage": stage,
                "input_tokens": usage["input_tokens"],
                "cached_tokens": usage["input_tokens_details"]["cached_tokens"],
                "cache_write_tokens": usage["input_tokens_details"][
                    "cache_write_tokens"
                ],
                "output_tokens": usage["output_tokens"],
                "reasoning_tokens": usage["output_tokens_details"]["reasoning_tokens"],
                "spent_usd_nano": amount,
            },
        )
