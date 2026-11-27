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
    b2: bool = False
    b2u: bool = False

    @property
    def cases(self) -> tuple[str, ...]:
        return (
            CASE_IDS
            + (("LC",) if self.lifecycle else ())
            + (
                ("C5C", *B2U_CASES)
                if self.b2u
                else ("C5C", *B2_CASES)
                if self.b2
                else C5_CASES
                if self.c5
                else ()
            )
        )

    @property
    def key_material(self) -> bool:
        return self.b2 or self.b2u

    @property
    def limits(self) -> dict[str, int]:
        return dict(zip(BUDGET_FIELDS, self.capacity, strict=True))

    @property
    def contract_blob(self) -> str:
        if self.b2u:
            return B2U_CONTRACT_BLOB
        if self.b2:
            return B2_CONTRACT_BLOB
        return C5_CONTRACT_BLOB if self.c5 else LIFECYCLE_CONTRACT

    @property
    def checkpoint_ids(self) -> tuple[str, ...]:
        if self.b2u:
            return CHECKPOINT_IDS + B2_COMPATIBILITY_CHECKPOINTS + B2U_CHECKPOINT_IDS
        if self.b2:
            return CHECKPOINT_IDS + B2_COMPATIBILITY_CHECKPOINTS + B2_CHECKPOINT_IDS
        return CHECKPOINT_IDS + (C5_CHECKPOINT_IDS if self.c5 else ())

    @property
    def groups(self) -> tuple[str, ...]:
        if self.b2u:
            return tuple(B2U_CAPS)
        if self.b2:
            return tuple(B2_CAPS)
        return tuple(C5_CAPS) if self.c5 else ("compatibility", "LC", *LIFECYCLE_STAGES)

    @property
    def sources(self) -> tuple[str, ...]:
        if self.key_material:
            return B2_SOURCES
        return LIFECYCLE_SOURCES if self.lifecycle else SOURCE_FILES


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
B2_BASELINE = "00d4d6a45c1ab3cc9b472a182e0c76142969c2e4"
B2_CONTRACT_BLOB = "4340965cbce14e1b4a7f69f5522a61b9d8107ea1"
B2_SUITE = "client-key-material-b2-blackbox"
B2_PROFILE = "client_key_material_b2_blackbox_v1"
B2_CASES = ("B2M", "B2P", "B2S", "B2C", "B2H")
B2_HAZARD_CASES = ("B2S", "B2H")
B2_FIXTURES = (
    "cases/client_key_material/main.tf",
    "cases/client_key_material/.terraform.lock.hcl",
)
B2_SOURCES = LIFECYCLE_SOURCES + B2_FIXTURES
B2_SUITE_CONTRACT = SuiteContract(
    B2_SUITE,
    B2_PROFILE,
    B2_BASELINE,
    "client-key-material-b2-repair-8-native-v1",
    "gmi-auth0-client-key-material-b2-repair-8-v1",
    "b2_observation_v1",
    "client_key_material_b2_run_v1",
    "client_key_material_b2_summary_v1",
    "b2_budget_v1",
    (174, 208, 70, 16, 62, 0, 1176),
    lifecycle=True,
    b2=True,
)
B2U_BASELINE = "b03637da8f26d8a374f1534c43ef1f2b05b10ccc"
B2U_ORIGINAL_CONTRACT_BLOB = "e224967003d898e2b364d0f1e853ce9455680d45"
B2U_ORIGINAL_SOURCE_BLOB = "82513d63a10ae7fa1e1adc6ab5096ba4ef6da54c"
B2U_CONTRACT_BLOB = "a015552fcd7909d11ee3672b9182265bcfcc2a93"
B2U_CONTRACT_SHA256 = "2b7e1978e0f62efbf99eee95e46551069cac0ef8271f3460645411eedd32f67f"
B2U_CONTRACT_CORRECTIONS = (
    ("existing16 B2ResponseBinding keys", "existing15 B2ResponseBinding keys"),
    ("B2StateBinding's12 keys", "B2StateBinding's11 keys"),
    ("B2Finding's14 keys", "B2Finding's13 keys"),
    ("exactly the15 keys of B2 terminal:", "exactly the14 keys of B2 terminal:"),
)
B2U_ENGINE_REPRESENTATION_CORRECTIONS = (
    (
        "native execution, provider resource, authentication or application capability.\n\n## 1. Decision and authority",
        "native execution, provider resource, authentication or application capability.\n\nG17AG's later explicit user amendment distinguishes raw configuration/API null\nfrom the pinned SDK's removed engine map {}. The third native plan established\nthat exact engine representation; U/V state remains subject to native acceptance.\nOnly the corresponding paragraphs and state label below supersede the original\nliteral-null engine assumption. Configuration {}, wire {}, arbitrary null/map\nequivalence and unrelated shape changes remain outside this selected candidate.\n\n## 1. Decision and authority",
    ),
    (
        "`nonempty -> {}` is **not selected for this native candidate**. Source establishes",
        "`configuration: nonempty -> {}` is **not selected for this native candidate**. Source establishes",
    ),
    (
        "A_U equals A_N with **only** encryption_key changed from EC/EH to literal null.\nU01's refreshed prior_state and tfstate retain A_N; tfstate-prev represents S_N\nunder the pinned embedded-state normalization. There is no refresh drift in U.\nThe sole managed change is [update], before A_N, after A_U, after_unknown={}.\nIdentity/signing/all unrelated attributes and masks remain stable. U plan variable\nis null while before/prior/previous state contains the old configured map.",
        "A_U equals A_N with **only** encryption_key changed from EC/EH to exactly {}.\nThe raw generation1 configuration and U plan variable remain literal null.\nThe pinned SDK's PlanResourceChange/normalizeNullValues preserves its empty map\nduring planning; ApplyResourceChange normalizes null/empty to the planned value.\nG17AG's third native U plan confirms the empty map, not later apply/state results.\nU01's refreshed prior_state and tfstate retain A_N; tfstate-prev represents S_N\nunder the pinned embedded-state normalization. There is no refresh drift in U.\nThe sole managed change is [update], before A_N, after A_U, after_unknown={}.\nIdentity/signing/all unrelated attributes and masks remain stable.\nBefore/prior/previous state contains the old configured map.",
    ),
    (
        "old before/prior/previous values although current encryption is now null. V has\nnull configuration, fresh-null Read, no drift, no resource_changes, empty planned",
        "old before/prior/previous values although current engine encryption is now {}.\nV has null configuration, fresh-null service Read, unchanged {} engine value,\nno drift, no resource_changes, empty planned",
    ),
    (
        "corresponding complete binary path projection, including null values; raw state",
        "corresponding complete binary path projection, including null and empty-map values; raw state",
    ),
    (
        "| B2UP U, normal | service1/S_N; epoch0 EC -> epoch1 null; U01–05 | Update before EC/after null; both PATCH receipts and final full Read; S_U null, S_N backup; old EC in history | All exclusions/bindings -> V |",
        "| B2UP U, normal | service1/S_N; epoch0 EC -> epoch1 null; U01–05 | Engine update before EC/after {}; both PATCH receipts and final full Read; S_U {}, S_N backup; old EC in history | All exclusions/bindings -> V |",
    ),
    (
        "| B2UP V, normal | service3/S_U; epoch1 null; V01–05 | No drift/action, current/backup unchanged; old public config/history retained | normal_complete, candidate_admissible for this synthetic scope |",
        "| B2UP V, normal | service3/S_U; epoch1 null; V01–05 | Engine encryption {}; no drift/action, current/backup unchanged; old public config/history retained | normal_complete, candidate_admissible for this synthetic scope |",
    ),
    (
        "removed_null; signing is absent_before_create or public. service_revision is0–3,",
        "removed_empty_map; signing is absent_before_create or public. service_revision is0–3,",
    ),
    (
        "The new changed-private U payload and removed-null/V no-drift rules are separately\nsource-derived in Section6, not native-discovered exceptions.",
        "The changed-private U payload and removed-empty-map/V no-drift rules are\nspecified in Section6. G17AG's explicit engine-representation amendment uses\nthe pinned SDK and observed U plan; it does not grant a general normalization\nexception or claim unexecuted U/V state acceptance.",
    ),
)
B2U_SUITE = "client-configured-removal-b2-blackbox"
B2U_SERIAL_CORRECTIONS = (
    (
        "U03 persists S_U with A_U, serial s+2, stable lineage and backup exactly S_N;\nretain the overwritten prior backup S_B first.",
        "U03 persists S_U with A_U, serial s+3 (exactly S_N serial+2), stable lineage\nand backup exactly S_N; retain the overwritten prior backup S_B first.\nG17AG's fourth native B2UP observed serials B=1, N=2, U=4 with exact S_N backup\nand {} encryption state. Its subsequent explicit user amendment corrects only\nthis U increment. The pinned Terraform managed-update hook writes state, then\nlocal apply writes the final state; the filesystem manager increments relative\nto its read snapshot on each changed write while retaining one original backup.\nN still advances by exactly one, V changes no state/backup bytes, and no arbitrary\npositive increment or unrelated state change is accepted. B2UH and V still need\nnative acceptance under this corrected contract.",
    ),
)
B2U_PROFILE = "client_configured_removal_b2_blackbox_v1"
B2U_CASES = ("B2UP", "B2UH")
B2U_HAZARD_CASES = ("B2UH",)
B2U_SUITE_CONTRACT = SuiteContract(
    B2U_SUITE,
    B2U_PROFILE,
    B2U_BASELINE,
    "client-configured-removal-b2-fifth-native-v1",
    "gmi-auth0-client-configured-removal-b2-v1-fifth-native",
    "b2u_observation_v1",
    "b2u_run_v1",
    "b2u_summary_v1",
    "b2u_budget_v1",
    (154, 192, 56, 17, 48, 0, 792),
    lifecycle=True,
    b2u=True,
)
SUITE_CONTRACTS = MappingProxyType(
    {
        SUITE: LEGACY_CONTRACT,
        LIFECYCLE_SUITE: LIFECYCLE_SUITE_CONTRACT,
        C5_SUITE: C5_SUITE_CONTRACT,
        B2_SUITE: B2_SUITE_CONTRACT,
        B2U_SUITE: B2U_SUITE_CONTRACT,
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

B2_STAGES = MappingProxyType(
    {
        case: ("B", "N", "R", "E") if case in ("B2P", "B2H") else ("B", "N", "R")
        for case in B2_CASES
    }
)
B2_CONFIG_KINDS = MappingProxyType(
    dict(
        zip(
            B2_CASES,
            ("null", "empty", "null", "public", "configured_hazard"),
            strict=True,
        )
    )
)
B2_RESPONSE_FORMS = MappingProxyType(
    {
        "B2M": (("missing", "missing"), ("empty", "empty"), ("public", "public")),
        "B2P": (
            ("public", "public"),
            ("missing", "missing"),
            ("null", "null"),
            ("empty", "empty"),
        ),
        "B2S": (("public", "public"), ("hazard", "response_secret"), ("empty", "null")),
        "B2C": (("public", "public"), ("public", "missing"), ("public", "empty")),
        "B2H": (
            ("public", "public"),
            ("public", "missing"),
            ("public", "null"),
            ("public", "empty"),
        ),
    }
)
B2_PLAN_FILES = MappingProxyType(
    {
        "B": "b2-b-bootstrap.tfplan",
        "N": "b2-n-read.tfplan",
        "R": "b2-r-refresh.tfplan",
        "E": "b2-e-empty.tfplan",
    }
)
B2_EMPTY_LISTS = (
    "client_aliases",
    "allowed_logout_urls",
    "allowed_origins",
    "allowed_clients",
    "web_origins",
    "async_approval_notification_channels",
    "organization_discovery_methods",
)


@dataclass(frozen=True)
class B2Command:
    case_id: str
    stage: str
    index: int
    command: str
    arguments: tuple[str, ...]
    expected_exit: int

    @property
    def checkpoint(self) -> str:
        return f"{self.case_id}_{self.stage}_{self.index:02d}"


B2_COMMANDS = tuple(
    B2Command(case, stage, index, command, arguments, expected_exit)
    for case in B2_CASES
    for stage in B2_STAGES[case]
    for index, (command, arguments, expected_exit) in enumerate(
        (
            tuple(zip(COMMAND_IDS[:5], COMMANDS[:5], (0, 0, 0, 0, 0), strict=True))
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
                    "-refresh=false"
                    if stage == "B"
                    else "-refresh=true"
                    if stage == "N"
                    else "-refresh-only",
                    "-detailed-exitcode",
                    "-out=" + B2_PLAN_FILES[stage],
                ),
                2
                if stage == "B"
                or (stage == "R" and case in ("B2M", "B2S", "B2C"))
                or stage == "E"
                else 0,
            ),
            ("show_plan", ("show", "-json", B2_PLAN_FILES[stage]), 0),
            ("apply", ("apply", "-input=false", "-no-color", B2_PLAN_FILES[stage]), 0),
            ("show_state", ("show", "-json"), 0),
            ("output", ("output", "-json"), 0),
        ),
        1,
    )
)
B2_COMMAND_MAP = MappingProxyType({row.checkpoint: row for row in B2_COMMANDS})
B2_CHECKPOINT_IDS = tuple(
    checkpoint
    for case in B2_CASES
    for checkpoint in (case + "0",)
    + tuple(row.checkpoint for row in B2_COMMANDS if row.case_id == case)
)
B2_COMPATIBILITY_CHECKPOINTS = tuple(
    name for name in C5_CHECKPOINT_IDS if name.startswith("C5C")
)
B2_WINDOWS = MappingProxyType(
    {
        row.checkpoint: ("CREATE", "FULL") if row.stage == "B" else ("FULL",)
        for row in B2_COMMANDS
        if (row.stage == "B" and row.command == "apply")
        or (row.stage != "B" and row.command == "plan")
    }
)
B2_CAPS = MappingProxyType(
    {
        "Q": (64, 96, 16, 3, 8, 0, 64),
        "LC": (31, 38, 12, 4, 12, 0, 272),
        **LIFECYCLE_CAPS,
        **{name: limits for name, limits in C5_CAPS.items() if name.startswith("C5C")},
        "compatibility": (118, 164, 36, 11, 28, 0, 536),
        "B2": (56, 44, 34, 5, 34, 0, 640),
        **{
            case: (13, 10, 8, 1, 8, 0, 128)
            if case in ("B2P", "B2H")
            else (10, 8, 6, 1, 6, 0, 128)
            for case in B2_CASES
        },
        **{
            case + "_" + stage: (4, 4, 2, 1, 2, 0, 80)
            if stage == "B"
            else (3, 2, 2, 0, 2, 0, 40)
            for case in B2_CASES
            for stage in B2_STAGES[case]
        },
    }
)

B2U_STAGES = ("B", "N", "U", "V")
B2U_PLAN_FILES = MappingProxyType(
    {
        "B": "b2u-b-bootstrap.tfplan",
        "N": "b2u-n-control.tfplan",
        "U": "b2u-u-remove.tfplan",
        "V": "b2u-v-verify.tfplan",
    }
)
B2U_COMMANDS = tuple(
    B2Command(case, stage, index, command, arguments, expected_exit)
    for case in B2U_CASES
    for stage in B2U_STAGES
    for index, (command, arguments, expected_exit) in enumerate(
        (
            tuple(zip(COMMAND_IDS[:5], COMMANDS[:5], (0, 0, 0, 0, 0), strict=True))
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
                    "-refresh=false"
                    if stage == "B"
                    else "-refresh-only"
                    if stage == "V"
                    else "-refresh=true",
                    "-detailed-exitcode",
                    "-out=" + B2U_PLAN_FILES[stage],
                ),
                2 if stage in ("B", "U") else 0,
            ),
            ("show_plan", ("show", "-json", B2U_PLAN_FILES[stage]), 0),
            ("apply", ("apply", "-input=false", "-no-color", B2U_PLAN_FILES[stage]), 0),
            ("show_state", ("show", "-json"), 0),
            ("output", ("output", "-json"), 0),
        ),
        1,
    )
)
B2U_COMMAND_MAP = MappingProxyType({row.checkpoint: row for row in B2U_COMMANDS})
B2U_CHECKPOINT_IDS = tuple(
    checkpoint
    for case in B2U_CASES
    for checkpoint in (case + "0",)
    + tuple(row.checkpoint for row in B2U_COMMANDS if row.case_id == case)
)
B2U_CHECKPOINT_CASES = MappingProxyType(
    {
        checkpoint: case
        for case in B2U_CASES
        for checkpoint in (case + "0",)
        + tuple(row.checkpoint for row in B2U_COMMANDS if row.case_id == case)
    }
)
B2U_WINDOWS = MappingProxyType(
    {
        case + suffix: window
        for case in B2U_CASES
        for suffix, window in (
            ("_B_08", ("CREATE", "FULL")),
            ("_N_01", ("FULL",)),
            ("_U_01", ("FULL",)),
            ("_U_03", ("NULLABLE", "TYPED", "FULL")),
            ("_V_01", ("FULL",)),
        )
    }
)
B2U_REQUEST_ROWS = tuple(
    (case, index, case + checkpoint, ordinal, route, revision, flatten)
    for case in B2U_CASES
    for index, checkpoint, ordinal, route, revision, flatten in (
        (1, "_B_08", 1, "create", 1, False),
        (2, "_B_08", 2, "full_read", 1, True),
        (3, "_N_01", 1, "full_read", 1, True),
        (4, "_U_01", 1, "full_read", 1, True),
        (5, "_U_03", 1, "nullable_update", 2, False),
        (6, "_U_03", 2, "typed_update", 3, False),
        (7, "_U_03", 3, "full_read", 3, True),
        (8, "_V_01", 1, "full_read", 3, True),
    )
)
B2U_CAPS = MappingProxyType(
    {
        "Q": (64, 96, 16, 3, 8, 0, 64),
        "LC": (31, 38, 12, 4, 12, 0, 272),
        **LIFECYCLE_CAPS,
        **{name: limits for name, limits in C5_CAPS.items() if name.startswith("C5C")},
        "compatibility": (118, 164, 36, 11, 28, 0, 536),
        "B2U": (36, 28, 20, 6, 20, 0, 256),
        **{case: (18, 14, 10, 3, 10, 0, 128) for case in B2U_CASES},
        **{
            case + "_" + stage: (4, 4, 2, 1, 2, 0, 80)
            if stage == "B"
            else (8, 6, 4, 2, 4, 0, 40)
            if stage == "U"
            else (3, 2, 2, 0, 2, 0, 40)
            for case in B2U_CASES
            for stage in B2U_STAGES
        },
    }
)


# Shared failure types retain their original semantics for every profile.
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
    name = choice(value, (SUITE, LIFECYCLE_SUITE, C5_SUITE, B2_SUITE, B2U_SUITE))
    return SUITE_CONTRACTS[name]


