"""Closed contracts for the isolated release-binary black-box profile."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
from pathlib import Path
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


class Invalid(Exception):
    """Required evidence or a closed contract is invalid; messages are safe codes."""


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


def parse_cli(argv: list[str]) -> tuple[Path, Path]:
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
    require(fields["--suite"] == SUITE, "suite_mismatch")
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
    return bundle, evidence


def check_environment(environment: dict[str, str]) -> None:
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
    """Explicit grant initialization; neither startup nor a new root creates credit."""
    return {
        "schema": BUDGET_SCHEMA,
        "grant": CORRECTION_GRANT,
        "baseline": BASELINE,
        "capacity": dict(TASK_CAPACITY),
        "blocked": False,
        "runs": [],
        "counts": {name: 0 for name in TASK_CAPACITY},
    }


class BudgetLedger:
    """One stable lock inode; atomic snapshots; incomplete runs forbid admission."""

    def __init__(self, path: Path) -> None:
        import fcntl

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
                (
                    "schema",
                    "grant",
                    "baseline",
                    "capacity",
                    "blocked",
                    "runs",
                    "counts",
                ),
            )
            require(
                self.value["schema"] == BUDGET_SCHEMA
                and self.value["grant"] == CORRECTION_GRANT
                and self.value["baseline"] == BASELINE
                and self.value["capacity"] == TASK_CAPACITY,
                "budget_grant_identity",
            )
            self.counts = mapping(self.value["counts"], tuple(TASK_CAPACITY))
            for count in self.counts.values():
                integer(count)
            require(self.value["blocked"] is False, "task_budget_closed")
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
                for value in mapping(
                    row.get("final_evidence"), ("run.json", "summary.json")
                ).values():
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

    def reserve(self, run_id: str, evidence: Path, hashes: Record) -> None:
        require(self.current is None, "budget_run_already_reserved")
        # This correction authorizes one admitted suite, never automatic retries.
        require(not sequence(self.value["runs"]), "task_grant_already_used")
        require(not evidence.exists(), "budget_evidence_must_be_new")
        for name, capacity in TASK_CAPACITY.items():
            # IPC is a suite ceiling; all other ceilings belong to this grant.
            used = 0 if name == "plugin_connections" else integer(self.counts[name])
            require(used + capacity <= capacity, "task_budget_exhausted")
        row: Record = {
            "grant": CORRECTION_GRANT,
            "baseline": BASELINE,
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
        sequence(self.value["runs"]).append(row)
        self.current = row
        self.save()  # No child may start until this durable reservation succeeds.

    def observe(self, raw: JSON) -> bool:
        require(self.current is not None, "budget_without_reservation")
        assert self.current is not None
        event = validate_event(raw)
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
            require(
                integer(observed[name]) <= TASK_CAPACITY[name],
                "aggregate_budget_exceeded",
            )
        return True

    def quarantine(self) -> None:
        self.value["blocked"] = True
        if self.current is not None:
            self.current["status"] = "quarantined"
        self.save()

    def complete(self, observed: Record) -> None:
        require(self.current is not None, "budget_without_reservation")
        assert self.current is not None
        require(self.current["observed"] == observed, "budget_final_reconciliation")
        evidence = Path(string(self.current["evidence_root"]))
        final: Record = {}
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
                finally:
                    os.close(descriptor)
            for name in subdirs:
                if not (parent / name).is_symlink():
                    sync_directory(parent / name)
            sync_directory(parent)
        for name in ("run.json", "summary.json"):
            final[name] = sha256((evidence / name).read_bytes())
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


def source_inventory(root: Path) -> Record:
    private_ancestors(root)
    require(
        root.name == "auth0_synthetic_proof" and root.parent.name == "infrastructure",
        "fixed_source_owner",
    )
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    require(actual == set(SOURCE_FILES), "source_scope")
    result: Record = {}
    for name in SOURCE_FILES:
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
        result[name] = sha256(path.read_bytes())
    return result


def validate_event(value: JSON) -> Record:
    event = mapping(value, EVENT_KEYS)
    require(
        event["schema"] == EVENT_SCHEMA and event["evidence_profile"] == PROFILE,
        "event_profile",
    )
    choice(event["case_id"], CASE_IDS)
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


def validate_summary(value: JSON) -> Record:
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
    any_provider = False
    for raw_case in cases:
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
    validate_counts(totals["request_counts"], any_provider)
    validate_counts(totals["client_stage_counts"], any_provider, True)
    require(
        totals["uncertainty"] == uncertainties(any_provider, "aggregate"),
        "aggregate_uncertainty",
    )
    for artifact in sequence(summary["artifact_metadata"]):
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
    require(summary["residual_gates"] == list(RESIDUAL_GATES), "residual_gates")
    return summary


def validate_run(value: JSON) -> Record:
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
        ),
    )
    require(
        run["schema"] == RUN_SCHEMA
        and run["evidence_profile"] == PROFILE
        and run["suite"] == SUITE
        and run["source_commit"] == BASELINE
        and run["case_ids"] == list(CASE_IDS)
        and run["budgets"] == BUDGETS,
        "run_profile",
    )
    hashes = mapping(run["source_file_hashes"], SOURCE_FILES)
    for value_hash in hashes.values():
        digest(value_hash)
    require(run["bundle_manifest_hash"] == QUALIFIED_BUNDLE_HASH, "run_bundle")
    endpoint = mapping(
        run["endpoint"],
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
    require(len(identities) == 5, "isolation_case_count")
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
