"""Closed contracts for the isolated release-binary black-box profile."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TypeAlias, cast

JSON: TypeAlias = None | bool | int | float | str | list["JSON"] | dict[str, "JSON"]
Record: TypeAlias = dict[str, JSON]
BASELINE = "707699b9d8b96a20781926b1c558c34499f0558d"
CORRECTION_GRANT = "p0bb-budget-artifact-closure-correction-20260907"
CORRECTION_DIRECTORY = "gmi-auth0-p0bb-closure-correction"
BUDGET_SCHEMA = "gmi_auth0_correction_budget_v1"
TASK_CAPACITY = {
    "received": 64,
    "tls_connections": 96,
    "tls_failures": 16,
    "effects": 3,
    "additional_received": 8,
    "reconciliations": 8,
    "plugin_connections": 64,
}
PROFILE = "p0_isolated_blackbox_v1"
SUITE = "fresh-basic-blackbox"
BUNDLE_SCHEMA = "gmi_auth0_synthetic_bundle_v1"
RUN_SCHEMA = "gmi_auth0_synthetic_run_v2"
SUMMARY_SCHEMA = "gmi_auth0_synthetic_summary_v2"
EVENT_SCHEMA = "gmi_auth0_synthetic_observation_v2"
PROVIDER = "registry.terraform.io/auth0/auth0"
TF_VERSION = "1.15.9"
PROVIDER_VERSION = "1.56.0"
SOURCE_COMMITS: Record = {
    "terraform": "87488977e32a400445e0c0b4d95c0713a5eee941",
    "provider": "573bb7646fdcd2b4bb19064c36ae5622dfe0e876",
}
EXECUTABLE_HASHES = {
    "bin/terraform": "c39d41adb17963bac5dd610ad47815dd81e945371a7cabc344a45d63b1b093bd",
    "mirror/registry.terraform.io/auth0/auth0/1.56.0/linux_amd64/terraform-provider-auth0_v1.56.0": "e90d4c9f3f41da8c1645f18e62164bcb992cdcdfc7c84624c02b293279414559",
    "python/bin/python3.13": "93a93f4c8af5ae6f127fb0310f923d5fab89eb7257a0b801eec2e44b3f199840",
    "bin/bwrap": "f8f0eb5891a475ce6411b028311fbf6b4933052363fe1a9b903944b994ab7c3f",
}
QUALIFIED_BUNDLE_HASH = (
    "647c5ee6e7ecab9e76ad8ba54d869c1c7c473dd255478741d037464d9e30d696"
)
MIRROR = "mirror/registry.terraform.io/auth0/auth0/1.56.0/linux_amd64"
LOCK_H1 = "h1:63iVrTRd6MI+ms1rBbea0VZ+RUwOGpZU5fbADKliTw4="
LOCK_ZH = "zh:917d48ee0666a1d49c875901fb37cdfd9f6f826aea598ed260271fb66d589d40"
SOURCE_FILES = (
    "run_proof.py",
    "worker.py",
    "contract.py",
    "isolation.py",
    "synthetic_api.py",
    "artifact_scan.py",
    "tests/test_contract.py",
    "tests/test_artifact_scan.py",
    "cases/fresh_basic/main.tf",
    "cases/fresh_basic/.terraform.lock.hcl",
    "README.md",
)
RUNTIME_FILES = SOURCE_FILES[:6]
CASE_IDS = ("Q0", "Q1", "Q2", "Q3", "Q4")
COMMANDS: tuple[tuple[str, ...], ...] = (
    ("version", "-json"),
    ("fmt", "-check", "-no-color", "main.tf"),
    ("init", "-backend=false", "-input=false", "-lockfile=readonly", "-no-color"),
    ("validate", "-no-color"),
    ("providers", "schema", "-json"),
    (
        "plan",
        "-input=false",
        "-no-color",
        "-parallelism=1",
        "-refresh=false",
        "-detailed-exitcode",
        "-out=initial.tfplan",
    ),
    ("show", "-json", "initial.tfplan"),
    ("apply", "-input=false", "-no-color", "-parallelism=1", "initial.tfplan"),
    ("show", "-json", "terraform.tfstate"),
    ("output", "-json"),
)
COMMAND_IDS = (
    "version",
    "fmt",
    "init",
    "validate",
    "schema",
    "plan",
    "show_plan",
    "apply",
    "show_state",
    "output",
)
COUNTERS = (
    "attempted",
    "received",
    "admitted",
    "completed",
    "effects",
    "reconciliations",
    "retries",
    "tls_connections",
    "tls_failures",
    "redirects",
    "additional_received",
    "token_posts_received",
    "redirects_emitted",
)
CLIENT_COUNTERS = ("attempted", "retries", "redirects")
CLIENT_STAGES = (
    "do_invocations",
    "roundtrip_invocations",
    "retry_scheduled",
    "retry_cancelled",
    "connect_starts",
    "tls_starts",
    "tls_failures",
    "write_started",
    "write_partial",
    "write_complete",
    "write_failed",
    "flush_complete",
    "dispatch_terminal",
)
KINDS = (
    "producer_ready",
    "producer_fault",
    "producer_end",
    "process_start",
    "process_end",
    "ipc_open",
    "ipc_close",
    "capture_ready",
    "capture_end",
    "deadline_expired",
    "termination_sent",
    "process_reaped",
    "thread_joined",
    "connection_accepted",
    "connection_closed",
    "tls_start",
    "tls_end",
    "ingress_start",
    "ingress_rejected",
    "request_admitted",
    "request_completed",
    "effect_committed",
    "reservation_used",
    "artifact_checked",
    "journal_sealed",
)
PRODUCERS = ("server", "supervisor", "capture", "scanner")
EVENT_KEYS = (
    "schema",
    "evidence_profile",
    "run_id",
    "case_id",
    "command_id",
    "producer_id",
    "producer_epoch",
    "seq",
    "monotonic_ns",
    "process_ref",
    "endpoint_ref",
    "connection_ref",
    "request_ref",
    "effect_ref",
    "reservation_ref",
    "kind",
    "result",
    "byte_count",
    "safe_detail",
)
BUDGETS: Record = {
    "api_case": 16,
    "api_aggregate": 64,
    "tls_case": 24,
    "tls_aggregate": 96,
    "tls_failures_case": 8,
    "tls_failures_aggregate": 16,
    "additional_case": 3,
    "additional_aggregate": 8,
    "effects_aggregate": 3,
    "reconciliation_case": 2,
    "reconciliation_aggregate": 8,
    "command_seconds": 120,
    "case_seconds": 300,
    "suite_seconds": 900,
    "q2_cutoff_seconds": 15,
    "term_seconds": 2,
    "reap_seconds": 5,
    "probe_seconds": 5,
    "probes_total_seconds": 30,
    "body_bytes": 65536,
    "header_bytes": 16384,
    "service_connections": 16,
    "service_threads": 16,
    "ipc_concurrent": 4,
    "ipc_command": 8,
    "ipc_suite": 64,
    "stream_bytes": 8388608,
    "artifact_bytes": 16777216,
    "state_bytes": 33554432,
    "plan_bytes": 33554432,
    "plan_expanded_bytes": 67108864,
    "zip_entries": 128,
    "decode_depth": 32,
    "decode_nodes": 100000,
    "scalar_bytes": 4194304,
    "case_bytes": 134217728,
    "suite_bytes": 536870912,
    "scan_artifact_seconds": 30,
    "scan_case_seconds": 120,
}
RESIDUAL_GATES = (
    "strict_P0_G-OBS-CLIENT",
    "P1",
    "P2",
    "complete_L3",
    "L4",
    "W3",
    "Resend_whole_object_exception",
    "W4_W5_W6_W7_6a_W8",
    "BFF_React_6b",
    "AuthDB-4_operator_MFA_lifecycle_audit_quota",
    "PostgreSQL_report_project",
    "filesystem_migration_export_delete",
    "selected_sources",
    "hosted_security_recovery",
    "compatibility_formative_Gates1-6",
)


LIFECYCLE_BASELINE = "256d2f8412b36ec63257557af877f7005bd98d71"
LIFECYCLE_CONTRACT = "eb98d0f4cbc273b9a23b06e6c8b746d749cb7f5d"
LIFECYCLE_PROFILE = "credential_lifecycle_c2_c4_blackbox_v1"
LIFECYCLE_SUITE = "credential-lifecycle-c2-c4-blackbox"
LIFECYCLE_FIXTURES = (
    "cases/credential_lifecycle/main.tf",
    "cases/credential_lifecycle/.terraform.lock.hcl",
)
LIFECYCLE_SOURCES = SOURCE_FILES + LIFECYCLE_FIXTURES
CHECKPOINT_SCHEMA = "gmi_auth0_credential_lifecycle_checkpoint_v1"
REGISTRY_SCHEMA = "gmi_auth0_synthetic_input_registry_v2"
BUDGET_FIELDS = tuple(TASK_CAPACITY)


@dataclass(frozen=True)
class SuiteContract:
    """Source-owned selection; no caller-controlled policy or grant location."""

    suite: str
    profile: str
    baseline: str
    grant: str
    directory: str
    event_schema: str
    run_schema: str
    summary_schema: str
    budget_schema: str
    capacity: tuple[int, ...]
    lifecycle: bool = False
    c5: bool = False

    @property
    def cases(self) -> tuple[str, ...]:
        return (
            CASE_IDS
            + (("LC",) if self.lifecycle else ())
            + (C5_CASES if self.c5 else ())
        )

    @property
    def limits(self) -> dict[str, int]:
        return dict(zip(BUDGET_FIELDS, self.capacity, strict=True))

    @property
    def contract_blob(self) -> str:
        return C5_CONTRACT_BLOB if self.c5 else LIFECYCLE_CONTRACT

    @property
    def checkpoint_ids(self) -> tuple[str, ...]:
        return CHECKPOINT_IDS + (C5_CHECKPOINT_IDS if self.c5 else ())

    @property
    def groups(self) -> tuple[str, ...]:
        return tuple(C5_CAPS) if self.c5 else ("compatibility", "LC", *LIFECYCLE_STAGES)


LEGACY_CONTRACT = SuiteContract(
    SUITE,
    PROFILE,
    BASELINE,
    CORRECTION_GRANT,
    CORRECTION_DIRECTORY,
    EVENT_SCHEMA,
    RUN_SCHEMA,
    SUMMARY_SCHEMA,
    BUDGET_SCHEMA,
    tuple(TASK_CAPACITY.values()),
)
LIFECYCLE_SUITE_CONTRACT = SuiteContract(
    LIFECYCLE_SUITE,
    LIFECYCLE_PROFILE,
    LIFECYCLE_BASELINE,
    "credential-lifecycle-c2-c4-repair-native-v5",
    "gmi-auth0-credential-lifecycle-c2-c4-repair-v5",
    "gmi_auth0_synthetic_observation_v3",
    "gmi_auth0_credential_lifecycle_run_v1",
    "gmi_auth0_credential_lifecycle_summary_v1",
    "gmi_auth0_synthetic_budget_v2",
    (95, 134, 28, 7, 20, 0, 336),
    True,
)
C5_BASELINE = "cc00f834b900760837026b51f9610c517de7e574"
C5_CONTRACT_BLOB = "d87b63ac285a90ffa4df0b4751caeff2a846b478"
C5_SUITE = "secret-response-c5-blackbox"
C5_PROFILE = "secret_response_c5_blackbox_v1"
C5_CHECKPOINT_SCHEMA = "gmi_auth0_secret_response_c5_checkpoint_v1"
C5_REGISTRY_SCHEMA = "gmi_auth0_secret_response_c5_input_registry_v1"
C5_TERMINAL_SCHEMA = "gmi_auth0_secret_response_c5_terminal_v1"
C5_SOURCES = LIFECYCLE_SOURCES
C5_CASES = ("C5C", "C5M", "C5N", "C5E")
C5_STAGES = ("B", "N", "R", "U")
C5_VARIANTS = MappingProxyType(
    dict(zip(C5_CASES, ("nonempty", "missing", "null", "empty"), strict=True))
)
C5_SUITE_CONTRACT = SuiteContract(
    C5_SUITE,
    C5_PROFILE,
    C5_BASELINE,
    "secret-response-c5-repair-2-native-v1",
    "gmi-auth0-secret-response-c5-repair-2-v1",
    "gmi_auth0_synthetic_observation_v4",
    "gmi_auth0_secret_response_c5_run_v1",
    "gmi_auth0_secret_response_c5_summary_v1",
    "gmi_auth0_secret_response_c5_budget_v1",
    (187, 254, 60, 23, 52, 0, 1136),
    True,
    True,
)
SUITE_CONTRACTS = MappingProxyType(
    {
        SUITE: LEGACY_CONTRACT,
        LIFECYCLE_SUITE: LIFECYCLE_SUITE_CONTRACT,
        C5_SUITE: C5_SUITE_CONTRACT,
    }
)


@dataclass(frozen=True)
class LifecycleCommand:
    stage: str
    command: str
    arguments: tuple[str, ...]
    expected_exit: int

    @property
    def checkpoint(self) -> str:
        return self.stage + "_" + self.command


# Literal argv from G17Z Section 4. These rows are the only LC engine commands.
LIFECYCLE_COMMANDS = (
    LifecycleCommand("LC1", "version", ("version", "-json"), 0),
    LifecycleCommand("LC1", "fmt", ("fmt", "-check", "-no-color", "main.tf"), 0),
    LifecycleCommand(
        "LC1",
        "init",
        ("init", "-backend=false", "-input=false", "-lockfile=readonly", "-no-color"),
        0,
    ),
    LifecycleCommand("LC1", "validate", ("validate", "-no-color"), 0),
    LifecycleCommand("LC1", "schema", ("providers", "schema", "-json"), 0),
    LifecycleCommand(
        "LC1",
        "plan",
        (
            "plan",
            "-input=false",
            "-no-color",
            "-parallelism=1",
            "-refresh=false",
            "-detailed-exitcode",
            "-out=lc1-bootstrap.tfplan",
        ),
        2,
    ),
    LifecycleCommand("LC1", "show_plan", ("show", "-json", "lc1-bootstrap.tfplan"), 0),
    LifecycleCommand(
        "LC1",
        "apply",
        (
            "apply",
            "-input=false",
            "-no-color",
            "-parallelism=1",
            "lc1-bootstrap.tfplan",
        ),
        0,
    ),
    LifecycleCommand("LC1", "show_state", ("show", "-json", "terraform.tfstate"), 0),
    LifecycleCommand("LC1", "output", ("output", "-json"), 0),
    LifecycleCommand(
        "LC2",
        "plan",
        (
            "plan",
            "-input=false",
            "-no-color",
            "-parallelism=1",
            "-refresh=true",
            "-detailed-exitcode",
            "-out=lc2-same.tfplan",
        ),
        0,
    ),
    LifecycleCommand("LC2", "show_plan", ("show", "-json", "lc2-same.tfplan"), 0),
    LifecycleCommand(
        "LC2",
        "apply",
        ("apply", "-input=false", "-no-color", "-parallelism=1", "lc2-same.tfplan"),
        0,
    ),
    LifecycleCommand("LC2", "show_state", ("show", "-json", "terraform.tfstate"), 0),
    LifecycleCommand("LC2", "output", ("output", "-json"), 0),
    LifecycleCommand(
        "LC3",
        "plan",
        (
            "plan",
            "-input=false",
            "-no-color",
            "-parallelism=1",
            "-refresh=true",
            "-detailed-exitcode",
            "-out=lc3-diagnostic.tfplan",
        ),
        0,
    ),
    LifecycleCommand("LC3", "show_plan", ("show", "-json", "lc3-diagnostic.tfplan"), 0),
    LifecycleCommand("LC3", "show_state", ("show", "-json", "terraform.tfstate"), 0),
    LifecycleCommand("LC3", "output", ("output", "-json"), 0),
    LifecycleCommand(
        "LC4",
        "plan",
        (
            "plan",
            "-input=false",
            "-no-color",
            "-parallelism=1",
            "-refresh-only",
            "-refresh=true",
            "-detailed-exitcode",
            "-out=lc4-refresh-v1.tfplan",
        ),
        0,
    ),
    LifecycleCommand("LC4", "show_plan", ("show", "-json", "lc4-refresh-v1.tfplan"), 0),
    LifecycleCommand(
        "LC4",
        "apply",
        (
            "apply",
            "-input=false",
            "-no-color",
            "-parallelism=1",
            "lc4-refresh-v1.tfplan",
        ),
        0,
    ),
    LifecycleCommand("LC4", "show_state", ("show", "-json", "terraform.tfstate"), 0),
    LifecycleCommand("LC4", "output", ("output", "-json"), 0),
    LifecycleCommand(
        "LC5",
        "plan",
        (
            "plan",
            "-input=false",
            "-no-color",
            "-parallelism=1",
            "-refresh=true",
            "-detailed-exitcode",
            "-out=lc5-advance.tfplan",
        ),
        2,
    ),
    LifecycleCommand("LC5", "show_plan", ("show", "-json", "lc5-advance.tfplan"), 0),
    LifecycleCommand(
        "LC5",
        "apply",
        ("apply", "-input=false", "-no-color", "-parallelism=1", "lc5-advance.tfplan"),
        0,
    ),
    LifecycleCommand("LC5", "show_state", ("show", "-json", "terraform.tfstate"), 0),
    LifecycleCommand("LC5", "output", ("output", "-json"), 0),
    LifecycleCommand(
        "LC6",
        "plan",
        (
            "plan",
            "-input=false",
            "-no-color",
            "-parallelism=1",
            "-refresh-only",
            "-refresh=true",
            "-detailed-exitcode",
            "-out=lc6-refresh-v2.tfplan",
        ),
        0,
    ),
    LifecycleCommand("LC6", "show_plan", ("show", "-json", "lc6-refresh-v2.tfplan"), 0),
    LifecycleCommand(
        "LC6",
        "apply",
        (
            "apply",
            "-input=false",
            "-no-color",
            "-parallelism=1",
            "lc6-refresh-v2.tfplan",
        ),
        0,
    ),
    LifecycleCommand("LC6", "show_state", ("show", "-json", "terraform.tfstate"), 0),
    LifecycleCommand("LC6", "output", ("output", "-json"), 0),
)
LIFECYCLE_STAGES = ("LC1", "LC2", "LC3", "LC4", "LC5", "LC6")
CHECKPOINT_IDS = ("LC0",) + tuple(row.checkpoint for row in LIFECYCLE_COMMANDS)
LIFECYCLE_CAPS = MappingProxyType(
    {
        "LC1": (8, 12, 2, 3, 2, 0, 80),
        "LC2": (4, 4, 2, 0, 2, 0, 40),
        "LC3": (4, 4, 2, 0, 2, 0, 32),
        "LC4": (4, 4, 2, 0, 2, 0, 40),
        "LC5": (7, 10, 2, 1, 2, 0, 40),
        "LC6": (4, 4, 2, 0, 2, 0, 40),
    }
)
LIFECYCLE_WINDOWS = MappingProxyType(
    {
        "LC1_apply": ("CREATE", "FULL", "SELECT", "METHOD", "SECRET1", "FULL"),
        "LC2_plan": ("FULL", "FULL"),
        "LC3_plan": ("FULL", "FULL"),
        "LC4_plan": ("FULL", "FULL"),
        "LC5_plan": ("FULL", "FULL"),
        "LC5_apply": ("SELECT", "SECRET2", "FULL"),
        "LC6_plan": ("FULL", "FULL"),
    }
)


@dataclass(frozen=True)
class C5Command:
    """One source-owned command in one fresh C5 case."""

    case_id: str
    stage: str
    command: str
    arguments: tuple[str, ...]
    expected_exit: int

    @property
    def checkpoint(self) -> str:
        return self.case_id + "_" + self.stage + "_" + self.command


C5_PLAN_FILES = MappingProxyType(
    {
        "B": "c5-b-bootstrap.tfplan",
        "N": "c5-n-same.tfplan",
        "R": "c5-r-refresh.tfplan",
        "U": "c5-u-advance.tfplan",
    }
)
C5_COMMANDS = tuple(
    C5Command(case, stage, command, arguments, expected_exit)
    for case in C5_CASES
    for stage in C5_STAGES
    for command, arguments, expected_exit in (
        (
            tuple(
                (command, arguments, 0)
                for command, arguments in zip(
                    COMMAND_IDS[:5], COMMANDS[:5], strict=True
                )
            )
            if stage == "B"
            else ()
        )
        + (
            (
                "plan",
                (
                    "plan",
                    "-input=false",
                    "-no-color",
                    "-parallelism=1",
                    "-refresh-only"
                    if stage == "R"
                    else "-refresh=false"
                    if stage == "B"
                    else "-refresh=true",
                    "-detailed-exitcode",
                    "-out=" + C5_PLAN_FILES[stage],
                ),
                2 if stage in ("B", "U") else 0,
            ),
            ("show_plan", ("show", "-json", C5_PLAN_FILES[stage]), 0),
            (
                "apply",
                (
                    "apply",
                    "-input=false",
                    "-no-color",
                    "-parallelism=1",
                    C5_PLAN_FILES[stage],
                ),
                0,
            ),
            ("show_state", ("show", "-json", "terraform.tfstate"), 0),
            ("output", ("output", "-json"), 0),
        )
    )
)
C5_CHECKPOINT_IDS = tuple(
    checkpoint
    for case in C5_CASES
    for checkpoint in (case + "0",)
    + tuple(row.checkpoint for row in C5_COMMANDS if row.case_id == case)
)
C5_WINDOWS = MappingProxyType(
    {
        case + "_" + command: window
        for case in C5_CASES
        for command, window in (
            ("B_apply", ("CREATE", "FULL", "SELECT", "METHOD", "SECRET1", "FULL")),
            ("N_plan", ("FULL", "FULL")),
            ("R_plan", ("FULL", "FULL")),
            ("U_plan", ("FULL", "FULL")),
            ("U_apply", ("SELECT", "SECRET2", "FULL")),
        )
    }
)
C5_CAPS = MappingProxyType(
    {
        "compatibility": (64, 96, 16, 3, 8, 0, 64),
        "LC": (31, 38, 12, 4, 12, 0, 272),
        **LIFECYCLE_CAPS,
        "C5": (92, 120, 32, 16, 32, 0, 800),
        **{case: (23, 30, 8, 4, 8, 0, 200) for case in C5_CASES},
        **{
            case + "_" + stage: limits
            for case in C5_CASES
            for stage, limits in (
                ("B", (8, 12, 2, 3, 2, 0, 80)),
                ("N", (4, 4, 2, 0, 2, 0, 40)),
                ("R", (4, 4, 2, 0, 2, 0, 40)),
                ("U", (7, 10, 2, 1, 2, 0, 40)),
            )
        },
    }
)


class Invalid(Exception):
    """Invalid evidence; only fixed safe codes cross the process boundary."""


class Failure(Exception):
    """A valid observation establishes a semantic or omission failure."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise Invalid(code)