def validate_b2u_contract_correction(corrected: bytes) -> None:
    """Bind four numeric fixes and approved engine/serial contract amendments."""
    require(
        not corrected.startswith(b"\xef\xbb\xbf")
        and b"\r" not in corrected
        and corrected.endswith(b"\n")
        and sha256(corrected) == B2U_CONTRACT_SHA256,
        "b2u_effective_contract_bytes",
    )
    original = corrected.decode("utf-8")
    corrections = (
        *B2U_CONTRACT_CORRECTIONS,
        *B2U_ENGINE_REPRESENTATION_CORRECTIONS,
        *B2U_SERIAL_CORRECTIONS,
    )
    for old, new in reversed(corrections):
        require(
            original.count(old) == 0 and original.count(new) == 1,
            "b2u_contract_unique_correction",
        )
        original = original.replace(new, old)
    raw = original.encode("utf-8")
    header = b"blob " + str(len(raw)).encode("ascii") + b"\x00"
    require(
        hashlib.sha1(header + raw).hexdigest() == B2U_ORIGINAL_CONTRACT_BLOB,
        "b2u_original_contract_blob",
    )
    for old, new in corrections:
        require(original.count(old) == 1, "b2u_contract_original_cardinality")
        original = original.replace(old, new)
    require(original.encode("utf-8") == corrected, "b2u_exact_approved_substitutions")
    effective_header = b"blob " + str(len(corrected)).encode("ascii") + b"\x00"
    require(
        hashlib.sha1(effective_header + corrected).hexdigest() == B2U_CONTRACT_BLOB,
        "b2u_effective_contract_blob",
    )


def b2u_command(checkpoint: JSON) -> B2Command:
    return B2U_COMMAND_MAP[choice(checkpoint, tuple(B2U_COMMAND_MAP))]


def b2u_epoch(checkpoint: JSON) -> int:
    name = choice(checkpoint, B2U_CHECKPOINT_IDS)
    if name in tuple(case + "0" for case in B2U_CASES):
        return 0
    return 0 if b2u_command(name).stage in ("B", "N") else 1


def b2u_selector(case: str) -> Record:
    choice(case, B2U_CASES)
    return {
        "case_id": case,
        "classification": "hazard_control" if case == "B2UH" else "normal",
        "configuration_transition": "hazard_to_null"
        if case == "B2UH"
        else "public_to_null",
    }


def validate_b2u_selector(raw: JSON) -> Record:
    value = mapping(raw, ("case_id", "classification", "configuration_transition"))
    require(
        value == b2u_selector(choice(value["case_id"], B2U_CASES)),
        "b2u_selector_identity",
    )
    return value


def b2u_channel_roles(case: str) -> Record:
    choice(case, B2U_CASES)
    return {
        "T": "helper",
        "G": "wire_effect_custody",
        **({"HE": "hazardous_configuration"} if case == "B2UH" else {}),
    }


def b2u_command_cap(checkpoint: str) -> dict[str, int]:
    row = b2u_command(checkpoint)
    window = B2U_WINDOWS.get(checkpoint, ())
    capacity = (
        (4, 4, 2, 1, 2, 0, 8)
        if window == ("CREATE", "FULL")
        else (5, 4, 2, 2, 2, 0, 8)
        if window == ("NULLABLE", "TYPED", "FULL")
        else (3, 2, 2, 0, 2, 0, 8)
        if window == ("FULL",)
        else (0, 0, 0, 0, 0, 0, 4)
    )
    require(row.checkpoint == checkpoint, "b2u_command_capacity_identity")
    return dict(zip(BUDGET_FIELDS, capacity, strict=True))


def validate_b2u_input_binding(raw: JSON, case: str) -> Record:
    value = mapping(
        raw,
        (
            "source_hashes",
            "fixture_sha256",
            "lock_sha256",
            "regular_inputs_manifest_sha256",
            "configuration_sha256",
            "configuration_origin",
            "public_material_refs",
            "channel_roles",
            "input_epoch",
            "generation_ref",
            "previous_generation_sha256",
        ),
    )
    choice(case, B2U_CASES)
    hashes = validate_b2_sources(value["source_hashes"])
    for key in (
        "fixture_sha256",
        "lock_sha256",
        "regular_inputs_manifest_sha256",
        "configuration_sha256",
    ):
        digest(value[key])
    require(
        value["fixture_sha256"] == hashes[B2_FIXTURES[0]]
        and value["lock_sha256"] == hashes[B2_FIXTURES[1]],
        "b2u_input_fixture_binding",
    )
    epoch = integer(value["input_epoch"])
    require(epoch in (0, 1), "b2u_input_epoch")
    origin = (
        "removed_configuration"
        if epoch == 1
        else "configured_hazard"
        if case == "B2UH"
        else "public_configuration"
    )
    require(
        value["configuration_origin"] == origin
        and value["channel_roles"] == b2u_channel_roles(case)
        and value["generation_ref"]
        == "inputs/b2u-configuration-" + str(epoch) + ".json",
        "b2u_input_generation_identity",
    )
    if epoch == 0:
        require(value["previous_generation_sha256"] is None, "b2u_first_generation")
    else:
        digest(value["previous_generation_sha256"])
        require(
            value["configuration_sha256"] == sha256(b"null\n"),
            "b2u_null_generation_bytes",
        )
    refs = mapping(
        value["public_material_refs"], ("server_certificate", "ca_certificate")
    )
    require(
        refs
        == {
            "server_certificate": case + "/inputs/server.pem",
            "ca_certificate": case + "/inputs/ca.pem",
        },
        "b2u_public_material_refs",
    )
    return value


def validate_b2u_service(raw: JSON) -> Record:
    value = mapping(raw, SERVICE_KEYS)
    require(type(value["exists"]) is bool, "b2u_service_exists_type")
    revision = integer(value["revision"])
    require(revision in (0, 1, 2, 3), "b2u_service_revision")
    if revision == 0:
        require(
            value
            == {
                "exists": False,
                "revision": 0,
                "method": None,
                "secret_channel": None,
                "state_sha256": None,
                "effect_refs": [],
            },
            "b2u_absent_service",
        )
    else:
        require(
            value["exists"] is True
            and value["method"] == "client_secret_post"
            and value["secret_channel"] == "G"
            and value["effect_refs"]
            == ["effect-" + str(index) for index in range(1, revision + 1)],
            "b2u_committed_service",
        )
        digest(value["state_sha256"])
    return value


def validate_b2u_effect(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "schema",
            "case_id",
            "stage_id",
            "command_id",
            "request_index",
            "request_ordinal",
            "revision",
            "operation",
            "before_sha256",
            "after_sha256",
            "after",
            "previous_effect_sha256",
            "semantic_change",
        ),
    )
    row = b2u_command(value["command_id"])
    revision = integer(value["revision"], 1)
    request_index = integer(value["request_index"], 1)
    ordinal = integer(value["request_ordinal"], 1)
    require(revision in (1, 2, 3), "b2u_effect_revision")
    operation = ("create", "nullable_update", "typed_update")[revision - 1]
    require(
        value["schema"] == "b2u_effect_v1"
        and value["case_id"] == row.case_id
        and value["stage_id"] == row.stage
        and value["operation"] == operation
        and (request_index, ordinal, row.stage, row.index)
        == ((1, 1, "B", 8), (5, 1, "U", 3), (6, 2, "U", 3))[revision - 1]
        and type(value["semantic_change"]) is bool
        and value["semantic_change"] is (revision != 3),
        "b2u_effect_identity",
    )
    after = mapping(value["after"])
    require(
        digest(value["after_sha256"]) == sha256(encode(after)),
        "b2u_effect_after_hash",
    )
    if revision == 1:
        require(
            value["before_sha256"] is None and value["previous_effect_sha256"] is None,
            "b2u_create_effect_predecessor",
        )
    else:
        digest(value["before_sha256"])
        digest(value["previous_effect_sha256"])
        require(
            (value["before_sha256"] == value["after_sha256"]) is (revision == 3),
            "b2u_effect_semantic_change",
        )
    from synthetic_api import b2_create_request

    configuration = mapping(after.get("encryption_key")) if revision == 1 else None
    if configuration is not None:
        mapping(configuration, ("cert",))
        require(bool(string(configuration["cert"])), "b2u_effect_nonempty_config")
    secret = string(after.get("client_secret"))
    require(
        re.fullmatch(r"gmi_G_[0-9a-f]{48}", secret) is not None,
        "b2u_effect_generated_channel",
    )
    expected = {
        **b2_create_request(configuration),
        "encryption_key": configuration,
        "client_id": "gmi-synthetic-client",
        "client_secret": secret,
    }
    require(encode(after) == encode(expected), "b2u_effect_complete_domain")
    return value


def validate_b2_sources(raw: JSON) -> Record:
    hashes = mapping(raw, B2_SOURCES)
    for value in hashes.values():
        digest(value)
    return hashes


def validate_b2u_response_binding(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "case_id",
            "stage_id",
            "command_id",
            "request_ordinal",
            "route",
            "status",
            "request_ref",
            "response_ref",
            "request_sha256",
            "response_sha256",
            "service_revision",
            "effect_ref",
            "signing_form",
            "encryption_form",
            "flatten_target",
            "request_index",
            "service_after_sha256",
        ),
    )
    row = b2u_command(value["command_id"])
    index = integer(value["request_index"], 1)
    ordinal = integer(value["request_ordinal"], 1)
    revision = integer(value["service_revision"], 1)
    require(type(value["flatten_target"]) is bool, "b2u_response_flatten_type")
    require(
        (
            value["case_id"],
            index,
            row.checkpoint,
            ordinal,
            value["route"],
            revision,
            value["flatten_target"],
        )
        in B2U_REQUEST_ROWS
        and value["case_id"] == row.case_id
        and value["stage_id"] == row.stage
        and integer(value["status"]) == (201 if index == 1 else 200)
        and value["signing_form"] == "public"
        and value["encryption_form"] == ("public" if index <= 4 else "null"),
        "b2u_response_fixed_position",
    )
    for kind in ("request", "response"):
        require(
            value[kind + "_ref"]
            == row.case_id + "/inputs/" + kind + "-" + str(index) + ".http",
            "b2u_response_original_identity",
        )
        digest(value[kind + "_sha256"])
    require(
        value["effect_ref"]
        == row.case_id + "/inputs/effect-" + str(revision) + ".json",
        "b2u_response_effect_identity",
    )
    digest(value["service_after_sha256"])
    return value


def validate_b2u_state_binding(
    raw: JSON, case: str, *, incomplete: bool = False
) -> Record:
    value = mapping(
        raw,
        (
            "state_ref",
            "state_sha256",
            "backup_ref",
            "backup_sha256",
            "lineage",
            "serial",
            "client_id",
            "signing_value",
            "encryption_value",
            "service_revision",
            "checkpoint_ref",
        ),
    )
    choice(case, B2U_CASES)
    require(type(incomplete) is bool, "b2u_state_completeness_type")
    choice(
        value["checkpoint_ref"],
        tuple(
            "checkpoints/" + checkpoint + "/manifest.json"
            for checkpoint, owner in B2U_CHECKPOINT_CASES.items()
            if owner == case
        ),
    )
    for prefix in ("state", "backup"):
        if value[prefix + "_ref"] is None:
            require(value[prefix + "_sha256"] is None, "b2u_absent_state_hash")
        else:
            filename = "terraform.tfstate" + (".backup" if prefix == "backup" else "")
            require(
                value[prefix + "_ref"] == case + "/outputs/work/" + filename,
                "b2u_state_owner",
            )
            digest(value[prefix + "_sha256"])
    revision = integer(value["service_revision"])
    require(revision in (0, 1, 2, 3), "b2u_state_service_revision")
    if value["state_ref"] is None:
        require(
            all(
                value[key] is None
                for key in ("lineage", "serial", "client_id", "backup_ref")
            )
            and (revision == 0 or incomplete)
            and value["signing_value"]
            == value["encryption_value"]
            == "absent_before_create",
            "b2u_absent_state_binding",
        )
    else:
        require(
            bool(string(value["lineage"]))
            and value["client_id"] == "gmi-synthetic-client"
            and revision in (1, 2, 3)
            and value["signing_value"] == "public",
            "b2u_state_identity",
        )
        integer(value["serial"])
        choice(
            value["encryption_value"],
            ("configured_hazard" if case == "B2UH" else "public_configuration",)
            + ("removed_empty_map",),
        )
        if not incomplete:
            require(
                revision != 2
                and (value["encryption_value"] == "removed_empty_map")
                is (revision == 3),
                "b2u_complete_state_revision",
            )
    return value


def b2u_finding_channels() -> tuple[str, ...]:
    old_case_channels = {
        case + "_" + channel for case in B2_CASES for channel in b2_channel_roles(case)
    }
    inherited = tuple(
        channel
        for channel in b2_finding_channels()
        if channel not in {"HS", "ER", *old_case_channels}
    )
    return inherited + tuple(
        case + "_" + channel
        for case in B2U_CASES
        for channel in b2u_channel_roles(case)
    )


def validate_b2u_finding(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "case_id",
            "stage_id",
            "command_id",
            "channel",
            "artifact_ref",
            "artifact_sha256",
            "container_member",
            "location_kind",
            "location",
            "origin",
            "origin_ref",
            "expected",
            "disposition",
            "occurrence_start",
            "occurrence_end",
        ),
    )
    row = b2u_command(value["command_id"])
    require(
        value["case_id"] == row.case_id and value["stage_id"] == row.stage,
        "b2u_finding_command_identity",
    )
    channel = choice(value["channel"], b2u_finding_channels())
    relative_path(value["artifact_ref"])
    digest(value["artifact_sha256"])
    if value["container_member"] is not None:
        relative_path(value["container_member"])
    choice(value["location_kind"], ("json_pointer", "decoded_value", "byte_offset"))
    require(0 < len(string(value["location"])) <= 4096, "b2u_finding_location")
    require(
        integer(value["occurrence_end"]) > integer(value["occurrence_start"]),
        "b2u_finding_occurrence_span",
    )
    origin = choice(
        value["origin"],
        (
            "configuration",
            "wire_request",
            "wire_response",
            "service_effect",
            "state",
            "plan_variable",
            "plan_value",
            "plan_previous",
            "backup",
            "exact_copy",
            "unexpected",
        ),
    )
    if value["origin_ref"] is None:
        require(origin == "unexpected", "b2u_finding_required_origin")
    else:
        relative_path(value["origin_ref"])
        require(origin != "unexpected", "b2u_finding_unknown_origin_reference")
    require(type(value["expected"]) is bool, "b2u_finding_expected_type")
    disposition = choice(
        value["disposition"],
        ("expected_hazard", "forbidden_secret", "unexpected_hazard"),
    )
    require(
        value["expected"] is (disposition == "expected_hazard"),
        "b2u_finding_expected_disposition",
    )
    if value["expected"]:
        require(
            row.case_id == "B2UH"
            and channel == "HE"
            and origin not in ("unexpected", "wire_response"),
            "b2u_finding_hazard_owner",
        )
    else:
        require(
            disposition
            == (
                "unexpected_hazard"
                if channel in ("HE", "B2UH_HE")
                else "forbidden_secret"
            ),
            "b2u_finding_forbidden_channel",
        )
    return value


def validate_b2u_manifest_ref(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "checkpoint_id",
            "path",
            "sha256",
            "physical_count",
            "physical_bytes",
            "sequence_start",
            "sequence_end",
            "complete",
        ),
    )
    checkpoint = choice(value["checkpoint_id"], B2U_CHECKPOINT_IDS)
    require(
        value["path"] == "checkpoints/" + checkpoint + "/manifest.json",
        "b2u_manifest_reference",
    )
    digest(value["sha256"])
    require(
        integer(value["physical_count"]) <= 128
        and integer(value["physical_bytes"]) <= 67108864
        and integer(value["sequence_start"]) <= integer(value["sequence_end"])
        and type(value["complete"]) is bool,
        "b2u_manifest_bounds",
    )
    return value


def validate_b2u_finding_manifest(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "schema",
            "case_id",
            "checkpoint_id",
            "source_hashes",
            "originals_manifest_ref",
            "originals_manifest_sha256",
            "findings",
            "complete",
        ),
    )
    checkpoint = choice(value["checkpoint_id"], B2U_CHECKPOINT_IDS)
    require(
        value["schema"] == "b2u_findings_v1"
        and value["case_id"] == B2U_CHECKPOINT_CASES[checkpoint]
        and value["originals_manifest_ref"]
        == "checkpoints/" + checkpoint + "/manifest.json"
        and type(value["complete"]) is bool,
        "b2u_finding_manifest_identity",
    )
    validate_b2_sources(value["source_hashes"])
    digest(value["originals_manifest_sha256"])
    rows = sequence(value["findings"])
    if checkpoint not in B2U_COMMAND_MAP:
        require(not rows, "b2u_initial_findings")
    else:
        seen: set[bytes] = set()
        for item in rows:
            finding = validate_b2u_finding(item)
            require(
                finding["command_id"] == checkpoint
                and finding["case_id"] == value["case_id"]
                and encode(finding) not in seen,
                "b2u_finding_manifest_owner",
            )
            seen.add(encode(finding))
    return value


def b2_command(checkpoint: JSON) -> B2Command:
    selected = choice(checkpoint, tuple(B2_COMMAND_MAP))
    return B2_COMMAND_MAP[selected]


def validate_b2_service(raw: JSON) -> Record:
    value = mapping(raw, SERVICE_KEYS)
    require(type(value["exists"]) is bool, "b2_service_exists_type")
    if not value["exists"]:
        require(
            value
            == {
                "exists": False,
                "revision": 0,
                "method": None,
                "secret_channel": None,
                "state_sha256": None,
                "effect_refs": [],
            },
            "b2_absent_service",
        )
        integer(value["revision"])
    else:
        require(
            integer(value["revision"]) == 1
            and value["method"] == "client_secret_post"
            and value["secret_channel"] == "G"
            and value["effect_refs"] == ["effect-1"],
            "b2_created_service",
        )
        digest(value["state_sha256"])
    return value


def validate_b2u_event(raw: JSON) -> Record:
    """Validate the new identity before sharing the unchanged event envelope."""
    event = mapping(
        raw, EVENT_KEYS + ("checkpoint_id", "stage_id", "variant", "b2_classification")
    )
    require(
        event["schema"] == B2U_SUITE_CONTRACT.event_schema
        and event["evidence_profile"] == B2U_PROFILE,
        "b2u_event_profile",
    )
    case = choice(event["case_id"], B2U_SUITE_CONTRACT.cases)
    child = {key: value for key, value in event.items() if key != "b2_classification"}
    child["schema"] = C5_SUITE_CONTRACT.event_schema
    child["evidence_profile"] = C5_PROFILE
    if case in B2U_CASES:
        require(
            event["b2_classification"] == b2u_selector(case)["classification"]
            and event["variant"] == "not_applicable",
            "b2u_event_classification",
        )
        checkpoint = event["checkpoint_id"]
        if checkpoint is None:
            require(
                event["stage_id"] is None and event["command_id"] is None,
                "b2u_event_no_command",
            )
        else:
            row = b2u_command(checkpoint)
            require(
                row.case_id == case
                and row.stage == event["stage_id"]
                and row.command == event["command_id"],
                "b2u_event_command",
            )
        child["case_id"] = "Q1"
        child["stage_id"] = None
        child["checkpoint_id"] = (
            None if checkpoint is None else "Q1_" + string(event["command_id"])
        )
    else:
        require(
            event["b2_classification"] == "not_applicable",
            "b2u_compatibility_classification",
        )
    validate_event(child, C5_SUITE_CONTRACT)
    return event


