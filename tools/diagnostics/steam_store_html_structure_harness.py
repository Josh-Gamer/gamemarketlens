"""Offline-testable, non-production Steam Store structure diagnostic harness.

This module is diagnostic tooling only. It is excluded from the shipped package,
is never imported by product runtime code, and performs no import-time network,
environment, or file-system activity.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import sys
import tempfile
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from html.parser import HTMLParser
from pathlib import Path
from typing import Final, Literal
from urllib.parse import urlsplit

import httpx

SCHEMA_VERSION: Final = "gmi_g9a2_structure_diagnostic_v1"
FIXED_EXECUTION_NAMESPACE: Final = "phase_6g_g9a_2_steam_store_structure_diagnosis_v1"
FIXED_TITLE: Final = "Hades"
FIXED_APP_ID: Final = "1145360"
FIXED_SCHEME: Final = "https"
FIXED_HOST: Final = "store.steampowered.com"
FIXED_PORT: Final = 443
FIXED_TARGET: Final = "/app/1145360/"
FIXED_USER_AGENT: Final = (
    "GameMarketIntelligenceAgent/Phase-6G-G9A.1 "
    "(single-operator bounded diagnostic; no browser impersonation)"
)
BODY_CAP_BYTES: Final = 1_048_576
CONNECT_TIMEOUT_SECONDS: Final = 3.0
READ_TIMEOUT_SECONDS: Final = 8.0
OVERALL_TIMEOUT_SECONDS: Final = 10.0

PROXY_ENV_NAMES: Final = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
)

EXCLUDED_VISIBLE_TAGS: Final = frozenset(
    {
        "script",
        "style",
        "noscript",
        "svg",
        "form",
        "button",
        "input",
        "select",
        "option",
        "textarea",
    }
)
HEADING_TAGS: Final = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
HEX_64_PATTERN: Final = re.compile(r"^[0-9a-f]{64}$")
EXECUTION_ID_PATTERN: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{7,127}$")
UTC_TIMESTAMP_PATTERN: Final = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$"
)
APP_PATH_PATTERN: Final = re.compile(r"^/app/([1-9][0-9]*)(?:/[A-Za-z0-9_-]+)?/?$")
ASCII_WHITESPACE_PATTERN: Final = re.compile(r"[ \t\r\n\f]+")

SidecarState = Literal["ready", "request_started", "complete"]
DecisionOutcome = Literal["Outcome A", "Outcome B", "Outcome C"]
TransportFactory = Callable[[], httpx.AsyncBaseTransport]
Clock = Callable[[], datetime]
StateBoundaryHook = Callable[[SidecarState], None]


class FailureCategory(StrEnum):
    """Bounded diagnostic failure categories safe for persisted output."""

    SOURCE_TIMEOUT = "source_timeout"
    SOURCE_TRANSPORT_FAILURE = "source_transport_failure"
    SOURCE_REDIRECT_REJECTED = "source_redirect_rejected"
    SOURCE_HTTP_STATUS = "source_http_status"
    SOURCE_CONTENT_TYPE_INVALID = "source_content_type_invalid"
    SOURCE_CONTENT_ENCODING_INVALID = "source_content_encoding_invalid"
    SOURCE_RESPONSE_TOO_LARGE = "source_response_too_large"
    SOURCE_UTF8_INVALID = "source_utf8_invalid"
    HTML_ELEMENT_MISSING_OR_DUPLICATE = "html_element_missing_or_duplicate"
    HTML_LANGUAGE_MISSING_OR_AMBIGUOUS = "html_language_missing_or_ambiguous"
    HTML_LANGUAGE_NOT_ENGLISH = "html_language_not_english"
    IDENTITY_URL_MISSING = "identity_url_missing"
    IDENTITY_URL_INVALID = "identity_url_invalid"
    IDENTITY_APPID_MISMATCH = "identity_appid_mismatch"
    VISIBLE_TITLE_MISSING_OR_EMPTY = "visible_title_missing_or_empty"
    VISIBLE_TITLE_DUPLICATE = "visible_title_duplicate"
    VISIBLE_TITLE_MISMATCH_OR_AMBIGUOUS = "visible_title_mismatch_or_ambiguous"
    SHORT_DESCRIPTION_MISSING = "short_description_missing"
    SHORT_DESCRIPTION_DUPLICATE = "short_description_duplicate"
    SHORT_DESCRIPTION_EMPTY = "short_description_empty"
    ABOUT_CONTAINER_MISSING = "about_container_missing"
    ABOUT_CONTAINER_DUPLICATE = "about_container_duplicate"
    ABOUT_CONTAINER_EMPTY = "about_container_empty"
    ABOUT_HEADING_MISSING = "about_heading_missing"
    ABOUT_HEADING_DUPLICATE = "about_heading_duplicate"
    ABOUT_HEADING_MISMATCH = "about_heading_mismatch"
    PROTOCOL_INTERNAL_FAILURE = "protocol_internal_failure"


HTML_STAGE_FAILURES: Final = frozenset(
    {
        FailureCategory.HTML_ELEMENT_MISSING_OR_DUPLICATE,
        FailureCategory.HTML_LANGUAGE_MISSING_OR_AMBIGUOUS,
        FailureCategory.HTML_LANGUAGE_NOT_ENGLISH,
        FailureCategory.IDENTITY_URL_MISSING,
        FailureCategory.IDENTITY_URL_INVALID,
        FailureCategory.IDENTITY_APPID_MISMATCH,
        FailureCategory.VISIBLE_TITLE_MISSING_OR_EMPTY,
        FailureCategory.VISIBLE_TITLE_DUPLICATE,
        FailureCategory.VISIBLE_TITLE_MISMATCH_OR_AMBIGUOUS,
        FailureCategory.SHORT_DESCRIPTION_MISSING,
        FailureCategory.SHORT_DESCRIPTION_DUPLICATE,
        FailureCategory.SHORT_DESCRIPTION_EMPTY,
        FailureCategory.ABOUT_CONTAINER_MISSING,
        FailureCategory.ABOUT_CONTAINER_DUPLICATE,
        FailureCategory.ABOUT_CONTAINER_EMPTY,
        FailureCategory.ABOUT_HEADING_MISSING,
        FailureCategory.ABOUT_HEADING_DUPLICATE,
        FailureCategory.ABOUT_HEADING_MISMATCH,
    }
)
OUTCOME_A_FAILURES: Final = frozenset(
    {
        FailureCategory.VISIBLE_TITLE_MISSING_OR_EMPTY,
        FailureCategory.VISIBLE_TITLE_DUPLICATE,
        FailureCategory.SHORT_DESCRIPTION_MISSING,
        FailureCategory.SHORT_DESCRIPTION_DUPLICATE,
        FailureCategory.SHORT_DESCRIPTION_EMPTY,
        FailureCategory.ABOUT_CONTAINER_MISSING,
        FailureCategory.ABOUT_CONTAINER_DUPLICATE,
        FailureCategory.ABOUT_CONTAINER_EMPTY,
        FailureCategory.ABOUT_HEADING_MISSING,
        FailureCategory.ABOUT_HEADING_DUPLICATE,
        FailureCategory.ABOUT_HEADING_MISMATCH,
    }
)


class HarnessError(RuntimeError):
    """Base class for sanitized harness failures."""


class HarnessUsageError(HarnessError):
    """Raised when the explicit command authority is incomplete or malformed."""


class SidecarIntegrityError(HarnessError):
    """Raised for a bounded sidecar publication, validation, or cleanup failure."""


class _BoundedFailure(Exception):
    def __init__(self, category: FailureCategory) -> None:
        super().__init__(category.value)
        self.category = category


@dataclass(frozen=True)
class FixedRequestPlan:
    """Immutable, non-configurable request plan for the one diagnostic target."""

    method: Literal["GET"] = "GET"
    scheme: Literal["https"] = FIXED_SCHEME
    host: Literal["store.steampowered.com"] = FIXED_HOST
    port: Literal[443] = FIXED_PORT
    target: Literal["/app/1145360/"] = FIXED_TARGET
    query: None = None
    body: None = None
    title: Literal["Hades"] = FIXED_TITLE
    app_id: Literal["1145360"] = FIXED_APP_ID
    connect_timeout_seconds: float = CONNECT_TIMEOUT_SECONDS
    read_timeout_seconds: float = READ_TIMEOUT_SECONDS
    overall_timeout_seconds: float = OVERALL_TIMEOUT_SECONDS
    body_cap_bytes: int = BODY_CAP_BYTES

    @property
    def request_url(self) -> str:
        return f"{self.scheme}://{self.host}{self.target}"

    @property
    def headers(self) -> tuple[tuple[str, str], ...]:
        return (
            ("User-Agent", FIXED_USER_AGENT),
            ("Accept", "text/html"),
            ("Accept-Encoding", "identity"),
            ("Accept-Language", "en-US,en;q=0.9"),
            ("Connection", "close"),
        )


FIXED_PLAN: Final = FixedRequestPlan()


@dataclass(frozen=True)
class RequestObservation:
    attempted_count: int = 0
    response_received: bool = False
    retrieved_at_utc: str | None = None
    http_status: int | None = None
    redirect_observed: bool | None = None
    normalized_mime: str | None = None
    byte_count: int | None = None
    body_sha256: str | None = None
    failure_category: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "attempted_count": self.attempted_count,
            "response_received": self.response_received,
            "retrieved_at_utc": self.retrieved_at_utc,
            "http_status": self.http_status,
            "redirect_observed": self.redirect_observed,
            "normalized_mime": self.normalized_mime,
            "byte_count": self.byte_count,
            "body_sha256": self.body_sha256,
            "failure_category": self.failure_category,
        }


@dataclass(frozen=True)
class StructureObservations:
    html_element_count: int = 0
    html_lang_attribute_count: int = 0
    html_lang_present: bool = False
    html_primary_language_is_en: bool = False
    html_language_stage_passed: bool = False
    canonical_url_count: int = 0
    canonical_safe_url_count: int = 0
    canonical_appid_1145360_count: int = 0
    og_url_count: int = 0
    og_safe_url_count: int = 0
    og_appid_1145360_count: int = 0
    identity_url_total_count: int = 0
    identity_url_all_safe: bool = False
    identity_url_all_bound: bool = False
    identity_binding_stage_passed: bool = False
    apphub_app_name_container_count: int = 0
    apphub_app_name_nonempty_count: int = 0
    apphub_app_name_exact_hades_count: int = 0
    visible_title_stage_passed: bool = False
    short_description_container_count: int = 0
    short_description_nonempty_count: int = 0
    short_description_stage_passed: bool = False
    about_container_count: int = 0
    about_container_nonempty_count: int = 0
    about_container_stage_passed: bool = False
    about_heading_candidate_count: int = 0
    about_heading_exact_count: int = 0
    about_heading_stage_passed: bool = False

    def as_dict(self) -> dict[str, object]:
        return {
            "html_element_count": self.html_element_count,
            "html_lang_attribute_count": self.html_lang_attribute_count,
            "html_lang_present": self.html_lang_present,
            "html_primary_language_is_en": self.html_primary_language_is_en,
            "html_language_stage_passed": self.html_language_stage_passed,
            "canonical_url_count": self.canonical_url_count,
            "canonical_safe_url_count": self.canonical_safe_url_count,
            "canonical_appid_1145360_count": self.canonical_appid_1145360_count,
            "og_url_count": self.og_url_count,
            "og_safe_url_count": self.og_safe_url_count,
            "og_appid_1145360_count": self.og_appid_1145360_count,
            "identity_url_total_count": self.identity_url_total_count,
            "identity_url_all_safe": self.identity_url_all_safe,
            "identity_url_all_bound": self.identity_url_all_bound,
            "identity_binding_stage_passed": self.identity_binding_stage_passed,
            "apphub_app_name_container_count": self.apphub_app_name_container_count,
            "apphub_app_name_nonempty_count": self.apphub_app_name_nonempty_count,
            "apphub_app_name_exact_hades_count": (
                self.apphub_app_name_exact_hades_count
            ),
            "visible_title_stage_passed": self.visible_title_stage_passed,
            "short_description_container_count": (
                self.short_description_container_count
            ),
            "short_description_nonempty_count": self.short_description_nonempty_count,
            "short_description_stage_passed": self.short_description_stage_passed,
            "about_container_count": self.about_container_count,
            "about_container_nonempty_count": self.about_container_nonempty_count,
            "about_container_stage_passed": self.about_container_stage_passed,
            "about_heading_candidate_count": self.about_heading_candidate_count,
            "about_heading_exact_count": self.about_heading_exact_count,
            "about_heading_stage_passed": self.about_heading_stage_passed,
        }


@dataclass(frozen=True)
class DiagnosticSidecar:
    schema_version: str
    execution_id: str
    protocol_sha256: str
    started_at_utc: str
    finished_at_utc: str | None
    offline_self_check_passed: bool
    state: SidecarState
    request_count: int
    request: RequestObservation
    observations: StructureObservations
    failed_stage_count: int
    first_failed_stage: str
    decision_outcome: DecisionOutcome | None
    g9a3_parser_contract_correction_eligible: bool

    def as_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "execution_id": self.execution_id,
            "protocol_sha256": self.protocol_sha256,
            "started_at_utc": self.started_at_utc,
            "finished_at_utc": self.finished_at_utc,
            "offline_self_check_passed": self.offline_self_check_passed,
            "state": self.state,
            "request_count": self.request_count,
            "request": self.request.as_dict(),
            "observations": self.observations.as_dict(),
            "failed_stage_count": self.failed_stage_count,
            "first_failed_stage": self.first_failed_stage,
            "decision_outcome": self.decision_outcome,
            "g9a3_parser_contract_correction_eligible": (
                self.g9a3_parser_contract_correction_eligible
            ),
        }


@dataclass(frozen=True)
class DiagnosticResult:
    """Typed sanitized result returned after strict final sidecar read-back."""

    sidecar: DiagnosticSidecar
    sidecar_sha256: str


@dataclass
class SyntheticTransportState:
    request_count: int = 0
    close_count: int = 0


@dataclass(frozen=True)
class AtomicOperations:
    write_new: Callable[[Path, bytes], None]
    replace: Callable[[Path, Path], None]
    read: Callable[[Path], bytes]
    unlink: Callable[[Path], None]


def _write_new_bytes(path: Path, payload: bytes) -> None:
    with path.open("xb") as handle:
        handle.write(payload)
        handle.flush()
        try:
            os.fsync(handle.fileno())
        except OSError:
            pass


def _replace_file(source: Path, target: Path) -> None:
    os.replace(source, target)


def _read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def _unlink_file(path: Path) -> None:
    path.unlink()


def default_atomic_operations() -> AtomicOperations:
    return AtomicOperations(
        write_new=_write_new_bytes,
        replace=_replace_file,
        read=_read_bytes,
        unlink=_unlink_file,
    )


class SidecarPublisher:
    """Atomic, exact-read-back publisher for one approved sidecar path."""

    def __init__(
        self,
        sidecar_path: Path,
        *,
        operations: AtomicOperations | None = None,
    ) -> None:
        self.sidecar_path = sidecar_path
        self.temp_path = sidecar_path.with_name(f"{sidecar_path.name}.tmp")
        self._operations = operations or default_atomic_operations()

    def publish(self, sidecar: DiagnosticSidecar) -> tuple[DiagnosticSidecar, str]:
        payload = _serialize_sidecar(sidecar)
        if self.temp_path.exists():
            raise SidecarIntegrityError("Sidecar publication failed.")
        try:
            self._operations.write_new(self.temp_path, payload)
            self._operations.replace(self.temp_path, self.sidecar_path)
            read_back = self._operations.read(self.sidecar_path)
            parsed = parse_sidecar_bytes(read_back)
            if parsed != sidecar or read_back != payload:
                raise SidecarIntegrityError("Sidecar read-back failed.")
            return parsed, hashlib.sha256(read_back).hexdigest()
        except SidecarIntegrityError:
            self._remove_owned_temp_after_failure()
            raise
        except Exception:
            self._remove_owned_temp_after_failure()
            raise SidecarIntegrityError("Sidecar publication failed.") from None

    def _remove_owned_temp_after_failure(self) -> None:
        if not self.temp_path.exists():
            return
        try:
            self._operations.unlink(self.temp_path)
        except Exception:
            raise SidecarIntegrityError("Sidecar temporary cleanup failed.") from None


TOP_LEVEL_KEYS: Final = frozenset(
    {
        "schema_version",
        "execution_id",
        "protocol_sha256",
        "started_at_utc",
        "finished_at_utc",
        "offline_self_check_passed",
        "state",
        "request_count",
        "request",
        "observations",
        "failed_stage_count",
        "first_failed_stage",
        "decision_outcome",
        "g9a3_parser_contract_correction_eligible",
    }
)
REQUEST_KEYS: Final = frozenset(RequestObservation().as_dict())
OBSERVATION_KEYS: Final = frozenset(StructureObservations().as_dict())


def _serialize_sidecar(sidecar: DiagnosticSidecar) -> bytes:
    validate_sidecar(sidecar)
    return (
        json.dumps(
            sidecar.as_dict(),
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise SidecarIntegrityError("Sidecar schema validation failed.")
        result[key] = value
    return result


def parse_sidecar_bytes(payload: bytes) -> DiagnosticSidecar:
    try:
        if payload.startswith(b"\xef\xbb\xbf"):
            raise SidecarIntegrityError("Sidecar encoding validation failed.")
        decoded = payload.decode("utf-8", errors="strict")
        raw = json.loads(decoded, object_pairs_hook=_reject_duplicate_keys)
    except SidecarIntegrityError:
        raise
    except Exception:
        raise SidecarIntegrityError("Sidecar parsing failed.") from None
    if not isinstance(raw, dict) or frozenset(raw) != TOP_LEVEL_KEYS:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    request_raw = raw["request"]
    observations_raw = raw["observations"]
    if not isinstance(request_raw, dict) or frozenset(request_raw) != REQUEST_KEYS:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if (
        not isinstance(observations_raw, dict)
        or frozenset(observations_raw) != OBSERVATION_KEYS
    ):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    sidecar = DiagnosticSidecar(
        schema_version=_strict_str(raw["schema_version"]),
        execution_id=_strict_str(raw["execution_id"]),
        protocol_sha256=_strict_str(raw["protocol_sha256"]),
        started_at_utc=_strict_str(raw["started_at_utc"]),
        finished_at_utc=_strict_optional_str(raw["finished_at_utc"]),
        offline_self_check_passed=_strict_bool(raw["offline_self_check_passed"]),
        state=_strict_state(raw["state"]),
        request_count=_strict_int(raw["request_count"]),
        request=RequestObservation(
            attempted_count=_strict_int(request_raw["attempted_count"]),
            response_received=_strict_bool(request_raw["response_received"]),
            retrieved_at_utc=_strict_optional_str(request_raw["retrieved_at_utc"]),
            http_status=_strict_optional_int(request_raw["http_status"]),
            redirect_observed=_strict_optional_bool(request_raw["redirect_observed"]),
            normalized_mime=_strict_optional_str(request_raw["normalized_mime"]),
            byte_count=_strict_optional_int(request_raw["byte_count"]),
            body_sha256=_strict_optional_str(request_raw["body_sha256"]),
            failure_category=_strict_optional_str(request_raw["failure_category"]),
        ),
        observations=_parse_structure_observations(observations_raw),
        failed_stage_count=_strict_int(raw["failed_stage_count"]),
        first_failed_stage=_strict_str(raw["first_failed_stage"]),
        decision_outcome=_strict_optional_decision(raw["decision_outcome"]),
        g9a3_parser_contract_correction_eligible=_strict_bool(
            raw["g9a3_parser_contract_correction_eligible"]
        ),
    )
    validate_sidecar(sidecar)
    return sidecar


def _parse_structure_observations(
    raw: Mapping[str, object],
) -> StructureObservations:
    return StructureObservations(
        html_element_count=_strict_int(raw["html_element_count"]),
        html_lang_attribute_count=_strict_int(raw["html_lang_attribute_count"]),
        html_lang_present=_strict_bool(raw["html_lang_present"]),
        html_primary_language_is_en=_strict_bool(raw["html_primary_language_is_en"]),
        html_language_stage_passed=_strict_bool(raw["html_language_stage_passed"]),
        canonical_url_count=_strict_int(raw["canonical_url_count"]),
        canonical_safe_url_count=_strict_int(raw["canonical_safe_url_count"]),
        canonical_appid_1145360_count=_strict_int(raw["canonical_appid_1145360_count"]),
        og_url_count=_strict_int(raw["og_url_count"]),
        og_safe_url_count=_strict_int(raw["og_safe_url_count"]),
        og_appid_1145360_count=_strict_int(raw["og_appid_1145360_count"]),
        identity_url_total_count=_strict_int(raw["identity_url_total_count"]),
        identity_url_all_safe=_strict_bool(raw["identity_url_all_safe"]),
        identity_url_all_bound=_strict_bool(raw["identity_url_all_bound"]),
        identity_binding_stage_passed=_strict_bool(
            raw["identity_binding_stage_passed"]
        ),
        apphub_app_name_container_count=_strict_int(
            raw["apphub_app_name_container_count"]
        ),
        apphub_app_name_nonempty_count=_strict_int(
            raw["apphub_app_name_nonempty_count"]
        ),
        apphub_app_name_exact_hades_count=_strict_int(
            raw["apphub_app_name_exact_hades_count"]
        ),
        visible_title_stage_passed=_strict_bool(raw["visible_title_stage_passed"]),
        short_description_container_count=_strict_int(
            raw["short_description_container_count"]
        ),
        short_description_nonempty_count=_strict_int(
            raw["short_description_nonempty_count"]
        ),
        short_description_stage_passed=_strict_bool(
            raw["short_description_stage_passed"]
        ),
        about_container_count=_strict_int(raw["about_container_count"]),
        about_container_nonempty_count=_strict_int(
            raw["about_container_nonempty_count"]
        ),
        about_container_stage_passed=_strict_bool(raw["about_container_stage_passed"]),
        about_heading_candidate_count=_strict_int(raw["about_heading_candidate_count"]),
        about_heading_exact_count=_strict_int(raw["about_heading_exact_count"]),
        about_heading_stage_passed=_strict_bool(raw["about_heading_stage_passed"]),
    )


def _strict_str(value: object) -> str:
    if not isinstance(value, str):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    return value


def _strict_optional_str(value: object) -> str | None:
    if value is None:
        return None
    return _strict_str(value)


def _strict_bool(value: object) -> bool:
    if not isinstance(value, bool):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    return value


def _strict_optional_bool(value: object) -> bool | None:
    if value is None:
        return None
    return _strict_bool(value)


def _strict_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    return value


def _strict_optional_int(value: object) -> int | None:
    if value is None:
        return None
    return _strict_int(value)


def _strict_state(value: object) -> SidecarState:
    state = _strict_str(value)
    if state not in {"ready", "request_started", "complete"}:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    return state  # type: ignore[return-value]


def _strict_optional_decision(value: object) -> DecisionOutcome | None:
    if value is None:
        return None
    decision = _strict_str(value)
    if decision not in {"Outcome A", "Outcome B", "Outcome C"}:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    return decision  # type: ignore[return-value]


def validate_sidecar(sidecar: DiagnosticSidecar) -> None:
    if sidecar.schema_version != SCHEMA_VERSION:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if not EXECUTION_ID_PATTERN.fullmatch(sidecar.execution_id):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if not HEX_64_PATTERN.fullmatch(sidecar.protocol_sha256):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if not UTC_TIMESTAMP_PATTERN.fullmatch(sidecar.started_at_utc):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if sidecar.finished_at_utc is not None and not UTC_TIMESTAMP_PATTERN.fullmatch(
        sidecar.finished_at_utc
    ):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if sidecar.request_count not in {0, 1}:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if sidecar.request.attempted_count != sidecar.request_count:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if sidecar.failed_stage_count < 0 or sidecar.failed_stage_count > 6:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    _validate_request_observation(sidecar.request)
    _validate_structure_observations(sidecar.observations)
    if sidecar.state == "ready":
        if (
            sidecar.request_count != 0
            or sidecar.finished_at_utc is not None
            or sidecar.decision_outcome is not None
            or sidecar.first_failed_stage != "none"
            or sidecar.request != RequestObservation()
            or sidecar.observations != StructureObservations()
        ):
            raise SidecarIntegrityError("Sidecar lifecycle validation failed.")
    elif sidecar.state == "request_started":
        if (
            sidecar.request_count != 1
            or sidecar.finished_at_utc is not None
            or sidecar.decision_outcome is not None
            or sidecar.first_failed_stage != "none"
            or sidecar.request != RequestObservation(attempted_count=1)
            or sidecar.observations != StructureObservations()
        ):
            raise SidecarIntegrityError("Sidecar lifecycle validation failed.")
    else:
        if (
            sidecar.request_count != 1
            or sidecar.finished_at_utc is None
            or sidecar.decision_outcome is None
            or sidecar.request.attempted_count != 1
        ):
            raise SidecarIntegrityError("Sidecar lifecycle validation failed.")
        if sidecar.first_failed_stage == "none":
            if sidecar.request.failure_category is not None:
                raise SidecarIntegrityError("Sidecar lifecycle validation failed.")
        elif sidecar.first_failed_stage not in {item.value for item in FailureCategory}:
            raise SidecarIntegrityError("Sidecar lifecycle validation failed.")


def _validate_request_observation(request: RequestObservation) -> None:
    if request.attempted_count not in {0, 1}:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if request.retrieved_at_utc is not None and not UTC_TIMESTAMP_PATTERN.fullmatch(
        request.retrieved_at_utc
    ):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if request.http_status is not None and not 100 <= request.http_status <= 599:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if request.normalized_mime not in {None, "text/html"}:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if request.byte_count is not None and not 0 <= request.byte_count <= BODY_CAP_BYTES:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if request.body_sha256 is not None and not HEX_64_PATTERN.fullmatch(
        request.body_sha256
    ):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if (request.byte_count is None) != (request.body_sha256 is None):
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if request.failure_category is not None and request.failure_category not in {
        item.value for item in FailureCategory
    }:
        raise SidecarIntegrityError("Sidecar schema validation failed.")
    if not request.response_received and any(
        value is not None
        for value in (
            request.retrieved_at_utc,
            request.http_status,
            request.redirect_observed,
            request.normalized_mime,
            request.byte_count,
            request.body_sha256,
        )
    ):
        raise SidecarIntegrityError("Sidecar schema validation failed.")


def _validate_structure_observations(observations: StructureObservations) -> None:
    for key, value in observations.as_dict().items():
        if isinstance(value, bool):
            continue
        if not isinstance(value, int) or value < 0:
            raise SidecarIntegrityError(f"Invalid observation field: {key}")


@dataclass
class _Capture:
    kind: Literal["title", "short", "about", "heading"]
    tag: str
    depth: int
    parts: list[str]


class _StructureParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.active_captures: list[_Capture] = []
        self.html_element_count = 0
        self.html_lang_attribute_count = 0
        self.html_lang_values: list[str] = []
        self.canonical_url_count = 0
        self.canonical_safe_url_count = 0
        self.canonical_bound_count = 0
        self.og_url_count = 0
        self.og_safe_url_count = 0
        self.og_bound_count = 0
        self.title_container_count = 0
        self.title_texts: list[str] = []
        self.short_container_count = 0
        self.short_texts: list[str] = []
        self.about_container_count = 0
        self.about_texts: list[str] = []
        self.heading_candidate_count = 0
        self.heading_texts: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        normalized_tag = tag.lower()
        normalized_attrs = [(name.lower(), value) for name, value in attrs]
        self._observe_element(normalized_tag, normalized_attrs)
        depth = len(self.stack)
        class_tokens = {
            token
            for value in _attribute_values(normalized_attrs, "class")
            for token in ASCII_WHITESPACE_PATTERN.split(value.strip())
            if token
        }
        ids = _attribute_values(normalized_attrs, "id")
        if "apphub_AppName" in class_tokens:
            self.title_container_count += 1
            self.active_captures.append(_Capture("title", normalized_tag, depth, []))
        if "game_description_snippet" in class_tokens:
            self.short_container_count += 1
            self.active_captures.append(_Capture("short", normalized_tag, depth, []))
        if "game_area_description" in ids:
            self.about_container_count += 1
            self.active_captures.append(_Capture("about", normalized_tag, depth, []))
        inside_about = any(capture.kind == "about" for capture in self.active_captures)
        if normalized_tag in HEADING_TAGS and inside_about:
            self.heading_candidate_count += 1
            self.active_captures.append(_Capture("heading", normalized_tag, depth, []))
        self.stack.append(normalized_tag)

    def handle_startendtag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        normalized_tag = tag.lower()
        if normalized_tag not in self.stack:
            return
        reverse_index = self.stack[::-1].index(normalized_tag)
        depth = len(self.stack) - reverse_index - 1
        closing = [
            capture for capture in self.active_captures if capture.depth >= depth
        ]
        for capture in sorted(closing, key=lambda item: item.depth, reverse=True):
            self._finalize_capture(capture)
            self.active_captures.remove(capture)
        self.stack = self.stack[:depth]

    def handle_data(self, data: str) -> None:
        if any(tag in EXCLUDED_VISIBLE_TAGS for tag in self.stack):
            return
        for capture in self.active_captures:
            capture.parts.append(data)

    def close(self) -> None:
        super().close()
        for capture in sorted(
            self.active_captures, key=lambda item: item.depth, reverse=True
        ):
            self._finalize_capture(capture)
        self.active_captures.clear()
        self.stack.clear()

    def _observe_element(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag == "html":
            self.html_element_count += 1
            lang_values = _attribute_values(attrs, "lang", include_empty=True)
            self.html_lang_attribute_count += len(lang_values)
            self.html_lang_values.extend(
                value for value in lang_values if value.strip()
            )
        if tag == "link":
            rel_tokens = {
                token.lower()
                for value in _attribute_values(attrs, "rel")
                for token in ASCII_WHITESPACE_PATTERN.split(value.strip())
                if token
            }
            if "canonical" in rel_tokens:
                for candidate in _attribute_values(attrs, "href"):
                    self.canonical_url_count += 1
                    safe, bound = _validate_identity_url(candidate)
                    self.canonical_safe_url_count += int(safe)
                    self.canonical_bound_count += int(bound)
        if tag == "meta":
            names = {
                value.lower()
                for attribute in ("property", "name")
                for value in _attribute_values(attrs, attribute)
            }
            if "og:url" in names:
                for candidate in _attribute_values(attrs, "content"):
                    self.og_url_count += 1
                    safe, bound = _validate_identity_url(candidate)
                    self.og_safe_url_count += int(safe)
                    self.og_bound_count += int(bound)

    def _finalize_capture(self, capture: _Capture) -> None:
        normalized_text = _normalize_visible_text("".join(capture.parts))
        if capture.kind == "title":
            self.title_texts.append(normalized_text)
        elif capture.kind == "short":
            self.short_texts.append(normalized_text)
        elif capture.kind == "about":
            self.about_texts.append(normalized_text)
        else:
            self.heading_texts.append(normalized_text)


def _attribute_values(
    attrs: Sequence[tuple[str, str | None]],
    name: str,
    *,
    include_empty: bool = False,
) -> list[str]:
    values: list[str] = []
    for attribute_name, value in attrs:
        if attribute_name != name:
            continue
        normalized = value or ""
        if include_empty or normalized.strip():
            values.append(normalized)
    return values


def _normalize_visible_text(value: str) -> str:
    return " ".join(value.split())


def _validate_identity_url(candidate: str) -> tuple[bool, bool]:
    try:
        parsed = urlsplit(candidate)
        if (
            parsed.scheme != FIXED_SCHEME
            or parsed.netloc != FIXED_HOST
            or parsed.hostname != FIXED_HOST
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port is not None
            or parsed.query
            or parsed.fragment
            or "%" in parsed.path
            or "//" in parsed.path
            or any(part in {".", ".."} for part in parsed.path.split("/"))
        ):
            return False, False
        match = APP_PATH_PATTERN.fullmatch(parsed.path)
    except ValueError:
        return False, False
    if match is None:
        return False, False
    return True, match.group(1) == FIXED_APP_ID


def parse_structure(source_text: str) -> StructureObservations:
    parser = _StructureParser()
    parser.feed(source_text)
    parser.close()
    nonempty_lang_values = [value for value in parser.html_lang_values if value.strip()]
    language_present = len(nonempty_lang_values) == 1
    primary_is_en = (
        language_present and nonempty_lang_values[0].split("-", 1)[0].lower() == "en"
    )
    language_passed = (
        parser.html_element_count == 1
        and parser.html_lang_attribute_count == 1
        and language_present
        and primary_is_en
    )
    identity_total = parser.canonical_url_count + parser.og_url_count
    identity_safe = (
        identity_total > 0
        and parser.canonical_safe_url_count + parser.og_safe_url_count == identity_total
    )
    identity_bound = (
        identity_total > 0
        and parser.canonical_bound_count + parser.og_bound_count == identity_total
    )
    title_nonempty = sum(bool(text) for text in parser.title_texts)
    title_exact = sum(text == FIXED_TITLE for text in parser.title_texts)
    short_nonempty = sum(bool(text) for text in parser.short_texts)
    about_nonempty = sum(bool(text) for text in parser.about_texts)
    heading_exact = sum(text == "About This Game" for text in parser.heading_texts)
    return StructureObservations(
        html_element_count=parser.html_element_count,
        html_lang_attribute_count=parser.html_lang_attribute_count,
        html_lang_present=language_present,
        html_primary_language_is_en=primary_is_en,
        html_language_stage_passed=language_passed,
        canonical_url_count=parser.canonical_url_count,
        canonical_safe_url_count=parser.canonical_safe_url_count,
        canonical_appid_1145360_count=parser.canonical_bound_count,
        og_url_count=parser.og_url_count,
        og_safe_url_count=parser.og_safe_url_count,
        og_appid_1145360_count=parser.og_bound_count,
        identity_url_total_count=identity_total,
        identity_url_all_safe=identity_safe,
        identity_url_all_bound=identity_bound,
        identity_binding_stage_passed=identity_safe and identity_bound,
        apphub_app_name_container_count=parser.title_container_count,
        apphub_app_name_nonempty_count=title_nonempty,
        apphub_app_name_exact_hades_count=title_exact,
        visible_title_stage_passed=(
            parser.title_container_count in {1, 2}
            and title_nonempty == parser.title_container_count
            and title_exact == parser.title_container_count
        ),
        short_description_container_count=parser.short_container_count,
        short_description_nonempty_count=short_nonempty,
        short_description_stage_passed=(
            parser.short_container_count == 1 and short_nonempty == 1
        ),
        about_container_count=parser.about_container_count,
        about_container_nonempty_count=about_nonempty,
        about_container_stage_passed=(
            parser.about_container_count == 1 and about_nonempty == 1
        ),
        about_heading_candidate_count=parser.heading_candidate_count,
        about_heading_exact_count=heading_exact,
        about_heading_stage_passed=heading_exact == 1,
    )


def _language_failure(observations: StructureObservations) -> FailureCategory | None:
    if observations.html_element_count != 1:
        return FailureCategory.HTML_ELEMENT_MISSING_OR_DUPLICATE
    if (
        observations.html_lang_attribute_count != 1
        or not observations.html_lang_present
    ):
        return FailureCategory.HTML_LANGUAGE_MISSING_OR_AMBIGUOUS
    if not observations.html_primary_language_is_en:
        return FailureCategory.HTML_LANGUAGE_NOT_ENGLISH
    return None


def _identity_failure(observations: StructureObservations) -> FailureCategory | None:
    if observations.identity_url_total_count == 0:
        return FailureCategory.IDENTITY_URL_MISSING
    if not observations.identity_url_all_safe:
        return FailureCategory.IDENTITY_URL_INVALID
    if not observations.identity_url_all_bound:
        return FailureCategory.IDENTITY_APPID_MISMATCH
    return None


def _title_failure(observations: StructureObservations) -> FailureCategory | None:
    container_count = observations.apphub_app_name_container_count
    if container_count == 0:
        return FailureCategory.VISIBLE_TITLE_MISSING_OR_EMPTY
    if container_count > 2:
        return FailureCategory.VISIBLE_TITLE_DUPLICATE
    if observations.apphub_app_name_nonempty_count != container_count:
        return FailureCategory.VISIBLE_TITLE_MISSING_OR_EMPTY
    if observations.apphub_app_name_exact_hades_count != container_count:
        return FailureCategory.VISIBLE_TITLE_MISMATCH_OR_AMBIGUOUS
    return None


def _short_failure(observations: StructureObservations) -> FailureCategory | None:
    if observations.short_description_container_count == 0:
        return FailureCategory.SHORT_DESCRIPTION_MISSING
    if observations.short_description_container_count > 1:
        return FailureCategory.SHORT_DESCRIPTION_DUPLICATE
    if observations.short_description_nonempty_count != 1:
        return FailureCategory.SHORT_DESCRIPTION_EMPTY
    return None


def _about_failure(observations: StructureObservations) -> FailureCategory | None:
    if observations.about_container_count == 0:
        return FailureCategory.ABOUT_CONTAINER_MISSING
    if observations.about_container_count > 1:
        return FailureCategory.ABOUT_CONTAINER_DUPLICATE
    if observations.about_container_nonempty_count != 1:
        return FailureCategory.ABOUT_CONTAINER_EMPTY
    return None


def _heading_failure(observations: StructureObservations) -> FailureCategory | None:
    if observations.about_heading_candidate_count == 0:
        return FailureCategory.ABOUT_HEADING_MISSING
    if observations.about_heading_exact_count > 1:
        return FailureCategory.ABOUT_HEADING_DUPLICATE
    if observations.about_heading_exact_count == 0:
        return FailureCategory.ABOUT_HEADING_MISMATCH
    return None


def classify_structure(
    observations: StructureObservations,
) -> tuple[int, FailureCategory | None, DecisionOutcome, bool]:
    failures = [
        failure
        for failure in (
            _language_failure(observations),
            _identity_failure(observations),
            _title_failure(observations),
            _short_failure(observations),
            _about_failure(observations),
            _heading_failure(observations),
        )
        if failure is not None
    ]
    first_failure = failures[0] if failures else None
    eligible = len(failures) == 1 and first_failure in OUTCOME_A_FAILURES
    outcome: DecisionOutcome = "Outcome A" if eligible else "Outcome B"
    return len(failures), first_failure, outcome, eligible


@dataclass
class _RequestProgress:
    response_received: bool = False
    retrieved_at_utc: str | None = None
    http_status: int | None = None
    redirect_observed: bool | None = None
    normalized_mime: str | None = None
    byte_count: int | None = None
    body_sha256: str | None = None

    def as_observation(self, failure: FailureCategory | None) -> RequestObservation:
        return RequestObservation(
            attempted_count=1,
            response_received=self.response_received,
            retrieved_at_utc=self.retrieved_at_utc,
            http_status=self.http_status,
            redirect_observed=self.redirect_observed,
            normalized_mime=self.normalized_mime,
            byte_count=self.byte_count,
            body_sha256=self.body_sha256,
            failure_category=failure.value if failure is not None else None,
        )


async def _perform_one_request(
    *,
    plan: FixedRequestPlan,
    transport_factory: TransportFactory,
    progress: _RequestProgress,
    clock: Clock,
) -> StructureObservations:
    transport = transport_factory()
    timeout = httpx.Timeout(
        connect=plan.connect_timeout_seconds,
        read=plan.read_timeout_seconds,
        write=plan.read_timeout_seconds,
        pool=plan.connect_timeout_seconds,
    )
    client = httpx.AsyncClient(
        transport=transport,
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
        cookies={},
    )
    response: httpx.Response | None = None
    try:
        request = client.build_request(
            plan.method,
            plan.request_url,
            headers=dict(plan.headers),
            content=None,
        )
        response = await client.send(request, stream=True, follow_redirects=False)
        progress.response_received = True
        progress.retrieved_at_utc = _format_utc(clock())
        progress.http_status = response.status_code
        progress.redirect_observed = 300 <= response.status_code < 400
        if progress.redirect_observed:
            raise _BoundedFailure(FailureCategory.SOURCE_REDIRECT_REJECTED)
        if response.status_code != 200:
            raise _BoundedFailure(FailureCategory.SOURCE_HTTP_STATUS)
        mime, charset = _parse_content_type(response.headers.get("Content-Type"))
        if mime != "text/html" or charset not in {None, "utf-8"}:
            raise _BoundedFailure(FailureCategory.SOURCE_CONTENT_TYPE_INVALID)
        progress.normalized_mime = mime
        content_encoding = response.headers.get("Content-Encoding")
        if (
            content_encoding is not None
            and content_encoding.strip().lower() != "identity"
        ):
            raise _BoundedFailure(FailureCategory.SOURCE_CONTENT_ENCODING_INVALID)
        declared_length = _parse_content_length(response.headers.get("Content-Length"))
        if declared_length is not None and declared_length > plan.body_cap_bytes:
            raise _BoundedFailure(FailureCategory.SOURCE_RESPONSE_TOO_LARGE)
        chunks: list[bytes] = []
        total = 0
        async for chunk in response.aiter_raw():
            next_total = total + len(chunk)
            if next_total > plan.body_cap_bytes:
                raise _BoundedFailure(FailureCategory.SOURCE_RESPONSE_TOO_LARGE)
            if declared_length is not None and next_total > declared_length:
                raise _BoundedFailure(FailureCategory.SOURCE_TRANSPORT_FAILURE)
            chunks.append(chunk)
            total = next_total
        if declared_length is not None and total != declared_length:
            raise _BoundedFailure(FailureCategory.SOURCE_TRANSPORT_FAILURE)
        body = b"".join(chunks)
        progress.byte_count = total
        progress.body_sha256 = hashlib.sha256(body).hexdigest()
        try:
            source_text = body.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            raise _BoundedFailure(FailureCategory.SOURCE_UTF8_INVALID) from None
        return parse_structure(source_text)
    finally:
        if response is not None:
            await response.aclose()
        await client.aclose()


def _parse_content_type(value: str | None) -> tuple[str | None, str | None]:
    if value is None:
        return None, None
    parts = [part.strip() for part in value.split(";")]
    mime = parts[0].lower()
    if not mime:
        return None, None
    charset: str | None = None
    for parameter in parts[1:]:
        if "=" not in parameter:
            return None, None
        name, raw_value = parameter.split("=", 1)
        if name.strip().lower() != "charset" or charset is not None:
            return None, None
        charset = raw_value.strip().strip('"').lower()
        if not charset:
            return None, None
    return mime, charset


def _parse_content_length(value: str | None) -> int | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped or not stripped.isascii() or not stripped.isdecimal():
        raise _BoundedFailure(FailureCategory.SOURCE_TRANSPORT_FAILURE)
    return int(stripped)


async def run_diagnostic(
    *,
    sidecar_path: Path,
    execution_id: str,
    protocol_sha256: str,
    transport_factory: TransportFactory,
    clock: Clock | None = None,
    publisher: SidecarPublisher | None = None,
    state_boundary_hook: StateBoundaryHook | None = None,
    _overall_timeout_seconds: float | None = None,
) -> DiagnosticResult:
    """Run exactly one injected request and publish its sanitized state machine."""

    active_clock = clock or _utc_now
    active_publisher = publisher or SidecarPublisher(sidecar_path)
    hook = state_boundary_hook or _no_state_boundary_action
    started_at = _format_utc(active_clock())
    ready = DiagnosticSidecar(
        schema_version=SCHEMA_VERSION,
        execution_id=execution_id,
        protocol_sha256=protocol_sha256,
        started_at_utc=started_at,
        finished_at_utc=None,
        offline_self_check_passed=True,
        state="ready",
        request_count=0,
        request=RequestObservation(),
        observations=StructureObservations(),
        failed_stage_count=0,
        first_failed_stage="none",
        decision_outcome=None,
        g9a3_parser_contract_correction_eligible=False,
    )
    hook("ready")
    active_publisher.publish(ready)
    started = replace(
        ready,
        state="request_started",
        request_count=1,
        request=RequestObservation(attempted_count=1),
    )
    hook("request_started")
    active_publisher.publish(started)

    progress = _RequestProgress()
    observations = StructureObservations()
    failed_stage_count = 0
    first_failure: FailureCategory | None = None
    decision: DecisionOutcome = "Outcome C"
    eligible = False
    timeout_seconds = (
        FIXED_PLAN.overall_timeout_seconds
        if _overall_timeout_seconds is None
        else _overall_timeout_seconds
    )
    try:
        async with asyncio.timeout(timeout_seconds):
            observations = await _perform_one_request(
                plan=FIXED_PLAN,
                transport_factory=transport_factory,
                progress=progress,
                clock=active_clock,
            )
        failed_stage_count, first_failure, decision, eligible = classify_structure(
            observations
        )
    except _BoundedFailure as failure:
        first_failure = failure.category
        decision = _decision_for_bounded_failure(failure.category, progress)
    except (httpx.TimeoutException, TimeoutError):
        progress.byte_count = None
        progress.body_sha256 = None
        first_failure = FailureCategory.SOURCE_TIMEOUT
        decision = _decision_for_bounded_failure(first_failure, progress)
    except (httpx.TransportError, httpx.StreamError):
        progress.byte_count = None
        progress.body_sha256 = None
        first_failure = FailureCategory.SOURCE_TRANSPORT_FAILURE
        decision = _decision_for_bounded_failure(first_failure, progress)
    except Exception:
        progress.byte_count = None
        progress.body_sha256 = None
        first_failure = FailureCategory.PROTOCOL_INTERNAL_FAILURE
        decision = "Outcome C"

    request_observation = progress.as_observation(first_failure)
    finished = replace(
        started,
        finished_at_utc=_format_utc(active_clock()),
        state="complete",
        request=request_observation,
        observations=observations,
        failed_stage_count=failed_stage_count,
        first_failed_stage=(
            first_failure.value if first_failure is not None else "none"
        ),
        decision_outcome=decision,
        g9a3_parser_contract_correction_eligible=eligible,
    )
    hook("complete")
    final_sidecar, final_hash = active_publisher.publish(finished)
    return DiagnosticResult(sidecar=final_sidecar, sidecar_sha256=final_hash)


def _decision_for_bounded_failure(
    failure: FailureCategory,
    progress: _RequestProgress,
) -> DecisionOutcome:
    if failure == FailureCategory.PROTOCOL_INTERNAL_FAILURE:
        return "Outcome C"
    if not progress.response_received and failure in {
        FailureCategory.SOURCE_TIMEOUT,
        FailureCategory.SOURCE_TRANSPORT_FAILURE,
    }:
        return "Outcome C"
    if failure in HTML_STAGE_FAILURES:
        return "Outcome B"
    return "Outcome B"


def real_transport_factory() -> httpx.AsyncBaseTransport:
    """Construct the sole approved public production transport for future use."""

    return httpx.AsyncHTTPTransport(retries=0)


class _SyntheticByteStream(httpx.AsyncByteStream):
    def __init__(self, body: bytes, state: SyntheticTransportState) -> None:
        self._body = body
        self._state = state
        self._iterated = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        if self._iterated:
            raise RuntimeError("Synthetic stream cannot be iterated twice.")
        self._iterated = True
        yield self._body

    async def aclose(self) -> None:
        self._state.close_count += 1


def offline_synthetic_transport_factory(
    state: SyntheticTransportState | None = None,
) -> httpx.AsyncBaseTransport:
    """Construct an in-memory transport used only by offline self-checks."""

    active_state = state or SyntheticTransportState()
    body = _complete_synthetic_html().encode("utf-8")

    async def handler(request: httpx.Request) -> httpx.Response:
        active_state.request_count += 1
        if active_state.request_count != 1 or not _request_matches_fixed_plan(request):
            raise AssertionError("Synthetic fixed-request contract failed.")
        return httpx.Response(
            200,
            headers={
                "Content-Type": "text/html; charset=UTF-8",
                "Content-Length": str(len(body)),
                "Connection": "close",
            },
            stream=_SyntheticByteStream(body, active_state),
            request=request,
        )

    return httpx.MockTransport(handler)


def _complete_synthetic_html() -> str:
    identity = f"{FIXED_SCHEME}://{FIXED_HOST}{FIXED_TARGET}"
    return (
        f'<html lang="en"><head><link rel="canonical" href="{identity}">'
        f'<meta property="og:url" content="{identity}"></head><body>'
        '<div class="apphub_AppName">Hades</div>'
        '<div class="game_description_snippet">Synthetic description.</div>'
        '<div id="game_area_description"><h2>About This Game</h2>'
        "<p>Synthetic about text.</p></div></body></html>"
    )


def _request_matches_fixed_plan(request: httpx.Request) -> bool:
    explicit_headers = {name.lower(): value for name, value in FIXED_PLAN.headers}
    request_headers = {name.lower(): value for name, value in request.headers.items()}
    return (
        request.method == FIXED_PLAN.method
        and request.url.scheme == FIXED_PLAN.scheme
        and request.url.host == FIXED_PLAN.host
        and request.url.port in {None, FIXED_PLAN.port}
        and request.url.path == FIXED_PLAN.target
        and request.url.query == b""
        and request.content == b""
        and all(
            request_headers.get(name) == value
            for name, value in explicit_headers.items()
        )
        and "cookie" not in request_headers
        and "authorization" not in request_headers
        and "proxy-authorization" not in request_headers
        and "referer" not in request_headers
    )


def run_self_check(
    *,
    temp_root: Path,
    forbidden_roots: Sequence[Path],
) -> dict[str, object]:
    """Run one offline synthetic lifecycle and remove every owned artifact."""

    validated_root = validate_external_temp_root(temp_root, forbidden_roots)
    owner = Path(tempfile.mkdtemp(prefix="g9a2-self-check-", dir=validated_root))
    sidecar = owner / "diagnostic-sidecar.json"
    state = SyntheticTransportState()
    try:
        result = asyncio.run(
            run_diagnostic(
                sidecar_path=sidecar,
                execution_id="g9a2-self-check",
                protocol_sha256="0" * 64,
                transport_factory=lambda: offline_synthetic_transport_factory(state),
            )
        )
        if (
            result.sidecar.decision_outcome != "Outcome B"
            or result.sidecar.first_failed_stage != "none"
            or state.request_count != 1
        ):
            raise HarnessError("Offline self-check failed.")
        cleanup_owned_artifacts(sidecar_path=sidecar, owner_root=owner)
    except Exception:
        _best_effort_owned_cleanup(sidecar, owner)
        raise HarnessError("Offline self-check failed.") from None
    if owner.exists():
        raise HarnessError("Offline self-check cleanup failed.")
    return {
        "mode": "self-check",
        "offline": True,
        "passed": True,
        "provider_request_count": 0,
        "synthetic_request_count": state.request_count,
        "real_transport_construction_count": 0,
        "artifacts_remaining": 0,
    }


def remove_proxy_environment_names() -> None:
    """Remove ambient proxy names without reading, printing, or retaining values."""

    for name in PROXY_ENV_NAMES:
        if name in os.environ:
            del os.environ[name]


def validate_external_temp_root(
    temp_root: Path,
    forbidden_roots: Sequence[Path],
) -> Path:
    if not temp_root.is_absolute() or not forbidden_roots:
        raise HarnessUsageError("External temporary root validation failed.")
    root = temp_root.resolve(strict=True)
    if not root.is_dir() or _has_reparse_ambiguity(root):
        raise HarnessUsageError("External temporary root validation failed.")
    for forbidden in forbidden_roots:
        if not forbidden.is_absolute():
            raise HarnessUsageError("Forbidden root validation failed.")
        resolved_forbidden = forbidden.resolve(strict=False)
        if _path_contains(resolved_forbidden, root) or _path_contains(
            root, resolved_forbidden
        ):
            raise HarnessUsageError("External temporary root validation failed.")
    return root


def validate_sidecar_destination(
    sidecar_path: Path,
    forbidden_roots: Sequence[Path],
) -> tuple[Path, Path]:
    if not sidecar_path.is_absolute():
        raise HarnessUsageError("Sidecar destination validation failed.")
    if sidecar_path.exists():
        raise HarnessUsageError("Sidecar destination validation failed.")
    owner = sidecar_path.parent.resolve(strict=True)
    validate_external_temp_root(owner, forbidden_roots)
    if any(owner.iterdir()):
        raise HarnessUsageError("Sidecar owner must be empty.")
    resolved_sidecar = owner / sidecar_path.name
    if resolved_sidecar.with_name(f"{resolved_sidecar.name}.tmp").exists():
        raise HarnessUsageError("Sidecar destination validation failed.")
    return resolved_sidecar, owner


def cleanup_owned_artifacts(*, sidecar_path: Path, owner_root: Path) -> None:
    owner = owner_root.resolve(strict=True)
    if _has_reparse_ambiguity(owner):
        raise SidecarIntegrityError("Owned cleanup validation failed.")
    expected_sidecar = owner / sidecar_path.name
    if (
        sidecar_path.parent.resolve(strict=True) != owner
        or expected_sidecar != sidecar_path
    ):
        raise SidecarIntegrityError("Owned cleanup validation failed.")
    temp_path = sidecar_path.with_name(f"{sidecar_path.name}.tmp")
    allowed_children = {sidecar_path, temp_path}
    if any(child not in allowed_children for child in owner.iterdir()):
        raise SidecarIntegrityError("Owned cleanup refused a nonempty directory.")
    for target in (temp_path, sidecar_path):
        if not target.exists():
            continue
        if target.is_dir() or target.is_symlink() or _has_reparse_ambiguity(target):
            raise SidecarIntegrityError("Owned cleanup validation failed.")
        target.unlink()
        if target.exists():
            raise SidecarIntegrityError("Owned cleanup failed.")
    if any(owner.iterdir()):
        raise SidecarIntegrityError("Owned cleanup refused a nonempty directory.")
    owner.rmdir()
    if owner.exists():
        raise SidecarIntegrityError("Owned cleanup failed.")


def _best_effort_owned_cleanup(sidecar_path: Path, owner_root: Path) -> None:
    try:
        cleanup_owned_artifacts(sidecar_path=sidecar_path, owner_root=owner_root)
    except Exception:
        pass


def _has_reparse_ambiguity(path: Path) -> bool:
    current = path
    while True:
        try:
            attributes = getattr(os.lstat(current), "st_file_attributes", 0)
        except OSError:
            return True
        if current.is_symlink() or attributes & 0x400:
            return True
        if current.parent == current:
            return False
        current = current.parent


def _path_contains(root: Path, candidate: Path) -> bool:
    root_text = os.path.normcase(str(root))
    candidate_text = os.path.normcase(str(candidate))
    return candidate_text == root_text or candidate_text.startswith(
        root_text.rstrip("\\/") + os.sep
    )


def _format_utc(value: datetime) -> str:
    if value.tzinfo is None:
        raise HarnessError("UTC clock validation failed.")
    utc_value = value.astimezone(UTC)
    milliseconds = utc_value.microsecond // 1000
    return utc_value.strftime("%Y-%m-%dT%H:%M:%S.") + f"{milliseconds:03d}Z"


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _no_state_boundary_action(_state: SidecarState) -> None:
    return None


def _parse_flag_values(
    values: Sequence[str],
    *,
    allowed: frozenset[str],
    repeatable: frozenset[str] = frozenset(),
    switches: frozenset[str] = frozenset(),
) -> dict[str, list[str]]:
    parsed: dict[str, list[str]] = {}
    index = 0
    while index < len(values):
        flag = values[index]
        if flag not in allowed:
            raise HarnessUsageError("Unsupported command argument.")
        if flag in switches:
            if flag in parsed:
                raise HarnessUsageError("Duplicate command argument.")
            parsed[flag] = []
            index += 1
            continue
        if index + 1 >= len(values) or values[index + 1].startswith("--"):
            raise HarnessUsageError("Missing command argument value.")
        if flag in parsed and flag not in repeatable:
            raise HarnessUsageError("Duplicate command argument.")
        parsed.setdefault(flag, []).append(values[index + 1])
        index += 2
    return parsed


def _require_one(parsed: Mapping[str, list[str]], flag: str) -> str:
    values = parsed.get(flag)
    if values is None or len(values) != 1:
        raise HarnessUsageError("Required command authority is missing.")
    return values[0]


def _require_forbidden_roots(parsed: Mapping[str, list[str]]) -> tuple[Path, ...]:
    values = parsed.get("--forbidden-root")
    if not values:
        raise HarnessUsageError("Required forbidden roots are missing.")
    roots = tuple(Path(value) for value in values)
    if any(not root.is_absolute() for root in roots):
        raise HarnessUsageError("Forbidden root validation failed.")
    return roots


def _validate_protocol_authority(path_value: str, expected_hash: str) -> None:
    if not HEX_64_PATTERN.fullmatch(expected_hash):
        raise HarnessUsageError("Protocol authority validation failed.")
    path = Path(path_value)
    if (
        not path.is_absolute()
        or not path.is_file()
        or path.is_symlink()
        or _has_reparse_ambiguity(path)
    ):
        raise HarnessUsageError("Protocol authority validation failed.")
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_hash:
        raise HarnessUsageError("Protocol authority validation failed.")


def _execute_command(
    values: Sequence[str],
    *,
    execute_transport_factory: TransportFactory,
) -> dict[str, object]:
    allowed = frozenset(
        {
            "--allow-live-request",
            "--execution-authority-id",
            "--protocol-path",
            "--protocol-sha256",
            "--sidecar-path",
            "--forbidden-root",
        }
    )
    parsed = _parse_flag_values(
        values,
        allowed=allowed,
        repeatable=frozenset({"--forbidden-root"}),
        switches=frozenset({"--allow-live-request"}),
    )
    if "--allow-live-request" not in parsed:
        raise HarnessUsageError("Explicit live-request authority is missing.")
    execution_id = _require_one(parsed, "--execution-authority-id")
    protocol_path = _require_one(parsed, "--protocol-path")
    protocol_sha256 = _require_one(parsed, "--protocol-sha256")
    sidecar_value = _require_one(parsed, "--sidecar-path")
    forbidden_roots = _require_forbidden_roots(parsed)
    if not EXECUTION_ID_PATTERN.fullmatch(execution_id):
        raise HarnessUsageError("Execution authority validation failed.")
    _validate_protocol_authority(protocol_path, protocol_sha256)
    sidecar_path, owner = validate_sidecar_destination(
        Path(sidecar_value), forbidden_roots
    )
    run_self_check(temp_root=owner, forbidden_roots=forbidden_roots)
    remove_proxy_environment_names()
    result = asyncio.run(
        run_diagnostic(
            sidecar_path=sidecar_path,
            execution_id=execution_id,
            protocol_sha256=protocol_sha256,
            transport_factory=execute_transport_factory,
        )
    )
    return {
        "mode": "execute",
        "completed": True,
        "request_count": result.sidecar.request_count,
        "response_received": result.sidecar.request.response_received,
        "decision_outcome": result.sidecar.decision_outcome,
        "failure_category": result.sidecar.request.failure_category,
        "sidecar_sha256": result.sidecar_sha256,
    }


def main(
    argv: Sequence[str] | None = None,
    *,
    execute_transport_factory: TransportFactory | None = None,
) -> int:
    """Own the explicit self-check and future-authority execute commands."""

    arguments = list(argv if argv is not None else sys.argv[1:])
    try:
        if not arguments:
            raise HarnessUsageError("A command is required.")
        command, values = arguments[0], arguments[1:]
        if command == "self-check":
            parsed = _parse_flag_values(
                values,
                allowed=frozenset({"--temp-root", "--forbidden-root"}),
                repeatable=frozenset({"--forbidden-root"}),
            )
            result = run_self_check(
                temp_root=Path(_require_one(parsed, "--temp-root")),
                forbidden_roots=_require_forbidden_roots(parsed),
            )
        elif command == "execute":
            result = _execute_command(
                values,
                execute_transport_factory=(
                    execute_transport_factory or real_transport_factory
                ),
            )
        else:
            raise HarnessUsageError("Unsupported command.")
    except HarnessError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(result, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