def mapping(value: JSON, keys: tuple[str, ...] | None = None) -> Record:
    require(isinstance(value, dict), "object_required")
    result = cast(Record, value)
    if keys is not None:
        require(set(result) == set(keys), "closed_keys")
    return result


def sequence(value: JSON) -> list[JSON]:
    require(isinstance(value, list), "array_required")
    return cast(list[JSON], value)


def string(value: JSON) -> str:
    require(type(value) is str, "string_required")
    return cast(str, value)


def integer(value: JSON, minimum: int = 0) -> int:
    require(type(value) is int, "integer_required")
    result = cast(int, value)
    require(result >= minimum, "integer_range")
    return result


def choice(value: JSON, allowed: tuple[str, ...]) -> str:
    result = string(value)
    require(result in allowed, "closed_enum")
    return result


def digest(value: JSON, length: int = 64) -> str:
    result = string(value)
    require(
        re.fullmatch("[0-9a-f]{" + str(length) + "}", result) is not None,
        "digest_format",
    )
    return result


def reference(value: JSON) -> str:
    result = string(value)
    require(
        re.fullmatch(r"[A-Za-z0-9_-]{1,100}", result) is not None, "reference_format"
    )
    return result


def _pairs(items: list[tuple[str, JSON]]) -> Record:
    result: Record = {}
    for key, value in items:
        require(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def _nonfinite(_: str) -> JSON:
    raise Invalid("nonfinite_json")


def strict_json(raw: bytes | str) -> JSON:
    try:
        value = cast(
            JSON, json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite)
        )
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise Invalid("malformed_json") from exc
    nodes = 0

    def check(item: JSON, depth: int) -> None:
        nonlocal nodes
        nodes += 1
        require(nodes <= 100000 and depth <= 32, "json_limit")
        if isinstance(item, float):
            require(math.isfinite(item), "nonfinite_json")
        elif isinstance(item, str):
            require(len(item.encode("utf-8")) <= 4194304, "json_scalar_limit")
        elif isinstance(item, list):
            for child in item:
                check(child, depth + 1)
        elif isinstance(item, dict):
            for key, child in item.items():
                check(key, depth + 1)
                check(child, depth + 1)

    check(value, 0)
    return value