def validate_b2_event(raw: JSON) -> Record:
    # This validator continues to reject the configured-removal profile.
    event = mapping(
        raw, EVENT_KEYS + ("checkpoint_id", "stage_id", "variant", "b2_classification")
    )
    require(
        event["schema"] == B2_SUITE_CONTRACT.event_schema
        and event["evidence_profile"] == B2_PROFILE,
        "b2_event_profile",
    )
    case = choice(event["case_id"], B2_SUITE_CONTRACT.cases)
    child = {key: value for key, value in event.items() if key != "b2_classification"}
    child["schema"] = C5_SUITE_CONTRACT.event_schema
    child["evidence_profile"] = C5_PROFILE
    if case in B2_CASES:
        require(
            event["b2_classification"] == b2_selector(case)["classification"]
            and event["variant"] == "not_applicable",
            "b2_event_classification",
        )
        checkpoint = event["checkpoint_id"]
        if checkpoint is None:
            require(
                event["stage_id"] is None and event["command_id"] is None,
                "b2_event_no_command",
            )
        else:
            row = b2_command(checkpoint)
            require(
                row.case_id == case
                and row.stage == event["stage_id"]
                and row.command == event["command_id"],
                "b2_event_command",
            )
        # The source command is checked above. Only the common event envelope
        # is projected onto Q1 for reuse of the original closed field validator.
        child["case_id"] = "Q1"
        child["stage_id"] = None
        child["checkpoint_id"] = (
            None if checkpoint is None else "Q1_" + string(event["command_id"])
        )
    else:
        require(
            event["b2_classification"] == "not_applicable",
            "b2_compatibility_classification",
        )
    validate_event(child, C5_SUITE_CONTRACT)
    return event


def b2_command_cap(checkpoint: str) -> dict[str, int]:
    row = b2_command(checkpoint)
    limits = (
        ((4, 4, 2, 1, 2, 0, 8) if row.stage == "B" else (3, 2, 2, 0, 2, 0, 8))
        if checkpoint in B2_WINDOWS
        else (0, 0, 0, 0, 0, 0, 4)
    )
    return dict(zip(BUDGET_FIELDS, limits, strict=True))


def b2_selector(case: str) -> Record:
    choice(case, B2_CASES)
    return {
        "case_id": case,
        "classification": "hazard_control" if case in B2_HAZARD_CASES else "normal",
        "config_kind": B2_CONFIG_KINDS[case],
        "stages": list(B2_STAGES[case]),
        "profile": B2_PROFILE,
    }


def validate_b2_selector(raw: JSON) -> Record:
    value = mapping(
        raw, ("case_id", "classification", "config_kind", "stages", "profile")
    )
    require(
        value == b2_selector(choice(value["case_id"], B2_CASES)), "b2_selector_identity"
    )
    return value


def b2_channel_roles(case: str) -> Record:
    choice(case, B2_CASES)
    roles: Record = {"T": "helper", "G": "wire_effect_custody"}
    if case == "B2S":
        roles.update({"HS": "wire_effect_custody", "ER": "wire_effect_custody"})
    if case == "B2H":
        roles["HE"] = "hazardous_configuration"
    return roles


def b2_expected_counts(http: int, effects: int) -> Record:
    integer(http)
    integer(effects)
    return {
        field: None
        if field in (*CLIENT_COUNTERS, "tls_connections", "tls_failures")
        else http
        if field in ("received", "admitted", "completed")
        else effects
        if field == "effects"
        else 0
        for field in COUNTERS
    }


def b2_count_evidence(
    raw: JSON, provider_ran: bool, validity: str, scope: str
) -> tuple[Record | None, list[JSON]]:
    """Separate design unknowns, missing required observation and unstarted work."""
    choice(validity, ("valid", "invalid", "not_started"))
    reference(scope)
    require(type(provider_ran) is bool, "b2_provider_observation_type")
    if validity == "not_started":
        require(raw is None and not provider_ran, "b2_unstarted_counts")
        return None, []
    uncertainty: list[JSON] = (
        [
            {"field": field, "scope": scope, "reason": "not_observed_by_design"}
            for field in CLIENT_COUNTERS
        ]
        if provider_ran
        else []
    )
    if raw is None:
        require(validity == "invalid", "b2_required_counter_observation")
        uncertainty.append(
            {
                "field": "observed_counts",
                "scope": scope,
                "reason": "required_evidence_unavailable",
            }
        )
        return None, uncertainty
    return validate_counts(raw, provider_ran), uncertainty


def validate_b2_input_binding(raw: JSON, case: str) -> Record:
    """Validate the fixed input identity independently of observed counters."""
    value = mapping(
        raw,
        (
            "source_hashes",
            "fixture_sha256",
            "lock_sha256",
            "regular_inputs_manifest_sha256",
            "configuration_sha256",
            "configuration_origin",
            "public_material_refs",
            "channel_roles",
            "input_epoch",
        ),
    )
    hashes = mapping(value["source_hashes"], B2_SOURCES)
    for item in hashes.values():
        digest(item)
    for key in (
        "fixture_sha256",
        "lock_sha256",
        "regular_inputs_manifest_sha256",
        "configuration_sha256",
    ):
        digest(value[key])
    require(
        value["fixture_sha256"] == hashes[B2_FIXTURES[0]]
        and value["lock_sha256"] == hashes[B2_FIXTURES[1]],
        "b2_input_fixture_binding",
    )
    require(
        value["configuration_origin"] == B2_CONFIG_KINDS[choice(case, B2_CASES)]
        and value["channel_roles"] == b2_channel_roles(case)
        and integer(value["input_epoch"]) == 0,
        "b2_input_fixed_identity",
    )
    refs = mapping(
        value["public_material_refs"], ("server_certificate", "ca_certificate")
    )
    require(
        refs
        == {
            "server_certificate": case + "/inputs/server.pem",
            "ca_certificate": case + "/inputs/ca.pem",
        },
        "b2_public_material_refs",
    )
    return value


def validate_b2_response_binding(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "case_id",
            "stage_id",
            "command_id",
            "request_ordinal",
            "route",
            "status",
            "request_ref",
            "response_ref",
            "request_sha256",
            "response_sha256",
            "service_revision",
            "effect_ref",
            "signing_form",
            "encryption_form",
            "flatten_target",
        ),
    )
    row = b2_command(value["command_id"])
    ordinal = integer(value["request_ordinal"], 1)
    window = B2_WINDOWS.get(row.checkpoint, ())
    require(
        ordinal <= len(window)
        and value["case_id"] == row.case_id
        and value["stage_id"] == row.stage,
        "b2_response_position",
    )
    create = window[ordinal - 1] == "CREATE"
    forms = B2_RESPONSE_FORMS[row.case_id][B2_STAGES[row.case_id].index(row.stage)]
    require(
        value["route"] == ("create" if create else "full_read")
        and type(value["flatten_target"]) is bool
        and value["flatten_target"] is (not create)
        and integer(value["status"]) == (201 if create else 200)
        and integer(value["service_revision"]) == 1
        and (value["signing_form"], value["encryption_form"]) == forms,
        "b2_response_selection",
    )
    for key in ("request_ref", "response_ref", "effect_ref"):
        require(
            relative_path(value[key]).startswith(row.case_id + "/inputs/"),
            "b2_response_original_owner",
        )
    require(
        value["effect_ref"] == row.case_id + "/inputs/effect-1.json",
        "b2_response_effect_identity",
    )
    digest(value["request_sha256"])
    digest(value["response_sha256"])
    return value


def validate_b2_state_binding(raw: JSON, case: str) -> Record:
    value = mapping(
        raw,
        (
            "state_ref",
            "state_sha256",
            "backup_ref",
            "backup_sha256",
            "lineage",
            "serial",
            "client_id",
            "signing_value",
            "encryption_value",
            "service_revision",
            "checkpoint_ref",
        ),
    )
    choice(case, B2_CASES)
    choice(
        value["checkpoint_ref"],
        tuple(
            "checkpoints/" + checkpoint + "/manifest.json"
            for checkpoint in B2_CHECKPOINT_IDS
            if checkpoint.startswith(case)
        ),
    )
    for prefix in ("state", "backup"):
        if value[prefix + "_ref"] is None:
            require(value[prefix + "_sha256"] is None, "b2_absent_state_hash")
        else:
            filename = "terraform.tfstate" + (".backup" if prefix == "backup" else "")
            require(
                value[prefix + "_ref"] == case + "/outputs/work/" + filename,
                "b2_state_owner",
            )
            digest(value[prefix + "_sha256"])
    revision = integer(value["service_revision"])
    require(revision in (0, 1), "b2_state_service_revision")
    if value["state_ref"] is None:
        require(
            all(
                value[key] is None
                for key in ("lineage", "serial", "client_id", "backup_ref")
            )
            and revision == 0
            and value["signing_value"]
            == value["encryption_value"]
            == "absent_before_create",
            "b2_absent_state_binding",
        )
    else:
        require(
            bool(string(value["lineage"]))
            and value["client_id"] == "gmi-synthetic-client"
            and revision == 1,
            "b2_state_identity",
        )
        integer(value["serial"])
        choice(value["signing_value"], ("empty", "public", "hazard"))
        choice(
            value["encryption_value"],
            ("empty", "public_configuration", "configured_hazard"),
        )
    return value


def b2_finding_channels() -> tuple[str, ...]:
    """Use local channel names and the original suite-owner-qualified identities."""
    inherited = (
        "token",
        "initial_secret",
        "login_v1",
        "old",
        "new",
    )
    return (
        "T",
        "G",
        "HS",
        "ER",
        "HE",
        *(
            owner + "_" + channel
            for owner in (*C5_TERMINATION_CASES[:10], "C5C")
            for channel in (
                (
                    "token",
                    "initial_secret",
                    "login_v1",
                    "same_marker_changed",
                    "login_v2",
                )
                if owner == "LC"
                else ("token", "initial_secret", "login_v1", "login_v2")
                if owner == "C5C"
                else (*inherited, "same_marker_changed", "login_v2")
                if owner == "Q3"
                else inherited
            )
        ),
        *(
            case + "_" + channel
            for case in B2_CASES
            for channel in b2_channel_roles(case)
        ),
    )


def validate_b2_finding(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "case_id",
            "stage_id",
            "command_id",
            "channel",
            "artifact_ref",
            "artifact_sha256",
            "container_member",
            "location_kind",
            "location",
            "origin",
            "origin_ref",
            "expected",
            "disposition",
        ),
    )
    row = b2_command(value["command_id"])
    require(
        value["case_id"] == row.case_id and value["stage_id"] == row.stage,
        "b2_finding_command_identity",
    )
    channel = choice(value["channel"], b2_finding_channels())
    relative_path(value["artifact_ref"])
    digest(value["artifact_sha256"])
    if value["container_member"] is not None:
        relative_path(value["container_member"])
    choice(value["location_kind"], ("json_pointer", "decoded_value", "byte_offset"))
    require(0 < len(string(value["location"])) <= 4096, "b2_finding_location")
    origin = choice(
        value["origin"],
        (
            "wire_response",
            "configuration",
            "state",
            "plan_variable",
            "plan_value",
            "plan_previous",
            "backup",
            "exact_copy",
            "unexpected",
        ),
    )
    if value["origin_ref"] is None:
        require(origin == "unexpected", "b2_finding_required_origin")
    else:
        relative_path(value["origin_ref"])
        require(origin != "unexpected", "b2_finding_unknown_origin_reference")
    require(type(value["expected"]) is bool, "b2_finding_expected_type")
    disposition = choice(
        value["disposition"],
        ("expected_hazard", "forbidden_secret", "unexpected_hazard"),
    )
    require(
        value["expected"] is (disposition == "expected_hazard"),
        "b2_finding_disposition",
    )
    if value["expected"]:
        require(
            (row.case_id == "B2S" and channel == "HS" and row.stage != "B")
            or (row.case_id == "B2H" and channel == "HE"),
            "b2_finding_hazard_scope",
        )
        require(origin != "unexpected", "b2_finding_unbound_hazard")
    else:
        hazardous = channel in ("HS", "HE") or channel in ("B2S_HS", "B2H_HE")
        require(
            disposition == ("unexpected_hazard" if hazardous else "forbidden_secret"),
            "b2_finding_secret_disposition",
        )
    return value


def b2_expected_exit(row: B2Command, *, not_started: bool = False) -> Record:
    return {
        "command_id": row.checkpoint,
        "exit": None if not_started else row.expected_exit,
        "signal": None,
        "not_started": not_started,
    }


def validate_b2u_stage_result(raw: JSON, case: str, stage: str) -> Record:
    """Bind the fixed new stage without widening any old B2 outcome."""
    choice(case, B2U_CASES)
    choice(stage, B2U_STAGES)
    value = mapping(
        raw,
        (
            "case_id",
            "stage_id",
            "classification",
            "validity",
            "operation_result",
            "omission",
            "admissibility",
            "control_result",
            "proof_result",
            "expected_exits",
            "actual_exits",
            "expected_counts",
            "observed_counts",
            "uncertainties",
            "input_binding",
            "before_state",
            "after_state",
            "response_refs",
            "checkpoint_refs",
            "finding_refs",
            "artifact_completeness",
            "primary_safe_code",
            "finalization_safe_code",
        ),
    )
    identity = case + "_" + stage
    require(
        value["case_id"] == case
        and value["stage_id"] == stage
        and value["classification"] == b2u_selector(case)["classification"],
        "b2u_stage_identity",
    )
    rows = tuple(
        row for row in B2U_COMMANDS if row.case_id == case and row.stage == stage
    )
    expected: list[JSON] = [b2_expected_exit(row) for row in rows]
    actual = sequence(value["actual_exits"])
    require(
        encode(value["expected_exits"]) == encode(expected)
        and len(actual) == len(rows),
        "b2u_stage_command_inventory",
    )
    started: list[str] = []
    stopped = False
    for row, item in zip(rows, actual, strict=True):
        unknown = validate_b2_actual_exit(
            item,
            incomplete=value["validity"] == "invalid"
            and value["artifact_completeness"] == "incomplete"
            and value["operation_result"] == "blocked"
            and value["primary_safe_code"] is not None,
        )
        outcome = mapping(item)
        require(outcome["command_id"] == row.checkpoint, "b2u_stage_command_identity")
        if outcome["not_started"]:
            stopped = True
        else:
            require(not stopped, "b2u_stage_command_prefix")
            started.append(row.checkpoint)
            stopped = unknown
    validity = choice(value["validity"], ("valid", "invalid", "not_started"))
    operation = choice(value["operation_result"], ("expected", "unexpected", "blocked"))
    omission = choice(value["omission"], ("pass", "fail", "blocked"))
    admission = choice(
        value["admissibility"], ("candidate_admissible", "forbidden", "blocked")
    )
    control = choice(
        value["control_result"], ("pass", "fail", "blocked", "not_applicable")
    )
    proof = choice(
        value["proof_result"],
        (
            "normal_complete",
            "hazard_control_complete",
            "valid_fail",
            "invalid",
            "not_started",
        ),
    )
    completeness = choice(
        value["artifact_completeness"], ("complete", "incomplete", "not_started")
    )
    b2_safe_codes(value)
    hazard = case == "B2UH"
    require(not hazard or omission != "pass", "b2u_hazard_omission_pass")
    complete_operation = validity == "valid" and operation == "expected"
    if complete_operation:
        require(
            completeness == "complete"
            and encode(actual) == encode(expected)
            and value["primary_safe_code"] is value["finalization_safe_code"] is None,
            "b2u_stage_complete_evidence",
        )
        require(
            (omission, admission, control, proof)
            == (
                ("fail", "forbidden", "pass", "hazard_control_complete")
                if hazard
                else (
                    "pass",
                    "candidate_admissible",
                    "not_applicable",
                    "normal_complete",
                )
            ),
            "b2u_stage_complete_disposition",
        )
    elif validity == "not_started":
        require(
            not started
            and operation == omission == admission == control == "blocked"
            and proof == completeness == "not_started",
            "b2u_unstarted_stage_result",
        )
    elif validity == "invalid":
        require(
            operation == control == "blocked"
            and omission in ("blocked", "fail")
            and admission == ("forbidden" if hazard else "blocked")
            and proof == "invalid"
            and completeness == "incomplete",
            "b2u_invalid_stage_result",
        )
    else:
        require(
            operation == "unexpected"
            and omission == "fail"
            and admission == ("forbidden" if hazard else "blocked")
            and control == ("fail" if hazard else "not_applicable")
            and proof == "valid_fail"
            and completeness == "complete",
            "b2u_failed_stage_result",
        )
    expected_http, expected_effects = (
        (2, 1) if stage == "B" else (4, 2) if stage == "U" else (1, 0)
    )
    require(
        encode(value["expected_counts"])
        == encode(b2_expected_counts(expected_http, expected_effects)),
        "b2u_stage_expected_counts",
    )
    provider_ran = any(
        row.checkpoint in started
        and (stage != "B" or row.command not in COMMAND_IDS[:3])
        for row in rows
    )
    counts, uncertainties = b2_count_evidence(
        value["observed_counts"], provider_ran, validity, identity
    )
    if counts is not None:
        for field, maximum in zip(BUDGET_FIELDS, B2U_CAPS[identity], strict=True):
            if field != "plugin_connections":
                require(
                    validity == "invalid" or integer(counts[field]) <= maximum,
                    "b2u_stage_lower_cap",
                )
        require(
            integer(counts["completed"])
            <= integer(counts["admitted"])
            <= integer(counts["received"]),
            "b2u_stage_counter_order",
        )
        if complete_operation:
            require(
                counts["received"]
                == counts["admitted"]
                == counts["completed"]
                == expected_http
                and counts["effects"] == expected_effects
                and all(
                    counts[field] == 0
                    for field in (
                        "reconciliations",
                        "additional_received",
                        "token_posts_received",
                        "redirects_emitted",
                        "tls_failures",
                    )
                ),
                "b2u_stage_observed_graph",
            )
    for field in ("input_binding", "before_state", "after_state"):
        binding = value[field]
        if binding is None:
            require(
                validity in ("invalid", "not_started"), "b2u_required_stage_binding"
            )
            if validity == "invalid":
                uncertainties.append(
                    {
                        "field": field,
                        "scope": identity,
                        "reason": "required_evidence_unavailable",
                    }
                )
        elif field == "input_binding":
            require(validity != "not_started", "b2u_unstarted_input_binding")
            bound = validate_b2u_input_binding(binding, case)
            require(
                bound["input_epoch"] == (0 if stage in ("B", "N") else 1),
                "b2u_stage_epoch",
            )
        else:
            require(validity != "not_started", "b2u_unstarted_state_binding")
            bound = validate_b2u_state_binding(
                binding, case, incomplete=not complete_operation
            )
            if complete_operation:
                expected_revision = (
                    (0 if stage == "B" else 3 if stage == "V" else 1)
                    if field == "before_state"
                    else (1 if stage in ("B", "N") else 3)
                )
                require(
                    bound["service_revision"] == expected_revision,
                    "b2u_stage_service_binding",
                )
    require(
        encode(value["uncertainties"]) == encode(uncertainties),
        "b2u_stage_uncertainties",
    )
    responses = b2_refs(value["response_refs"])
    offset = {"B": 0, "N": 2, "U": 3, "V": 7}[stage]
    expected_responses = [
        case + "/inputs/response-" + str(number) + ".http"
        for number in range(offset + 1, offset + expected_http + 1)
    ]
    require(
        responses == expected_responses[: len(responses)]
        and len(responses) <= expected_http
        and (not complete_operation or responses == expected_responses),
        "b2u_stage_response_prefix",
    )
    manifests = [
        validate_b2u_manifest_ref(item) for item in sequence(value["checkpoint_refs"])
    ]
    checkpoints = ([case + "0"] if stage == "B" else []) + [
        row.checkpoint for row in rows
    ]
    require(
        [item["checkpoint_id"] for item in manifests] == checkpoints[: len(manifests)]
        and len(manifests) <= len(started) + (1 if stage == "B" else 0)
        and (
            not complete_operation
            or (
                len(manifests) == len(checkpoints)
                and all(item["complete"] for item in manifests)
            )
        ),
        "b2u_stage_checkpoint_prefix",
    )
    finding_refs = b2_refs(value["finding_refs"])
    owners = {string(item["checkpoint_id"]) for item in manifests}
    require(
        all(
            ref
            in {
                "checkpoints/" + checkpoint + "/findings.json"
                for checkpoint in owners
                if checkpoint != case + "0"
            }
            for ref in finding_refs
        ),
        "b2u_stage_finding_owners",
    )
    if validity == "not_started":
        require(
            not responses and not manifests and not finding_refs,
            "b2u_unstarted_evidence",
        )
    return value


def validate_b2_stage_result(raw: JSON, case: str, stage: str) -> Record:
    """Preserve the original B2 result grammar and bootstrap exception."""
    choice(case, B2_CASES)
    choice(stage, B2_STAGES[case])
    value = mapping(
        raw,
        (
            "case_id",
            "stage_id",
            "classification",
            "validity",
            "operation_result",
            "omission",
            "admissibility",
            "control_result",
            "proof_result",
            "expected_exits",
            "actual_exits",
            "expected_counts",
            "observed_counts",
            "uncertainties",
            "input_binding",
            "before_state",
            "after_state",
            "response_refs",
            "checkpoint_refs",
            "finding_refs",
            "artifact_completeness",
            "primary_safe_code",
            "finalization_safe_code",
        ),
    )
    selector = b2_selector(case)
    identity = case + "_" + stage
    require(
        value["case_id"] == case
        and value["stage_id"] == stage
        and value["classification"] == selector["classification"],
        "b2_stage_identity",
    )
    rows = tuple(
        row for row in B2_COMMANDS if row.case_id == case and row.stage == stage
    )
    expected: list[JSON] = [b2_expected_exit(row) for row in rows]
    actual = sequence(value["actual_exits"])
    require(
        encode(value["expected_exits"]) == encode(expected)
        and len(actual) == len(rows),
        "b2_stage_command_inventory",
    )
    started: list[str] = []
    unstarted_seen = False
    for row, item in zip(rows, actual, strict=True):
        unknown = validate_b2_actual_exit(
            item,
            incomplete=value["validity"] == "invalid"
            and value["artifact_completeness"] == "incomplete"
            and value["operation_result"] == "blocked"
            and value["primary_safe_code"] is not None,
        )
        outcome = mapping(item)
        require(outcome["command_id"] == row.checkpoint, "b2_stage_command_identity")
        if outcome["not_started"]:
            unstarted_seen = True
        else:
            require(not unstarted_seen, "b2_stage_command_prefix")
            started.append(row.checkpoint)
            # An unobserved admitted command is the final started command.
            unstarted_seen = unknown
    validity = choice(value["validity"], ("valid", "invalid", "not_started"))
    operation = choice(value["operation_result"], ("expected", "unexpected", "blocked"))
    omission = choice(value["omission"], ("pass", "fail", "blocked"))
    admissibility = choice(
        value["admissibility"], ("candidate_admissible", "forbidden", "blocked")
    )
    control = choice(
        value["control_result"], ("pass", "fail", "blocked", "not_applicable")
    )
    proof = choice(
        value["proof_result"],
        (
            "normal_complete",
            "hazard_control_complete",
            "valid_fail",
            "invalid",
            "not_started",
        ),
    )
    completeness = choice(
        value["artifact_completeness"], ("complete", "incomplete", "not_started")
    )
    b2_safe_codes(value)
    hazard = case in B2_HAZARD_CASES
    require(not hazard or omission != "pass", "b2_hazard_omission_pass")
    complete_operation = validity == "valid" and operation == "expected"
    if complete_operation:
        require(
            completeness == "complete"
            and encode(actual) == encode(expected)
            and value["primary_safe_code"] is None
            and value["finalization_safe_code"] is None,
            "b2_stage_complete_evidence",
        )
        if not hazard:
            require(
                omission == "pass"
                and admissibility == "candidate_admissible"
                and control == "not_applicable"
                and proof == "normal_complete",
                "b2_normal_stage_result",
            )
        else:
            require(
                omission == "fail" and admissibility == "forbidden",
                "b2_hazard_exclusion",
            )
            # B2S B has completed operations, but its hazard proof has not started.
            require(
                control == ("blocked" if case == "B2S" and stage == "B" else "pass")
                and proof
                == (
                    "not_started"
                    if case == "B2S" and stage == "B"
                    else "hazard_control_complete"
                ),
                "b2_hazard_stage_control",
            )
    elif validity == "not_started":
        require(
            not started
            and operation == omission == admissibility == control == "blocked"
            and proof == completeness == "not_started",
            "b2_unstarted_stage_result",
        )
    elif validity == "invalid":
        require(
            operation == omission == admissibility == control == "blocked"
            and proof == "invalid"
            and completeness == "incomplete",
            "b2_invalid_stage_result",
        )
    else:
        require(
            operation == "unexpected"
            and omission == "fail"
            and admissibility == "forbidden"
            and control == ("fail" if hazard else "not_applicable")
            and proof == "valid_fail"
            and completeness == "complete",
            "b2_failed_stage_result",
        )
    expected_http = 2 if stage == "B" else 1
    expected_effects = 1 if stage == "B" else 0
    require(
        encode(value["expected_counts"])
        == encode(b2_expected_counts(expected_http, expected_effects)),
        "b2_stage_expected_counts",
    )
    provider_ran = any(
        row.checkpoint in started
        and (stage != "B" or row.command not in COMMAND_IDS[:3])
        for row in rows
    )
    counts, uncertainties = b2_count_evidence(
        value["observed_counts"], provider_ran, validity, identity
    )
    if counts is not None:
        for field, maximum in zip(BUDGET_FIELDS, B2_CAPS[identity], strict=True):
            if field != "plugin_connections":
                require(
                    validity == "invalid" or integer(counts[field]) <= maximum,
                    "b2_stage_lower_cap",
                )
        require(
            integer(counts["completed"])
            <= integer(counts["admitted"])
            <= integer(counts["received"]),
            "b2_stage_counter_order",
        )
        if complete_operation:
            require(
                counts["received"]
                == counts["admitted"]
                == counts["completed"]
                == expected_http
                and counts["effects"] == expected_effects
                and all(
                    counts[field] == 0
                    for field in (
                        "reconciliations",
                        "additional_received",
                        "token_posts_received",
                        "redirects_emitted",
                        "tls_failures",
                    )
                ),
                "b2_stage_observed_graph",
            )
    for field in ("input_binding", "before_state", "after_state"):
        binding = value[field]
        if binding is None:
            require(validity in ("invalid", "not_started"), "b2_required_stage_binding")
            if validity == "invalid":
                uncertainties.append(
                    {
                        "field": field,
                        "scope": identity,
                        "reason": "required_evidence_unavailable",
                    }
                )
        elif field == "input_binding":
            require(validity != "not_started", "b2_unstarted_input_binding")
            validate_b2_input_binding(binding, case)
        else:
            require(validity != "not_started", "b2_unstarted_state_binding")
            validate_b2_state_binding(binding, case)
    require(
        encode(value["uncertainties"]) == encode(uncertainties),
        "b2_stage_uncertainties",
    )
    responses = b2_refs(value["response_refs"])
    offset = 0 if stage == "B" else B2_STAGES[case].index(stage) + 1
    expected_responses = [
        case + "/inputs/response-" + str(number) + ".http"
        for number in range(offset + 1, offset + expected_http + 1)
    ]
    require(
        responses == expected_responses[: len(responses)]
        and len(responses) <= expected_http
        and (not complete_operation or responses == expected_responses),
        "b2_stage_response_prefix",
    )
    manifests = [
        validate_b2_manifest_ref(item) for item in sequence(value["checkpoint_refs"])
    ]
    checkpoints = ([case + "0"] if stage == "B" else []) + [
        row.checkpoint for row in rows
    ]
    require(
        [item["checkpoint_id"] for item in manifests] == checkpoints[: len(manifests)]
        and len(manifests) <= len(started) + (1 if stage == "B" else 0)
        and (
            not complete_operation
            or (
                len(manifests) == len(checkpoints)
                and all(item["complete"] for item in manifests)
            )
        ),
        "b2_stage_checkpoint_prefix",
    )
    finding_refs = b2_refs(value["finding_refs"])
    owners = {string(item["checkpoint_id"]) for item in manifests}
    require(
        all(
            ref
            in {
                "checkpoints/" + checkpoint + "/findings.json"
                for checkpoint in owners
                if checkpoint != case + "0"
            }
            for ref in finding_refs
        ),
        "b2_stage_finding_owners",
    )
    if validity == "not_started":
        require(
            not responses and not manifests and not finding_refs,
            "b2_unstarted_evidence",
        )
    return value


def validate_b2_case_result(raw: JSON, case: str) -> Record:
    """Reconcile all fixed stages, retaining an actual stopped prefix."""
    choice(case, B2_CASES)
    value = mapping(
        raw,
        (
            "case_id",
            "classification",
            "stages",
            "validity",
            "omission",
            "admissibility",
            "control_result",
            "proof_result",
            "artifact_completeness",
            "expected_counts",
            "observed_counts",
            "uncertainties",
            "primary_safe_code",
            "finalization_safe_code",
        ),
    )
    require(
        value["case_id"] == case
        and value["classification"] == b2_selector(case)["classification"],
        "b2_case_identity",
    )
    raw_stages = sequence(value["stages"])
    require(len(raw_stages) == len(B2_STAGES[case]), "b2_case_stage_count")
    stages = [
        validate_b2_stage_result(item, case, stage)
        for item, stage in zip(raw_stages, B2_STAGES[case], strict=True)
    ]
    stopped = False
    unverified_evidence = False
    started = []
    for stage in stages:
        if stopped:
            require(stage["validity"] == "not_started", "b2_case_stopped_suffix")
        if unverified_evidence:
            require(
                stage["validity"] in ("invalid", "not_started"),
                "b2_case_unverified_suffix",
            )
        # G17AD 8.1 retains actual exits when a final scan fails after execution.
        # This branch cannot resume an operation failure or create a later Pass.
        manifest_refs = sequence(stage["checkpoint_refs"])
        completed_before_scan_failure = (
            stage["validity"] == "invalid"
            and stage["primary_safe_code"] is None
            and stage["finalization_safe_code"] is not None
            and encode(stage["actual_exits"]) == encode(stage["expected_exits"])
            and len(manifest_refs) == (11 if stage["stage_id"] == "B" else 5)
            and any(mapping(ref)["complete"] is False for ref in manifest_refs)
            and all(
                stage[field] is not None
                for field in (
                    "input_binding",
                    "before_state",
                    "after_state",
                )
            )
        )
        if stage["validity"] != "not_started":
            started.append(stage)
        if completed_before_scan_failure:
            unverified_evidence = True
        elif stage["operation_result"] != "expected":
            stopped = True
    hazard = case in B2_HAZARD_CASES
    complete = all(
        stage["validity"] == "valid" and stage["operation_result"] == "expected"
        for stage in stages
    )
    validity = choice(value["validity"], ("valid", "invalid", "not_started"))
    if complete:
        expected_result = {
            "validity": "valid",
            "omission": "fail" if hazard else "pass",
            "admissibility": "forbidden" if hazard else "candidate_admissible",
            "control_result": "pass" if hazard else "not_applicable",
            "proof_result": "hazard_control_complete" if hazard else "normal_complete",
            "artifact_completeness": "complete",
        }
    elif not started:
        expected_result = {
            "validity": "not_started",
            "omission": "blocked",
            "admissibility": "blocked",
            "control_result": "blocked",
            "proof_result": "not_started",
            "artifact_completeness": "not_started",
        }
    else:
        terminal_stage = started[-1]
        expected_result = {
            key: string(terminal_stage[key])
            for key in (
                "validity",
                "omission",
                "admissibility",
                "control_result",
                "proof_result",
                "artifact_completeness",
            )
        }
    require(
        all(value[key] == result for key, result in expected_result.items()),
        "b2_case_result_reconciliation",
    )
    b2_safe_codes(value)
    if complete or not started:
        require(
            value["primary_safe_code"] is None
            and value["finalization_safe_code"] is None,
            "b2_case_safe_codes",
        )
    expected_http = len(B2_STAGES[case]) + 1
    require(
        encode(value["expected_counts"])
        == encode(b2_expected_counts(expected_http, 1)),
        "b2_case_expected_counts",
    )
    admitted = {
        string(mapping(outcome)["command_id"])
        for item in started
        for outcome in sequence(item["actual_exits"])
        if mapping(outcome)["not_started"] is False
    }
    provider_ran = any(
        row.checkpoint in admitted
        and (row.stage != "B" or row.command not in COMMAND_IDS[:3])
        for row in B2_COMMANDS
        if row.case_id == case
    )
    counts, uncertainties = b2_count_evidence(
        value["observed_counts"], provider_ran, validity, case
    )
    observed_stages = [stage["observed_counts"] for stage in started]
    if counts is not None:
        require(
            all(item is not None for item in observed_stages),
            "b2_case_missing_stage_counts",
        )
        for field in COUNTERS:
            expected_count = (
                None
                if provider_ran and field in CLIENT_COUNTERS
                else sum(integer(mapping(item)[field]) for item in observed_stages)
            )
            require(counts[field] == expected_count, "b2_case_counter_sum")
        for field, maximum in zip(BUDGET_FIELDS, B2_CAPS[case], strict=True):
            if field != "plugin_connections":
                require(
                    validity == "invalid" or integer(counts[field]) <= maximum,
                    "b2_case_lower_cap",
                )
    require(
        encode(value["uncertainties"]) == encode(uncertainties), "b2_case_uncertainties"
    )
    return value


def validate_b2u_case_result(raw: JSON, case: str) -> Record:
    choice(case, B2U_CASES)
    value = mapping(
        raw,
        (
            "case_id",
            "classification",
            "stages",
            "validity",
            "omission",
            "admissibility",
            "control_result",
            "proof_result",
            "artifact_completeness",
            "expected_counts",
            "observed_counts",
            "uncertainties",
            "primary_safe_code",
            "finalization_safe_code",
        ),
    )
    require(
        value["case_id"] == case
        and value["classification"] == b2u_selector(case)["classification"],
        "b2u_case_identity",
    )
    raw_stages = sequence(value["stages"])
    require(len(raw_stages) == 4, "b2u_case_stage_count")
    stages = [
        validate_b2u_stage_result(item, case, stage)
        for item, stage in zip(raw_stages, B2U_STAGES, strict=True)
    ]
    stopped = False
    unverified_evidence = False
    started: list[Record] = []
    for stage in stages:
        if stopped:
            require(stage["validity"] == "not_started", "b2u_case_stopped_suffix")
        if unverified_evidence:
            require(
                stage["validity"] in ("invalid", "not_started"),
                "b2u_case_unverified_suffix",
            )
        refs = sequence(stage["checkpoint_refs"])
        completed_before_scan_failure = (
            stage["validity"] == "invalid"
            and stage["primary_safe_code"] is None
            and stage["finalization_safe_code"] is not None
            and encode(stage["actual_exits"]) == encode(stage["expected_exits"])
            and len(refs) == (11 if stage["stage_id"] == "B" else 5)
            and any(mapping(ref)["complete"] is False for ref in refs)
            and all(
                stage[field] is not None
                for field in ("input_binding", "before_state", "after_state")
            )
        )
        if stage["validity"] != "not_started":
            started.append(stage)
        if completed_before_scan_failure:
            unverified_evidence = True
        elif stage["operation_result"] != "expected":
            stopped = True
    hazard = case == "B2UH"
    complete = all(
        stage["validity"] == "valid" and stage["operation_result"] == "expected"
        for stage in stages
    )
    validity = choice(value["validity"], ("valid", "invalid", "not_started"))
    if complete:
        expected_result = {
            "validity": "valid",
            "omission": "fail" if hazard else "pass",
            "admissibility": "forbidden" if hazard else "candidate_admissible",
            "control_result": "pass" if hazard else "not_applicable",
            "proof_result": "hazard_control_complete" if hazard else "normal_complete",
            "artifact_completeness": "complete",
        }
        generation_zero = mapping(stages[0]["input_binding"])
        for index, stage in enumerate(stages):
            binding = mapping(stage["input_binding"])
            require(
                binding["source_hashes"] == generation_zero["source_hashes"]
                and binding["fixture_sha256"] == generation_zero["fixture_sha256"]
                and binding["lock_sha256"] == generation_zero["lock_sha256"]
                and binding["public_material_refs"]
                == generation_zero["public_material_refs"]
                and binding["channel_roles"] == generation_zero["channel_roles"]
                and (
                    binding["configuration_sha256"]
                    == generation_zero["configuration_sha256"]
                    if index < 2
                    else binding["previous_generation_sha256"]
                    == generation_zero["configuration_sha256"]
                ),
                "b2u_case_generation_continuity",
            )
            if index:
                before = mapping(stage["before_state"])
                preceding = mapping(stages[index - 1]["after_state"])
                require(
                    all(
                        before[field] == preceding[field]
                        for field in before
                        if field != "checkpoint_ref"
                    ),
                    "b2u_case_state_continuity",
                )
    elif not started:
        expected_result = {
            "validity": "not_started",
            "omission": "blocked",
            "admissibility": "blocked",
            "control_result": "blocked",
            "proof_result": "not_started",
            "artifact_completeness": "not_started",
        }
    else:
        expected_result = {
            key: string(started[-1][key])
            for key in (
                "validity",
                "omission",
                "admissibility",
                "control_result",
                "proof_result",
                "artifact_completeness",
            )
        }
        if expected_result["validity"] == "invalid" and any(
            stage["omission"] == "fail" for stage in started
        ):
            expected_result["omission"] = "fail"
    require(
        all(value[key] == expected for key, expected in expected_result.items()),
        "b2u_case_result_reconciliation",
    )
    b2_safe_codes(value)
    if complete or not started:
        require(
            value["primary_safe_code"] is value["finalization_safe_code"] is None,
            "b2u_case_safe_codes",
        )
    require(
        encode(value["expected_counts"]) == encode(b2_expected_counts(8, 3)),
        "b2u_case_expected_counts",
    )
    admitted = {
        string(mapping(outcome)["command_id"])
        for item in started
        for outcome in sequence(item["actual_exits"])
        if mapping(outcome)["not_started"] is False
    }
    provider_ran = any(
        row.checkpoint in admitted
        and (row.stage != "B" or row.command not in COMMAND_IDS[:3])
        for row in B2U_COMMANDS
        if row.case_id == case
    )
    counts, uncertainties = b2_count_evidence(
        value["observed_counts"], provider_ran, validity, case
    )
    observed_stages = [stage["observed_counts"] for stage in started]
    if counts is not None:
        require(
            all(item is not None for item in observed_stages),
            "b2u_case_missing_stage_counts",
        )
        for field in COUNTERS:
            expected_count = (
                None
                if provider_ran and field in CLIENT_COUNTERS
                else sum(integer(mapping(item)[field]) for item in observed_stages)
            )
            require(counts[field] == expected_count, "b2u_case_counter_sum")
        for field, maximum in zip(BUDGET_FIELDS, B2U_CAPS[case], strict=True):
            if field != "plugin_connections":
                require(
                    validity == "invalid" or integer(counts[field]) <= maximum,
                    "b2u_case_lower_cap",
                )
    require(
        encode(value["uncertainties"]) == encode(uncertainties),
        "b2u_case_uncertainties",
    )
    return value