def encode(value: JSON) -> bytes:
    return (
        json.dumps(
            value,
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode("ascii")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def relative_path(value: JSON) -> str:
    result = string(value)
    require(
        bool(result)
        and not result.startswith("/")
        and "\\" not in result
        and all(part not in ("", ".", "..") for part in result.split("/"))
        and ":" not in result
        and "\x00" not in result,
        "relative_path",
    )
    return result


def private_ancestors(path: Path) -> None:
    require(path.is_absolute(), "absolute_path_required")
    for ancestor in (path, *path.parents):
        require(not ancestor.is_symlink(), "ancestor_symlink")
    require(path.resolve(strict=False) == path, "noncanonical_path")


def selected_suite(value: JSON) -> SuiteContract:
    name = choice(value, (SUITE, LIFECYCLE_SUITE, C5_SUITE))
    return SUITE_CONTRACTS[name]


def c5_command(checkpoint: JSON) -> C5Command:
    name = choice(checkpoint, tuple(row.checkpoint for row in C5_COMMANDS))
    return next(row for row in C5_COMMANDS if row.checkpoint == name)


def c5_input(stage: str) -> tuple[str, int]:
    choice(stage, C5_STAGES)
    return ("V2", 2) if stage == "U" else ("V1", 1)


def c5_command_cap(checkpoint: str) -> dict[str, int]:
    row = c5_command(checkpoint)
    window = C5_WINDOWS.get(row.checkpoint, ())
    http = len(window)
    effects = sum(step in ("CREATE", "METHOD", "SECRET1", "SECRET2") for step in window)
    limits = (
        (http + 2, 2 * http, 2, effects, 2, 0, 8) if http else (0, 0, 0, 0, 0, 0, 8)
    )
    return dict(zip(BUDGET_FIELDS, limits, strict=True))


def lifecycle_command(checkpoint: JSON) -> LifecycleCommand:
    name = choice(checkpoint, CHECKPOINT_IDS[1:])
    return LIFECYCLE_COMMANDS[CHECKPOINT_IDS.index(name) - 1]


def lifecycle_input(stage: str) -> tuple[str, int]:
    choice(stage, LIFECYCLE_STAGES)
    return (
        ("D", 1)
        if stage == "LC3"
        else (("V2", 2) if stage in ("LC5", "LC6") else ("V1", 1))
    )


def packet_suite(packet: Record) -> SuiteContract:
    legacy_keys = (
        "case_id",
        "run_id",
        "mode",
        "source_hashes",
        "peer_port",
        "fault",
        "command_id",
    )
    suite = selected_suite(packet["suite"]) if "suite" in packet else LEGACY_CONTRACT
    mapping(
        packet,
        legacy_keys
        + (("suite", "evidence_profile", "checkpoint_id") if suite.lifecycle else ())
        + (("stage_id", "variant") if suite.c5 else ()),
    )
    case = choice(packet["case_id"], suite.cases)
    mode = choice(packet["mode"], ("case", "peer", "fault", "engine"))
    reference(packet["run_id"])
    hashes = mapping(
        packet["source_hashes"], LIFECYCLE_SOURCES if suite.lifecycle else SOURCE_FILES
    )
    for value in hashes.values():
        digest(value)
    command = packet["command_id"]
    fault = packet["fault"]
    if case == "Q4":
        choice(
            fault, ("server_sequence", "capture_loss", "lifetime_overflow", "stubborn")
        )
        require(
            mode == "fault" or (mode == "engine" and command == "stubborn"),
            "packet_fault_mode",
        )
    else:
        require(fault is None, "packet_unexpected_fault")
    if mode == "peer":
        require(case == "Q0" and packet["peer_port"] is None, "packet_peer_scope")
    elif case == "Q0":
        require(integer(packet["peer_port"], 1) < 65536, "packet_peer_port")
    else:
        require(packet["peer_port"] is None, "packet_unexpected_peer")
    if mode == "engine":
        if case in C5_CASES:
            c5_row = c5_command(packet.get("checkpoint_id"))
            require(
                c5_row.case_id == case
                and command == c5_row.command
                and packet.get("stage_id") == c5_row.stage,
                "c5_packet_command",
            )
        elif case == "LC":
            require(
                command == lifecycle_command(packet.get("checkpoint_id")).command,
                "lifecycle_packet_command",
            )
        elif case in ("Q1", "Q2"):
            choice(command, COMMAND_IDS)
        else:
            require(
                (case, command) in (("Q0", "ipc_probe"), ("Q4", "stubborn")),
                "packet_engine_scope",
            )
    else:
        require(command is None, "packet_initial_command")
        require(mode != "case" or case != "Q4", "packet_case_scope")
        require(mode != "fault" or case == "Q4", "packet_fault_scope")
    if suite.lifecycle:
        require(packet["evidence_profile"] == suite.profile, "packet_profile")
        checkpoint = packet["checkpoint_id"]
        if case in C5_CASES:
            require(suite.c5 and mode in ("case", "engine"), "c5_packet_mode")
            require(
                packet["variant"] == C5_VARIANTS[case]
                and (
                    mode == "engine"
                    or (checkpoint is None and packet["stage_id"] is None)
                ),
                "c5_packet_identity",
            )
        elif case == "LC":
            require(mode in ("case", "engine"), "lifecycle_packet_mode")
            require(mode == "engine" or checkpoint is None, "lifecycle_initial_packet")
        elif mode == "engine" and case != "Q4":
            expected = (
                "Q0_probe" if command == "ipc_probe" else case + "_" + string(command)
            )
            require(checkpoint == expected, "compatibility_checkpoint")
        else:
            require(checkpoint is None, "packet_initial_checkpoint")
    if suite.c5 and case not in C5_CASES:
        require(packet["variant"] == "not_applicable", "compatibility_packet_variant")
        expected_stage = (
            lifecycle_command(packet["checkpoint_id"]).stage
            if case == "LC" and mode == "engine"
            else None
        )
        require(packet["stage_id"] == expected_stage, "compatibility_packet_stage")
    return suite


def parse_cli(argv: list[str]) -> tuple[SuiteContract, Path, Path]:
    require(len(argv) == 6, "three_flags_required")
    fields: dict[str, str] = {}
    for offset in (0, 2, 4):
        key, value = argv[offset : offset + 2]
        require(
            key in ("--suite", "--bundle-root", "--evidence-root")
            and key not in fields
            and not value.startswith("--"),
            "cli_flags",
        )
        fields[key] = value
    suite = selected_suite(fields["--suite"])
    bundle, evidence = Path(fields["--bundle-root"]), Path(fields["--evidence-root"])
    private_ancestors(bundle)
    private_ancestors(evidence)
    require(bundle.is_dir() and not evidence.exists(), "root_existence")
    require(
        evidence.parent.is_dir()
        and evidence.parent.stat().st_uid == os.getuid()
        and os.access(evidence.parent, os.W_OK),
        "evidence_parent_ownership",
    )
    require(
        not evidence.is_relative_to(bundle) and not bundle.is_relative_to(evidence),
        "root_overlap",
    )
    return suite, bundle, evidence


STATE_KEYS = (
    "exists",
    "format",
    "sha256",
    "bytes",
    "lineage",
    "serial",
    "marker",
    "resource_ids",
)
SERVICE_KEYS = (
    "exists",
    "revision",
    "method",
    "secret_channel",
    "state_sha256",
    "effect_refs",
)
INPUT_KEYS = (
    "registry_sha256",
    "token_channel",
    "login_channel",
    "marker",
    "domain_ref",
    "hcl_sha256",
    "lock_sha256",
    "plan_sha256",
)
RESOURCE_ADDRESSES = ("auth0_client.synthetic", "auth0_client_credentials.synthetic")
CHECKPOINT_KEYS = (
    "schema",
    "run_id",
    "evidence_profile",
    "case_id",
    "checkpoint_id",
    "predecessor_manifest_sha256",
    "source_hashes",
    "bundle_manifest_sha256",
    "fixture_hashes",
    "input_binding",
    "starting_state",
    "ending_state",
    "service_before",
    "service_after",
    "commands",
    "artifacts",
    "producer_windows",
    "counts",
    "uncertainty",
    "validity",
    "omission",
    "sealed",
)
WINDOW_KEYS = (
    "producer_id",
    "producer_epoch",
    "first_seq",
    "final_seq",
    "produced",
    "delivered",
    "lost",
    "original_sha256",
    "original_bytes",
)
LIFECYCLE_CONTROL_IDS = (
    "lifecycle-current-v1",
    "lifecycle-current-v2",
    "lifecycle-backup-old-only",
    "lifecycle-plan-prev-old-only",
    "lifecycle-config-diagnostic",
    "lifecycle-all-five",
    "lifecycle-negative",
    "lifecycle-missing-snapshot",
    "lifecycle-tampered-snapshot",
    "lifecycle-wrong-input-version",
    "lifecycle-unregistered-input",
)


def validate_state_binding(raw: JSON) -> Record:
    value = mapping(raw, STATE_KEYS)
    require(type(value["exists"]) is bool, "state_exists_type")
    kind = choice(value["format"], ("absent", "empty_shell", "tfstate_v4"))
    if kind == "absent":
        require(
            value["exists"] is False
            and all(value[key] is None for key in STATE_KEYS[2:]),
            "absent_state_binding",
        )
    else:
        require(value["exists"] is True, "present_state_binding")
        digest(value["sha256"])
        integer(value["bytes"])
        if kind == "empty_shell":
            require(
                value["bytes"] == 0
                and value["sha256"] == sha256(b"")
                and all(value[key] is None for key in STATE_KEYS[4:]),
                "empty_shell_binding",
            )
        else:
            require(integer(value["bytes"], 1) <= 33554432, "state_binding_size")
            require(bool(string(value["lineage"])), "state_lineage_required")
            integer(value["serial"])
            require(integer(value["marker"], 1) in (1, 2), "state_marker")
            ids = mapping(value["resource_ids"], RESOURCE_ADDRESSES)
            require(
                all(item == "gmi-synthetic-client" for item in ids.values()),
                "state_resource_ids",
            )
    return value


def validate_service_binding(raw: JSON) -> Record:
    value = mapping(raw, SERVICE_KEYS)
    require(type(value["exists"]) is bool, "service_exists_type")
    revision = integer(value["revision"])
    require(revision <= 4, "service_revision_bound")
    refs = sequence(value["effect_refs"])
    require(
        refs == ["effect-" + str(i) for i in range(1, revision + 1)],
        "service_effect_refs",
    )
    if value["exists"] is False:
        require(
            revision == 0
            and value["method"] is None
            and value["secret_channel"] == "absent"
            and value["state_sha256"] is None,
            "absent_service",
        )
    else:
        require(revision in (1, 2, 3, 4), "service_revision")
        require(
            value["method"]
            == ("client_secret_post" if revision == 1 else "client_secret_basic"),
            "service_method",
        )
        require(
            value["secret_channel"]
            == ("G" if revision < 3 else "V1" if revision == 3 else "V2"),
            "service_secret_channel",
        )
        digest(value["state_sha256"])
    return value


def validate_input_binding(raw: JSON, stage: str, *, c5: bool = False) -> Record:
    value = mapping(raw, INPUT_KEYS)
    channel, marker = c5_input(stage) if c5 else lifecycle_input(stage)
    require(
        value["token_channel"] == "T"
        and value["login_channel"] == channel
        and integer(value["marker"]) == marker
        and value["domain_ref"] == "synthetic-endpoint",
        "input_stage_binding",
    )
    for key in ("registry_sha256", "hcl_sha256", "lock_sha256"):
        digest(value[key])
    if value["plan_sha256"] is not None:
        digest(value["plan_sha256"])
    return value


def validate_checkpoint(
    raw: JSON, *, suite: SuiteContract = LIFECYCLE_SUITE_CONTRACT
) -> Record:
    if suite.c5:
        envelope = mapping(raw)
        if envelope.get("case_id") in C5_CASES:
            return validate_c5_checkpoint(raw)
        require(
            envelope.get("evidence_profile") == C5_PROFILE
            and envelope.get("case_id") == "LC",
            "c5_lifecycle_envelope",
        )
        logical = dict(envelope)
        logical["evidence_profile"] = LIFECYCLE_PROFILE
        validate_checkpoint(logical)
        return envelope
    value = mapping(raw, CHECKPOINT_KEYS)
    require(
        value["schema"] == CHECKPOINT_SCHEMA
        and value["evidence_profile"] == LIFECYCLE_PROFILE
        and value["case_id"] == "LC",
        "checkpoint_profile",
    )
    checkpoint = choice(value["checkpoint_id"], CHECKPOINT_IDS)
    reference(value["run_id"])
    if checkpoint == "LC0":
        require(
            value["predecessor_manifest_sha256"] is None,
            "initial_checkpoint_predecessor",
        )
    else:
        digest(value["predecessor_manifest_sha256"])
    for item in mapping(value["source_hashes"], LIFECYCLE_SOURCES).values():
        digest(item)
    require(
        value["bundle_manifest_sha256"] == QUALIFIED_BUNDLE_HASH, "checkpoint_bundle"
    )
    fixtures = mapping(value["fixture_hashes"], LIFECYCLE_FIXTURES)
    require(
        all(
            fixtures[key] == mapping(value["source_hashes"])[key]
            for key in LIFECYCLE_FIXTURES
        ),
        "checkpoint_fixture_binding",
    )
    stage = "LC1" if checkpoint == "LC0" else lifecycle_command(checkpoint).stage
    validate_input_binding(value["input_binding"], stage)
    for key in ("starting_state", "ending_state"):
        validate_state_binding(value[key])
    for key in ("service_before", "service_after"):
        validate_service_binding(value[key])
    if checkpoint == "LC0":
        require(
            mapping(value["starting_state"])["exists"] is False
            and value["starting_state"] == value["ending_state"]
            and mapping(value["service_before"])["exists"] is False
            and value["service_before"] == value["service_after"]
            and value["commands"] == [],
            "lc0_precondition",
        )
    else:
        command = lifecycle_command(checkpoint)
        commands = sequence(value["commands"])
        require(len(commands) == 1, "checkpoint_one_command")
        record = mapping(commands[0], ("expected", "actual"))
        validate_exit(record["expected"])
        validate_exit(record["actual"])
        require(
            record["expected"]
            == {
                "command_id": checkpoint,
                "exit": command.expected_exit,
                "signal": None,
                "not_started": False,
            }
            and record["actual"] == record["expected"],
            "checkpoint_command_exit",
        )
    windows = sequence(value["producer_windows"])
    require(
        [mapping(row).get("producer_id") for row in windows] == list(PRODUCERS),
        "checkpoint_producers",
    )
    for raw_window in windows:
        window = mapping(raw_window, WINDOW_KEYS)
        reference(window["producer_epoch"])
        require(
            integer(window["first_seq"], 1) == 1
            and integer(window["final_seq"], 1)
            == integer(window["produced"], 1)
            == integer(window["delivered"], 1)
            and integer(window["lost"]) == 0,
            "checkpoint_window_counts",
        )
        digest(window["original_sha256"])
        integer(window["original_bytes"], 1)
    provider_ran = CHECKPOINT_IDS.index(checkpoint) >= CHECKPOINT_IDS.index(
        "LC1_validate"
    )
    validate_counts(value["counts"], provider_ran)
    require(
        value["uncertainty"] == uncertainties(provider_ran), "checkpoint_uncertainty"
    )
    require(
        value["validity"] == "valid"
        and value["omission"] in ("pass", "fail")
        and value["sealed"] is True,
        "checkpoint_not_complete",
    )
    return _checkpoint_artifacts(value, "LC", checkpoint)


def _checkpoint_artifacts(value: Record, case: str, checkpoint: str) -> Record:
    """The original artifact grammar, bound to the selected immutable case."""
    seen: set[str] = set()
    for raw_artifact in sequence(value["artifacts"]):
        artifact = mapping(
            raw_artifact,
            (
                "logical_class",
                "expected",
                "exists",
                "bytes",
                "sha256",
                "format",
                "check",
                "completeness",
                "original_path",
                "copy_path",
                "copy_sha256",
                "mirror_target",
                "mirror_target_sha256",
            ),
        )
        original = relative_path(artifact["original_path"])
        require(
            original.startswith(case + "/outputs/") and original not in seen,
            "checkpoint_artifact_identity",
        )
        seen.add(original)
        require(
            type(artifact["expected"]) is bool and type(artifact["exists"]) is bool,
            "checkpoint_artifact_boolean",
        )
        reference(artifact["logical_class"])
        string(artifact["format"])
        allowed_checks = (
            ("clear", "absent", "match")
            if value["omission"] == "fail"
            or (case in C5_CASES and value["validity"] == "invalid")
            else ("clear", "absent")
        )
        require(
            artifact["completeness"] == "complete"
            and artifact["check"] in allowed_checks,
            "checkpoint_artifact_incomplete",
        )
        if artifact["exists"] is False:
            require(
                artifact["expected"] is False
                and artifact["check"] == "absent"
                and all(
                    artifact[key] is None
                    for key in (
                        "bytes",
                        "sha256",
                        "copy_path",
                        "copy_sha256",
                        "mirror_target",
                        "mirror_target_sha256",
                    )
                ),
                "checkpoint_absence",
            )
            continue
        size = integer(artifact["bytes"])
        require(artifact["check"] in ("clear", "match"), "checkpoint_existing_check")
        if artifact["format"] == "exact_readonly_mirror_link":
            require(
                original
                == case + "/outputs/tfdata/providers/" + MIRROR.removeprefix("mirror/")
                and artifact["copy_path"] is None
                and artifact["copy_sha256"] is None
                and size == 0
                and artifact["mirror_target"] == "/toolchain/" + MIRROR,
                "checkpoint_mirror_identity",
            )
            require(
                artifact["sha256"] == sha256(string(artifact["mirror_target"]).encode())
                and artifact["mirror_target_sha256"]
                == EXECUTABLE_HASHES[MIRROR + "/terraform-provider-auth0_v1.56.0"],
                "checkpoint_mirror_hash",
            )
            continue
        require(
            artifact["mirror_target"] is None
            and artifact["mirror_target_sha256"] is None,
            "checkpoint_nonmirror_target",
        )
        require(
            relative_path(artifact["copy_path"])
            == "checkpoints/"
            + checkpoint
            + "/outputs/"
            + original.removeprefix(case + "/outputs/"),
            "checkpoint_copy_path",
        )
        if artifact["format"] == "directory":
            require(
                size == 0
                and artifact["sha256"] is None
                and artifact["copy_sha256"] is None,
                "checkpoint_directory_metadata",
            )
        else:
            require(
                digest(artifact["sha256"]) == digest(artifact["copy_sha256"])
                and size <= 33554432,
                "checkpoint_copy_hash_size",
            )
    require(bool(seen), "checkpoint_missing_inventory")
    return value


def c5_expected_exit(row: C5Command, *, not_started: bool = False) -> Record:
    return {
        "command_id": row.checkpoint,
        "exit": None if not_started else row.expected_exit,
        "signal": None,
        "not_started": not_started,
    }


def validate_c5_response_metadata(
    raw: JSON, checkpoint: str, *, complete: bool
) -> list[JSON]:
    """Validate metadata identities; callers must separately reparse wire originals."""
    row = c5_command(checkpoint)
    window = C5_WINDOWS.get(checkpoint, ())
    records = sequence(raw)
    require(
        len(records) == len(window) if complete else len(records) <= len(window),
        "c5_response_count",
    )
    offset = (
        sum(
            len(value)
            for key, value in C5_WINDOWS.items()
            if key.startswith(row.case_id + "_")
            and list(C5_WINDOWS).index(key) < list(C5_WINDOWS).index(checkpoint)
        )
        if window
        else 0
    )
    positions = (
        (
            ("client_create", 1),
            ("client_read", 1),
            ("credentials_select", 1),
            ("credentials_method", 2),
            ("credentials_secret", 3),
            ("credentials_read", 3),
        )
        if row.stage == "B"
        else (("client_read", 3), ("credentials_read", 3))
        if row.command == "plan"
        else (
            ("credentials_select", 3),
            ("credentials_secret", 4),
            ("credentials_read", 4),
        )
    )
    for ordinal, raw_record in enumerate(records, 1):
        record = mapping(
            raw_record,
            (
                "checkpoint_id",
                "ordinal",
                "owner",
                "request_ref",
                "response_path",
                "response_sha256",
                "response_bytes",
                "variant",
                "field_present",
                "field_type",
                "value_channel",
                "service_revision",
            ),
        )
        selected = window[ordinal - 1] == "SELECT"
        variant = "not_applicable" if selected else C5_VARIANTS[row.case_id]
        owner, revision = positions[ordinal - 1]
        channel = "G" if revision < 3 else "V1" if revision == 3 else "V2"
        expected: Record = {
            "checkpoint_id": checkpoint,
            "ordinal": ordinal,
            "owner": owner,
            "request_ref": "request-" + str(offset + ordinal),
            "response_path": (
                row.case_id + "/inputs/response-" + str(offset + ordinal) + ".http"
            ),
            "response_sha256": digest(record["response_sha256"]),
            "response_bytes": integer(record["response_bytes"], 1),
            "variant": variant,
            "field_present": variant not in ("not_applicable", "missing"),
            "field_type": (
                "absent"
                if variant in ("not_applicable", "missing")
                else "null"
                if variant == "null"
                else "string"
            ),
            "value_channel": channel if variant == "nonempty" else None,
            "service_revision": revision,
        }
        require(
            integer(record["response_bytes"], 1) <= 65536
            and encode(record) == encode(expected),
            "c5_response_metadata_mismatch",
        )
    return records


def validate_c5_checkpoint(raw: JSON) -> Record:
    """C5 has its own finite success, negative and incomplete evidence states."""
    value = mapping(
        raw,
        CHECKPOINT_KEYS
        + (
            "stage_id",
            "variant",
            "response_observations",
            "operation_result",
            "completion_state",
        ),
    )
    case = choice(value["case_id"], C5_CASES)
    checkpoints = tuple(item for item in C5_CHECKPOINT_IDS if item.startswith(case))
    checkpoint = choice(value["checkpoint_id"], checkpoints)
    initial = checkpoint == case + "0"
    row = None if initial else c5_command(checkpoint)
    stage = "B" if row is None else row.stage
    require(
        value["schema"] == C5_CHECKPOINT_SCHEMA
        and value["evidence_profile"] == C5_PROFILE
        and value["stage_id"] == ("initial" if initial else stage)
        and value["variant"] == C5_VARIANTS[case],
        "c5_checkpoint_profile",
    )
    reference(value["run_id"])
    if initial:
        require(value["predecessor_manifest_sha256"] is None, "c5_initial_predecessor")
    else:
        digest(value["predecessor_manifest_sha256"])
    sources = mapping(value["source_hashes"], C5_SOURCES)
    for source_hash in sources.values():
        digest(source_hash)
    require(
        value["bundle_manifest_sha256"] == QUALIFIED_BUNDLE_HASH
        and mapping(value["fixture_hashes"], LIFECYCLE_FIXTURES)
        == {name: sources[name] for name in LIFECYCLE_FIXTURES},
        "c5_checkpoint_provenance",
    )
    validity = choice(value["validity"], ("valid", "invalid"))
    operation = choice(value["operation_result"], ("pass", "fail", "blocked"))
    omission = choice(value["omission"], ("pass", "fail", "blocked"))
    completion = choice(value["completion_state"], ("complete", "stopped"))
    require(type(value["sealed"]) is bool, "c5_checkpoint_seal_type")
    passed = operation == "pass" and omission == "pass"
    require(
        (
            validity == "valid"
            and value["sealed"] is True
            and operation in ("pass", "fail")
            and (omission == "fail" or operation == "fail" or passed)
        )
        or (
            validity == "invalid"
            and value["sealed"] is False
            and omission == "blocked"
            and operation in ("fail", "blocked")
        ),
        "c5_checkpoint_disposition",
    )
    require(
        completion == ("complete" if passed else "stopped"),
        "c5_checkpoint_completion",
    )
    missing: list[str] = []
    for field in (
        "input_binding",
        "starting_state",
        "ending_state",
        "service_before",
        "service_after",
    ):
        if value[field] is None:
            require(validity == "invalid", "c5_required_binding")
            missing.append(field)
        elif field == "input_binding":
            validate_input_binding(value[field], stage, c5=True)
        elif field in ("starting_state", "ending_state"):
            validate_state_binding(value[field])
        else:
            validate_service_binding(value[field])
    commands = sequence(value["commands"])
    if row is None:
        require(
            not commands and value["response_observations"] == [], "c5_initial_commands"
        )
        if validity == "valid":
            require(
                mapping(value["starting_state"])["exists"] is False
                and value["starting_state"] == value["ending_state"]
                and mapping(value["service_before"])["exists"] is False
                and value["service_before"] == value["service_after"],
                "c5_initial_bindings",
            )
    else:
        require(len(commands) == 1, "c5_checkpoint_command_count")
        pair = mapping(commands[0], ("expected", "actual"))
        validate_exit(pair["expected"])
        validate_exit(pair["actual"])
        actual = mapping(pair["actual"])
        require(
            encode(pair["expected"]) == encode(c5_expected_exit(row))
            and actual["command_id"] == checkpoint,
            "c5_checkpoint_command_identity",
        )
        if actual["not_started"] is True:
            require(validity == "invalid", "c5_checkpoint_command_unobserved")
            missing.append("actual_exit")
        if passed:
            require(encode(actual) == encode(pair["expected"]), "c5_checkpoint_exit")
        validate_c5_response_metadata(
            value["response_observations"], checkpoint, complete=passed
        )
    provider_ran = checkpoints.index(checkpoint) >= checkpoints.index(
        case + "_B_validate"
    )
    counts = mapping(value["counts"], COUNTERS)
    for field in COUNTERS:
        count = counts[field]
        if provider_ran and field in CLIENT_COUNTERS:
            require(count is None, "client_unknown_required")
        elif count is None:
            require(validity == "invalid", "c5_required_counter")
            missing.append(field)
        else:
            integer(count)
    if initial and validity == "valid":
        require(all(count == 0 for count in counts.values()), "c5_initial_counts")
    windows = sequence(value["producer_windows"])
    owners = [mapping(window).get("producer_id") for window in windows]
    require(
        owners == [owner for owner in PRODUCERS if owner in owners],
        "c5_checkpoint_producer_order",
    )
    incomplete_windows = len(windows) != len(PRODUCERS)
    for raw_window in windows:
        window = mapping(raw_window, WINDOW_KEYS)
        reference(window["producer_epoch"])
        digest(window["original_sha256"])
        integer(window["original_bytes"], 1)
        for field in ("first_seq", "final_seq", "produced", "delivered", "lost"):
            integer(window[field])
        incomplete_windows |= not (
            window["first_seq"] == 1
            and window["final_seq"] == window["produced"] == window["delivered"]
            and integer(window["produced"]) > 0
            and window["lost"] == 0
        )
    if incomplete_windows:
        require(validity == "invalid", "c5_checkpoint_producers_incomplete")
        missing.append("producer_windows")
    if not sequence(value["artifacts"]):
        require(validity == "invalid", "c5_checkpoint_artifacts_missing")
        missing.append("artifacts")
    else:
        _checkpoint_artifacts(value, case, checkpoint)
    expected_uncertainty = uncertainties(provider_ran) + [
        {"field": field, "scope": checkpoint, "reason": "required_evidence_unavailable"}
        for field in missing
    ]
    require(
        encode(value["uncertainty"]) == encode(expected_uncertainty),
        "c5_checkpoint_uncertainty",
    )
    return value


C5_BASE_RESULT_KEYS = (
    "id",
    "validity",
    "omission",
    "control_result",
    "expected_exit",
    "actual_exit",
    "request_counts",
    "uncertainty",
    "artifact_completeness",
    "safe_findings",
    "observation",
)


def c5_count_evidence(
    raw: JSON, provider_ran: bool, validity: str, scope: str
) -> tuple[Record, list[JSON]]:
    """Keep client-design unknowns distinct from unavailable required counters."""
    values = mapping(raw, COUNTERS)
    uncertainty = uncertainties(provider_ran)
    for key in COUNTERS:
        count = values[key]
        if provider_ran and key in CLIENT_COUNTERS:
            require(count is None, "client_unknown_required")
        elif count is None:
            require(validity == "invalid", "c5_required_counter")
            uncertainty.append(
                {
                    "field": key,
                    "scope": scope,
                    "reason": "required_evidence_unavailable",
                }
            )
        else:
            integer(count)
    return values, uncertainty


def validate_c5_observation(raw: JSON, provider_ran: bool, complete: bool) -> Record:
    """Validate reconciled journals, including explicitly incomplete C5 evidence."""
    observation = mapping(
        raw,
        (
            "client_gate",
            "client_status",
            "server_gate",
            "lifetime_gate",
            "coverage_ids",
            "ledger_metadata",
            "client_stage_counts",
            "source_expectations",
        ),
    )
    require(
        observation["client_gate"] == "not_claimed"
        and observation["client_status"]
        == ("not_observed_by_design" if provider_ran else "no_provider_proven"),
        "c5_client_observation",
    )
    validate_counts(observation["client_stage_counts"], provider_ran, True)
    for gate in ("server_gate", "lifetime_gate"):
        choice(observation[gate], ("pass", "fail", "blocked"))
        require(not complete or observation[gate] == "pass", "c5_complete_gate")
    coverage = [choice(item, KINDS) for item in sequence(observation["coverage_ids"])]
    require(len(coverage) == len(set(coverage)), "duplicate_coverage")
    ledgers = mapping(
        observation["ledger_metadata"],
        (
            "producers",
            "outer_reconciled",
            "injected_child_invalid",
        ),
    )
    require(
        type(ledgers["outer_reconciled"]) is bool
        and ledgers["injected_child_invalid"] is False,
        "c5_ledger_flags",
    )
    producers = sequence(ledgers["producers"])
    require(
        [mapping(item).get("producer") for item in producers] == list(PRODUCERS),
        "required_producers",
    )
    for raw_ledger in producers:
        ledger = mapping(
            raw_ledger,
            (
                "producer",
                "epoch",
                "coverage_ids",
                "ready_seq",
                "final_seq",
                "produced",
                "delivered",
                "lost",
                "seal_sha256",
                "completeness",
            ),
        )
        state = choice(ledger["completeness"], ("complete", "incomplete"))
        if state == "complete":
            reference(ledger["epoch"])
            digest(ledger["seal_sha256"])
            require(
                integer(ledger["ready_seq"], 1) == 1
                and integer(ledger["lost"]) == 0
                and integer(ledger["final_seq"], 1)
                == integer(ledger["produced"], 1)
                == integer(ledger["delivered"], 1),
                "ledger_counts",
            )
            ids = [choice(item, KINDS) for item in sequence(ledger["coverage_ids"])]
            require(len(ids) == len(set(ids)), "duplicate_coverage")
        else:
            require(not complete, "c5_incomplete_ledger")
            require(
                all(
                    ledger[key] is None
                    for key in (
                        "epoch",
                        "ready_seq",
                        "final_seq",
                        "produced",
                        "delivered",
                        "lost",
                    )
                )
                and ledger["coverage_ids"] == [],
                "unknown_ledger_counts",
            )
            if ledger["seal_sha256"] is not None:
                digest(ledger["seal_sha256"])
    require(
        not complete or ledgers["outer_reconciled"] is True, "c5_outer_reconciliation"
    )
    return observation


def validate_c5_result(raw: JSON, case: str, stage: str | None = None) -> Record:
    """Validate one source-owned case or stage, including a stopped prefix."""
    choice(case, C5_CASES)
    if stage is not None:
        choice(stage, C5_STAGES)
    value = mapping(
        raw,
        C5_BASE_RESULT_KEYS
        + (
            (
                "variant",
                "operation_result",
                "completion_state",
                "stages",
                "response_observations",
            )
            if stage is None
            else ("stage_id", "operation_result", "completion_state", "checkpoint_ids")
        ),
    )
    identity = case if stage is None else case + "_" + stage
    require(value["id"] == identity, "c5_result_identity")
    if stage is None:
        require(value["variant"] == C5_VARIANTS[case], "c5_result_variant")
    else:
        require(value["stage_id"] == stage, "c5_result_stage")
    rows = tuple(
        row
        for row in C5_COMMANDS
        if row.case_id == case and (stage is None or row.stage == stage)
    )
    expected: list[JSON] = [c5_expected_exit(row) for row in rows]
    actual = sequence(value["actual_exit"])
    require(
        encode(value["expected_exit"]) == encode(expected) and len(actual) == len(rows),
        "c5_result_command_inventory",
    )
    unstarted_seen = False
    started: list[str] = []
    for row, raw_exit in zip(rows, actual, strict=True):
        validate_exit(raw_exit)
        outcome = mapping(raw_exit)
        require(outcome["command_id"] == row.checkpoint, "c5_result_command_identity")
        if outcome["not_started"]:
            unstarted_seen = True
        else:
            require(not unstarted_seen, "c5_result_command_prefix")
            started.append(row.checkpoint)
    validity = choice(value["validity"], ("valid", "invalid"))
    operation = choice(value["operation_result"], ("pass", "fail", "blocked"))
    omission = choice(value["omission"], ("pass", "fail", "blocked"))
    completion = choice(
        value["completion_state"], ("complete", "stopped", "not_started")
    )
    artifacts = choice(
        value["artifact_completeness"], ("complete", "incomplete", "not_started")
    )
    passed = completion == "complete"
    complete_evidence = artifacts == "complete"
    findings = [choice(item, C5_FINDINGS) for item in sequence(value["safe_findings"])]
    require(
        bool(findings) and len(findings) == len(set(findings)), "c5_result_findings"
    )
    if passed:
        require(
            validity == "valid"
            and operation == omission == "pass"
            and complete_evidence
            and encode(actual) == encode(expected)
            and findings == ["c5_complete"],
            "c5_result_success",
        )
    elif completion == "not_started":
        require(
            validity == "invalid"
            and operation == omission == "blocked"
            and artifacts == "not_started"
            and not started
            and value["observation"] is None
            and findings == ["c5_not_started"],
            "c5_result_unstarted",
        )
    else:
        require(
            (
                validity == "valid"
                and complete_evidence
                and operation == "fail"
                and omission in ("fail", "blocked")
            )
            or (
                validity == "invalid"
                and artifacts == "incomplete"
                and omission == "blocked"
                and operation in ("fail", "blocked")
            ),
            "c5_result_stopped",
        )
        require(
            "c5_complete" not in findings and "c5_not_started" not in findings,
            "c5_result_failure_finding",
        )
    expected_control = (
        ("pass" if passed else "fail" if complete_evidence else "blocked")
        if case == "C5C"
        else "not_applicable"
    )
    require(value["control_result"] == expected_control, "c5_control_result")
    provider_ran = any(
        row.checkpoint in started
        and (row.stage != "B" or row.command not in COMMAND_IDS[:3])
        for row in rows
    )
    counts, expected_uncertainty = c5_count_evidence(
        value["request_counts"], provider_ran, validity, identity
    )
    for field, maximum in zip(BUDGET_FIELDS, C5_CAPS[identity], strict=True):
        if field != "plugin_connections" and counts[field] is not None:
            require(integer(counts[field]) <= maximum, "c5_result_lower_cap")
    for field in ("admitted", "completed"):
        if counts[field] is not None and counts["received"] is not None:
            require(
                integer(counts[field]) <= integer(counts["received"]),
                "c5_result_receipt_order",
            )
    if value["observation"] is None:
        require(not complete_evidence, "c5_required_observation")
        if completion != "not_started":
            expected_uncertainty.append(
                {
                    "field": "observation",
                    "scope": identity,
                    "reason": "required_evidence_unavailable",
                }
            )
    else:
        observation = validate_c5_observation(
            value["observation"], provider_ran, complete_evidence
        )
        expected_http = sum(len(C5_WINDOWS.get(row.checkpoint, ())) for row in rows)
        expected_effects = sum(
            step in ("CREATE", "METHOD", "SECRET1", "SECRET2")
            for row in rows
            for step in C5_WINDOWS.get(row.checkpoint, ())
        )
        require(
            encode(
                mapping(
                    observation["source_expectations"], ("label", "http", "effects")
                )
            )
            == encode(
                {
                    "label": "source_derived",
                    "http": expected_http,
                    "effects": expected_effects,
                }
            ),
            "c5_source_expectations",
        )
        if passed:
            require(
                counts["received"]
                == counts["admitted"]
                == counts["completed"]
                == expected_http
                and counts["effects"] == expected_effects
                and counts["additional_received"]
                == counts["reconciliations"]
                == counts["tls_failures"]
                == 0,
                "c5_result_measured_semantics",
            )
    require(
        encode(value["uncertainty"]) == encode(expected_uncertainty),
        "c5_result_uncertainty",
    )
    if completion == "not_started":
        require(all(count == 0 for count in counts.values()), "c5_unstarted_counts")
    if stage is not None:
        scheduled = ((case + "0",) if stage == "B" else ()) + tuple(
            row.checkpoint for row in rows
        )
        checkpoints = [string(item) for item in sequence(value["checkpoint_ids"])]
        require(
            checkpoints == list(scheduled[: len(checkpoints)])
            and (not passed or checkpoints == list(scheduled))
            and (completion != "not_started" or not checkpoints)
            and all(item == case + "0" or item in started for item in checkpoints),
            "c5_result_checkpoint_prefix",
        )
        return value
    stages = sequence(value["stages"])
    require(len(stages) == len(C5_STAGES), "c5_result_stage_inventory")
    validated = [
        validate_c5_result(item, case, stage_name)
        for item, stage_name in zip(stages, C5_STAGES, strict=True)
    ]
    stopped_seen = False
    for child in validated:
        child_state = child["completion_state"]
        require(
            not stopped_seen or child_state == "not_started", "c5_result_stage_prefix"
        )
        # Missing final observation can invalidate several already executed
        # stages. Admission order follows actual exits, never that later label.
        stopped_seen |= (
            child_state == "not_started"
            or child["actual_exit"] != child["expected_exit"]
            or (child["validity"] == "valid" and child_state == "stopped")
        )
    require(
        (
            not passed
            or all(child["completion_state"] == "complete" for child in validated)
        )
        and (
            completion != "not_started"
            or all(child["completion_state"] == "not_started" for child in validated)
        )
        and actual
        == [item for child in validated for item in sequence(child["actual_exit"])],
        "c5_result_stage_reconciliation",
    )
    for field in COUNTERS:
        if field not in CLIENT_COUNTERS:
            children = [mapping(child["request_counts"])[field] for child in validated]
            total = (
                None
                if any(item is None for item in children)
                else sum(integer(item) for item in children)
            )
            require(counts[field] == total, "c5_result_counted_once")
    responses = sequence(value["response_observations"])
    cursor = 0
    for row in rows:
        selected: list[JSON] = []
        while (
            cursor < len(responses)
            and mapping(responses[cursor]).get("checkpoint_id") == row.checkpoint
        ):
            selected.append(responses[cursor])
            cursor += 1
        require(not selected or row.checkpoint in started, "c5_response_before_command")
        validate_c5_response_metadata(selected, row.checkpoint, complete=passed)
    require(cursor == len(responses), "c5_result_response_order")
    require(completion != "not_started" or not responses, "c5_unstarted_responses")
    return value


C5_FINDINGS = (
    "c5_complete",
    "c5_wire_variant_mismatch",
    "c5_operation_mismatch",
    "c5_normal_output_match",
    "c5_partial_effect",
    "c5_evidence_incomplete",
    "c5_not_started",
)
C5_ALL_COMMAND_IDS = (
    "Q0_probe",
    *(case + "_" + command for case in ("Q2", "Q1") for command in COMMAND_IDS),
    *(row.checkpoint for row in LIFECYCLE_COMMANDS),
    *(row.checkpoint for row in C5_COMMANDS),
)
C5_TERMINATION_CASES = (
    "Q0-peer",
    "Q0",
    "Q3",
    "Q4-server_sequence",
    "Q4-capture_loss",
    "Q4-lifetime_overflow",
    "Q4-stubborn",
    "Q2",
    "Q1",
    "LC",
    *C5_CASES,
)


def validate_c5_terminal(raw: JSON) -> Record:
    """Validate terminal identities and actual prefixes, without settling credit."""
    value = mapping(
        raw,
        (
            "schema",
            "suite",
            "evidence_profile",
            "run_id",
            "status",
            "stopped_at",
            "reason",
            "operation_result",
            "omission",
            "evidence_complete",
            "counts",
            "unknown_fields",
            "completed_checkpoints",
            "unstarted_commands",
            "termination_refs",
            "run_sha256",
            "summary_sha256",
        ),
    )
    require(
        value["schema"] == C5_TERMINAL_SCHEMA
        and value["suite"] == C5_SUITE
        and value["evidence_profile"] == C5_PROFILE,
        "c5_terminal_profile",
    )
    reference(value["run_id"])
    status = choice(value["status"], ("valid_pass", "valid_fail", "invalid"))
    reason = choice(value["reason"], C5_FINDINGS)
    operation = choice(value["operation_result"], ("pass", "fail", "blocked"))
    omission = choice(value["omission"], ("pass", "fail", "blocked"))
    require(type(value["evidence_complete"]) is bool, "c5_terminal_complete_type")
    complete = value["evidence_complete"] is True
    counts = mapping(value["counts"], BUDGET_FIELDS)
    unknown = [field for field in BUDGET_FIELDS if counts[field] is None]
    require(value["unknown_fields"] == unknown, "c5_terminal_unknown_fields")
    for field in BUDGET_FIELDS:
        if counts[field] is not None:
            require(
                integer(counts[field]) <= C5_SUITE_CONTRACT.limits[field],
                "c5_terminal_budget",
            )
    checkpoints = [string(item) for item in sequence(value["completed_checkpoints"])]
    scheduled = C5_SUITE_CONTRACT.checkpoint_ids
    require(
        checkpoints == list(scheduled[: len(checkpoints)]),
        "c5_terminal_checkpoint_prefix",
    )
    unstarted = [string(item) for item in sequence(value["unstarted_commands"])]
    require(
        unstarted == [name for name in C5_ALL_COMMAND_IDS if name in unstarted],
        "c5_terminal_unstarted_order",
    )
    conditional = tuple("Q2_" + name for name in COMMAND_IDS[8:])
    mandatory = [name for name in C5_ALL_COMMAND_IDS if name not in conditional]
    started = [name for name in C5_ALL_COMMAND_IDS if name not in unstarted]
    started_mandatory = [name for name in mandatory if name in started]
    started_conditional = [name for name in conditional if name in started]
    require(
        started_mandatory == mandatory[: len(started_mandatory)]
        and started_conditional == list(conditional[: len(started_conditional)])
        and (not started_conditional or "Q2_apply" in started)
        and (
            len(started_conditional) != 1
            or (status == "invalid" and "Q1_version" not in started)
        ),
        "c5_terminal_command_prefix",
    )
    require(
        all(name not in unstarted for name in checkpoints)
        and all(
            name in checkpoints
            or (
                len(checkpoints) < len(scheduled)
                and name == scheduled[len(checkpoints)]
            )
            for name in started
            if name in scheduled
        ),
        "c5_terminal_checkpoint_admission",
    )
    refs = [string(item) for item in sequence(value["termination_refs"])]
    allowed_refs = tuple(case + "/outer-lifetime.json" for case in C5_TERMINATION_CASES)
    require(
        len(refs) == len(set(refs)) and all(item in allowed_refs for item in refs),
        "c5_terminal_termination_refs",
    )
    for field in ("run_sha256", "summary_sha256"):
        if value[field] is not None:
            digest(value[field])
        else:
            require(status == "invalid", "c5_terminal_required_record")
    if status == "valid_pass":
        require(
            complete
            and not unknown
            and value["stopped_at"] is None
            and reason == "c5_complete"
            and operation == omission == "pass"
            and checkpoints == list(scheduled)
            and set(refs) == set(allowed_refs)
            and counts["received"] == 85
            and counts["effects"] == 23
            and counts["additional_received"] == counts["reconciliations"] == 0
            and unstarted in ([], list(conditional)),
            "c5_terminal_success",
        )
    else:
        stop = choice(
            value["stopped_at"],
            ("initial", "finalization", *C5_SUITE_CONTRACT.cases, *scheduled),
        )
        if stop != "finalization":
            if stop == "initial":
                permitted: tuple[str, ...] = ()
                checkpoint_limit = 0
            elif stop in scheduled:
                checkpoint_limit = scheduled.index(stop) + 1
                permitted = tuple(
                    name
                    for name in C5_ALL_COMMAND_IDS
                    if name not in scheduled or name in scheduled[:checkpoint_limit]
                )
            else:
                stage_order = ("Q0", "Q3", "Q4", "Q2", "Q1", "LC", *C5_CASES)
                permitted_cases = stage_order[: stage_order.index(stop) + 1]
                permitted = tuple(
                    name
                    for name in C5_ALL_COMMAND_IDS
                    if name.split("_", 1)[0] in permitted_cases
                    or (name.startswith("LC") and "LC" in permitted_cases)
                )
                checkpoint_limit = sum(
                    name.startswith("LC")
                    and "LC" in permitted_cases
                    or any(
                        name.startswith(case)
                        for case in C5_CASES
                        if case in permitted_cases
                    )
                    for name in scheduled
                )
            require(
                len(checkpoints) <= checkpoint_limit
                and all(name in permitted for name in started),
                "c5_terminal_stopped_scope",
            )
        require(reason != "c5_complete", "c5_terminal_failure_reason")
        require(
            (
                status == "valid_fail"
                and complete
                and not unknown
                and operation == "fail"
                and omission in ("fail", "blocked")
            )
            or (
                status == "invalid"
                and not complete
                and omission == "blocked"
                and operation in ("fail", "blocked")
            ),
            "c5_terminal_failure",
        )
    return value


# Ambient-authority rejection is shared by the three closed suite profiles.
def check_environment(environment: dict[str, str]) -> None:
    """Reject ambient authority by name without exposing any value."""
    forbidden_prefixes = (
        "AUTH0_",
        "AWS_",
        "AZURE_",
        "GOOGLE_",
        "GCLOUD_",
        "CLOUDSDK_",
        "ARM_",
        "TF_VAR_",
        "TF_CLI_ARGS",
        "TF_LOG",
        "TF_REATTACH",
        "TF_PLUGIN",
        "VAULT_",
    )
    forbidden = {
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "TF_CLI_CONFIG_FILE",
        "TF_DATA_DIR",
        "TF_WORKSPACE",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "CURL_CA_BUNDLE",
        "REQUESTS_CA_BUNDLE",
        "SSH_AUTH_SOCK",
        "DOCKER_HOST",
        "DBUS_SESSION_BUS_ADDRESS",
        "LD_PRELOAD",
        "LD_LIBRARY_PATH",
        "GODEBUG",
        "NETRC",
        "GIT_CONFIG_COUNT",
    }
    for key in environment:
        upper = key.upper()
        require(
            upper not in forbidden and not upper.startswith(forbidden_prefixes),
            "forbidden_environment_present",
        )


def sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def correction_ledger_path() -> Path:
    import pwd

    return (
        Path(pwd.getpwuid(os.getuid()).pw_dir)
        / CORRECTION_DIRECTORY
        / "native-budget.json"
    )


def empty_correction_budget() -> Record:
    """Preserve the legacy unit-fixture initializer; startup never creates credit."""
    return empty_budget(LEGACY_CONTRACT)


def ledger_path(suite: SuiteContract) -> Path:
    import pwd

    require(suite is SUITE_CONTRACTS[suite.suite], "source_owned_suite")
    return (
        Path(pwd.getpwuid(os.getuid()).pw_dir) / suite.directory / "native-budget.json"
    )


def empty_budget(suite: SuiteContract) -> Record:
    """Called explicitly by the authorized custodian, never by public startup."""
    require(suite is SUITE_CONTRACTS[suite.suite], "source_owned_suite")
    result: Record = {
        "schema": suite.budget_schema,
        "grant": suite.grant,
        "baseline": suite.baseline,
        "capacity": cast(Record, suite.limits),
        "blocked": False,
        "runs": [],
        "counts": {name: 0 for name in BUDGET_FIELDS},
    }
    if suite.lifecycle:
        result.update(
            {
                "suite": suite.suite,
                "evidence_profile": suite.profile,
                "contract_blob": suite.contract_blob,
            }
        )
    return result


class BudgetLedger:
    """One stable lock inode; atomic snapshots; incomplete runs forbid admission."""

    def __init__(self, path: Path, suite: SuiteContract = LEGACY_CONTRACT) -> None:
        import fcntl

        require(suite is SUITE_CONTRACTS[suite.suite], "source_owned_suite")
        self.suite = suite
        BASELINE, CORRECTION_GRANT = suite.baseline, suite.grant
        BUDGET_SCHEMA, TASK_CAPACITY = suite.budget_schema, suite.limits
        LIFECYCLE_CONTRACT = suite.contract_blob
        private_ancestors(path.parent)
        require(path.parent.stat().st_mode & 0o077 == 0, "budget_directory_mode")
        self.path = path
        self.pending = path.with_name("native-budget.pending")
        lock_path = path.with_name("native-budget.lock")
        self.lock_fd = os.open(lock_path, os.O_RDWR | os.O_NOFOLLOW)
        self.current: Record | None = None
        self.seen: dict[tuple[str, str, str, int], str] = {}
        try:
            info = os.fstat(self.lock_fd)
            require(
                stat.S_ISREG(info.st_mode)
                and info.st_nlink == 1
                and info.st_uid == os.getuid()
                and info.st_mode & 0o077 == 0
                and os.path.samestat(info, lock_path.lstat()),
                "budget_lock_identity",
            )
            fcntl.flock(self.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            require(
                not self.pending.exists() and not self.pending.is_symlink(),
                "budget_interrupted_write",
            )
            info = path.lstat()
            require(
                stat.S_ISREG(info.st_mode)
                and info.st_nlink == 1
                and info.st_uid == os.getuid()
                and info.st_mode & 0o077 == 0,
                "budget_file_identity",
            )
            self.value = mapping(
                strict_json(path.read_bytes()),
                ("schema", "grant", "baseline", "capacity", "blocked", "runs", "counts")
                + (
                    ("suite", "evidence_profile", "contract_blob")
                    if suite.lifecycle
                    else ()
                ),
            )
            require(
                self.value["schema"] == BUDGET_SCHEMA
                and self.value["grant"] == CORRECTION_GRANT
                and self.value["baseline"] == BASELINE
                and self.value["capacity"] == TASK_CAPACITY,
                "budget_grant_identity",
            )
            capacities = mapping(self.value["capacity"], BUDGET_FIELDS)
            require(
                all(
                    integer(capacities[key]) == TASK_CAPACITY[key]
                    for key in BUDGET_FIELDS
                ),
                "budget_capacity_types",
            )
            if suite.lifecycle:
                require(
                    self.value["suite"] == suite.suite
                    and self.value["evidence_profile"] == suite.profile
                    and self.value["contract_blob"] == LIFECYCLE_CONTRACT,
                    "lifecycle_grant_identity",
                )
            self.counts = mapping(self.value["counts"], tuple(TASK_CAPACITY))
            for count in self.counts.values():
                integer(count)
            require(self.value["blocked"] is False, "task_budget_closed")
            if suite.c5:
                require(not sequence(self.value["runs"]), "task_grant_already_used")
            totals: Record = {name: 0 for name in TASK_CAPACITY}
            for raw in sequence(self.value["runs"]):
                row = mapping(raw)
                require(
                    row.get("status") == "verified_complete"
                    and row.get("counts_complete") is True
                    and row.get("unknown_totals") == [],
                    "budget_incomplete_run",
                )
                require(
                    row.get("grant") == CORRECTION_GRANT
                    and row.get("baseline") == BASELINE,
                    "budget_run_identity",
                )
                observed = mapping(row.get("observed"), tuple(TASK_CAPACITY))
                reserved = mapping(row.get("reserved"), tuple(TASK_CAPACITY))
                for name in TASK_CAPACITY:
                    require(
                        integer(reserved[name]) == 0, "budget_unsettled_reservation"
                    )
                    totals[name] = integer(totals[name]) + integer(observed[name])
                final_files: tuple[str, ...] = ("run.json", "summary.json")
                if suite.lifecycle:
                    mapping(
                        row,
                        (
                            "grant",
                            "baseline",
                            "run",
                            "evidence_root",
                            "source_hashes",
                            "status",
                            "counts_complete",
                            "reserved",
                            "observed",
                            "conservative_consumption",
                            "unknown_totals",
                            "final_evidence",
                            "suite",
                            "evidence_profile",
                            "contract_blob",
                            "bundle_root",
                            "bundle_manifest_hash",
                            "checkpoint_admissions",
                            "checkpoint_manifests",
                            "group_observed",
                        ),
                    )
                    require(
                        row["suite"] == suite.suite
                        and row["evidence_profile"] == suite.profile
                        and row["contract_blob"] == LIFECYCLE_CONTRACT
                        and row["bundle_manifest_hash"] == QUALIFIED_BUNDLE_HASH,
                        "budget_history_binding",
                    )
                    for source_hash in mapping(
                        row["source_hashes"], LIFECYCLE_SOURCES
                    ).values():
                        digest(source_hash)
                    for manifest_hash in mapping(
                        row["checkpoint_manifests"], CHECKPOINT_IDS
                    ).values():
                        digest(manifest_hash)
                    admissions = [
                        mapping(
                            item,
                            (
                                "case_id",
                                "checkpoint_id",
                                "command_id",
                                "status",
                                "observed",
                                "actual_exit",
                                "manifest_sha256",
                                "registry_sha256",
                            ),
                        )
                        for item in sequence(row["checkpoint_admissions"])
                    ]
                    require(
                        [
                            item["checkpoint_id"]
                            for item in admissions
                            if item["case_id"] == "LC"
                        ]
                        == list(CHECKPOINT_IDS[1:]),
                        "budget_history_commands",
                    )
                    for item in admissions:
                        require(
                            item["status"] == "complete", "budget_history_admission"
                        )
                        validate_exit(item["actual_exit"])
                        for count in mapping(item["observed"], BUDGET_FIELDS).values():
                            integer(count)
                    groups = mapping(
                        row["group_observed"],
                        ("compatibility", "LC", *LIFECYCLE_STAGES),
                    )
                    for name in BUDGET_FIELDS:
                        require(
                            integer(mapping(groups["compatibility"])[name])
                            + integer(mapping(groups["LC"])[name])
                            == integer(observed[name]),
                            "budget_history_group_total",
                        )
                        require(
                            sum(
                                integer(mapping(groups[stage])[name])
                                for stage in LIFECYCLE_STAGES
                            )
                            == integer(mapping(groups["LC"])[name]),
                            "budget_history_stage_total",
                        )
                        require(
                            integer(
                                mapping(row["conservative_consumption"], BUDGET_FIELDS)[
                                    name
                                ]
                            )
                            == integer(observed[name]),
                            "budget_history_settled_consumption",
                        )
                    final_files += (
                        tuple(
                            "checkpoints/" + checkpoint + "/" + name
                            for checkpoint in CHECKPOINT_IDS
                            for name in ("manifest.json", "input-registry.json")
                        )
                        + ("checkpoints/initial-registry.json",)
                        + tuple(
                            name + "/result.json"
                            for name in (
                                "Q0-peer",
                                "Q0",
                                "Q1",
                                "Q2",
                                "Q3",
                                "Q4-server_sequence",
                                "Q4-capture_loss",
                                "Q4-lifetime_overflow",
                                "Q4-stubborn",
                                "LC",
                            )
                        )
                    )
                for value in mapping(row.get("final_evidence"), final_files).values():
                    digest(value)
            require(totals == self.counts, "budget_history_counts")
        except BaseException:
            os.close(self.lock_fd)
            raise

    def save(self) -> None:
        descriptor = os.open(
            self.pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600
        )
        with os.fdopen(descriptor, "wb") as stream:
            raw = encode(self.value)
            require(stream.write(raw) == len(raw), "budget_short_write")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(self.pending, self.path)
        sync_directory(self.path.parent)

    def reserve(
        self, run_id: str, evidence: Path, hashes: Record, bundle: Path | None = None
    ) -> None:
        TASK_CAPACITY = self.suite.limits
        require(self.current is None, "budget_run_already_reserved")
        require(not sequence(self.value["runs"]), "task_grant_already_used")
        require(not evidence.exists(), "budget_evidence_must_be_new")
        for name, capacity in TASK_CAPACITY.items():
            used = 0 if name == "plugin_connections" else integer(self.counts[name])
            require(used + capacity <= capacity, "task_budget_exhausted")
        row: Record = {
            "grant": self.suite.grant,
            "baseline": self.suite.baseline,
            "run": run_id,
            "evidence_root": str(evidence),
            "source_hashes": hashes,
            "status": "in_flight",
            "counts_complete": False,
            "reserved": dict(TASK_CAPACITY),
            "observed": {name: 0 for name in TASK_CAPACITY},
            "conservative_consumption": {
                name: integer(self.counts[name]) + capacity
                for name, capacity in TASK_CAPACITY.items()
            },
            "unknown_totals": list(TASK_CAPACITY),
            "final_evidence": None,
        }
        if self.suite.lifecycle:
            require(bundle is not None, "grant_bundle_required")
            assert bundle is not None
            private_ancestors(bundle)
            for digest_value in mapping(hashes, LIFECYCLE_SOURCES).values():
                digest(digest_value)
            require(
                sha256((bundle / "bundle.json").read_bytes()) == QUALIFIED_BUNDLE_HASH,
                "grant_bundle_identity",
            )
            row.update(
                {
                    "suite": self.suite.suite,
                    "evidence_profile": self.suite.profile,
                    "contract_blob": self.suite.contract_blob,
                    "bundle_root": str(bundle),
                    "bundle_manifest_hash": QUALIFIED_BUNDLE_HASH,
                    "checkpoint_admissions": [],
                    "checkpoint_manifests": {},
                    "group_observed": {
                        key: {field: 0 for field in BUDGET_FIELDS}
                        for key in self.suite.groups
                    },
                }
            )
        sequence(self.value["runs"]).append(row)
        self.current = row
        self.save()  # No child may start until this durable reservation succeeds.

    def observe(self, raw: JSON) -> bool:
        TASK_CAPACITY = self.suite.limits
        require(self.current is not None, "budget_without_reservation")
        assert self.current is not None
        event = validate_event(raw, self.suite)
        require(event["run_id"] == self.current["run"], "budget_event_run")
        key = (
            string(event["case_id"]),
            string(event["producer_id"]),
            string(event["producer_epoch"]),
            integer(event["seq"], 1),
        )
        fingerprint = sha256(encode(event))
        if key in self.seen:
            require(self.seen[key] == fingerprint, "budget_conflicting_delivery")
            return False
        self.seen[key] = fingerprint
        kind = string(event["kind"])
        name = {
            "ingress_start": "received",
            "connection_accepted": "tls_connections",
            "effect_committed": "effects",
            "reservation_used": "reconciliations",
            "ingress_rejected": "additional_received",
            "ipc_open": "plugin_connections",
        }.get(kind)
        if kind == "tls_end" and event["result"] == "failure":
            name = "tls_failures"
        if name is not None:
            require(
                event["producer_id"]
                == ("supervisor" if name == "plugin_connections" else "server"),
                "budget_event_owner",
            )
            observed = mapping(self.current["observed"])
            observed[name] = integer(observed[name]) + 1
            self.counts[name] = integer(self.counts[name]) + 1
            consumption = mapping(self.current["conservative_consumption"])
            consumption[name] = max(
                integer(consumption[name]), integer(self.counts[name])
            )
            self.save()
            if self.suite.lifecycle:
                self.charge_group(event, name)
            require(
                integer(observed[name]) <= TASK_CAPACITY[name],
                "aggregate_budget_exceeded",
            )
        return True

    def admit_command(self, case: str, checkpoint: str) -> None:
        """Durable, single-use command admission before the outer release byte."""
        if not self.suite.lifecycle:
            return
        require(self.current is not None, "command_without_grant")
        assert self.current is not None
        rows = sequence(self.current["checkpoint_admissions"])
        require(
            not any(mapping(row)["checkpoint_id"] == checkpoint for row in rows),
            "duplicate_command_admission",
        )
        selected = [mapping(row) for row in rows if mapping(row)["case_id"] == case]
        require(
            not selected or selected[-1]["status"] == "complete",
            "previous_command_incomplete",
        )
        if case in C5_CASES:
            require(self.suite.c5, "c5_admission_profile")
            commands = tuple(row for row in C5_COMMANDS if row.case_id == case)
            require(len(selected) < len(commands), "c5_commands_exhausted")
            c5_row = commands[len(selected)]
            require(c5_row.checkpoint == checkpoint, "c5_command_admission_order")
            preceding = self.suite.checkpoint_ids.index(checkpoint)
            require(
                list(mapping(self.current["checkpoint_manifests"]))
                == list(self.suite.checkpoint_ids[:preceding]),
                "command_before_previous_snapshot",
            )
            command_id = c5_row.command
        elif case == "LC":
            require(
                len(selected) < len(LIFECYCLE_COMMANDS), "lifecycle_command_exhausted"
            )
            command = LIFECYCLE_COMMANDS[len(selected)]
            require(command.checkpoint == checkpoint, "lifecycle_stage_admission_order")
            manifests = mapping(self.current["checkpoint_manifests"])
            require(
                list(manifests) == list(CHECKPOINT_IDS[: len(selected) + 1]),
                "command_before_previous_snapshot",
            )
            command_id = command.command
        elif case == "Q0":
            require(not selected and checkpoint == "Q0_probe", "probe_admission")
            command_id = "probe"
        else:
            require(
                case in ("Q1", "Q2") and len(selected) < len(COMMAND_IDS),
                "compatibility_command_scope",
            )
            command_id = COMMAND_IDS[len(selected)]
            require(
                checkpoint == case + "_" + command_id, "compatibility_command_order"
            )
        rows.append(
            {
                "case_id": case,
                "checkpoint_id": checkpoint,
                "command_id": command_id,
                "status": "admitted",
                "observed": {name: 0 for name in BUDGET_FIELDS},
                "actual_exit": None,
                "manifest_sha256": None,
                "registry_sha256": None,
            }
        )
        self.save()

    def charge_group(self, event: Record, field: str) -> None:
        """Charge all observed arrivals, including the one that closes admission."""
        require(self.current is not None, "group_without_grant")
        assert self.current is not None
        case = string(event["case_id"])
        checkpoint = event["checkpoint_id"]
        groups = mapping(self.current["group_observed"])
        selected_groups: tuple[str, ...] = (
            ("C5", case)
            if self.suite.c5 and case in C5_CASES
            else ("LC",)
            if case == "LC"
            else ("compatibility",)
        )
        if case in C5_CASES and checkpoint is not None:
            selected_groups += (case + "_" + c5_command(checkpoint).stage,)
        elif case == "LC" and checkpoint is not None:
            selected_groups += (lifecycle_command(checkpoint).stage,)
        for group in selected_groups:
            values = mapping(groups[group])
            values[field] = integer(values[field]) + 1
        matches = [
            mapping(row)
            for row in sequence(self.current["checkpoint_admissions"])
            if mapping(row)["checkpoint_id"] == checkpoint
        ]
        if matches:
            values = mapping(matches[0]["observed"])
            values[field] = integer(values[field]) + 1
        self.save()
        for group in selected_groups:
            capacity = (
                C5_CAPS[group]
                if self.suite.c5
                else (31, 38, 12, 4, 12, 0, 272)
                if group == "LC"
                else (64, 96, 16, 3, 8, 0, 64)
                if group == "compatibility"
                else LIFECYCLE_CAPS[group]
            )
            require(
                integer(mapping(groups[group])[field])
                <= capacity[BUDGET_FIELDS.index(field)],
                "group_budget_exceeded",
            )
        require(
            len(matches) == 1 and matches[0]["status"] == "admitted",
            "unadmitted_budget_event",
        )
        observed = mapping(matches[0]["observed"])
        if field == "plugin_connections":
            require(integer(observed[field]) <= 8, "command_plugin_budget")
        if case in C5_CASES:
            require(self.suite.c5, "c5_group_profile")
            limits = c5_command_cap(string(checkpoint))
            require(
                all(integer(observed[key]) <= limits[key] for key in BUDGET_FIELDS),
                "c5_command_budget_exceeded",
            )
        elif case == "LC":
            expected = LIFECYCLE_WINDOWS.get(string(checkpoint), ())
            if field == "received":
                require(
                    integer(observed[field]) <= (len(expected) + 2 if expected else 0),
                    "command_receipt_budget",
                )
            require(
                field not in ("tls_failures", "additional_received", "reconciliations"),
                "forbidden_lifecycle_budget_event",
            )
        elif case in ("Q0", "Q3", "Q4"):
            require(
                field == "plugin_connections" and case == "Q0", "control_api_budget"
            )
        else:
            for key, limit in (
                ("received", 16),
                ("tls_connections", 24),
                ("tls_failures", 8),
                ("additional_received", 3),
            ):
                total = sum(
                    integer(mapping(mapping(row)["observed"])[key])
                    for row in sequence(self.current["checkpoint_admissions"])
                    if mapping(row)["case_id"] == case
                )
                require(total <= limit, "compatibility_case_budget")

    def complete_command(self, checkpoint: str, outcome: Record) -> None:
        if not self.suite.lifecycle:
            return
        require(self.current is not None, "completion_without_grant")
        assert self.current is not None
        matches = [
            mapping(row)
            for row in sequence(self.current["checkpoint_admissions"])
            if mapping(row)["checkpoint_id"] == checkpoint
        ]
        require(
            len(matches) == 1 and matches[0]["status"] == "admitted",
            "unadmitted_command_completion",
        )
        row = matches[0]
        validate_exit(outcome)
        require(
            outcome["not_started"] is False and outcome["signal"] is None,
            "incomplete_command_exit",
        )
        row["actual_exit"] = outcome
        row["status"] = "complete"
        self.save()

    def seal_checkpoint(
        self,
        checkpoint: str,
        manifest_hash: str,
        counts: Record,
        registry_hash: str,
        *,
        actual_exit: Record | None = None,
    ) -> None:
        require(
            self.suite.lifecycle and self.current is not None,
            "checkpoint_without_grant",
        )
        assert self.current is not None
        manifests = mapping(self.current["checkpoint_manifests"])
        checkpoints = self.suite.checkpoint_ids
        require(
            len(manifests) < len(checkpoints)
            and checkpoints[len(manifests)] == checkpoint,
            "checkpoint_ledger_order",
        )
        digest(manifest_hash)
        digest(registry_hash)
        initial = checkpoint == "LC0" or checkpoint in tuple(
            case + "0" for case in C5_CASES
        )
        if not initial:
            rows = [
                mapping(row)
                for row in sequence(self.current["checkpoint_admissions"])
                if mapping(row)["checkpoint_id"] == checkpoint
            ]
            require(
                len(rows) == 1 and rows[0]["status"] == "admitted",
                "checkpoint_admission_missing",
            )
            row = rows[0]
            for key in BUDGET_FIELDS:
                if key != "plugin_connections":
                    require(
                        mapping(row["observed"])[key] == counts[key],
                        "checkpoint_ledger_counts",
                    )
            if row["case_id"] in C5_CASES:
                require(
                    self.suite.c5 and actual_exit is not None, "c5_actual_exit_required"
                )
                assert actual_exit is not None
                validate_exit(actual_exit)
                require(
                    actual_exit["command_id"] == checkpoint
                    and actual_exit["not_started"] is False,
                    "c5_actual_exit_identity",
                )
                if row["actual_exit"] is not None:
                    require(
                        encode(row["actual_exit"]) == encode(actual_exit),
                        "c5_actual_exit_changed",
                    )
                observed_exit = actual_exit
            else:
                require(actual_exit is None, "legacy_seal_exit_argument")
                command = lifecycle_command(checkpoint)
                observed_exit = {
                    "command_id": checkpoint,
                    "exit": command.expected_exit,
                    "signal": None,
                    "not_started": False,
                }
            row.update(
                {
                    "status": "complete",
                    "manifest_sha256": manifest_hash,
                    "registry_sha256": registry_hash,
                    "actual_exit": observed_exit,
                }
            )
        else:
            case = "LC" if checkpoint == "LC0" else checkpoint[:-1]
            require(
                actual_exit is None
                and not any(
                    mapping(row)["case_id"] == case
                    for row in sequence(self.current["checkpoint_admissions"])
                ),
                "initial_checkpoint_after_command",
            )
        manifests[checkpoint] = manifest_hash
        self.save()

    def status_projection(self) -> Record:
        require(self.current is not None, "grant_status_without_run")
        assert self.current is not None
        # This is the actual pre-settlement snapshot. Final ledger publication is
        # later and hashes the completed run/summary without a self-hash cycle.
        return mapping(
            strict_json(
                encode(
                    {
                        key: self.current[key]
                        for key in (
                            "status",
                            "reserved",
                            "observed",
                            "conservative_consumption",
                            "unknown_totals",
                            "final_evidence",
                        )
                    }
                )
            )
        )

    def quarantine(self, *, counts_complete: bool = False) -> None:
        """Close admission permanently, retaining the full nonreusable reservation."""
        require(type(counts_complete) is bool, "quarantine_counts_type")
        require(not counts_complete or self.suite.c5, "quarantine_complete_profile")
        self.value["blocked"] = True
        if self.current is not None:
            self.current["status"] = "quarantined"
            if counts_complete:
                require(
                    self.current["observed"] == self.counts,
                    "quarantine_count_reconciliation",
                )
                self.current["counts_complete"] = True
                self.current["unknown_totals"] = []
        self.save()

    def complete(self, observed: Record) -> None:
        TASK_CAPACITY = self.suite.limits
        require(self.current is not None, "budget_without_reservation")
        assert self.current is not None
        require(self.current["observed"] == observed, "budget_final_reconciliation")
        require(
            self.current["status"] == "in_flight" and self.value["blocked"] is False,
            "settlement_after_quarantine",
        )
        evidence = Path(string(self.current["evidence_root"]))
        final = cast(Record, {})
        if self.suite.lifecycle:
            run = validate_run(
                strict_json((evidence / "run.json").read_bytes()), self.suite
            )
            summary = validate_summary(
                strict_json((evidence / "summary.json").read_bytes()), self.suite
            )
            binding = mapping(run["grant_binding"])
            require(
                binding["source_hashes"] == self.current["source_hashes"]
                and binding["baseline"] == self.suite.baseline,
                "settlement_source_binding",
            )
            require(
                mapping(summary["grant_status"])["observed"] == observed,
                "settlement_summary_counts",
            )
            require(
                observed["received"] == (85 if self.suite.c5 else 25)
                and observed["effects"] == (23 if self.suite.c5 else 7)
                and observed["reconciliations"] == 0,
                "settlement_observed_semantics",
            )
            checkpoints = self.suite.checkpoint_ids
            manifests = mapping(self.current["checkpoint_manifests"], checkpoints)
            outer_manifests = dict(mapping(run["checkpoint_manifests"]))
            if self.suite.c5:
                require(
                    run["completion_state"]
                    == summary["completion_state"]
                    == "complete",
                    "settlement_stopped_run",
                )
                outer_manifests.update(mapping(run["c5_checkpoint_manifests"]))
            require(outer_manifests == manifests, "settlement_checkpoint_map")
            admissions = [
                mapping(row) for row in sequence(self.current["checkpoint_admissions"])
            ]
            require(
                all(
                    row["status"] == "complete" and row["actual_exit"] is not None
                    for row in admissions
                ),
                "settlement_incomplete_command",
            )
            require(
                [row["checkpoint_id"] for row in admissions if row["case_id"] == "LC"]
                == list(CHECKPOINT_IDS[1:]),
                "settlement_missing_lifecycle_command",
            )
            require(
                [row["checkpoint_id"] for row in admissions if row["case_id"] == "Q0"]
                == ["Q0_probe"],
                "settlement_probe_command",
            )
            require(
                [row["command_id"] for row in admissions if row["case_id"] == "Q1"]
                == list(COMMAND_IDS),
                "settlement_compatibility_commands",
            )
            q2_commands = [
                row["command_id"] for row in admissions if row["case_id"] == "Q2"
            ]
            require(
                q2_commands in (list(COMMAND_IDS[:8]), list(COMMAND_IDS)),
                "settlement_certificate_commands",
            )
            require(
                all(
                    row["case_id"]
                    in ("Q0", "Q1", "Q2", "LC") + (C5_CASES if self.suite.c5 else ())
                    for row in admissions
                ),
                "settlement_admission_scope",
            )
            groups = mapping(
                self.current["group_observed"],
                self.suite.groups,
            )
            if self.suite.c5:
                c5_admissions = [
                    row for row in admissions if row["case_id"] in C5_CASES
                ]
                require(
                    [row["checkpoint_id"] for row in c5_admissions]
                    == [row.checkpoint for row in C5_COMMANDS],
                    "settlement_missing_c5_command",
                )
                for command, admission in zip(C5_COMMANDS, c5_admissions, strict=True):
                    require(
                        encode(admission["actual_exit"])
                        == encode(c5_expected_exit(command)),
                        "settlement_c5_actual_exit",
                    )
                terminal = validate_c5_terminal(
                    strict_json((evidence / "terminal.json").read_bytes())
                )
                admitted = [string(row["checkpoint_id"]) for row in admissions]
                require(
                    admitted
                    == [name for name in C5_ALL_COMMAND_IDS if name in admitted]
                    and terminal["status"] == "valid_pass"
                    and terminal["run_id"] == self.current["run"]
                    and encode(terminal["counts"]) == encode(observed)
                    and terminal["unstarted_commands"]
                    == [name for name in C5_ALL_COMMAND_IDS if name not in admitted]
                    and terminal["run_sha256"]
                    == sha256((evidence / "run.json").read_bytes())
                    and terminal["summary_sha256"]
                    == sha256((evidence / "summary.json").read_bytes()),
                    "settlement_c5_terminal",
                )
                for group, capacities in C5_CAPS.items():
                    values = mapping(groups[group], BUDGET_FIELDS)
                    require(
                        all(
                            integer(values[field]) <= maximum
                            for field, maximum in zip(
                                BUDGET_FIELDS, capacities, strict=True
                            )
                        ),
                        "settlement_group_cap",
                    )
                for parent_group, children in (
                    ("C5", C5_CASES),
                    *(
                        (case, tuple(case + "_" + stage for stage in C5_STAGES))
                        for case in C5_CASES
                    ),
                ):
                    for field in BUDGET_FIELDS:
                        require(
                            integer(mapping(groups[parent_group])[field])
                            == sum(
                                integer(mapping(groups[child])[field])
                                for child in children
                            ),
                            "settlement_c5_counted_once",
                        )
                require(
                    mapping(groups["C5"])["received"] == 60
                    and mapping(groups["C5"])["effects"] == 16
                    and mapping(groups["C5"])["tls_failures"]
                    == mapping(groups["C5"])["additional_received"]
                    == mapping(groups["C5"])["reconciliations"]
                    == 0,
                    "settlement_c5_observed_semantics",
                )
            for name in BUDGET_FIELDS:
                require(
                    sum(integer(mapping(row["observed"])[name]) for row in admissions)
                    == integer(observed[name]),
                    "settlement_command_totals",
                )
                require(
                    integer(mapping(groups["compatibility"])[name])
                    + integer(mapping(groups["LC"])[name])
                    + (integer(mapping(groups["C5"])[name]) if self.suite.c5 else 0)
                    == integer(observed[name]),
                    "settlement_group_totals",
                )
                require(
                    sum(
                        integer(mapping(groups[stage])[name])
                        for stage in LIFECYCLE_STAGES
                    )
                    == integer(mapping(groups["LC"])[name]),
                    "settlement_stage_totals",
                )
            for checkpoint in checkpoints:
                name = "checkpoints/" + checkpoint + "/manifest.json"
                raw = (evidence / name).read_bytes()
                record = validate_checkpoint(strict_json(raw), suite=self.suite)
                require(
                    record["run_id"] == self.current["run"]
                    and record["source_hashes"] == self.current["source_hashes"]
                    and sha256(raw) == manifests[checkpoint]
                    and record["omission"] == "pass",
                    "settlement_checkpoint_identity",
                )
                final[name] = sha256(raw)
                registry_name = "checkpoints/" + checkpoint + "/input-registry.json"
                final[registry_name] = sha256((evidence / registry_name).read_bytes())
            final["checkpoints/initial-registry.json"] = sha256(
                (evidence / "checkpoints/initial-registry.json").read_bytes()
            )
            for case_name in (
                "Q0-peer",
                "Q0",
                "Q1",
                "Q2",
                "Q3",
                "Q4-server_sequence",
                "Q4-capture_loss",
                "Q4-lifetime_overflow",
                "Q4-stubborn",
                "LC",
            ) + (C5_CASES if self.suite.c5 else ()):
                name = case_name + "/result.json"
                final[name] = sha256((evidence / name).read_bytes())
                if self.suite.c5:
                    lifetime_name = case_name + "/outer-lifetime.json"
                    lifetime = mapping(
                        strict_json((evidence / lifetime_name).read_bytes())
                    )
                    require(
                        lifetime.get("all_owned_dead") is True
                        and lifetime.get("reap_complete") is True
                        and lifetime.get("namespace_identified") is True,
                        "settlement_owned_termination",
                    )
                    final[lifetime_name] = sha256(
                        (evidence / lifetime_name).read_bytes()
                    )
        # The full run is already quiescent, reconciled and scanned by its owner.
        # Sync originals and containing directories before publishing completion.
        for directory, subdirs, files in os.walk(evidence, followlinks=False):
            parent = Path(directory)
            for name in files:
                path = parent / name
                if path.is_symlink():
                    continue  # Only the scanner's exact read-only mirror exception.
                descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
                try:
                    os.fsync(descriptor)
                    if self.suite.c5:
                        before = os.fstat(descriptor)
                        require(
                            stat.S_ISREG(before.st_mode)
                            and before.st_nlink == 1
                            and before.st_uid == os.getuid()
                            and stat.S_IMODE(before.st_mode) == 0o600,
                            "settlement_original_identity",
                        )
                        hasher = hashlib.sha256()
                        while chunk := os.read(descriptor, 1048576):
                            hasher.update(chunk)
                        after = os.fstat(descriptor)
                        require(
                            (
                                before.st_dev,
                                before.st_ino,
                                before.st_size,
                                before.st_mtime_ns,
                            )
                            == (
                                after.st_dev,
                                after.st_ino,
                                after.st_size,
                                after.st_mtime_ns,
                            )
                            and path.lstat() == after,
                            "settlement_original_changed",
                        )
                        relative = path.relative_to(evidence).as_posix()
                        identity = hasher.hexdigest()
                        require(
                            relative not in final or final[relative] == identity,
                            "settlement_final_hash_changed",
                        )
                        final[relative] = identity
                finally:
                    os.close(descriptor)
            for name in subdirs:
                if not (parent / name).is_symlink():
                    sync_directory(parent / name)
            sync_directory(parent)
        for name in ("run.json", "summary.json"):
            identity = sha256((evidence / name).read_bytes())
            require(
                not self.suite.c5 or final[name] == identity,
                "settlement_canonical_hash_changed",
            )
            final[name] = identity
        if self.suite.c5:
            require(
                terminal["run_sha256"] == final["run.json"]
                and terminal["summary_sha256"] == final["summary.json"]
                and final["terminal.json"]
                == sha256((evidence / "terminal.json").read_bytes()),
                "settlement_terminal_hash_order",
            )
        retained_consumption = dict(mapping(self.current["conservative_consumption"]))
        self.current.update(
            {
                # All required originals exist before the completion snapshot.
                "status": "verified_complete",
                "counts_complete": True,
                "unknown_totals": [],
                "final_evidence": final,
                "reserved": {name: 0 for name in TASK_CAPACITY},
                "conservative_consumption": dict(self.counts),
            }
        )
        try:
            self.save()
        except BaseException:
            self.current.update(
                {
                    "status": "quarantined",
                    "counts_complete": False,
                    "reserved": dict(TASK_CAPACITY),
                    "unknown_totals": list(TASK_CAPACITY),
                    "conservative_consumption": retained_consumption,
                    "final_evidence": None,
                }
            )
            self.value["blocked"] = True
            try:
                self.save()
            except (OSError, Invalid):
                pass  # Pending or historical admission still forbids another suite.
            raise

    def close(self) -> None:
        os.close(self.lock_fd)


def validate_bundle(root: Path) -> tuple[Record, str]:
    """Check the exact previously qualified, immutable bundle."""
    private_ancestors(root)
    raw = (root / "bundle.json").read_bytes()
    require(sha256(raw) == QUALIFIED_BUNDLE_HASH, "unqualified_bundle_identity")
    bundle = mapping(
        strict_json(raw),
        (
            "schema",
            "platform",
            "terraform_version",
            "provider_address",
            "provider_version",
            "source_commits",
            "files",
        ),
    )
    require(
        bundle["schema"] == BUNDLE_SCHEMA
        and bundle["platform"] == "linux_amd64"
        and bundle["terraform_version"] == TF_VERSION
        and bundle["provider_address"] == PROVIDER
        and bundle["provider_version"] == PROVIDER_VERSION
        and bundle["source_commits"] == SOURCE_COMMITS,
        "bundle_pin_mismatch",
    )
    actual = {str(p.relative_to(root)) for p in root.rglob("*")}
    actual.remove("bundle.json")
    seen: set[str] = set()
    for raw_item in sequence(bundle["files"]):
        item = mapping(raw_item, ("path", "kind", "sha256", "role", "provenance"))
        name = relative_path(item["path"])
        require(name not in seen, "duplicate_bundle_path")
        seen.add(name)
        path = root / name
        info = path.lstat()
        require(
            info.st_uid == os.getuid()
            and not info.st_mode & 0o6222
            and not path.is_symlink(),
            "bundle_mode_ownership",
        )
        kind = choice(item["kind"], ("file", "directory"))
        choice(
            item["role"],
            (
                "python",
                "python-runtime",
                "cryptography",
                "bubblewrap",
                "terraform",
                "provider",
                "mirror",
                "trust-provenance",
            ),
        )
        require(bool(string(item["provenance"])), "provenance_required")
        if kind == "file":
            require(
                stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "bundle_file_type"
            )
            require(sha256(path.read_bytes()) == digest(item["sha256"]), "bundle_hash")
        else:
            require(
                stat.S_ISDIR(info.st_mode) and item["sha256"] is None,
                "bundle_directory",
            )
    require(seen == actual, "bundle_inventory")
    for name, expected in EXECUTABLE_HASHES.items():
        require(sha256((root / name).read_bytes()) == expected, "executable_identity")
    return bundle, sha256(raw)


def source_inventory(root: Path, suite: SuiteContract = LEGACY_CONTRACT) -> Record:
    """Bind thirteen LC sources while preserving the legacy eleven-key v2 map."""
    private_ancestors(root)
    require(
        root.name == "auth0_synthetic_proof" and root.parent.name == "infrastructure",
        "fixed_source_owner",
    )
    actual = {str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()}
    selected = LIFECYCLE_SOURCES if suite.lifecycle else SOURCE_FILES
    require(
        actual == set(LIFECYCLE_SOURCES)
        or (not suite.lifecycle and actual == set(SOURCE_FILES)),
        "source_scope",
    )
    result: Record = {}
    for name in sorted(actual):
        path = root / name
        info = path.lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and not path.is_symlink()
            and info.st_nlink == 1
            and info.st_uid == os.getuid()
            and not info.st_mode & 0o022,
            "source_ownership",
        )
        value = sha256(path.read_bytes())
        if name in selected:
            result[name] = value
    return result


def validate_event(value: JSON, suite: SuiteContract = LEGACY_CONTRACT) -> Record:
    event = mapping(
        value,
        EVENT_KEYS
        + (("checkpoint_id",) if suite.lifecycle else ())
        + (("stage_id", "variant") if suite.c5 else ()),
    )
    require(
        event["schema"] == suite.event_schema
        and event["evidence_profile"] == suite.profile,
        "event_profile",
    )
    case = choice(event["case_id"], suite.cases)
    stage: str | None = None
    if suite.lifecycle:
        checkpoint = event["checkpoint_id"]
        command = event["command_id"]
        if checkpoint is None:
            require(command in (None, "peer", "fault"), "event_checkpoint_missing")
        elif case in C5_CASES:
            row = c5_command(checkpoint)
            require(
                suite.c5 and row.case_id == case and row.command == command,
                "c5_event_command",
            )
            stage = row.stage
        elif case == "LC":
            lc_row = lifecycle_command(checkpoint)
            require(lc_row.command == command, "event_stage_command")
            stage = lc_row.stage
        else:
            expected = (
                "Q0_probe"
                if case == "Q0" and command == "probe"
                else case + "_" + string(command)
            )
            require(
                checkpoint == expected
                and (
                    (case in ("Q1", "Q2") and command in COMMAND_IDS)
                    or (case == "Q0" and command == "probe")
                ),
                "event_compatibility_checkpoint",
            )
    if suite.c5:
        require(
            event["stage_id"] == stage
            and event["variant"] == C5_VARIANTS.get(case, "not_applicable"),
            "c5_event_envelope",
        )
    choice(event["producer_id"], PRODUCERS)
    for key in ("run_id", "producer_epoch", "process_ref"):
        reference(event[key])
    integer(event["seq"], 1)
    integer(event["monotonic_ns"])
    kind = choice(event["kind"], KINDS)
    choice(
        event["result"],
        ("start", "success", "failure", "cancelled", "unknown", "not_applicable"),
    )
    detail = mapping(
        event["safe_detail"],
        (
            "code",
            "reason",
            "coverage_ids",
            "final_seq",
            "produced",
            "delivered",
            "lost",
        ),
    )
    choice(
        detail["code"],
        (
            "ready",
            "complete",
            "rejected",
            "partial",
            "limit",
            "loss",
            "overflow",
            "timeout",
            "certificate_rejection",
            "unknown_failure",
            "not_applicable",
        ),
    )
    require(
        detail["reason"] in (None, "not_applicable", "incomplete", "injected_control"),
        "event_reason",
    )
    for key in (
        "command_id",
        "endpoint_ref",
        "connection_ref",
        "request_ref",
        "effect_ref",
        "reservation_ref",
    ):
        if event[key] is not None:
            reference(event[key])
    if event["command_id"] is None:
        require(detail["reason"] == "not_applicable", "command_applicability")
    if kind in (
        "process_start",
        "process_end",
        "capture_ready",
        "capture_end",
        "ipc_open",
        "ipc_close",
    ):
        require(event["command_id"] is not None, "command_reference")
    if kind.startswith(("connection_", "tls_", "ingress_", "request_")) or kind in (
        "effect_committed",
        "reservation_used",
    ):
        require(
            event["endpoint_ref"] is not None and event["connection_ref"] is not None,
            "server_reference",
        )
    if kind.startswith(("ingress_", "request_")) or kind in (
        "effect_committed",
        "reservation_used",
    ):
        require(event["request_ref"] is not None, "request_reference")
    if kind == "effect_committed":
        require(event["effect_ref"] is not None, "effect_reference")
    if kind == "reservation_used":
        require(event["reservation_ref"] is not None, "reservation_reference")
    if event["byte_count"] is not None:
        integer(event["byte_count"])
    control = kind in ("producer_ready", "producer_end", "journal_sealed")
    if control:
        for coverage in sequence(detail["coverage_ids"]):
            choice(coverage, KINDS)
        for field in ("final_seq", "produced", "delivered", "lost"):
            integer(detail[field])
    else:
        require(
            all(
                detail[key] is None
                for key in (
                    "coverage_ids",
                    "final_seq",
                    "produced",
                    "delivered",
                    "lost",
                )
            ),
            "unexpected_control_fields",
        )
    return event


def counters(provider_ran: bool) -> Record:
    return {
        key: None if provider_ran and key in CLIENT_COUNTERS else 0 for key in COUNTERS
    }


def client_stages(provider_ran: bool) -> Record:
    return {key: None if provider_ran else 0 for key in CLIENT_STAGES}


def uncertainties(provider_ran: bool, scope: str = "case") -> list[JSON]:
    if not provider_ran:
        return []
    return [
        {"field": key, "scope": scope, "reason": "not_observed_by_design"}
        for key in (*CLIENT_COUNTERS, *CLIENT_STAGES)
    ]


def validate_counts(value: JSON, provider_ran: bool, stages: bool = False) -> Record:
    result = mapping(value, CLIENT_STAGES if stages else COUNTERS)
    for key, count in result.items():
        if provider_ran and (stages or key in CLIENT_COUNTERS):
            require(count is None, "client_unknown_required")
        else:
            integer(count)
    return result


def validate_exit(value: JSON) -> None:
    record = mapping(value, ("command_id", "exit", "signal", "not_started"))
    reference(record["command_id"])
    require(type(record["not_started"]) is bool, "exit_not_started")
    if record["exit"] is not None:
        integer(record["exit"])
    if record["signal"] is not None:
        integer(record["signal"], 1)
    require(
        not (record["exit"] is not None and record["signal"] is not None),
        "exit_signal_separation",
    )
    require(
        (record["exit"] is None and record["signal"] is None) == record["not_started"],
        "exit_completeness",
    )


def validate_summary(value: JSON, suite: SuiteContract = LEGACY_CONTRACT) -> Record:
    SUMMARY_SCHEMA, PROFILE = suite.summary_schema, suite.profile
    SUITE, BASELINE = suite.suite, suite.baseline
    CASE_IDS = LIFECYCLE_SUITE_CONTRACT.cases if suite.c5 else suite.cases
    summary = mapping(
        value,
        (
            "schema",
            "evidence_profile",
            "suite",
            "source_commit",
            "versions",
            "safe_platform",
            "cases",
            "totals",
            "artifact_metadata",
            "residual_gates",
        )
        + (("lifecycle_checkpoints", "grant_status") if suite.lifecycle else ())
        + (("c5_results", "completion_state", "terminal_ref") if suite.c5 else ()),
    )
    require(
        summary["schema"] == SUMMARY_SCHEMA
        and summary["evidence_profile"] == PROFILE
        and summary["suite"] == SUITE
        and summary["source_commit"] == BASELINE,
        "summary_profile",
    )
    versions = mapping(
        summary["versions"],
        ("terraform", "provider", "python", "cryptography", "bubblewrap"),
    )
    require(
        versions
        == {
            "terraform": TF_VERSION,
            "provider": PROVIDER_VERSION,
            "python": "3.13.15",
            "cryptography": "50.0.1",
            "bubblewrap": "0.11.0",
        },
        "summary_versions",
    )
    require(summary["safe_platform"] == "linux_amd64", "summary_platform")
    cases = sequence(summary["cases"])
    require(
        [mapping(case).get("id") for case in cases] == list(CASE_IDS),
        "summary_case_order",
    )
    c5_results: list[JSON] = []
    complete = True
    if suite.c5:
        complete = (
            choice(summary["completion_state"], ("complete", "stopped")) == "complete"
        )
        require(
            summary["terminal_ref"] == "terminal.json", "c5_summary_terminal_reference"
        )
        c5_results = sequence(summary["c5_results"])
        require(len(c5_results) == len(C5_CASES), "c5_summary_case_inventory")
        stopped = False
        for case_name, result in zip(C5_CASES, c5_results, strict=True):
            c5_result = validate_c5_result(result, case_name)
            require(
                (not complete or c5_result["completion_state"] == "complete")
                and (not stopped or c5_result["completion_state"] == "not_started"),
                "c5_summary_case_prefix",
            )
            stopped |= c5_result["completion_state"] != "complete"
    stages: list[JSON] = []
    if suite.lifecycle:
        stages = sequence(summary["lifecycle_checkpoints"])
        require(
            [mapping(item).get("id") for item in stages] == list(LIFECYCLE_STAGES),
            "summary_stage_order",
        )
        grant_status = mapping(
            summary["grant_status"],
            (
                "status",
                "reserved",
                "observed",
                "conservative_consumption",
                "unknown_totals",
                "final_evidence",
            ),
        )
        require(
            grant_status["status"] == "in_flight"
            and grant_status["final_evidence"] is None
            and grant_status["unknown_totals"] == list(BUDGET_FIELDS),
            "summary_presettlement_status",
        )
        for name in ("reserved", "observed", "conservative_consumption"):
            values = mapping(grant_status[name], BUDGET_FIELDS)
            for key in BUDGET_FIELDS:
                amount = integer(values[key])
                require(amount <= suite.limits[key], "summary_grant_budget")
                if name in ("reserved", "conservative_consumption"):
                    require(
                        amount == suite.limits[key], "summary_unsettled_reservation"
                    )
    any_provider = False
    for raw_case in cases + stages:
        case = mapping(
            raw_case,
            (
                "id",
                "validity",
                "omission",
                "control_result",
                "expected_exit",
                "actual_exit",
                "request_counts",
                "uncertainty",
                "artifact_completeness",
                "safe_findings",
                "observation",
            ),
        )
        choice(case["validity"], ("valid", "invalid"))
        choice(case["omission"], ("pass", "fail", "forbidden", "blocked"))
        choice(case["control_result"], ("pass", "fail", "not_applicable"))
        require(
            case["validity"] != "invalid" or case["omission"] == "blocked",
            "invalid_omission",
        )
        if suite.c5 and case["observation"] is None:
            require(
                not complete
                and case["validity"] == "invalid"
                and case["omission"] == "blocked"
                and case["artifact_completeness"] in ("incomplete", "not_started"),
                "c5_compatibility_missing_observation",
            )
            for field in ("expected_exit", "actual_exit"):
                for outcome in sequence(case[field]):
                    validate_exit(outcome)
            provider_ran = any(
                mapping(outcome)["not_started"] is False
                and any(
                    string(mapping(outcome)["command_id"]) == command
                    or string(mapping(outcome)["command_id"]).endswith("_" + command)
                    for command in COMMAND_IDS[3:]
                )
                for outcome in sequence(case["actual_exit"])
            )
            any_provider |= provider_ran
            counts, uncertainty = c5_count_evidence(
                case["request_counts"], provider_ran, "invalid", string(case["id"])
            )
            if case["artifact_completeness"] == "not_started":
                require(
                    not provider_ran
                    and all(count == 0 for count in counts.values())
                    and all(
                        mapping(outcome)["not_started"] is True
                        for outcome in sequence(case["actual_exit"])
                    ),
                    "c5_compatibility_unstarted",
                )
            else:
                uncertainty.append(
                    {
                        "field": "observation",
                        "scope": case["id"],
                        "reason": "required_evidence_unavailable",
                    }
                )
            require(
                encode(case["uncertainty"]) == encode(uncertainty),
                "c5_compatibility_uncertainty",
            )
            for finding in sequence(case["safe_findings"]):
                reference(finding)
            continue
        observation = mapping(
            case["observation"],
            (
                "client_gate",
                "client_status",
                "server_gate",
                "lifetime_gate",
                "coverage_ids",
                "ledger_metadata",
                "client_stage_counts",
                "source_expectations",
            ),
        )
        require(observation["client_gate"] == "not_claimed", "client_gate")
        status = choice(
            observation["client_status"],
            ("not_observed_by_design", "no_provider_proven"),
        )
        provider_ran = status == "not_observed_by_design"
        any_provider |= provider_ran
        validate_counts(case["request_counts"], provider_ran)
        validate_counts(observation["client_stage_counts"], provider_ran, True)
        require(case["uncertainty"] == uncertainties(provider_ran), "uncertainty")
        for gate in ("server_gate", "lifetime_gate"):
            choice(observation[gate], ("pass", "fail", "invalid", "not_applicable"))
        coverage = sequence(observation["coverage_ids"])
        require(
            len(coverage) == len({string(item) for item in coverage}),
            "duplicate_coverage",
        )
        for item in coverage:
            choice(item, KINDS)
        expectations = mapping(
            observation["source_expectations"], ("q1_received", "q1_effects", "label")
        )
        require(
            expectations
            == {"q1_received": 6, "q1_effects": 3, "label": "source_derived"},
            "source_expectation_separation",
        )
        ledgers = mapping(
            observation["ledger_metadata"],
            ("producers", "outer_reconciled", "injected_child_invalid"),
        )
        require(
            type(ledgers["outer_reconciled"]) is bool
            and type(ledgers["injected_child_invalid"]) is bool,
            "ledger_types",
        )
        producers = sequence(ledgers["producers"])
        require(
            [mapping(item).get("producer") for item in producers] == list(PRODUCERS),
            "required_producers",
        )
        for raw_ledger in producers:
            item = mapping(
                raw_ledger,
                (
                    "producer",
                    "epoch",
                    "coverage_ids",
                    "ready_seq",
                    "final_seq",
                    "produced",
                    "delivered",
                    "lost",
                    "seal_sha256",
                    "completeness",
                ),
            )
            digest(item["seal_sha256"])
            choice(item["completeness"], ("complete", "incomplete"))
            if item["completeness"] == "complete":
                reference(item["epoch"])
                require(
                    integer(item["ready_seq"], 1) == 1 and integer(item["lost"]) == 0,
                    "ledger_sequence",
                )
                require(
                    integer(item["final_seq"], 1)
                    == integer(item["produced"], 1)
                    == integer(item["delivered"], 1),
                    "ledger_counts",
                )
                for coverage_id in sequence(item["coverage_ids"]):
                    choice(coverage_id, KINDS)
            else:
                require(
                    ledgers["injected_child_invalid"] is True
                    and case["id"] == "Q4"
                    and case["omission"] == "blocked",
                    "unqualified_incomplete_ledger",
                )
                require(
                    all(
                        item[key] is None
                        for key in (
                            "epoch",
                            "ready_seq",
                            "final_seq",
                            "produced",
                            "delivered",
                            "lost",
                        )
                    ),
                    "unknown_ledger_counts",
                )
        for key in ("expected_exit", "actual_exit"):
            for exit_record in sequence(case[key]):
                validate_exit(exit_record)
        choice(case["artifact_completeness"], ("complete", "incomplete", "not_started"))
        for finding in sequence(case["safe_findings"]):
            reference(finding)
    totals = mapping(
        summary["totals"], ("request_counts", "client_stage_counts", "uncertainty")
    )
    any_provider |= any(
        mapping(result)["observation"] is not None
        and mapping(mapping(result)["observation"])["client_status"]
        == "not_observed_by_design"
        or any(
            row.stage != "B" or row.command not in COMMAND_IDS[:3]
            for row, outcome in zip(
                (
                    command
                    for command in C5_COMMANDS
                    if command.case_id == mapping(result)["id"]
                ),
                sequence(mapping(result)["actual_exit"]),
                strict=True,
            )
            if mapping(outcome)["not_started"] is False
        )
        for result in c5_results
    )
    expected_uncertainty = uncertainties(any_provider, "aggregate")
    if suite.c5:
        counts = mapping(totals["request_counts"], COUNTERS)
        for key in COUNTERS:
            count = counts[key]
            if any_provider and key in CLIENT_COUNTERS:
                require(count is None, "client_unknown_required")
            elif count is None:
                require(not complete, "c5_summary_required_count")
                expected_uncertainty.append(
                    {
                        "field": key,
                        "scope": "aggregate",
                        "reason": "required_evidence_unavailable",
                    }
                )
            else:
                integer(count)
    else:
        validate_counts(totals["request_counts"], any_provider)
    validate_counts(totals["client_stage_counts"], any_provider, True)
    require(
        encode(totals["uncertainty"]) == encode(expected_uncertainty),
        "aggregate_uncertainty",
    )
    if suite.lifecycle:
        lifecycle = mapping(cases[-1])
        for key in COUNTERS:
            if key not in CLIENT_COUNTERS:
                parent_counts = [
                    mapping(mapping(case)["request_counts"])[key]
                    for case in cases + c5_results
                ]
                stage_counts = [
                    mapping(mapping(stage)["request_counts"])[key] for stage in stages
                ]
                parent_total = (
                    None
                    if any(item is None for item in parent_counts)
                    else sum(integer(item) for item in parent_counts)
                )
                stage_total = (
                    None
                    if any(item is None for item in stage_counts)
                    else sum(integer(item) for item in stage_counts)
                )
                require(
                    mapping(totals["request_counts"])[key] == parent_total,
                    "summary_parent_total",
                )
                require(
                    mapping(lifecycle["request_counts"])[key] == stage_total,
                    "summary_lifecycle_counted_once",
                )
        grant_observed = mapping(mapping(summary["grant_status"])["observed"])
        for key in BUDGET_FIELDS:
            if key == "plugin_connections":
                continue
            measured = mapping(totals["request_counts"])[key]
            if measured is not None:
                require(
                    integer(grant_observed[key]) == integer(measured),
                    "summary_grant_observed_reconciliation",
                )
        if complete:
            require(
                mapping(lifecycle["request_counts"])["received"] == 19
                and mapping(lifecycle["request_counts"])["effects"] == 4
                and mapping(totals["request_counts"])["received"]
                == (85 if suite.c5 else 25)
                and mapping(totals["request_counts"])["effects"]
                == (23 if suite.c5 else 7),
                "summary_measured_semantics",
            )
            for raw_result in [lifecycle, *stages]:
                result = mapping(raw_result)
                require(
                    result["validity"] == "valid"
                    and result["omission"] == "pass"
                    and result["artifact_completeness"] == "complete",
                    "summary_lifecycle_acceptance",
                )
                selected_commands = [
                    row
                    for row in LIFECYCLE_COMMANDS
                    if result["id"] == "LC" or row.stage == result["id"]
                ]
                expected_exits = [
                    {
                        "command_id": row.checkpoint,
                        "exit": row.expected_exit,
                        "signal": None,
                        "not_started": False,
                    }
                    for row in selected_commands
                ]
                require(
                    result["expected_exit"] == expected_exits
                    and result["actual_exit"] == expected_exits,
                    "summary_lifecycle_commands",
                )
    for artifact in sequence(summary.get("artifact_metadata")):
        item = mapping(
            artifact,
            (
                "logical_class",
                "expected",
                "exists",
                "bytes",
                "sha256",
                "format",
                "check",
                "completeness",
            ),
        )
        require(
            type(item["expected"]) is bool and type(item["exists"]) is bool,
            "artifact_existence_types",
        )
        reference(item["logical_class"])
        string(item["format"])
        choice(item["check"], ("match", "clear", "invalid", "absent"))
        choice(item["completeness"], ("complete", "incomplete"))
        if item["exists"]:
            integer(item["bytes"])
            digest(item["sha256"])
        else:
            require(
                item["bytes"] is None
                and item["sha256"] is None
                and not item["expected"],
                "missing_artifact_metadata",
            )
    residual = list(RESIDUAL_GATES) + (
        ["C5_runtime_blocked"] if suite.c5 and not complete else []
    )
    require(summary["residual_gates"] == residual, "residual_gates")
    return summary


def suite_budgets(suite: SuiteContract) -> Record:
    if not suite.lifecycle:
        return dict(BUDGETS)
    limits = {
        key: value
        for key, value in BUDGETS.items()
        if key
        in (
            "command_seconds",
            "case_seconds",
            "q2_cutoff_seconds",
            "term_seconds",
            "reap_seconds",
            "probe_seconds",
            "probes_total_seconds",
            "body_bytes",
            "header_bytes",
            "service_connections",
            "service_threads",
            "ipc_concurrent",
            "ipc_command",
            "stream_bytes",
            "artifact_bytes",
            "state_bytes",
            "plan_bytes",
            "plan_expanded_bytes",
            "zip_entries",
            "decode_depth",
            "decode_nodes",
            "scalar_bytes",
            "case_bytes",
            "scan_artifact_seconds",
            "scan_case_seconds",
        )
    }
    limits.update(
        {
            "compatibility_seconds": 900,
            "suite_seconds": 3000,
            "compatibility_bytes": 536870912,
            "suite_bytes": 1610612736,
            "inputs_bytes": 134217728,
            "inputs_entries": 4096,
            "input_file_bytes": 16777216,
            "final_lifecycle_scan_seconds": 120,
        }
    )
    if suite.c5:
        limits.update(
            {
                "c5_group_seconds": 1200,
                "c5_case_bytes": 134217728,
                "c5_group_bytes": 536870912,
                "scan_stage_seconds": 120,
                "final_canonical_and_terminal_scan_seconds": 120,
            }
        )
    result: Record = {
        "compatibility": dict(
            zip(BUDGET_FIELDS, (64, 96, 16, 3, 8, 0, 64), strict=True)
        ),
        "LC": dict(zip(BUDGET_FIELDS, (31, 38, 12, 4, 12, 0, 272), strict=True)),
        "stages": {
            stage: dict(zip(BUDGET_FIELDS, LIFECYCLE_CAPS[stage], strict=True))
            for stage in LIFECYCLE_STAGES
        },
        "aggregate": cast(Record, suite.limits),
        "limits": limits,
    }
    if suite.c5:
        result.update(
            {
                "C5": dict(zip(BUDGET_FIELDS, C5_CAPS["C5"], strict=True)),
                "c5_cases": {
                    case: dict(zip(BUDGET_FIELDS, C5_CAPS[case], strict=True))
                    for case in C5_CASES
                },
                "c5_stages": {
                    case + "_" + stage: dict(
                        zip(BUDGET_FIELDS, C5_CAPS[case + "_" + stage], strict=True)
                    )
                    for case in C5_CASES
                    for stage in C5_STAGES
                },
            }
        )
    return result


def validate_run(value: JSON, suite: SuiteContract = LEGACY_CONTRACT) -> Record:
    RUN_SCHEMA, PROFILE, SUITE = suite.run_schema, suite.profile, suite.suite
    BASELINE, CASE_IDS, BUDGETS = suite.baseline, suite.cases, suite_budgets(suite)
    SOURCE_FILES = (
        C5_SOURCES
        if suite.c5
        else (LIFECYCLE_SOURCES if suite.lifecycle else LIFECYCLE_SOURCES[:-2])
    )
    run = mapping(
        value,
        (
            "schema",
            "evidence_profile",
            "suite",
            "source_commit",
            "source_file_hashes",
            "bundle_manifest_hash",
            "case_ids",
            "isolation_check_results",
            "endpoint",
            "artifact_expectations",
            "budgets",
        )
        + (
            ("grant_binding", "checkpoint_ids", "checkpoint_manifests")
            if suite.lifecycle
            else ()
        )
        + (
            (
                "c5_checkpoint_ids",
                "c5_checkpoint_manifests",
                "case_endpoints",
                "completion_state",
                "terminal_ref",
            )
            if suite.c5
            else ()
        ),
    )
    complete = True
    endpoints: list[JSON] = [run["endpoint"]]
    if suite.c5:
        complete = (
            choice(run["completion_state"], ("complete", "stopped")) == "complete"
        )
        require(run["terminal_ref"] == "terminal.json", "c5_run_terminal_reference")
        c5_endpoints = mapping(run["case_endpoints"])
        require(
            set(c5_endpoints) == set(C5_CASES[: len(c5_endpoints)])
            and (not complete or set(c5_endpoints) == set(C5_CASES)),
            "c5_run_endpoint_inventory",
        )
        endpoints.extend(c5_endpoints.values())
    if suite.lifecycle:
        require(run["checkpoint_ids"] == list(CHECKPOINT_IDS), "run_checkpoint_order")
        domains = (("checkpoint_manifests", CHECKPOINT_IDS),) + (
            (("c5_checkpoint_manifests", C5_CHECKPOINT_IDS),) if suite.c5 else ()
        )
        for field, checkpoints in domains:
            manifests = mapping(run[field])
            # Arrays own ordering; canonical JSON objects sort their keys.
            require(
                set(manifests) == set(checkpoints[: len(manifests)])
                and (not complete or set(manifests) == set(checkpoints)),
                "run_checkpoint_manifest_prefix",
            )
            for manifest_hash in manifests.values():
                digest(manifest_hash)
        if suite.c5:
            require(
                run["c5_checkpoint_ids"] == list(C5_CHECKPOINT_IDS)
                and (
                    not mapping(run["c5_checkpoint_manifests"])
                    or set(mapping(run["checkpoint_manifests"])) == set(CHECKPOINT_IDS)
                ),
                "c5_run_checkpoint_order",
            )
            for checkpoint in mapping(run["c5_checkpoint_manifests"]):
                require(
                    checkpoint[:3] in mapping(run["case_endpoints"]),
                    "c5_run_checkpoint_endpoint",
                )
        binding = mapping(
            run["grant_binding"],
            (
                "grant",
                "baseline",
                "contract_blob",
                "source_hashes",
                "bundle_manifest_hash",
            ),
        )
        require(
            binding["grant"] == suite.grant
            and binding["baseline"] == suite.baseline
            and binding["contract_blob"] == suite.contract_blob
            and binding["source_hashes"] == run["source_file_hashes"]
            and binding["bundle_manifest_hash"] == QUALIFIED_BUNDLE_HASH,
            "run_grant_binding",
        )
    require(
        run["schema"] == RUN_SCHEMA
        and run["evidence_profile"] == PROFILE
        and run["suite"] == SUITE
        and run["source_commit"] == BASELINE
        and run["case_ids"] == list(CASE_IDS)
        and encode(run["budgets"]) == encode(BUDGETS),
        "run_profile",
    )
    hashes = mapping(run["source_file_hashes"], SOURCE_FILES)
    for value_hash in hashes.values():
        digest(value_hash)
    require(run["bundle_manifest_hash"] == QUALIFIED_BUNDLE_HASH, "run_bundle")
    for raw_endpoint in endpoints:
        endpoint = mapping(
            raw_endpoint,
            ("ip", "port", "socket_inode", "owner_pid", "certificate_sha256"),
        )
        require(
            endpoint["ip"] == "127.0.0.1" and integer(endpoint["port"], 1) <= 65535,
            "endpoint_literal",
        )
        integer(endpoint["socket_inode"], 1)
        integer(endpoint["owner_pid"], 1)
        digest(endpoint["certificate_sha256"])
    expectations = mapping(run["artifact_expectations"], CASE_IDS)
    for paths in expectations.values():
        for path in sequence(paths):
            relative_path(path)
    identities = sequence(run["isolation_check_results"])
    require(
        len(identities) == len(suite.cases)
        if complete
        else len(identities) <= len(suite.cases),
        "isolation_case_count",
    )
    for raw_identity in identities:
        identity = mapping(
            raw_identity,
            (
                "uid",
                "gid",
                "capabilities_zero",
                "no_new_privs",
                "loopback_only",
                "no_default_route",
                "pid1_reaper",
                "namespaces",
            ),
        )
        integer(identity["uid"], 1)
        integer(identity["gid"], 1)
        for key in (
            "capabilities_zero",
            "no_new_privs",
            "loopback_only",
            "no_default_route",
            "pid1_reaper",
        ):
            require(identity[key] is True, "isolation_boolean")
        namespaces = mapping(
            identity["namespaces"], ("user", "mnt", "pid", "net", "ipc", "uts")
        )
        for key, identifier in namespaces.items():
            require(
                re.fullmatch(key + r":\[[0-9]+\]", string(identifier)) is not None,
                "namespace_identifier",
            )
    return run