def b2_refs(raw: JSON) -> list[str]:
    """Validate ordered unique references without opening their originals."""
    refs = [relative_path(item) for item in sequence(raw)]
    require(len(refs) == len(set(refs)), "b2_duplicate_reference")
    return refs


def b2_safe_codes(value: Record) -> None:
    for key in ("primary_safe_code", "finalization_safe_code"):
        if value[key] is not None:
            reference(value[key])


def validate_b2_manifest_ref(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "checkpoint_id",
            "path",
            "sha256",
            "physical_count",
            "physical_bytes",
            "sequence_start",
            "sequence_end",
            "complete",
        ),
    )
    checkpoint = choice(value["checkpoint_id"], B2_CHECKPOINT_IDS)
    require(
        relative_path(value["path"]) == "checkpoints/" + checkpoint + "/manifest.json",
        "b2_manifest_reference",
    )
    digest(value["sha256"])
    integer(value["physical_count"])
    integer(value["physical_bytes"])
    require(
        integer(value["sequence_start"]) <= integer(value["sequence_end"])
        and type(value["complete"]) is bool,
        "b2_manifest_sequence",
    )
    return value


def validate_b2_finding_manifest(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "schema",
            "case_id",
            "checkpoint_id",
            "source_hashes",
            "originals_manifest_ref",
            "originals_manifest_sha256",
            "findings",
            "complete",
        ),
    )
    require(value["schema"] == "b2_findings_v1", "b2_findings_schema")
    case = choice(value["case_id"], B2_CASES)
    checkpoint = choice(
        value["checkpoint_id"],
        tuple(item for item in B2_CHECKPOINT_IDS if item.startswith(case)),
    )
    validate_b2_sources(value["source_hashes"])
    require(
        relative_path(value["originals_manifest_ref"])
        == "checkpoints/" + checkpoint + "/manifest.json",
        "b2_findings_originals_reference",
    )
    digest(value["originals_manifest_sha256"])
    require(type(value["complete"]) is bool, "b2_findings_complete_type")
    findings = sequence(value["findings"])
    require(checkpoint != case + "0" or not findings, "b2_initial_findings")
    seen: set[bytes] = set()
    for raw_finding in findings:
        finding = validate_b2_finding(raw_finding)
        require(
            finding["case_id"] == case and finding["command_id"] == checkpoint,
            "b2_findings_checkpoint",
        )
        identity = encode(finding)
        require(identity not in seen, "b2_duplicate_finding")
        seen.add(identity)
    return value


def validate_b2_terminal(raw: JSON) -> Record:
    """Keep proof completion and operation exclusion distinct from settlement."""
    value = mapping(
        raw,
        (
            "schema",
            "suite",
            "profile",
            "result",
            "proof_completion",
            "operation_admissibility",
            "source_hashes",
            "run_ref",
            "summary_ref",
            "run_sha256",
            "summary_sha256",
            "primary_safe_code",
            "finalization_safe_code",
            "settlement",
        ),
    )
    require(
        value["schema"] == "b2_terminal_v1"
        and value["suite"] == B2_SUITE
        and value["profile"] == B2_PROFILE,
        "b2_terminal_profile",
    )
    validate_b2_sources(value["source_hashes"])
    require(
        value["run_ref"] == "run.json" and value["summary_ref"] == "summary.json",
        "b2_terminal_references",
    )
    result = choice(
        value["result"], ("proof_complete_hazards_excluded", "valid_fail", "invalid")
    )
    complete = result == "proof_complete_hazards_excluded"
    require(
        value["proof_completion"] == ("complete" if complete else "incomplete")
        and value["operation_admissibility"]
        == ("exclusions_required" if complete else "blocked"),
        "b2_terminal_disposition",
    )
    settlement = choice(value["settlement"], ("pending", "quarantined"))
    require(
        not complete or settlement == "pending",
        "b2_terminal_pre_settlement",
    )
    b2_safe_codes(value)
    if complete:
        require(
            value["primary_safe_code"] is value["finalization_safe_code"] is None,
            "b2_terminal_complete_causes",
        )
    for field in ("run_sha256", "summary_sha256"):
        if value[field] is None:
            require(result == "invalid", "b2_terminal_missing_original")
        else:
            digest(value[field])
    return value


def validate_b2_external_completion(raw: JSON) -> Record:
    """Validate the B2 ledger payload; validation never returns reserved credit."""
    value = mapping(
        raw,
        (
            "schema",
            "grant",
            "source_hashes",
            "status",
            "completion_kind",
            "observed",
            "reserved",
            "final_manifest_ref",
            "final_manifest_sha256",
            "primary_safe_code",
            "finalization_safe_code",
        ),
    )
    require(
        value["schema"] == "b2_completion_v1"
        and value["grant"] == B2_SUITE_CONTRACT.grant,
        "b2_completion_grant",
    )
    validate_b2_sources(value["source_hashes"])
    reserved = mapping(value["reserved"], BUDGET_FIELDS)
    for field, limit in B2_SUITE_CONTRACT.limits.items():
        require(integer(reserved[field]) == limit, "b2_completion_reservation")
    status = choice(value["status"], ("verified_complete", "quarantined"))
    complete = status == "verified_complete"
    require(
        value["completion_kind"] == ("hazards_excluded" if complete else "none"),
        "b2_completion_kind",
    )
    b2_safe_codes(value)
    observed = value["observed"]
    if observed is None:
        require(not complete, "b2_completion_missing_counts")
    else:
        counts = mapping(observed, BUDGET_FIELDS)
        for field in BUDGET_FIELDS:
            integer(counts[field])
        if complete:
            require(
                all(
                    integer(counts[field]) <= B2_SUITE_CONTRACT.limits[field]
                    for field in BUDGET_FIELDS
                )
                and counts["received"] == 62
                and counts["effects"] == 16
                and counts["additional_received"] == counts["reconciliations"] == 0,
                "b2_completion_measured_graph",
            )
    if value["final_manifest_ref"] is None:
        require(
            not complete and value["final_manifest_sha256"] is None,
            "b2_completion_missing_manifest",
        )
    else:
        relative_path(value["final_manifest_ref"])
        digest(value["final_manifest_sha256"])
    if complete:
        require(
            value["primary_safe_code"] is value["finalization_safe_code"] is None,
            "b2_completion_complete_causes",
        )
    return value


def validate_b2u_terminal(raw: JSON) -> Record:
    value = mapping(
        raw,
        (
            "schema",
            "suite",
            "profile",
            "result",
            "proof_completion",
            "operation_admissibility",
            "source_hashes",
            "run_ref",
            "summary_ref",
            "run_sha256",
            "summary_sha256",
            "primary_safe_code",
            "finalization_safe_code",
            "settlement",
        ),
    )
    require(
        value["schema"] == "b2u_terminal_v1"
        and value["suite"] == B2U_SUITE
        and value["profile"] == B2U_PROFILE,
        "b2u_terminal_profile",
    )
    validate_b2_sources(value["source_hashes"])
    require(
        value["run_ref"] == "run.json" and value["summary_ref"] == "summary.json",
        "b2u_terminal_references",
    )
    result = choice(
        value["result"], ("proof_complete_hazards_excluded", "valid_fail", "invalid")
    )
    complete = result == "proof_complete_hazards_excluded"
    require(
        value["proof_completion"] == ("complete" if complete else "incomplete")
        and value["operation_admissibility"]
        == ("exclusions_required" if complete else "blocked")
        and value["settlement"] == ("pending" if complete else "quarantined"),
        "b2u_terminal_disposition",
    )
    b2_safe_codes(value)
    if complete:
        require(
            value["primary_safe_code"] is value["finalization_safe_code"] is None,
            "b2u_terminal_complete_causes",
        )
    for field in ("run_sha256", "summary_sha256"):
        if value[field] is None:
            require(result == "invalid", "b2u_terminal_missing_original")
        else:
            digest(value[field])
    return value


def validate_b2u_external_completion(raw: JSON) -> Record:
    """The immutable reservation is distinct from outstanding ledger credit."""
    value = mapping(
        raw,
        (
            "schema",
            "grant",
            "source_hashes",
            "status",
            "completion_kind",
            "observed",
            "reserved",
            "final_manifest_ref",
            "final_manifest_sha256",
            "primary_safe_code",
            "finalization_safe_code",
        ),
    )
    require(
        value["schema"] == "b2u_completion_v1"
        and value["grant"] == B2U_SUITE_CONTRACT.grant,
        "b2u_completion_grant",
    )
    validate_b2_sources(value["source_hashes"])
    reserved = mapping(value["reserved"], BUDGET_FIELDS)
    for field, limit in B2U_SUITE_CONTRACT.limits.items():
        require(integer(reserved[field]) == limit, "b2u_completion_reservation")
    status = choice(value["status"], ("verified_complete", "quarantined"))
    complete = status == "verified_complete"
    require(
        value["completion_kind"] == ("hazards_excluded" if complete else "none"),
        "b2u_completion_kind",
    )
    b2_safe_codes(value)
    if value["observed"] is None:
        require(not complete, "b2u_completion_missing_counts")
    else:
        counts = mapping(value["observed"], BUDGET_FIELDS)
        for field in BUDGET_FIELDS:
            integer(counts[field])
        if complete:
            require(
                all(
                    integer(counts[field]) <= B2U_SUITE_CONTRACT.limits[field]
                    for field in BUDGET_FIELDS
                )
                and counts["received"] == 56
                and counts["effects"] == 17
                and counts["additional_received"] == counts["reconciliations"] == 0,
                "b2u_completion_measured_graph",
            )
    if value["final_manifest_ref"] is None:
        require(
            not complete and value["final_manifest_sha256"] is None,
            "b2u_completion_missing_manifest",
        )
    else:
        relative_path(value["final_manifest_ref"])
        digest(value["final_manifest_sha256"])
    if complete:
        require(
            value["primary_safe_code"] is value["finalization_safe_code"] is None,
            "b2u_completion_complete_causes",
        )
    return value


def c5_command(checkpoint: JSON) -> C5Command:
    # C5 keeps its original closed checkpoint domain.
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
    if suite.key_material:
        cases = B2U_CASES if suite.b2u else B2_CASES
        profile = B2U_PROFILE if suite.b2u else B2_PROFILE
        selector_key = "b2u_selector" if suite.b2u else "b2_selector"
        selector = b2u_selector if suite.b2u else b2_selector
        validate_selector = validate_b2u_selector if suite.b2u else validate_b2_selector
        command_row = b2u_command if suite.b2u else b2_command
        require(packet.get("evidence_profile") == profile, "b2_packet_profile")
        hashes = validate_b2_sources(packet.get("source_hashes"))
        case = choice(packet.get("case_id"), suite.cases)
        if case not in cases:
            # This explicit parent adapter validates the complete fifteen-source
            # binding before invoking the unchanged v4 operation-packet validator.
            child = dict(packet)
            child["suite"] = C5_SUITE
            child["evidence_profile"] = C5_PROFILE
            child["source_hashes"] = {name: hashes[name] for name in C5_SOURCES}
            packet_suite(child)
            return suite
        mapping(
            packet,
            legacy_keys
            + ("suite", "evidence_profile", "checkpoint_id", "stage_id", selector_key),
        )
        require(
            validate_selector(packet[selector_key]) == selector(case),
            "b2_packet_selector",
        )
        reference(packet["run_id"])
        mode = choice(packet["mode"], ("case", "engine"))
        require(
            packet["peer_port"] is None and packet["fault"] is None,
            "b2_packet_no_peer_or_fault",
        )
        if mode == "case":
            require(
                all(
                    packet[key] is None
                    for key in ("command_id", "checkpoint_id", "stage_id")
                ),
                "b2_packet_initial",
            )
        else:
            row = command_row(packet["checkpoint_id"])
            require(
                row.case_id == case
                and row.command == packet["command_id"]
                and row.stage == packet["stage_id"],
                "b2_packet_command",
            )
        return suite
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
    if suite.key_material:
        envelope = mapping(raw)
        require(
            envelope.get("evidence_profile") == suite.profile, "b2_checkpoint_profile"
        )
        if suite.b2u and envelope.get("case_id") in B2U_CASES:
            return validate_b2u_checkpoint(raw)
        if suite.b2 and envelope.get("case_id") in B2_CASES:
            return validate_b2_checkpoint(raw)
        case = choice(envelope.get("case_id"), ("LC", "C5C"))
        hashes = validate_b2_sources(envelope.get("source_hashes"))
        # Validate the parent identity before the unchanged child grammar.
        child = dict(envelope)
        child["source_hashes"] = {name: hashes[name] for name in LIFECYCLE_SOURCES}
        child["evidence_profile"] = C5_PROFILE if case == "C5C" else LIFECYCLE_PROFILE
        validate_checkpoint(
            child,
            suite=C5_SUITE_CONTRACT if case == "C5C" else LIFECYCLE_SUITE_CONTRACT,
        )
        return envelope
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
        if case in (*B2_CASES, *B2U_CASES) and artifact["completeness"] == "incomplete":
            require(
                value["validity"] == "invalid"
                and value["sealed"] is False
                and artifact["check"] in ("invalid", "match")
                and artifact["format"]
                not in ("directory", "exact_readonly_mirror_link")
                and artifact["mirror_target"] is None
                and artifact["mirror_target_sha256"] is None,
                "b2_incomplete_checkpoint_artifact",
            )
            if artifact["bytes"] is not None:
                integer(artifact["bytes"])
            if artifact["sha256"] is not None:
                digest(artifact["sha256"])
                require(artifact["bytes"] is not None, "b2_incomplete_artifact_size")
            require(
                artifact["check"] != "match"
                or (artifact["exists"] is True and artifact["sha256"] is not None),
                "b2_incomplete_artifact_match",
            )
            if artifact["exists"] is False:
                require(
                    all(
                        artifact[key] is None
                        for key in (
                            "bytes",
                            "sha256",
                            "copy_path",
                            "copy_sha256",
                        )
                    ),
                    "b2_unobserved_artifact_bytes",
                )
            if artifact["copy_path"] is None:
                require(artifact["copy_sha256"] is None, "b2_unobserved_copy_hash")
            else:
                require(
                    artifact["exists"] is True
                    and artifact["copy_path"]
                    == "checkpoints/"
                    + checkpoint
                    + "/outputs/"
                    + original.removeprefix(case + "/outputs/"),
                    "b2_incomplete_copy_owner",
                )
                if artifact["copy_sha256"] is not None:
                    digest(artifact["copy_sha256"])
            continue
        allowed_checks = (
            ("clear", "absent", "match")
            if value["omission"] == "fail"
            or (
                case in (*C5_CASES, *B2_CASES, *B2U_CASES)
                and value["validity"] == "invalid"
            )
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


def validate_b2_checkpoint(raw: JSON) -> Record:
    """Keep the original B2 boundary vocabulary closed."""
    return _validate_key_material_checkpoint(raw, B2_SUITE_CONTRACT)


def validate_b2u_checkpoint(raw: JSON) -> Record:
    """Validate configured removal with its own closed command and epoch map."""
    return _validate_key_material_checkpoint(raw, B2U_SUITE_CONTRACT)


def _validate_key_material_checkpoint(raw: JSON, suite: SuiteContract) -> Record:
    require(suite in (B2_SUITE_CONTRACT, B2U_SUITE_CONTRACT), "key_material_suite")
    cases = B2U_CASES if suite.b2u else B2_CASES
    checkpoint_ids = B2U_CHECKPOINT_IDS if suite.b2u else B2_CHECKPOINT_IDS
    command_at = b2u_command if suite.b2u else b2_command
    selector_at = b2u_selector if suite.b2u else b2_selector
    response_binding = (
        validate_b2u_response_binding if suite.b2u else validate_b2_response_binding
    )
    input_binding = (
        validate_b2u_input_binding if suite.b2u else validate_b2_input_binding
    )
    service_binding = validate_b2u_service if suite.b2u else validate_b2_service
    command_cap = b2u_command_cap if suite.b2u else b2_command_cap
    command_windows = B2U_WINDOWS if suite.b2u else B2_WINDOWS
    value = mapping(
        raw,
        CHECKPOINT_KEYS
        + (
            "stage_id",
            "b2_selector",
            "response_observations",
            "operation_result",
            "completion_state",
            "admissibility",
            "control_result",
            "proof_result",
            "finding_manifest_refs",
            "primary_safe_code",
            "finalization_safe_code",
        ),
    )
    case = choice(value["case_id"], cases)
    checkpoints = tuple(
        name
        for name in checkpoint_ids
        if (B2U_CHECKPOINT_CASES[name] == case if suite.b2u else name.startswith(case))
    )
    checkpoint = choice(value["checkpoint_id"], checkpoints)
    initial = checkpoint == case + "0"
    row = None if initial else command_at(checkpoint)
    stage = "initial" if row is None else row.stage
    require(
        value["schema"] == ("b2u_checkpoint_v1" if suite.b2u else "b2_checkpoint_v1")
        and value["evidence_profile"] == suite.profile
        and value["stage_id"] == stage
        and value["b2_selector"] == selector_at(case),
        "b2_checkpoint_identity",
    )
    if suite.b2u:
        validate_b2u_selector(value["b2_selector"])
    else:
        validate_b2_selector(value["b2_selector"])
    reference(value["run_id"])
    sources = validate_b2_sources(value["source_hashes"])
    require(
        value["bundle_manifest_sha256"] == QUALIFIED_BUNDLE_HASH
        and mapping(value["fixture_hashes"], B2_FIXTURES)
        == {name: sources[name] for name in B2_FIXTURES},
        "b2_checkpoint_provenance",
    )
    if initial:
        require(value["predecessor_manifest_sha256"] is None, "b2_initial_predecessor")
    else:
        digest(value["predecessor_manifest_sha256"])
    validity = choice(value["validity"], ("valid", "invalid"))
    operation = choice(value["operation_result"], ("expected", "unexpected", "blocked"))
    omission = choice(value["omission"], ("pass", "fail", "blocked"))
    admissibility = choice(
        value["admissibility"], ("candidate_admissible", "forbidden", "blocked")
    )
    control = choice(
        value["control_result"], ("pass", "fail", "blocked", "not_applicable")
    )
    proof = choice(
        value["proof_result"],
        (
            "normal_complete",
            "hazard_control_complete",
            "valid_fail",
            "invalid",
            "not_started",
        ),
    )
    completion = choice(value["completion_state"], ("complete", "stopped"))
    require(type(value["sealed"]) is bool, "b2_checkpoint_seal_type")
    b2_safe_codes(value)
    hazard = case in (B2U_HAZARD_CASES if suite.b2u else B2_HAZARD_CASES)
    require(not hazard or omission != "pass", "b2_checkpoint_hazard_pass")
    complete = validity == "valid" and operation == "expected"
    if complete:
        require(
            value["sealed"] is True
            and completion == "complete"
            and value["primary_safe_code"] is None
            and value["finalization_safe_code"] is None,
            "b2_checkpoint_complete",
        )
        if hazard:
            injected = checkpoints.index(checkpoint) >= checkpoints.index(
                case + "_B_06"
                if suite.b2u
                else "B2S_N_01"
                if case == "B2S"
                else "B2H_B_06"
            )
            require(
                omission == "fail"
                and admissibility == "forbidden"
                and control == ("pass" if injected else "blocked")
                and proof == ("hazard_control_complete" if injected else "not_started"),
                "b2_checkpoint_hazard_control",
            )
        else:
            require(
                omission == "pass"
                and admissibility == "candidate_admissible"
                and control == "not_applicable"
                and proof == "normal_complete",
                "b2_checkpoint_normal_result",
            )
    elif validity == "invalid":
        disposition = (
            operation in ("blocked", "unexpected")
            and omission in ("blocked", "fail")
            and admissibility == ("forbidden" if hazard else "blocked")
            and control == "blocked"
            and (
                value["primary_safe_code"] is not None
                or value["finalization_safe_code"] is not None
            )
            if suite.b2u
            else operation == omission == admissibility == control == "blocked"
        )
        require(
            disposition
            and proof == "invalid"
            and completion == "stopped"
            and value["sealed"] is False,
            "b2_checkpoint_invalid_result",
        )
    else:
        require(
            operation == "unexpected"
            and omission == "fail"
            and admissibility
            == ("blocked" if suite.b2u and not hazard else "forbidden")
            and control == ("fail" if hazard else "not_applicable")
            and proof == "valid_fail"
            and completion == "stopped"
            and value["sealed"] is True,
            "b2_checkpoint_negative_result",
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
            require(validity == "invalid", "b2_checkpoint_required_binding")
            missing.append(field)
        elif field == "input_binding":
            binding = input_binding(value[field], case)
            require(binding["source_hashes"] == sources, "b2_checkpoint_input_sources")
            if suite.b2u:
                require(
                    binding["input_epoch"] == b2u_epoch(checkpoint),
                    "b2u_checkpoint_input_epoch",
                )
        elif field in ("starting_state", "ending_state"):
            if suite.b2u:
                # State refs retain the existing case-bound checkpoint grammar.
                validate_b2u_state_binding(value[field], case, incomplete=not complete)
            else:
                validate_b2_state_binding(value[field], case)
        else:
            service_binding(value[field])
    for state_field, service_field in (
        ("starting_state", "service_before"),
        ("ending_state", "service_after"),
    ):
        state_value, service_value = value[state_field], value[service_field]
        if state_value is not None and service_value is not None:
            require(
                mapping(state_value)["service_revision"]
                == mapping(service_value)["revision"],
                "b2_checkpoint_state_service_revision",
            )
    if suite.b2u and complete:
        position = checkpoints.index(checkpoint)
        creation = checkpoints.index(case + "_B_08")
        removal = checkpoints.index(case + "_U_03")
        for field, inclusive in (("service_before", False), ("service_after", True)):
            revision = sum(
                effects
                for boundary, effects in ((creation, 1), (removal, 2))
                if position > boundary or (inclusive and position == boundary)
            )
            require(
                mapping(value[field])["revision"] == revision,
                "b2u_checkpoint_exact_service_revision",
            )
    commands = sequence(value["commands"])
    responses = sequence(value["response_observations"])
    if initial:
        require(not commands and not responses, "b2_initial_command_response")
        if validity == "valid":
            require(
                mapping(value["starting_state"])["state_ref"] is None
                and value["starting_state"] == value["ending_state"]
                and mapping(value["service_before"])["exists"] is False
                and value["service_before"] == value["service_after"],
                "b2_initial_binding",
            )
    else:
        assert row is not None
        require(len(commands) == 1, "b2_checkpoint_command_count")
        pair = mapping(commands[0], ("expected", "actual"))
        validate_exit(pair["expected"])
        if suite.b2u:
            unknown = validate_b2_actual_exit(
                pair["actual"],
                incomplete=validity == "invalid"
                and completion == "stopped"
                and operation == "blocked"
                and value["primary_safe_code"] is not None,
            )
            if unknown:
                missing.append("actual_exit")
        else:
            validate_exit(pair["actual"])
        actual = mapping(pair["actual"])
        require(
            encode(pair["expected"]) == encode(b2_expected_exit(row))
            and actual["command_id"] == checkpoint,
            "b2_checkpoint_command_identity",
        )
        if actual["not_started"]:
            require(validity == "invalid", "b2_checkpoint_unobserved_exit")
            missing.append("actual_exit")
        if complete:
            require(
                encode(actual) == encode(pair["expected"]), "b2_checkpoint_command_exit"
            )
        expected_responses = len(command_windows.get(checkpoint, ()))
        require(
            len(responses) <= expected_responses
            and (not complete or len(responses) == expected_responses),
            "b2_checkpoint_response_count",
        )
        for ordinal, response in enumerate(responses, 1):
            observed = response_binding(response)
            require(
                observed["command_id"] == checkpoint
                and observed["request_ordinal"] == ordinal,
                "b2_checkpoint_response_identity",
            )
    provider_ran = checkpoints.index(checkpoint) >= checkpoints.index(case + "_B_04")
    counts, uncertainty = b2_count_evidence(
        value["counts"],
        provider_ran,
        validity,
        checkpoint,
    )
    if counts is not None:
        if initial and validity == "valid":
            require(all(count == 0 for count in counts.values()), "b2_initial_counts")
        if row is not None:
            cap = command_cap(checkpoint)
            for field in BUDGET_FIELDS:
                if field != "plugin_connections":
                    require(
                        validity == "invalid" or integer(counts[field]) <= cap[field],
                        "b2_checkpoint_command_cap",
                    )
            require(
                integer(counts["completed"])
                <= integer(counts["admitted"])
                <= integer(counts["received"]),
                "b2_checkpoint_counter_order",
            )
            if complete:
                http = len(command_windows.get(checkpoint, ()))
                effect = (
                    2
                    if suite.b2u and row.stage == "U" and row.command == "apply"
                    else 1
                    if row.stage == "B" and row.command == "apply"
                    else 0
                )
                require(
                    counts["received"]
                    == counts["admitted"]
                    == counts["completed"]
                    == http
                    and counts["effects"] == effect
                    and all(
                        counts[field] == 0
                        for field in (
                            "reconciliations",
                            "additional_received",
                            "token_posts_received",
                            "redirects_emitted",
                            "tls_failures",
                        )
                    ),
                    "b2_checkpoint_graph",
                )
    windows = sequence(value["producer_windows"])
    owners = [mapping(window).get("producer_id") for window in windows]
    require(
        owners == [owner for owner in PRODUCERS if owner in owners],
        "b2_checkpoint_producer_order",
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
        require(validity == "invalid", "b2_checkpoint_incomplete_producers")
        missing.append("producer_windows")
    artifacts = sequence(value["artifacts"])
    if artifacts:
        _checkpoint_artifacts(value, case, checkpoint)
        if any(
            mapping(artifact)["completeness"] == "incomplete" for artifact in artifacts
        ):
            missing.append("artifacts")
    else:
        require(validity == "invalid", "b2_checkpoint_artifacts_missing")
        missing.append("artifacts")
    references = b2_refs(value["finding_manifest_refs"])
    expected_references = (
        [] if initial else ["checkpoints/" + checkpoint + "/findings.json"]
    )
    require(
        references == expected_references[: len(references)]
        and len(references) <= len(expected_references)
        and (validity != "valid" or references == expected_references),
        "b2_checkpoint_finding_references",
    )
    if not initial and not references:
        missing.append("finding_manifest_refs")
    uncertainty.extend(
        {
            "field": field,
            "scope": checkpoint,
            "reason": "required_evidence_unavailable",
        }
        for field in missing
    )
    require(
        encode(value["uncertainty"]) == encode(uncertainty), "b2_checkpoint_uncertainty"
    )
    return value


def validate_c5_checkpoint(raw: JSON) -> Record:
    """Retain C5's finite success, negative and incomplete evidence states."""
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


def validate_c5_result(
    raw: JSON, case: str, stage: str | None = None, *, b2: bool = False
) -> Record:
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
        unknown = validate_b2_actual_exit(
            raw_exit,
            incomplete=b2
            and case == "C5C"
            and value["validity"] == "invalid"
            and value["operation_result"] == "blocked"
            and value["completion_state"] == "stopped"
            and value["artifact_completeness"] == "incomplete",
        )
        outcome = mapping(raw_exit)
        require(outcome["command_id"] == row.checkpoint, "c5_result_command_identity")
        if outcome["not_started"]:
            unstarted_seen = True
        else:
            require(not unstarted_seen, "c5_result_command_prefix")
            started.append(row.checkpoint)
            unstarted_seen = unknown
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
        validate_c5_result(item, case, stage_name, b2=b2)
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
def require_native_provider() -> None:
    require(PROVIDER_VERSION != "1.56.0", "native_provider_archived")


def check_environment(environment: dict[str, str]) -> None:
    """Check ambient authority and native admission before opening the evidence."""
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
    require_native_provider()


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
    if suite.lifecycle and not suite.key_material:
        result.update(
            {
                "suite": suite.suite,
                "evidence_profile": suite.profile,
                "contract_blob": suite.contract_blob,
            }
        )
    return result


def b2_final_inventory(
    evidence: Path,
    bundle: Path,
    *,
    synchronize: bool = False,
) -> Record:
    """Preserve the original B2 inventory and its retention limits."""
    return _key_material_final_inventory(
        evidence, bundle, B2_SUITE_CONTRACT, synchronize=synchronize
    )


def b2u_final_inventory(
    evidence: Path,
    bundle: Path,
    *,
    deadline: float,
    synchronize: bool = False,
) -> Record:
    """Bind the new graph to the parent\'s single finalization deadline."""
    return _key_material_final_inventory(
        evidence, bundle, B2U_SUITE_CONTRACT, synchronize=synchronize, deadline=deadline
    )


def _key_material_final_inventory(
    evidence: Path,
    bundle: Path,
    suite: SuiteContract,
    *,
    synchronize: bool,
    deadline: float | None = None,
) -> Record:
    """Hash the quiescent physical set; only the final manifest excludes itself."""
    import time

    require(type(synchronize) is bool, "b2_final_sync_type")
    private_ancestors(evidence)
    require(evidence.is_dir() and not evidence.is_symlink(), "b2_final_root")
    records: Record = {}
    seen: set[tuple[int, int]] = set()
    root_device = evidence.stat().st_dev
    started = time.monotonic()
    if deadline is None:
        require(suite is B2_SUITE_CONTRACT, "b2u_final_deadline_required")
        deadline = started + 120
    require(
        type(deadline) is float
        and math.isfinite(deadline)
        and started <= deadline <= started + 120,
        "b2_final_inventory_deadline",
    )
    cases = B2U_CASES if suite.b2u else B2_CASES
    allocations = {"compatibility": 0, "outer": 0, **{case: 0 for case in cases}}
    stack = [evidence]
    while stack:
        directory = stack.pop()
        info = directory.lstat()
        require(
            stat.S_ISDIR(info.st_mode)
            and not directory.is_symlink()
            and info.st_uid == os.getuid()
            and info.st_dev == root_device
            and stat.S_IMODE(info.st_mode) == 0o700,
            "b2_final_directory_identity",
        )
        for path in sorted(directory.iterdir()):
            require(time.monotonic() <= deadline, "b2_final_inventory_deadline")
            relative = path.relative_to(evidence).as_posix()
            info = path.lstat()
            require(
                info.st_dev == root_device and info.st_uid == os.getuid(),
                "b2_final_owner_device",
            )
            if stat.S_ISLNK(info.st_mode):
                suffix = "/outputs/tfdata/providers/" + MIRROR.removeprefix("mirror/")
                require(
                    relative
                    in {case + suffix for case in ("Q1", "Q2", "LC", "C5C", *cases)}
                    and os.readlink(path) == "/toolchain/" + MIRROR,
                    "b2_final_mirror_link",
                )
                target = bundle / MIRROR
                require(
                    target.resolve(strict=True) == target and not target.is_symlink(),
                    "b2_final_mirror_target",
                )
                for member in target.rglob("*"):
                    require(
                        not member.is_symlink()
                        and not member.stat().st_mode & 0o222
                        and (member.is_dir() or member.stat().st_nlink == 1),
                        "b2_final_mirror_mutable",
                    )
                executable = target / "terraform-provider-auth0_v1.56.0"
                require(
                    sha256(executable.read_bytes())
                    == EXECUTABLE_HASHES[MIRROR + "/" + executable.name],
                    "b2_final_mirror_hash",
                )
                continue
            if stat.S_ISDIR(info.st_mode):
                stack.append(path)
                continue
            require(
                stat.S_ISREG(info.st_mode)
                and info.st_nlink == 1
                and stat.S_IMODE(info.st_mode) == 0o600
                and (info.st_dev, info.st_ino) not in seen,
                "b2_final_regular_identity",
            )
            seen.add((info.st_dev, info.st_ino))
            require(
                len(seen) <= 12000
                and info.st_size
                <= (16777216 if relative == "final-evidence.json" else 33554432),
                "b2_final_physical_limit",
            )
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                before = os.fstat(descriptor)
                require(os.path.samestat(info, before), "b2_final_open_race")
                if synchronize:
                    os.fsync(descriptor)
                hasher = hashlib.sha256()
                size = 0
                while chunk := os.read(descriptor, 1048576):
                    require(time.monotonic() <= deadline, "b2_final_inventory_deadline")
                    hasher.update(chunk)
                    size += len(chunk)
                after = os.fstat(descriptor)
                current_info = path.lstat()
                require(
                    all(
                        getattr(before, field)
                        == getattr(after, field)
                        == getattr(current_info, field)
                        for field in (
                            "st_dev",
                            "st_ino",
                            "st_size",
                            "st_mtime_ns",
                            "st_ctime_ns",
                            "st_mode",
                            "st_uid",
                            "st_nlink",
                        )
                    )
                    and size == info.st_size,
                    "b2_final_hash_race",
                )
            finally:
                os.close(descriptor)
            if relative == "final-evidence.json":
                allocations["outer"] += size
                continue
            records[relative] = {"bytes": size, "sha256": hasher.hexdigest()}
            parts = relative.split("/")
            if suite.b2u and parts[0] == "checkpoints":
                initial_owners = {
                    "initial-registry.json": "compatibility",
                    "C5C-initial-registry.json": "compatibility",
                    **{case + "-initial-registry.json": case for case in B2U_CASES},
                }
                if len(parts) == 2:
                    require(parts[1] in initial_owners, "b2u_final_checkpoint_owner")
                    owner = initial_owners[parts[1]]
                else:
                    require(
                        len(parts) > 2 and parts[1] in suite.checkpoint_ids,
                        "b2u_final_checkpoint_owner",
                    )
                    owner = B2U_CHECKPOINT_CASES.get(parts[1], "compatibility")
            else:
                owner = (
                    parts[1][:3]
                    if parts[0] == "checkpoints" and len(parts) > 1
                    else parts[0]
                )
            allocation = (
                owner
                if owner in cases
                else "outer"
                if len(parts) == 1
                else "compatibility"
            )
            allocations[allocation] += size
        if synchronize:
            sync_directory(directory)
    require(
        allocations["compatibility"] <= 805306368
        and allocations["outer"] <= 134217728
        and all(allocations[case] <= 134217728 for case in cases)
        and sum(allocations[case] for case in cases)
        <= (268435456 if suite.b2u else 671088640)
        and sum(allocations.values()) <= (1207959552 if suite.b2u else 1610612736),
        "b2_final_retention_allocation",
    )
    return records


class BudgetLedger:
    """Retain one stable lock and atomic snapshots; incomplete runs forbid admission."""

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
                    if suite.lifecycle and not suite.key_material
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
            if suite.lifecycle and not suite.key_material:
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
            if suite.c5 or suite.key_material:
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
            for digest_value in mapping(hashes, self.suite.sources).values():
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
        if self.suite.key_material:
            row.update({"completion": None, "completion_kind": "none"})
        sequence(self.value["runs"]).append(row)
        self.current = row
        self.save()  # The durable whole-suite reservation precedes every child.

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
        if case in (*B2_CASES, *B2U_CASES):
            require(
                self.suite.b2u if case in B2U_CASES else self.suite.b2,
                "b2_admission_profile",
            )
            family_commands = B2U_COMMANDS if self.suite.b2u else B2_COMMANDS
            b2_commands = tuple(row for row in family_commands if row.case_id == case)
            require(len(selected) < len(b2_commands), "b2_commands_exhausted")
            if self.suite.b2u and selected:
                require(
                    encode(selected[-1]["actual_exit"])
                    == encode(b2_expected_exit(b2_commands[len(selected) - 1])),
                    "b2u_previous_operation_failed",
                )
            b2_row = b2_commands[len(selected)]
            require(b2_row.checkpoint == checkpoint, "b2_command_admission_order")
            preceding = self.suite.checkpoint_ids.index(checkpoint)
            require(
                list(mapping(self.current["checkpoint_manifests"]))
                == list(self.suite.checkpoint_ids[:preceding]),
                "command_before_previous_snapshot",
            )
            command_id = b2_row.command
        elif case in C5_CASES:
            require(
                self.suite.c5 or (self.suite.key_material and case == "C5C"),
                "c5_admission_profile",
            )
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
        selected_groups: tuple[str, ...]
        if self.suite.key_material:
            selected_groups = (
                ("B2U" if self.suite.b2u else "B2", case)
                if case in (B2U_CASES if self.suite.b2u else B2_CASES)
                else ("compatibility", "C5C")
                if case == "C5C"
                else ("compatibility", "LC")
                if case == "LC"
                else ("compatibility", "Q")
            )
        else:
            selected_groups = (
                ("C5", case)
                if self.suite.c5 and case in C5_CASES
                else ("LC",)
                if case == "LC"
                else ("compatibility",)
            )
        if case in B2U_CASES and checkpoint is not None:
            require(self.suite.b2u, "b2u_budget_stage_profile")
            selected_groups += (case + "_" + b2u_command(checkpoint).stage,)
        elif case in B2_CASES and checkpoint is not None:
            selected_groups += (case + "_" + b2_command(checkpoint).stage,)
        elif case in C5_CASES and checkpoint is not None:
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
                B2U_CAPS[group]
                if self.suite.b2u
                else B2_CAPS[group]
                if self.suite.b2
                else C5_CAPS[group]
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
        if case in (*B2_CASES, *B2U_CASES):
            require(
                self.suite.b2u if case in B2U_CASES else self.suite.b2,
                "b2_group_profile",
            )
            cap_at = b2u_command_cap if self.suite.b2u else b2_command_cap
            limits = cap_at(string(checkpoint))
            require(
                all(integer(observed[key]) <= limits[key] for key in BUDGET_FIELDS),
                "b2u_command_budget_exceeded"
                if self.suite.b2u
                else "b2_command_budget_exceeded",
            )
        elif case in C5_CASES:
            require(
                self.suite.c5 or (self.suite.key_material and case == "C5C"),
                "c5_group_profile",
            )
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
            case + "0" for case in (*C5_CASES, *B2_CASES, *B2U_CASES)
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
            if row["case_id"] in (*B2_CASES, *B2U_CASES):
                require(
                    (self.suite.b2u if row["case_id"] in B2U_CASES else self.suite.b2)
                    and actual_exit is not None,
                    "b2_actual_exit_required",
                )
                assert actual_exit is not None
                validate_exit(actual_exit)
                require(
                    actual_exit["command_id"] == checkpoint
                    and actual_exit["not_started"] is False,
                    "b2_actual_exit_identity",
                )
                if row["actual_exit"] is not None:
                    require(
                        encode(row["actual_exit"]) == encode(actual_exit),
                        "b2_actual_exit_changed",
                    )
                observed_exit = actual_exit
            elif row["case_id"] in C5_CASES:
                require(
                    (
                        self.suite.c5
                        or (self.suite.key_material and row["case_id"] == "C5C")
                    )
                    and actual_exit is not None,
                    "c5_actual_exit_required",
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

    def quarantine(
        self, *, counts_complete: bool = False, completion: Record | None = None
    ) -> None:
        """Retain the reservation, observations and any typed B2 failure payload."""
        require(type(counts_complete) is bool, "quarantine_counts_type")
        require(
            not counts_complete or self.suite.c5 or self.suite.key_material,
            "quarantine_complete_profile",
        )
        require(
            completion is None or self.suite.key_material, "quarantine_payload_profile"
        )
        if self.suite.key_material and self.current is not None:
            completion_validator = (
                validate_b2u_external_completion
                if self.suite.b2u
                else validate_b2_external_completion
            )
            if completion is None:
                completion = {
                    "schema": "b2u_completion_v1"
                    if self.suite.b2u
                    else "b2_completion_v1",
                    "grant": self.suite.grant,
                    "source_hashes": self.current["source_hashes"],
                    "status": "quarantined",
                    "completion_kind": "none",
                    "observed": dict(self.counts) if counts_complete else None,
                    "reserved": dict(self.suite.limits),
                    "final_manifest_ref": None,
                    "final_manifest_sha256": None,
                    "primary_safe_code": None,
                    "finalization_safe_code": None,
                }
            completion_validator(completion)
            require(
                completion["status"] == "quarantined"
                and completion["source_hashes"] == self.current["source_hashes"]
                and completion["observed"]
                == (self.counts if counts_complete else None),
                "b2_quarantine_payload_binding",
            )
            previous_completion = self.current.get("completion")
            completion = dict(completion)
            if isinstance(previous_completion, dict):
                for field in ("primary_safe_code", "finalization_safe_code"):
                    if previous_completion.get(field) is not None:
                        completion[field] = previous_completion[field]
            completion_validator(completion)
            self.current.update(
                {
                    "completion": completion,
                    "completion_kind": "none",
                    "reserved": dict(self.suite.limits),
                    "final_evidence": None,
                    "conservative_consumption": {
                        field: max(
                            self.suite.limits[field], integer(self.counts[field])
                        )
                        for field in BUDGET_FIELDS
                    },
                }
            )
            if not counts_complete:
                self.current["counts_complete"] = False
                self.current["unknown_totals"] = list(BUDGET_FIELDS)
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

    def complete_b2(self, observed: Record, *, deadline: float) -> None:
        """Keep the original settlement entry point restricted to the B2 suite."""
        require(self.suite.b2, "b2_settlement_profile")
        self._complete_key_material(observed, deadline=deadline)

    def complete_b2u(self, observed: Record, *, deadline: float) -> None:
        """Settle the new proof only after its immutable evidence DAG is complete."""
        require(self.suite.b2u, "b2u_settlement_profile")
        self._complete_key_material(observed, deadline=deadline)

    def _complete_key_material(self, observed: Record, *, deadline: float) -> None:
        """Reconcile one selected proof within the parent finalization deadline."""
        import time

        require(
            type(deadline) is float
            and math.isfinite(deadline)
            and time.monotonic() <= deadline <= time.monotonic() + 120,
            "b2_settlement_deadline",
        )
        require(
            self.suite.key_material and self.current is not None,
            "b2_settlement_profile",
        )
        assert self.current is not None
        suite = self.suite
        cases = B2U_CASES if suite.b2u else B2_CASES
        commands = B2U_COMMANDS if suite.b2u else B2_COMMANDS
        checkpoints = B2U_CHECKPOINT_IDS if suite.b2u else B2_CHECKPOINT_IDS
        command_for = b2u_command if suite.b2u else b2_command
        caps = B2U_CAPS if suite.b2u else B2_CAPS
        group = "B2U" if suite.b2u else "B2"
        prefix = "b2u_" if suite.b2u else "b2_"
        current = self.current
        require(
            current["status"] == "in_flight"
            and self.value["blocked"] is False
            and current["completion"] is None
            and current["completion_kind"] == "none",
            "b2_settlement_after_quarantine",
        )
        require(
            current["observed"] == self.counts == observed,
            "b2_settlement_measured_counts",
        )
        evidence = Path(string(current["evidence_root"]))
        bundle = Path(string(current["bundle_root"]))
        run = validate_run(
            strict_json((evidence / "run.json").read_bytes()), self.suite
        )
        summary = validate_summary(
            strict_json((evidence / "summary.json").read_bytes()), self.suite
        )
        (validate_b2u_record_sizes if suite.b2u else validate_b2_record_sizes)(
            run, summary
        )
        terminal = (validate_b2u_terminal if suite.b2u else validate_b2_terminal)(
            strict_json((evidence / "terminal.json").read_bytes())
        )
        require(
            run["completion_state"] == summary["completion_state"] == "complete"
            and run["source_file_hashes"]
            == terminal["source_hashes"]
            == current["source_hashes"]
            and terminal["result"] == "proof_complete_hazards_excluded"
            and mapping(summary["grant_status"])["observed"] == observed,
            "b2_settlement_proof_disposition",
        )
        raw_manifest = (evidence / "final-evidence.json").read_bytes()
        manifest = mapping(
            strict_json(raw_manifest),
            (
                "schema",
                "source_hashes",
                "files",
                "physical_count",
                "physical_bytes",
            ),
        )
        require(
            manifest["schema"] == "b2_final_evidence_v1"
            and manifest["source_hashes"] == current["source_hashes"],
            "b2_settlement_final_manifest",
        )
        physical = (
            b2u_final_inventory(evidence, bundle, synchronize=True, deadline=deadline)
            if suite.b2u
            else b2_final_inventory(evidence, bundle, synchronize=True)
        )
        require(
            encode(manifest["files"]) == encode(physical)
            and integer(manifest["physical_count"]) == len(physical)
            and integer(manifest["physical_bytes"])
            == sum(integer(mapping(row)["bytes"]) for row in physical.values()),
            "b2_settlement_physical_inventory",
        )
        require(
            terminal["run_sha256"] == mapping(physical["run.json"])["sha256"]
            and terminal["summary_sha256"]
            == mapping(physical["summary.json"])["sha256"]
            and (evidence / "final-evidence.json").read_bytes() == raw_manifest,
            "b2_settlement_terminal_hash_order",
        )
        admissions = [
            mapping(row) for row in sequence(current["checkpoint_admissions"])
        ]
        expected = (
            "Q0_probe",
            *(case + "_" + command for case in ("Q2", "Q1") for command in COMMAND_IDS),
            *(row.checkpoint for row in LIFECYCLE_COMMANDS),
            *(row.checkpoint for row in C5_COMMANDS if row.case_id == "C5C"),
            *(row.checkpoint for row in commands),
        )
        admitted = [string(row["checkpoint_id"]) for row in admissions]
        conditional = ("Q2_show_state", "Q2_output")
        require(
            len(admitted) == len(set(admitted))
            and tuple(admitted)
            in (
                expected,
                tuple(name for name in expected if name not in conditional),
            )
            and all(
                row["status"] == "complete" and row["actual_exit"] is not None
                for row in admissions
            ),
            "b2_settlement_command_graph",
        )
        groups = mapping(current["group_observed"], self.suite.groups)
        for field in BUDGET_FIELDS:
            require(
                sum(integer(mapping(row["observed"])[field]) for row in admissions)
                == integer(observed[field])
                and integer(mapping(groups["compatibility"])[field])
                + integer(mapping(groups[group])[field])
                == integer(observed[field]),
                "b2_settlement_counted_once",
            )
        families = (
            ("compatibility", ("Q", "LC", "C5C")),
            ("LC", LIFECYCLE_STAGES),
            ("C5C", tuple("C5C_" + stage for stage in C5_STAGES)),
            (group, cases),
            *(
                (
                    case,
                    tuple(
                        case + "_" + stage
                        for stage in (B2U_STAGES if suite.b2u else B2_STAGES[case])
                    ),
                )
                for case in cases
            ),
        )
        for parent, children in families:
            for field in BUDGET_FIELDS:
                require(
                    integer(mapping(groups[parent])[field])
                    == sum(
                        integer(mapping(groups[child])[field]) for child in children
                    ),
                    "b2_settlement_group_reconciliation",
                )
        for group, limits in caps.items():
            require(
                all(
                    integer(mapping(groups[group])[field]) <= maximum
                    for field, maximum in zip(BUDGET_FIELDS, limits, strict=True)
                ),
                "b2_settlement_group_cap",
            )
        manifests = mapping(current["checkpoint_manifests"], self.suite.checkpoint_ids)
        outer = {
            **mapping(run["checkpoint_manifests"]),
            **mapping(run["compatibility_c5_checkpoint_manifests"]),
            **mapping(run[prefix + "checkpoint_manifests"]),
        }
        require(outer == manifests, "b2_settlement_checkpoint_map")
        for checkpoint in self.suite.checkpoint_ids:
            name = "checkpoints/" + checkpoint + "/manifest.json"
            record = validate_checkpoint(
                strict_json((evidence / name).read_bytes()), suite=self.suite
            )
            require(
                mapping(physical[name])["sha256"] == manifests[checkpoint]
                and record["run_id"] == current["run"]
                and record["source_hashes"] == current["source_hashes"]
                and record["validity"] == "valid"
                and record["sealed"] is True,
                "b2_settlement_checkpoint_identity",
            )
            if checkpoint in checkpoints:
                require(
                    record["operation_result"] == "expected"
                    and record["completion_state"] == "complete",
                    "b2_settlement_operation",
                )
                if checkpoint not in {case + "0" for case in cases}:
                    admission = next(
                        row for row in admissions if row["checkpoint_id"] == checkpoint
                    )
                    require(
                        encode(admission["actual_exit"])
                        == encode(b2_expected_exit(command_for(checkpoint))),
                        "b2_settlement_actual_exit",
                    )
                    finding = (
                        validate_b2u_finding_manifest
                        if suite.b2u
                        else validate_b2_finding_manifest
                    )(
                        strict_json(
                            (
                                evidence / "checkpoints" / checkpoint / "findings.json"
                            ).read_bytes()
                        )
                    )
                    require(
                        finding["source_hashes"] == current["source_hashes"]
                        and finding["originals_manifest_sha256"]
                        == manifests[checkpoint]
                        and finding["complete"] is True,
                        "b2_settlement_finding_binding",
                    )
            else:
                require(
                    record["omission"] == "pass", "b2_settlement_compatibility_omission"
                )
        termination_cases = (*C5_TERMINATION_CASES[:10], "C5C", *cases)
        for case in termination_cases:
            name = case + "/outer-lifetime.json"
            lifetime = mapping(strict_json((evidence / name).read_bytes()))
            require(
                name in physical
                and lifetime.get("all_owned_dead") is True
                and lifetime.get("reap_complete") is True
                and lifetime.get("namespace_identified") is True,
                "b2_settlement_owned_termination",
            )
        completion = (
            validate_b2u_external_completion
            if suite.b2u
            else validate_b2_external_completion
        )(
            {
                "schema": prefix + "completion_v1",
                "grant": self.suite.grant,
                "source_hashes": current["source_hashes"],
                "status": "verified_complete",
                "completion_kind": "hazards_excluded",
                "observed": observed,
                "reserved": dict(self.suite.limits),
                "final_manifest_ref": "final-evidence.json",
                "final_manifest_sha256": sha256(raw_manifest),
                "primary_safe_code": None,
                "finalization_safe_code": None,
            }
        )
        require(time.monotonic() <= deadline, "b2_settlement_deadline")
        retained = dict(mapping(current["conservative_consumption"]))
        current.update(
            {
                "status": "verified_complete",
                "counts_complete": True,
                "unknown_totals": [],
                "reserved": {field: 0 for field in BUDGET_FIELDS},
                "conservative_consumption": dict(observed),
                "final_evidence": {
                    name: mapping(row)["sha256"] for name, row in physical.items()
                },
                "completion": completion,
                "completion_kind": "hazards_excluded",
            }
        )
        try:
            self.save()
            if suite.b2u:
                descriptor = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW)
                with os.fdopen(descriptor, "rb") as stream:
                    before_read = os.fstat(stream.fileno())
                    require(
                        stat.S_ISREG(before_read.st_mode)
                        and before_read.st_nlink == 1
                        and before_read.st_uid == os.getuid()
                        and stat.S_IMODE(before_read.st_mode) == 0o600
                        and before_read.st_size <= 16777216,
                        "b2u_settlement_readback_identity",
                    )
                    settled_raw = stream.read(16777217)
                    after_read = os.fstat(stream.fileno())
                require(
                    len(settled_raw) == before_read.st_size == after_read.st_size
                    and before_read.st_mtime_ns == after_read.st_mtime_ns
                    and before_read.st_ctime_ns == after_read.st_ctime_ns
                    and os.path.samestat(after_read, self.path.lstat())
                    and settled_raw == encode(self.value)
                    and encode(strict_json(settled_raw)) == settled_raw
                    and time.monotonic() <= deadline,
                    "b2u_settlement_readback",
                )
                validate_b2u_external_completion(
                    mapping(sequence(mapping(strict_json(settled_raw))["runs"])[0])[
                        "completion"
                    ]
                )
        except BaseException:
            current.update(
                {
                    "status": "quarantined",
                    "counts_complete": False,
                    "unknown_totals": list(BUDGET_FIELDS),
                    "reserved": dict(self.suite.limits),
                    "conservative_consumption": retained,
                    "final_evidence": None,
                    "completion": None,
                    "completion_kind": "none",
                }
            )
            self.value["blocked"] = True
            try:
                self.quarantine()
            except (OSError, Invalid):
                pass
            raise

    def complete(
        self,
        observed: Record,
    ) -> None:
        require(
            not self.suite.key_material,
            "b2u_requires_complete_b2u"
            if self.suite.b2u
            else "b2_requires_complete_b2",
        )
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
    """Validate the closed physical tree and the profile's exact source map."""
    private_ancestors(root)
    require(
        root.name == "auth0_synthetic_proof" and root.parent.name == "infrastructure",
        "fixed_source_owner",
    )
    paths = list(root.rglob("*"))
    require(not any(path.is_symlink() for path in paths), "source_symlink")
    actual = {path.relative_to(root).as_posix() for path in paths if path.is_file()}
    selected = suite.sources
    require(
        actual == set(B2_SOURCES)
        or (not suite.key_material and actual == set(LIFECYCLE_SOURCES))
        or (not suite.lifecycle and actual == set(SOURCE_FILES)),
        "source_scope",
    )
    fixture_pins = {
        "cases/fresh_basic/main.tf": "733efbd1b59baa3a224e7e1787684bf403d2e6364630b3baef2e21e0693f15ff",
        "cases/credential_lifecycle/main.tf": "5db2e4013379b298a2a82d1bd7c6ee8092d0f305afe7b0209a5e4f4686314d52",
        **{
            name: "43a9edcfae55a7061ac2c37ceb4102a117d00c65f93c2c9f58d486c8722d9fa8"
            for name in (
                "cases/fresh_basic/.terraform.lock.hcl",
                LIFECYCLE_FIXTURES[1],
                B2_FIXTURES[1],
            )
        },
    }
    result: Record = {}
    for name in sorted(actual):
        path = root / name
        info = path.lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1
            and info.st_uid == os.getuid()
            and not info.st_mode & 0o022,
            "source_ownership",
        )
        value = sha256(path.read_bytes())
        if actual == set(B2_SOURCES) and name in fixture_pins:
            require(value == fixture_pins[name], "source_fixed_fixture_identity")
        if name in selected:
            result[name] = value
    return result


def validate_event(value: JSON, suite: SuiteContract = LEGACY_CONTRACT) -> Record:
    if suite.b2u:
        return validate_b2u_event(value)
    if suite.b2:
        return validate_b2_event(value)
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


def validate_b2_actual_exit(value: JSON, *, incomplete: bool) -> bool:
    """Return whether an invalid B2 result retains an admitted, unobserved exit."""
    record = mapping(value, ("command_id", "exit", "signal", "not_started"))
    reference(record["command_id"])
    unknown = (
        record["not_started"] is False
        and record["exit"] is None
        and record["signal"] is None
    )
    if unknown:
        require(incomplete is True, "b2_unknown_exit_requires_incomplete")
    else:
        validate_exit(record)
    return unknown


def b2_admitted_exit(command: str, actual: JSON) -> Record:
    """Project a durable admission without inventing its missing terminal status."""
    reference(command)
    if actual is None:
        return {
            "command_id": command,
            "exit": None,
            "signal": None,
            "not_started": False,
        }
    validate_exit(actual)
    record = mapping(actual)
    require(
        record["command_id"] == command and record["not_started"] is False,
        "b2_admitted_exit_identity",
    )
    return record


def validate_summary(value: JSON, suite: SuiteContract = LEGACY_CONTRACT) -> Record:
    SUMMARY_SCHEMA, PROFILE = suite.summary_schema, suite.profile
    SUITE, BASELINE = suite.suite, suite.baseline
    CASE_IDS = (
        LIFECYCLE_SUITE_CONTRACT.cases
        if suite.c5 or suite.key_material
        else suite.cases
    )
    key_cases = B2U_CASES if suite.b2u else B2_CASES
    key_commands = B2U_COMMANDS if suite.b2u else B2_COMMANDS
    key_command = b2u_command if suite.b2u else b2_command
    key_result = validate_b2u_case_result if suite.b2u else validate_b2_case_result
    key_prefix = "b2u_" if suite.b2u else "b2_"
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
        + (("c5_results", "completion_state", "terminal_ref") if suite.c5 else ())
        + (
            (
                "compatibility_c5",
                key_prefix + "results",
                "completion_state",
                "terminal_ref",
                "proof_completion",
                "operation_admissibility",
                "primary_safe_code",
                "finalization_safe_code",
                "finding_manifest_refs",
            )
            if suite.key_material
            else ()
        ),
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
    b2_results: list[Record] = []
    complete = True
    if suite.key_material:
        complete = (
            choice(summary["completion_state"], ("complete", "stopped")) == "complete"
        )
        require(
            summary["terminal_ref"] == "terminal.json"
            and summary["proof_completion"]
            == ("complete" if complete else "incomplete")
            and summary["operation_admissibility"]
            == ("exclusions_required" if complete else "blocked"),
            "b2_summary_disposition",
        )
        b2_safe_codes(summary)
        require(
            not complete
            or summary["primary_safe_code"]
            is summary["finalization_safe_code"]
            is None,
            "b2_summary_complete_causes",
        )
        compatibility = validate_c5_result(summary["compatibility_c5"], "C5C", b2=True)
        c5_results = [compatibility]
        stopped = compatibility["completion_state"] != "complete"
        require(not complete or not stopped, "b2_summary_compatibility_complete")
        selected_results = sequence(summary[key_prefix + "results"])
        require(len(selected_results) == len(key_cases), "b2_summary_case_inventory")
        expected_refs: list[str] = []
        unverified_final_scan = False
        for case_name, raw_result in zip(key_cases, selected_results, strict=True):
            b2_result = key_result(raw_result, case_name)
            require(
                not unverified_final_scan
                or b2_result["validity"] in ("invalid", "not_started"),
                "b2_summary_unverified_case_suffix",
            )
            require(
                not stopped or b2_result["validity"] == "not_started",
                "b2_summary_case_prefix",
            )
            result_complete = b2_result["proof_result"] in (
                "normal_complete",
                "hazard_control_complete",
            )
            require(not complete or result_complete, "b2_summary_required_case")
            # G17AD 8.1: a complete negative discovered by the final scan
            # preserves the already executed graph. An operation-time failure
            # still requires every later case to remain unstarted.
            result_stages = [mapping(item) for item in sequence(b2_result["stages"])]
            late_negative = (
                b2_result["proof_result"] == "valid_fail"
                and b2_result["primary_safe_code"]
                == summary["primary_safe_code"]
                == "canonical_lifecycle_forbidden_persistence"
                and b2_result["finalization_safe_code"]
                is summary["finalization_safe_code"]
                is None
                and all(
                    stage["validity"] == "valid"
                    and encode(stage["actual_exits"]) == encode(stage["expected_exits"])
                    and len(sequence(stage["checkpoint_refs"]))
                    == (11 if stage["stage_id"] == "B" else 5)
                    and all(
                        mapping(ref)["complete"] is True
                        for ref in sequence(stage["checkpoint_refs"])
                    )
                    and stage["operation_result"]
                    == ("unexpected" if stage is result_stages[-1] else "expected")
                    and stage["primary_safe_code"]
                    == (
                        "canonical_lifecycle_forbidden_persistence"
                        if stage is result_stages[-1]
                        else None
                    )
                    for stage in result_stages
                )
            )
            late_unverified = (
                not complete
                and b2_result["validity"] == "invalid"
                and b2_result["primary_safe_code"] is None
                and b2_result["finalization_safe_code"]
                == summary["finalization_safe_code"]
                and (
                    summary["primary_safe_code"] is None
                    if suite.b2u
                    else summary["finalization_safe_code"]
                    == summary["primary_safe_code"]
                )
                and summary["finalization_safe_code"] is not None
                and any(
                    mapping(ref)["complete"] is False
                    for stage in result_stages
                    for ref in sequence(stage["checkpoint_refs"])
                )
                and all(
                    stage["primary_safe_code"] is None
                    and encode(stage["actual_exits"]) == encode(stage["expected_exits"])
                    and len(sequence(stage["checkpoint_refs"]))
                    == (11 if stage["stage_id"] == "B" else 5)
                    and all(
                        stage[field] is not None
                        for field in ("input_binding", "before_state", "after_state")
                    )
                    and (
                        stage["validity"] == "valid"
                        and stage["operation_result"] == "expected"
                        and stage["finalization_safe_code"] is None
                        or stage["validity"] == "invalid"
                        and stage["operation_result"] == "blocked"
                        and stage["finalization_safe_code"]
                        == summary["finalization_safe_code"]
                    )
                    for stage in result_stages
                )
            )
            unverified_final_scan |= late_unverified
            stopped |= not result_complete and not late_negative and not late_unverified
            b2_results.append(b2_result)
            for raw_stage in sequence(b2_result["stages"]):
                expected_refs.extend(b2_refs(mapping(raw_stage)["finding_refs"]))
        finding_refs = b2_refs(summary["finding_manifest_refs"])
        require(finding_refs == expected_refs, "b2_summary_finding_reconciliation")
        require(
            not complete
            or finding_refs
            == [
                "checkpoints/" + row.checkpoint + "/findings.json"
                for row in key_commands
            ],
            "b2_summary_complete_finding_inventory",
        )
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
                require(
                    amount <= suite.limits[key]
                    or (suite.key_material and not complete),
                    "summary_grant_budget",
                )
                if name == "reserved" or (
                    name == "conservative_consumption"
                    and (not suite.key_material or complete)
                ):
                    require(
                        amount == suite.limits[key], "summary_unsettled_reservation"
                    )
                elif name == "conservative_consumption":
                    require(
                        amount
                        == max(
                            suite.limits[key],
                            integer(mapping(grant_status["observed"])[key]),
                        ),
                        "b2_summary_conservative_consumption",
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
        if (suite.c5 or suite.key_material) and case["observation"] is None:
            require(
                not complete
                and case["validity"] == "invalid"
                and case["omission"] == "blocked"
                and case["artifact_completeness"] in ("incomplete", "not_started"),
                "c5_compatibility_missing_observation",
            )
            for field in ("expected_exit", "actual_exit"):
                suffix = False
                for outcome in sequence(case[field]):
                    unknown = validate_b2_actual_exit(
                        outcome,
                        incomplete=suite.key_material
                        and field == "actual_exit"
                        and case["artifact_completeness"] == "incomplete",
                    )
                    not_started = mapping(outcome)["not_started"] is True
                    require(
                        field != "actual_exit" or not suffix or not_started,
                        "b2_compatibility_exit_prefix",
                    )
                    suffix |= unknown or not_started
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
    any_provider |= any(
        mapping(outcome)["not_started"] is False
        and (
            key_command(mapping(outcome)["command_id"]).stage != "B"
            or key_command(mapping(outcome)["command_id"]).command
            not in COMMAND_IDS[:3]
        )
        for result in b2_results
        for raw_stage in sequence(result["stages"])
        for outcome in sequence(mapping(raw_stage)["actual_exits"])
    )
    expected_uncertainty = uncertainties(any_provider, "aggregate")
    if suite.c5 or suite.key_material:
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
                ] + [
                    0
                    if result["validity"] == "not_started"
                    else None
                    if result["observed_counts"] is None
                    else mapping(result["observed_counts"])[key]
                    for result in b2_results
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
                == (56 if suite.b2u else 62 if suite.b2 else 85 if suite.c5 else 25)
                and mapping(totals["request_counts"])["effects"]
                == (17 if suite.b2u else 16 if suite.b2 else 23 if suite.c5 else 7),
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
    artifacts = sequence(summary.get("artifact_metadata"))
    if suite.key_material:
        require(len(artifacts) <= 4000, "b2_summary_artifact_rows")
        strict_json(encode(summary))
    for artifact in artifacts:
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
        incomplete_b2 = suite.key_material and item["completeness"] == "incomplete"
        if incomplete_b2:
            require(
                not complete and item["check"] in ("invalid", "match"),
                "b2_incomplete_artifact_disposition",
            )
            if item["bytes"] is not None:
                integer(item["bytes"])
            if item["sha256"] is not None:
                digest(item["sha256"])
            require(
                (
                    item["check"] != "match"
                    or (item["exists"] is True and item["sha256"] is not None)
                )
                and (item["sha256"] is None or item["bytes"] is not None)
                and (
                    item["exists"] is True
                    or (item["bytes"] is None and item["sha256"] is None)
                ),
                "b2_incomplete_artifact_observations",
            )
        elif item["exists"]:
            integer(item["bytes"])
            digest(item["sha256"])
            require(
                not suite.key_material or item["check"] in ("clear", "match"),
                "b2_complete_artifact_check",
            )
        else:
            require(
                item["bytes"] is None
                and item["sha256"] is None
                and not item["expected"],
                "missing_artifact_metadata",
            )
            require(
                not suite.key_material or item["check"] == "absent",
                "b2_absent_artifact_check",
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
    if suite.key_material:
        prefix = "b2u_" if suite.b2u else "b2_"
        caps = B2U_CAPS if suite.b2u else B2_CAPS
        cases = B2U_CASES if suite.b2u else B2_CASES
        limits.update(
            {
                "compatibility_bytes": 805306368,
                "legacy_compatibility_bytes": 536870912,
                "outer_bytes": 134217728,
                prefix + "group_seconds": 600 if suite.b2u else 1200,
                prefix + "case_seconds": 300,
                prefix + "case_bytes": 134217728,
                prefix + "group_bytes": 268435456 if suite.b2u else 671088640,
                prefix + "snapshot_bytes": 67108864,
                prefix + "snapshot_entries": 128,
                "scan_stage_seconds": 120,
                "final_canonical_and_terminal_scan_seconds": 120,
                prefix + "summary_artifact_rows": 4000,
                prefix + "nonartifact_nodes": 20000,
                prefix + "whole_record_nodes": 88000,
            }
        )
        if suite.b2u:
            limits["suite_seconds"] = 2400
            limits["suite_bytes"] = 1207959552
        result.update(
            {
                "Q": dict(zip(BUDGET_FIELDS, caps["Q"], strict=True)),
                "compatibility": dict(
                    zip(BUDGET_FIELDS, caps["compatibility"], strict=True)
                ),
                "C5C": dict(zip(BUDGET_FIELDS, caps["C5C"], strict=True)),
                "c5c_stages": {
                    stage: dict(zip(BUDGET_FIELDS, caps["C5C_" + stage], strict=True))
                    for stage in C5_STAGES
                },
                # The frozen transform renames leading b2_ keys only.
                "B2": dict(
                    zip(BUDGET_FIELDS, caps["B2U" if suite.b2u else "B2"], strict=True)
                ),
                prefix + "cases": {
                    case: dict(zip(BUDGET_FIELDS, caps[case], strict=True))
                    for case in cases
                },
                prefix + "stages": {
                    case + "_" + stage: dict(
                        zip(BUDGET_FIELDS, caps[case + "_" + stage], strict=True)
                    )
                    for case in cases
                    for stage in (B2U_STAGES if suite.b2u else B2_STAGES[case])
                },
            }
        )
    return result


def validate_b2_record_sizes(run_value: JSON, summary_value: JSON) -> dict[str, int]:
    """Preserve the original B2 record model and measured node limits."""
    return _validate_key_material_record_sizes(
        run_value, summary_value, B2_SUITE_CONTRACT
    )


def validate_b2u_record_sizes(run_value: JSON, summary_value: JSON) -> dict[str, int]:
    """Reparse the new records without projecting away any retained node."""
    return _validate_key_material_record_sizes(
        run_value, summary_value, B2U_SUITE_CONTRACT
    )


def _validate_key_material_record_sizes(
    run_value: JSON,
    summary_value: JSON,
    suite: SuiteContract,
) -> dict[str, int]:
    """Enforce the same frozen combined metadata margin on actual records."""
    run = validate_run(strict_json(encode(run_value)), suite)
    summary = validate_summary(strict_json(encode(summary_value)), suite)

    def nodes(value: JSON) -> int:
        pending = [value]
        total = 0
        while pending:
            item = pending.pop()
            total += 1
            if isinstance(item, dict):
                pending.extend(item.keys())
                pending.extend(item.values())
            elif isinstance(item, list):
                pending.extend(item)
        return total

    run_nodes = nodes(run)
    summary_nodes = nodes(summary)
    artifact_nodes = sum(nodes(item) for item in sequence(summary["artifact_metadata"]))
    nonartifact_nodes = run_nodes + summary_nodes - artifact_nodes
    require(nonartifact_nodes <= 20000, "b2_nonartifact_node_budget")
    require(run_nodes + summary_nodes <= 88000, "b2_combined_node_budget")
    return {
        "run_nodes": run_nodes,
        "summary_nodes": summary_nodes,
        "nonartifact_nodes": nonartifact_nodes,
        "combined_nodes": run_nodes + summary_nodes,
    }


def validate_run(value: JSON, suite: SuiteContract = LEGACY_CONTRACT) -> Record:
    """Validate the selected source-owned run without adapting whole old suites."""
    RUN_SCHEMA, PROFILE, SUITE = suite.run_schema, suite.profile, suite.suite
    BASELINE, CASE_IDS, BUDGETS = suite.baseline, suite.cases, suite_budgets(suite)
    SOURCE_FILES = suite.sources
    key_cases = B2U_CASES if suite.b2u else B2_CASES
    key_checkpoints = B2U_CHECKPOINT_IDS if suite.b2u else B2_CHECKPOINT_IDS
    key_prefix = "b2u_" if suite.b2u else "b2_"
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
        )
        + (
            (
                "compatibility_c5_checkpoint_ids",
                "compatibility_c5_checkpoint_manifests",
                key_prefix + "checkpoint_ids",
                key_prefix + "checkpoint_manifests",
                "case_endpoints",
                "completion_state",
                "terminal_ref",
                "proof_completion",
                "operation_admissibility",
                "primary_safe_code",
                "finalization_safe_code",
            )
            if suite.key_material
            else ()
        ),
    )
    complete = True
    endpoints: list[JSON] = [run["endpoint"]]
    if suite.key_material:
        complete = (
            choice(run["completion_state"], ("complete", "stopped")) == "complete"
        )
        require(
            run["terminal_ref"] == "terminal.json"
            and run["proof_completion"] == ("complete" if complete else "incomplete")
            and run["operation_admissibility"]
            == ("exclusions_required" if complete else "blocked"),
            "b2_run_disposition",
        )
        b2_safe_codes(run)
        require(
            not complete
            or run["primary_safe_code"] is run["finalization_safe_code"] is None,
            "b2_run_complete_causes",
        )
        selected_endpoints = mapping(run["case_endpoints"])
        selected_cases = ("C5C", *key_cases)
        require(
            set(selected_endpoints) == set(selected_cases[: len(selected_endpoints)])
            and (not complete or set(selected_endpoints) == set(selected_cases)),
            "b2_run_endpoint_prefix",
        )
        endpoints.extend(selected_endpoints.values())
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
        if suite.key_material:
            require(
                run["compatibility_c5_checkpoint_ids"]
                == list(B2_COMPATIBILITY_CHECKPOINTS)
                and run[key_prefix + "checkpoint_ids"] == list(key_checkpoints),
                "b2_run_checkpoint_inventory",
            )
            domains += (
                ("compatibility_c5_checkpoint_manifests", B2_COMPATIBILITY_CHECKPOINTS),
                (key_prefix + "checkpoint_manifests", key_checkpoints),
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
        if suite.key_material:
            bound: set[str] = set()
            stopped_domain = False
            for field, checkpoints in domains:
                manifests = mapping(run[field])
                require(
                    not stopped_domain or not manifests, "b2_run_cross_domain_prefix"
                )
                stopped_domain |= len(manifests) != len(checkpoints)
                bound.update(manifests)
            selected_endpoints = mapping(run["case_endpoints"])
            for checkpoint in bound - set(CHECKPOINT_IDS):
                owner = (
                    B2U_CHECKPOINT_CASES[checkpoint]
                    if suite.b2u and checkpoint in B2U_CHECKPOINT_CASES
                    else checkpoint[:3]
                )
                require(owner in selected_endpoints, "b2_run_checkpoint_endpoint")
            preceding_checkpoints = list(CHECKPOINT_IDS)
            for case in ("C5C", *key_cases):
                if case in selected_endpoints:
                    require(
                        set(preceding_checkpoints) <= bound,
                        "b2_run_endpoint_before_predecessor",
                    )
                preceding_checkpoints.extend(
                    name for name in suite.checkpoint_ids if name.startswith(case)
                )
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
