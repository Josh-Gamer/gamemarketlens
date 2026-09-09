"""Fixed namespace policy, durable event delivery, capture and owned termination."""

from __future__ import annotations

import ctypes
import fcntl
import os
import selectors
import signal
import socket
import subprocess
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, cast

from contract import (
    JSON,
    LEGACY_CONTRACT,
    Invalid,
    Record,
    SuiteContract,
    encode,
    integer,
    mapping,
    require,
    sequence,
    strict_json,
    string,
    validate_event,
)

_PRODUCER_COMMON = ("producer_ready", "producer_end", "journal_sealed")
PRODUCER_COVERAGE: dict[str, tuple[str, ...]] = {
    "server": _PRODUCER_COMMON
    + (
        "connection_accepted",
        "connection_closed",
        "tls_start",
        "tls_end",
        "ingress_start",
        "ingress_rejected",
        "reservation_used",
        "request_admitted",
        "request_completed",
        "effect_committed",
        "thread_joined",
    ),
    "supervisor": _PRODUCER_COMMON
    + ("process_start", "process_end", "process_reaped", "ipc_open", "ipc_close"),
    "capture": _PRODUCER_COMMON + ("capture_ready", "capture_end", "thread_joined"),
    "scanner": _PRODUCER_COMMON + ("artifact_checked",),
}


_DECLARED_INPUTS: Record = {}
_INPUT_RECORDS: dict[str, Record] = {}
_INPUT_LOCK = threading.RLock()
_INPUT_SUITE = LEGACY_CONTRACT
_INPUT_CASE = "Q0"
_INPUT_CHECKPOINT: str | None = None
LEGACY_CONTROL_IDS = (
    "utf8",
    "utf16le",
    "utf16be",
    "json-escapes",
    "url",
    "base64",
    "base64url",
    "hex",
    "double-base64",
    "negative",
    "old-only",
    "new-only",
    "json-nested",
    "state-private",
    "state-attributes",
    "protobuf-dynamic",
    "protobuf-private",
    "msgpack-string",
    "msgpack-binary",
    "msgpack-map-array",
    "msgpack-unknown",
    "protobuf-clean",
    "state-clean",
    "state-private-null",
    "state-private-scalars",
    "state-private-whitespace",
    "json-duplicate",
    "json-nan",
    "state-version",
    "state-private-invalid",
    "state-private-null-trailing",
    "state-private-nonfinite",
    "protobuf-unknown",
    "protobuf-truncated",
    "protobuf-wire",
    "msgpack-extension",
    "msgpack-truncated",
    "msgpack-trailing",
    "msgpack-refinement-limit",
    "msgpack-depth",
    "zip-truncated",
    "unknown-binary",
    "msgpack-refinement",
    "saved-plan",
)


def configure_inputs(suite: SuiteContract, case_id: str) -> None:
    """One source-owned profile per fresh worker; no runtime reset interface."""
    from contract import choice, selected_suite

    global _INPUT_SUITE, _INPUT_CASE
    require(not _DECLARED_INPUTS and not _INPUT_RECORDS, "input_context_already_used")
    require(selected_suite(suite.suite) is suite, "input_suite_identity")
    _INPUT_SUITE = suite
    _INPUT_CASE = choice(case_id, suite.cases)


def input_checkpoint(checkpoint: str) -> None:
    from contract import (
        B2_CASES,
        B2_CHECKPOINT_IDS,
        B2U_CASES,
        B2U_CHECKPOINT_CASES,
        C5_CASES,
        C5_CHECKPOINT_IDS,
        CHECKPOINT_IDS,
        choice,
    )

    global _INPUT_CHECKPOINT
    b2u = _INPUT_SUITE.b2u and _INPUT_CASE in B2U_CASES
    b2 = _INPUT_SUITE.b2 and _INPUT_CASE in B2_CASES
    c5 = (_INPUT_SUITE.c5 and _INPUT_CASE in C5_CASES) or (
        _INPUT_SUITE.key_material and _INPUT_CASE == "C5C"
    )
    require(
        b2u or b2 or c5 or (_INPUT_SUITE.lifecycle and _INPUT_CASE == "LC"),
        "input_checkpoint_scope",
    )
    checkpoints = (
        tuple(
            item for item, case in B2U_CHECKPOINT_CASES.items() if case == _INPUT_CASE
        )
        if b2u
        else tuple(item for item in B2_CHECKPOINT_IDS if item.startswith(_INPUT_CASE))
        if b2
        else tuple(item for item in C5_CHECKPOINT_IDS if item.startswith(_INPUT_CASE))
        if c5
        else CHECKPOINT_IDS
    )
    selected = choice(checkpoint, checkpoints)
    previous = -1 if _INPUT_CHECKPOINT is None else checkpoints.index(_INPUT_CHECKPOINT)
    require(checkpoints.index(selected) == previous + 1, "input_checkpoint_order")
    _INPUT_CHECKPOINT = selected


def input_role(name: str, case_id: str) -> tuple[str, str]:
    """Closed producer vocabulary, evaluated before any helper output is opened."""
    import re

    from contract import (
        C5_CASES,
        C5_CHECKPOINT_IDS,
        CHECKPOINT_IDS,
        COMMAND_IDS,
        LIFECYCLE_CONTROL_IDS,
        c5_command,
        lifecycle_command,
    )

    c5 = case_id in C5_CASES
    supervisor_suffixes = (
        "-process.json",
        "-ipc-lifetime.json",
        "-ipc-lifetime-fault.json",
        "-ipc-lifetime-descriptor-fault.json",
        "-ipc-lifetime-abi.json",
    )
    if name in (
        "hosts",
        "resolv.conf",
        "isolation.json",
        "synthetic-inputs.json",
        "terraform.rc",
        "empty-cert-dir",
    ):
        return "worker", "helper"
    from contract import (
        B2_CASES,
        B2_CHECKPOINT_IDS,
        B2U_CASES,
        B2U_CHECKPOINT_CASES,
        b2_command,
        b2u_command,
    )

    if case_id in B2U_CASES:
        if name in ("ca.pem", "server.pem"):
            return "server", "public_material"
        if re.fullmatch(r"(request|response)-[1-8]\.http", name) is not None:
            return "server", "wire_effect_custody"
        if name in ("effect-1.json", "effect-2.json", "effect-3.json"):
            return "server", "wire_effect_custody"
        if name == "b2u-configuration-0.json":
            return (
                "worker",
                "hazardous_configuration" if case_id == "B2UH" else "public_material",
            )
        if name == "b2u-configuration-1.json":
            return "worker", "helper"
        if name == "checkpoints":
            return "worker", "helper"
        parts_b2u = name.split("/")
        if parts_b2u[0] == "checkpoints":
            require(
                len(parts_b2u) in (2, 3)
                and B2U_CHECKPOINT_CASES.get(parts_b2u[1]) == case_id,
                "b2u_input_checkpoint_path",
            )
            if len(parts_b2u) == 2 or parts_b2u[2] == "input-binding.json":
                return "worker", "helper"
            command_b2u = b2u_command(parts_b2u[1]).command
            require(
                parts_b2u[2]
                in tuple(command_b2u + suffix for suffix in supervisor_suffixes),
                "b2u_input_command_path",
            )
            return "supervisor", "helper"
        require(
            name
            in (
                "untrusted-ca.pem",
                "ca-key.pem",
                "server-key.pem",
                "untrusted-ca-key.pem",
                "endpoint.json",
            ),
            "b2u_input_closed_vocabulary",
        )
    if case_id in B2_CASES and name in ("ca.pem", "server.pem"):
        return "server", "public_material"
    if name in (
        "ca.pem",
        "server.pem",
        "untrusted-ca.pem",
        "ca-key.pem",
        "server-key.pem",
        "untrusted-ca-key.pem",
        "endpoint.json",
    ):
        return "server", "helper"

    if case_id in B2_CASES:
        wire_b2 = re.fullmatch(r"(request|response)-([1-5])\.http", name)
        if wire_b2 is not None:
            require(
                int(wire_b2[2]) <= (5 if case_id in ("B2P", "B2H") else 4),
                "b2_input_wire_scope",
            )
            return "server", "wire_effect_custody"
        if name == "effect-1.json":
            return "server", "wire_effect_custody"
        if name == "b2-configuration.json":
            return "worker", "hazardous_configuration" if case_id == "B2H" else "helper"
        if name == "checkpoints":
            return "worker", "helper"
        parts_b2 = name.split("/")
        require(
            len(parts_b2) in (2, 3)
            and parts_b2[0] == "checkpoints"
            and parts_b2[1]
            in tuple(item for item in B2_CHECKPOINT_IDS if item.startswith(case_id)),
            "b2_input_checkpoint_path",
        )
        if len(parts_b2) == 2 or parts_b2[2] == "input-binding.json":
            return "worker", "helper"
        command_b2 = b2_command(parts_b2[1]).command
        require(
            parts_b2[2] in tuple(command_b2 + suffix for suffix in supervisor_suffixes),
            "b2_input_command_path",
        )
        return "supervisor", "helper"
    wire: re.Match[str] | None = re.fullmatch(
        r"(request|response)-([1-9][0-9]?)\.http", name
    )
    if wire is not None:
        require(
            (c5 or case_id in ("LC", "Q1", "Q2"))
            and int(wire[2]) <= (23 if c5 else 31 if case_id == "LC" else 16),
            "input_wire_scope",
        )
        require(c5 or case_id == "LC" or wire[1] == "request", "legacy_response_scope")
        return "server", "wire_effect_custody"
    effect = re.fullmatch(r"effect-([1-4])\.json", name)
    if effect is not None:
        require(
            (c5 or case_id in ("LC", "Q1"))
            and int(effect[1]) <= (4 if c5 or case_id == "LC" else 3),
            "input_effect_scope",
        )
        return "server", "wire_effect_custody"
    if c5 or case_id == "LC":
        if name == "checkpoints":
            return "worker", "helper"
        parts = name.split("/")
        checkpoints = (
            tuple(item for item in C5_CHECKPOINT_IDS if item.startswith(case_id))
            if c5
            else CHECKPOINT_IDS
        )
        require(
            len(parts) in (2, 3)
            and parts[0] == "checkpoints"
            and parts[1] in checkpoints,
            "input_lifecycle_path",
        )
        if len(parts) == 2 or parts[2] == "input-binding.json":
            return "worker", "helper"
        command = (
            c5_command(parts[1]).command if c5 else lifecycle_command(parts[1]).command
        )
        require(
            parts[2] in tuple(command + suffix for suffix in supervisor_suffixes),
            "input_lifecycle_command_path",
        )
        return "supervisor", "helper"
    if case_id == "Q3":
        if name == "unsafe-controls":
            return "scanner", "unsafe_control"
        controls = {
            "unsafe-controls/" + item + ".control" for item in LEGACY_CONTROL_IDS
        }
        controls.update(
            "unsafe-controls/"
            + item
            + (
                ".tfplan"
                if item
                in ("lifecycle-plan-prev-old-only", "lifecycle-config-diagnostic")
                else ".json"
            )
            for item in LIFECYCLE_CONTROL_IDS
        )
        require(name in controls, "input_control_path")
        return "scanner", "unsafe_control"
    if case_id == "Q0" and name in (
        "peer.json",
        "ipc-probe.json",
        "probe-process.json",
        "probe-ipc-lifetime.json",
        "probe-ipc-lifetime-fault.json",
        "probe-ipc-lifetime-descriptor-fault.json",
        "probe-ipc-lifetime-abi.json",
    ):
        return (
            "supervisor" if "-process" in name or "-ipc-lifetime" in name else "worker"
        ), "helper"
    if case_id == "Q4" and name in (
        "stubborn-ready.json",
        "stubborn.json",
        "injected-fault.json",
    ):
        return "worker", "helper"
    if case_id in ("Q1", "Q2") and name in {
        command + suffix for command in COMMAND_IDS for suffix in supervisor_suffixes
    }:
        return "supervisor", "helper"
    raise Invalid("unregistered_input_path")


def remember_input(path: Path, *, producer: str = "worker") -> None:
    """Register exclusively produced bytes and their source-owned producer role."""
    from contract import sha256

    name = str(path.relative_to("/evidence/inputs"))
    with _INPUT_LOCK:
        require(
            name not in _DECLARED_INPUTS and not path.is_symlink(), "duplicate_input"
        )
        expected = None if path.is_dir() else sha256(path.read_bytes())
        if _INPUT_SUITE.lifecycle:
            role, classification = input_role(name, _INPUT_CASE)
            require(role == producer, "input_wrong_producer")
            info = path.lstat()
            require(
                info.st_uid == os.getuid() and not info.st_mode & 0o077,
                "input_owned_private",
            )
            _INPUT_RECORDS[name] = {
                "path": name,
                "sha256": expected,
                "type": "directory" if path.is_dir() else "file",
                "bytes": 0 if path.is_dir() else info.st_size,
                "producer": producer,
                "checkpoint_id": _INPUT_CHECKPOINT,
                "class": classification,
            }
        _DECLARED_INPUTS[name] = expected


def declared_inputs() -> Record:
    with _INPUT_LOCK:
        return dict(_DECLARED_INPUTS)


def declared_registry() -> Record:
    from contract import C5_REGISTRY_SCHEMA, REGISTRY_SCHEMA

    require(_INPUT_SUITE.lifecycle, "registry_profile")
    with _INPUT_LOCK:
        return {
            "schema": (
                "b2u_input_registry_v1"
                if _INPUT_SUITE.b2u
                else "b2_input_registry_v1"
                if _INPUT_SUITE.b2
                else C5_REGISTRY_SCHEMA
                if _INPUT_SUITE.c5
                else REGISTRY_SCHEMA
            ),
            "entries": [dict(_INPUT_RECORDS[name]) for name in sorted(_INPUT_RECORDS)],
        }


def write_private(path: Path, value: bytes, *, producer: str = "worker") -> None:
    is_input = path.is_relative_to("/evidence/inputs")
    if is_input and _INPUT_SUITE.lifecycle:
        role, _ = input_role(str(path.relative_to("/evidence/inputs")), _INPUT_CASE)
        require(producer == role, "input_wrong_producer")
    with path.open("xb") as output:
        os.chmod(path, 0o600)
        require(output.write(value) == len(value), "private_short_write")
        output.flush()
        os.fsync(output.fileno())
    if is_input:
        remember_input(path, producer=producer)


@dataclass
class Journal:
    path: Path
    run_id: str
    case_id: str
    producer: str
    process_ref: str
    delivery_fd: int | None
    failure_fd: int | None
    suite: SuiteContract = LEGACY_CONTRACT
    checkpoint: str | None = None
    command: str | None = None
    endpoint: str | None = None
    epoch: str = ""
    produced: int = 0
    delivered: int = 0
    lost: int = 0
    closed: bool = False
    lock: threading.RLock = field(default_factory=threading.RLock)
    output: BinaryIO = field(init=False)

    def __post_init__(self) -> None:
        self.epoch = self.producer + "-" + os.urandom(12).hex()
        self.output = self.path.open("xb")
        os.chmod(self.path, 0o600)

    def fault(self, code: str) -> None:
        self.lost += 1
        if self.failure_fd is not None:
            try:
                os.write(self.failure_fd, encode({"fault": code}))
            except OSError:
                pass

    def event(
        self,
        kind: str,
        result: str = "success",
        *,
        code: str = "complete",
        connection: str | None = None,
        request: str | None = None,
        effect: str | None = None,
        reservation: str | None = None,
        byte_count: int | None = None,
    ) -> Record:
        with self.lock:
            require(not self.closed, "journal_already_sealed")
            require(
                kind in PRODUCER_COVERAGE[self.producer], "producer_event_ownership"
            )
            self.produced += 1
            control = kind in ("producer_ready", "producer_end", "journal_sealed")
            detail: Record = {
                "code": code,
                "reason": None if self.command else "not_applicable",
                "coverage_ids": list(PRODUCER_COVERAGE[self.producer])
                if control
                else None,
                "final_seq": self.produced if control else None,
                "produced": self.produced if control else None,
                "delivered": self.delivered + 1 if control else None,
                "lost": self.lost if control else None,
            }
            value: Record = {
                "schema": self.suite.event_schema,
                "evidence_profile": self.suite.profile,
                "run_id": self.run_id,
                "case_id": self.case_id,
                "command_id": self.command,
                "producer_id": self.producer,
                "producer_epoch": self.epoch,
                "seq": self.produced,
                "monotonic_ns": time.monotonic_ns(),
                "process_ref": self.process_ref,
                "endpoint_ref": self.endpoint,
                "connection_ref": connection,
                "request_ref": request,
                "effect_ref": effect,
                "reservation_ref": reservation,
                "kind": kind,
                "result": result,
                "byte_count": byte_count,
                "safe_detail": detail,
            }
            if self.suite.lifecycle:
                value["checkpoint_id"] = self.checkpoint
            if self.suite.c5 or self.suite.key_material:
                from contract import (
                    B2_CASES,
                    B2U_CASES,
                    C5_CASES,
                    C5_VARIANTS,
                    b2_command,
                    b2_selector,
                    b2u_command,
                    b2u_selector,
                    c5_command,
                    lifecycle_command,
                )

                value["stage_id"] = (
                    None
                    if self.checkpoint is None
                    else b2u_command(self.checkpoint).stage
                    if self.suite.b2u and self.case_id in B2U_CASES
                    else b2_command(self.checkpoint).stage
                    if self.case_id in B2_CASES
                    else c5_command(self.checkpoint).stage
                    if self.case_id in C5_CASES
                    else lifecycle_command(self.checkpoint).stage
                    if self.case_id == "LC"
                    else None
                )
                value["variant"] = C5_VARIANTS.get(self.case_id, "not_applicable")
                if self.suite.key_material:
                    value["b2_classification"] = (
                        b2u_selector(self.case_id)["classification"]
                        if self.suite.b2u and self.case_id in B2U_CASES
                        else b2_selector(self.case_id)["classification"]
                        if self.case_id in B2_CASES
                        else "not_applicable"
                    )
            validate_event(value, self.suite)
            raw = encode(value)
            require(len(raw) <= 4096, "event_pipe_atomic_limit")
            try:
                self.output.write(raw)
                self.output.flush()
                os.fsync(self.output.fileno())
                if self.delivery_fd is not None:
                    require(
                        os.write(self.delivery_fd, raw) == len(raw),
                        "event_partial_write",
                    )
                self.delivered += 1
            except (OSError, Invalid):
                self.fault("journal_delivery")
                raise
            return value

    def ready(self, command: str | None = None, checkpoint: str | None = None) -> None:
        from contract import (
            B2_CASES,
            B2U_CASES,
            C5_CASES,
            b2_command,
            b2u_command,
            c5_command,
            lifecycle_command,
        )

        self.command = command
        self.checkpoint = None
        if self.suite.lifecycle and command not in (None, "peer", "fault"):
            if self.case_id in B2U_CASES:
                b2u_row = b2u_command(checkpoint)
                require(
                    self.suite.b2u
                    and b2u_row.case_id == self.case_id
                    and b2u_row.command == command,
                    "journal_b2u_command",
                )
                self.checkpoint = checkpoint
            elif self.case_id in B2_CASES:
                b2_row = b2_command(checkpoint)
                require(
                    self.suite.b2
                    and b2_row.case_id == self.case_id
                    and b2_row.command == command,
                    "journal_b2_command",
                )
                self.checkpoint = checkpoint
            elif self.case_id in C5_CASES:
                row = c5_command(checkpoint)
                require(
                    (
                        self.suite.c5
                        or (self.suite.key_material and self.case_id == "C5C")
                    )
                    and row.case_id == self.case_id
                    and row.command == command,
                    "journal_c5_stage",
                )
                self.checkpoint = checkpoint
            elif self.case_id == "LC":
                require(
                    lifecycle_command(checkpoint).command == command, "journal_stage"
                )
                self.checkpoint = checkpoint
            else:
                self.checkpoint = (
                    "Q0_probe"
                    if self.case_id == "Q0" and command == "probe"
                    else self.case_id + "_" + string(command)
                )
        self.event("producer_ready", code="ready")

    def frozen_prefix(self) -> Record:
        """Called only after engine, capture and request-thread quiescence."""
        from contract import sha256

        with self.lock:
            require(
                not self.closed and self.produced == self.delivered and self.lost == 0,
                "journal_prefix_loss",
            )
            self.output.flush()
            os.fsync(self.output.fileno())
            raw = self.path.read_bytes()
            require(len(raw.splitlines()) == self.produced, "journal_prefix_count")
            return {
                "producer_id": self.producer,
                "producer_epoch": self.epoch,
                "first_seq": 1,
                "final_seq": self.produced,
                "produced": self.produced,
                "delivered": self.delivered,
                "lost": self.lost,
                "original_sha256": sha256(raw),
                "original_bytes": len(raw),
            }

    def seal(self) -> None:
        self.command = None
        self.checkpoint = None
        self.event("producer_end")
        self.event("journal_sealed")
        self.output.close()
        self.closed = True


def reconcile_journal(
    raw: bytes, suite: SuiteContract = LEGACY_CONTRACT, *, prefix: bool = False
) -> list[Record]:
    require(bool(raw) and raw.endswith(b"\n"), "journal_partial")
    events: list[Record] = []
    seen: dict[int, bytes] = {}
    epoch: JSON = None
    for line in raw.splitlines():
        event = validate_event(strict_json(line), suite)
        number = integer(event["seq"], 1)
        if number in seen:
            require(seen[number] == line, "journal_conflicting_duplicate")
            continue
        require(number == len(events) + 1, "journal_sequence_loss")
        if epoch is None:
            epoch = event["producer_epoch"]
        require(epoch == event["producer_epoch"], "journal_epoch")
        seen[number] = line
        events.append(event)
    require(
        events[0]["kind"] == "producer_ready"
        and (
            (
                prefix
                and not any(
                    event["kind"] in ("producer_end", "journal_sealed")
                    for event in events
                )
            )
            or (
                not prefix
                and len(events) >= 3
                and events[-1]["kind"] == "journal_sealed"
                and events[-2]["kind"] == "producer_end"
            )
        ),
        "journal_missing_terminal",
    )
    require(
        not any(event["kind"] == "producer_fault" for event in events), "journal_fault"
    )
    for event in events:
        if event["kind"] in ("producer_ready", "producer_end", "journal_sealed"):
            detail = mapping(event["safe_detail"])
            require(
                detail["produced"] == event["seq"]
                and detail["delivered"] == event["seq"]
                and detail["final_seq"] == event["seq"]
                and detail["lost"] == 0,
                "journal_count_loss",
            )
    return events


def namespace_policy(
    bundle: Path, source: Path, evidence: Path, status_fd: int
) -> list[str]:
    arguments = [
        str(bundle / "bin/bwrap"),
        "--unshare-user",
        "--uid",
        str(os.getuid()),
        "--gid",
        str(os.getgid()),
        "--unshare-pid",
        "--unshare-net",
        "--unshare-ipc",
        "--unshare-uts",
        "--disable-userns",
        "--assert-userns-disabled",
        "--new-session",
        "--die-with-parent",
        "--cap-drop",
        "ALL",
        "--clearenv",
        "--info-fd",
        str(status_fd),
    ]
    for directory in (
        "/toolchain",
        "/proof",
        "/evidence",
        "/proc",
        "/dev",
        "/tmp",
        "/etc",
        "/lib",
        "/lib64",
        "/lib/x86_64-linux-gnu",
        "/usr",
        "/usr/lib",
        "/usr/lib/x86_64-linux-gnu",
    ):
        arguments += ["--dir", directory]
    arguments += [
        "--ro-bind",
        str(bundle),
        "/toolchain",
        "--ro-bind",
        str(source),
        "/proof",
        "--bind",
        str(evidence),
        "/evidence",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--bind",
        str(evidence / "outputs/tmp"),
        "/tmp",
        "--bind",
        str(evidence / "outputs/shm"),
        "/dev/shm",
    ]
    inventory = sequence(
        strict_json((bundle / "provenance/runtime-libraries.json").read_bytes())
    )
    for raw in inventory:
        item = mapping(raw, ("path", "mount_targets", "package", "version"))
        for target in sequence(item["mount_targets"]):
            arguments += [
                "--ro-bind",
                str(bundle / string(item["path"])),
                string(target),
            ]
    arguments += [
        "--ro-bind",
        str(evidence / "inputs/hosts"),
        "/etc/hosts",
        "--ro-bind",
        str(evidence / "inputs/resolv.conf"),
        "/etc/resolv.conf",
        "--remount-ro",
        "/dev",
        "--remount-ro",
        "/",
        "--chdir",
        "/evidence",
        "/toolchain/python/bin/python3.13",
        "-I",
        "-B",
        "/proof/worker.py",
    ]
    return arguments


def native_identity() -> Record:
    require(os.getuid() != 0 and os.getgid() != 0, "nonzero_identity")
    status = dict(
        line.split(":", 1)
        for line in Path("/proc/self/status").read_text().splitlines()
        if ":" in line
    )
    require(
        all(int(status[key].strip(), 16) == 0 for key in ("CapEff", "CapPrm", "CapAmb"))
        and status["NoNewPrivs"].strip() == "1",
        "namespace_security",
    )
    interfaces = [
        line.split(":")[0].strip()
        for line in Path("/proc/net/dev").read_text().splitlines()[2:]
    ]
    require(
        interfaces == ["lo"]
        and len(Path("/proc/net/route").read_text().splitlines()) == 1,
        "namespace_egress",
    )
    require(Path("/proc/1/comm").read_text().strip() == "bwrap", "pid1_reaper")
    require(not Path("/home").exists() and not Path("/run").exists(), "host_mount")
    return {
        "uid": os.getuid(),
        "gid": os.getgid(),
        "capabilities_zero": True,
        "no_new_privs": True,
        "loopback_only": True,
        "no_default_route": True,
        "pid1_reaper": True,
        "namespaces": {
            name: os.readlink("/proc/self/ns/" + name)
            for name in ("user", "mnt", "pid", "net", "ipc", "uts")
        },
    }


def fixed_ipc_probe(root: Path) -> Record:
    path = root / "probe.sock"
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.settimeout(3)
    client.settimeout(3)
    try:
        listener.bind(str(path))
        listener.listen(1)
        client.connect(str(path))
        peer, _ = listener.accept()
        with peer:
            peer.settimeout(3)
            client.sendall(b"gmi-ipc-probe")
            require(peer.recv(32) == b"gmi-ipc-probe", "ipc_bytes")
            peer.sendall(b"ack")
            require(client.recv(8) == b"ack", "ipc_ack")
        return {"connections": 1, "closed": True, "private_unix_ipc": True}
    finally:
        client.close()
        listener.close()
        path.unlink(missing_ok=True)


def verify_checkpoint_completion(events: list[Record], lifetime: Record) -> None:
    """Reconcile root/clone/exec events and both completed capture threads."""
    exits = [mapping(item) for item in sequence(lifetime["exits"])]
    execs = sequence(lifetime["execs"])
    require(
        lifetime["all_tracees_reaped"] is True
        and bool(exits)
        and len({string(item["process_ref"]) for item in exits}) == len(exits),
        "checkpoint_unique_reaped_processes",
    )
    expected = {
        ("supervisor", "process_start"): len(exits) + len(execs),
        ("supervisor", "process_reaped"): len(exits),
        ("supervisor", "process_end"): 1,
        ("capture", "capture_ready"): 1,
        ("capture", "capture_end"): 1,
        ("capture", "thread_joined"): 2,
    }
    for (owner, kind), count in expected.items():
        require(
            sum(
                event["producer_id"] == owner and event["kind"] == kind
                for event in events
            )
            == count,
            "checkpoint_capture_completion",
        )


@dataclass
class Capture:
    path: Path
    journal: Journal
    failure: Callable[[str], None]
    read_fd: int = field(init=False)
    write_fd: int = field(init=False)
    thread: threading.Thread = field(init=False)
    started: threading.Event = field(default_factory=threading.Event)
    error: bool = False

    def __post_init__(self) -> None:
        self.read_fd, self.write_fd = os.pipe()
        self.thread = threading.Thread(
            target=self._copy, name="proof-capture", daemon=False
        )

    def _copy(self) -> None:
        total = 0
        try:
            with self.path.open("xb") as output:
                os.chmod(self.path, 0o600)
                self.started.set()
                while True:
                    data = os.read(self.read_fd, 65536)
                    if not data:
                        break
                    total += len(data)
                    output.write(data)
                    if total > 8388608:
                        self.failure("capture_limit")
                        self.error = True
                        break
                output.flush()
                os.fsync(output.fileno())
        except OSError:
            self.error = True
            self.failure("capture_failure")
        finally:
            os.close(self.read_fd)

    def start(self) -> None:
        self.thread.start()
        require(self.started.wait(3), "capture_not_ready")

    def close_writer(self) -> None:
        os.close(self.write_fd)

    def join(self) -> None:
        self.thread.join(5)
        require(not self.thread.is_alive() and not self.error, "capture_incomplete")
        self.journal.event("thread_joined")


def descendants(pid: int) -> list[int]:
    result: list[int] = []
    pending = [pid]
    while pending:
        parent = pending.pop()
        path = Path(f"/proc/{parent}/task/{parent}/children")
        try:
            children = [int(value) for value in path.read_text().split()]
        except FileNotFoundError:
            continue
        for child in children:
            require(child not in result and len(result) < 64, "descendant_limit")
            result.append(child)
            pending.append(child)
    return result


def enable_subreaper() -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    require(libc.prctl(36, 1, 0, 0, 0) == 0, "subreaper_unavailable")


@dataclass
class NativeProcess:
    """One direct posix_spawn child, with explicit wait ownership."""

    pid: int
    returncode: int | None = None

    def poll(self) -> int | None:
        if self.returncode is None:
            found, status_value = os.waitpid(self.pid, os.WNOHANG)
            if found:
                self.returncode = os.waitstatus_to_exitcode(status_value)
        return self.returncode

    def wait(self, timeout: float) -> int:
        deadline = time.monotonic() + timeout
        while self.poll() is None:
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired("owned_bwrap", timeout)
            time.sleep(0.01)
        assert self.returncode is not None
        return self.returncode

    def kill(self) -> None:
        os.kill(self.pid, signal.SIGKILL)


@dataclass
class OwnedNamespace:
    bundle: Path
    source: Path
    evidence: Path
    configuration: Record
    process: NativeProcess = field(init=False)
    control_fd: int = field(init=False)
    event_fd: int = field(init=False)
    fault_fd: int = field(init=False)
    status_fd: int = field(init=False)
    namespace_pid: int | None = None
    namespace_pidfd: int | None = None
    known: dict[int, int] = field(default_factory=dict)
    exits: list[Record] = field(default_factory=list)
    handles: list[BinaryIO] = field(default_factory=list)

    def start(self) -> None:
        from contract import private_ancestors

        private_ancestors(self.evidence)
        for name in ("", "inputs", "outputs", "outputs/tmp", "outputs/shm"):
            path = self.evidence / name
            require(
                path.is_dir()
                and not path.is_symlink()
                and path.stat().st_uid == os.getuid()
                and path.stat().st_mode & 0o777 == 0o700,
                "namespace_backing_identity",
            )
        require(
            {path.name for path in (self.evidence / "outputs").iterdir()}
            == {"tmp", "shm"}
            and not any((self.evidence / "outputs/tmp").iterdir())
            and not any((self.evidence / "outputs/shm").iterdir()),
            "namespace_backing_not_fresh",
        )
        enable_subreaper()
        control_r, self.control_fd = os.pipe()
        self.event_fd, event_w = os.pipe()
        self.fault_fd, fault_w = os.pipe()
        self.status_fd, status_w = os.pipe()
        source_fds = [control_r, event_w, fault_w, status_w]
        copies = [fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 20) for fd in source_fds]

        stdout = (self.evidence / "outer.stdout").open("xb")
        stderr = (self.evidence / "outer.stderr").open("xb")
        self.handles = [stdout, stderr]
        try:
            actions: list[tuple[int, int, int] | tuple[int, int, str, int, int]] = [
                (os.POSIX_SPAWN_DUP2, fd, target)
                for fd, target in zip(copies, (3, 4, 5, 6), strict=True)
            ]
            actions.extend(
                [
                    (os.POSIX_SPAWN_DUP2, stdout.fileno(), 1),
                    (os.POSIX_SPAWN_DUP2, stderr.fileno(), 2),
                    (os.POSIX_SPAWN_OPEN, 0, "/dev/null", os.O_RDONLY, 0),
                ]
            )
            arguments = namespace_policy(self.bundle, self.source, self.evidence, 6)
            self.process = NativeProcess(
                os.posix_spawn(
                    arguments[0],
                    arguments,
                    {},
                    file_actions=actions,
                    setsigmask=(),
                )
            )
        finally:
            for fd in (*source_fds, *copies):
                os.close(fd)
        for fd in (self.event_fd, self.fault_fd, self.status_fd):
            os.set_blocking(fd, False)

    def send(self, value: Record) -> None:
        raw = encode(value)
        require(
            len(raw) <= 65536 and os.write(self.control_fd, raw) == len(raw),
            "control_pipe_write",
        )

    def accept_status(self, raw: bytes) -> None:
        value = mapping(strict_json(raw))
        pid = integer(value["child-pid"], 1)
        require(pid in descendants(self.process.pid), "namespace_pid_ownership")
        self.namespace_pid = pid
        self.namespace_pidfd = os.pidfd_open(pid)
        self.census()

    def census(self) -> None:
        for pid in descendants(self.process.pid):
            if pid not in self.known:
                try:
                    self.known[pid] = os.pidfd_open(pid)
                except ProcessLookupError:
                    continue

    def terminate(self) -> Record:
        if not hasattr(self, "process"):
            for output in self.handles:
                output.close()
            self.handles.clear()
            return {
                "bwrap_exit": None,
                "not_started": True,
                "all_owned_dead": True,
                "reap_complete": True,
            }
        self.census()
        for fd in self.known.values():
            try:
                signal.pidfd_send_signal(fd, signal.SIGTERM)
            except ProcessLookupError:
                pass
        end = time.monotonic() + 2
        while self.process.poll() is None and time.monotonic() < end:
            time.sleep(0.02)
        self.census()
        if self.namespace_pidfd is not None:
            try:
                signal.pidfd_send_signal(self.namespace_pidfd, signal.SIGKILL)
            except ProcessLookupError:
                pass
        for fd in self.known.values():
            try:
                signal.pidfd_send_signal(fd, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if self.process.poll() is None:
            self.process.kill()
        return self.finish()

    def finish(self) -> Record:
        deadline = time.monotonic() + 5
        try:
            code = self.process.wait(timeout=5)
        except subprocess.TimeoutExpired as exc:
            raise Invalid("namespace_reap_timeout") from exc
        for pid, fd in self.known.items():
            while True:
                try:
                    found, status_value = os.waitpid(pid, os.WNOHANG)
                except ChildProcessError:
                    break
                if found:
                    signum = (
                        os.WTERMSIG(status_value)
                        if os.WIFSIGNALED(status_value)
                        else None
                    )
                    self.exits.append(
                        {
                            "pid": pid,
                            "signal": signum,
                            "exit": os.WEXITSTATUS(status_value)
                            if os.WIFEXITED(status_value)
                            else None,
                        }
                    )
                    break
                require(time.monotonic() < deadline, "descendant_reap_timeout")
                time.sleep(0.01)
            with selectors.DefaultSelector() as selector:
                selector.register(fd, selectors.EVENT_READ)
                require(bool(selector.select(0)), "descendant_alive")
            os.close(fd)
        self.known.clear()
        if self.namespace_pidfd is not None:
            with selectors.DefaultSelector() as selector:
                selector.register(self.namespace_pidfd, selectors.EVENT_READ)
                require(bool(selector.select(0)), "namespace_alive")
            os.close(self.namespace_pidfd)
            self.namespace_pidfd = None
        require(not descendants(self.process.pid), "unreaped_descendants")
        for output in self.handles:
            output.flush()
            os.fsync(output.fileno())
            output.close()
        self.handles.clear()
        return {
            "bwrap_exit": code,
            "descendant_exits": [cast(JSON, item) for item in self.exits],
            "all_owned_dead": True,
            "reap_complete": True,
            "namespace_identified": self.namespace_pid is not None,
        }

    def close_pipes(self) -> None:
        for name in ("control_fd", "event_fd", "fault_fd", "status_fd"):
            fd = getattr(self, name, None)
            if fd is not None:
                os.close(fd)


@dataclass
class PluginSocket:
    reference: int
    family: int
    kind: str = "unclassified"
    address: str = ""
    socket_type: int = socket.SOCK_STREAM


@dataclass
class SocketDescriptor:
    socket: PluginSocket
    cloexec: bool


@dataclass
class TraceTask:
    descriptors: dict[int, SocketDescriptor]
    pending: tuple[int, tuple[int, ...]] | None = None
    state: str = "new"
    connection_record: Record | None = None
    group: int | None = None
    closing: tuple[dict[int, SocketDescriptor], SocketDescriptor | None] | None = None


class TraceExitPending(Exception):
    """An observed group exit superseded a stop; terminal evidence is still due."""


class PluginTracer:
    """Observe owned kernel IPC/lifetimes without interpreting Go HTTP internals."""

    def __init__(
        self,
        root_pid: int,
        journal: Journal,
        api_port: int,
        deadline: float,
        record_path: Path,
    ) -> None:
        self.root_pid = root_pid
        self.journal = journal
        self.api_port = api_port
        self.deadline = deadline
        self.tasks: dict[int, TraceTask] = {root_pid: TraceTask({})}
        self.socket_serial = 0
        self.connections = 0
        self.peak = 0
        self.exit_records: list[JSON] = []
        self.exec_records: list[JSON] = []
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.libc.ptrace.argtypes = (
            ctypes.c_uint,
            ctypes.c_uint,
            ctypes.c_void_p,
            ctypes.c_void_p,
        )
        self.libc.ptrace.restype = ctypes.c_long
        self.record_path = record_path
        self.recent_stops: deque[JSON] = deque(maxlen=64)
        self.exit_transitions: list[JSON] = []
        self.group_exits: dict[int, int] = {}
        self.ipc_calls: list[Record] = []
        self.termination_requests: list[JSON] = []
        self.descriptor_events: deque[JSON] = deque(maxlen=128)

    def ptrace(self, request: int, pid: int, address: int = 0, data: int = 0) -> int:
        ctypes.set_errno(0)
        result = int(
            self.libc.ptrace(
                request, pid, ctypes.c_void_p(address), ctypes.c_void_p(data)
            )
        )
        error = ctypes.get_errno()
        if (
            result == -1
            and error == 3
            and request in (24, 0x420E)
            and self.await_group_exit(pid, request)
        ):
            raise TraceExitPending
        if result == -1 and error != 0:
            fault_path = self.record_path.with_name(
                self.record_path.stem + "-fault.json"
            )
            write_private(
                fault_path,
                encode(
                    {
                        "request": request,
                        "errno": error,
                        "process_ref": "process-" + str(pid),
                        "owned": pid in self.tasks,
                        "observed_execs": self.exec_records,
                        "observed_exits": self.exit_records,
                        "recent_stops": list(self.recent_stops),
                        "exit_transitions": self.exit_transitions,
                        "tracer_native_id": threading.get_native_id(),
                        "tracer_identity": self.safe_process_status(os.getpid()),
                        "target_status": self.safe_process_status(pid),
                        "kernel_stop": self.stopped_kernel_metadata(pid)
                        if error == 3
                        else {"not_read": "permission_or_other_error"},
                        "termination_requests": self.termination_requests,
                        "task_states": {
                            str(key): value.state for key, value in self.tasks.items()
                        },
                    }
                ),
                producer="supervisor",
            )
            raise Invalid(
                "owned_ptrace_failure_request_" + str(request) + "_errno_" + str(error)
            )
        return result

    def await_group_exit(self, pid: int, request: int) -> bool:
        task = self.tasks.get(pid)
        if task is None or task.group not in self.group_exits:
            return False
        require(task.state == "stopped", "exit_transition_without_stop")
        pending = task.pending
        require(
            pending is None or pending[0] not in (41, 42, 43, 49, 53, 288),
            "exit_with_unresolved_socket_operation",
        )
        require(len(self.exit_transitions) < 64, "exit_transition_limit")
        self.exit_transitions.append(
            {
                "process_ref": "process-" + str(pid),
                "group": task.group,
                "request": request,
                "superseded_syscall": pending[0] if pending else None,
                "observed_group_exit": self.group_exits[task.group],
                "terminal_wait_still_required": True,
            }
        )
        task.pending = None
        task.state = "exit_wait"
        return True

    def stopped_kernel_metadata(self, pid: int) -> Record:
        """Read only signal headers and event identity for a failed owned stop."""
        status = self.safe_process_status(pid)
        if pid not in self.tasks or status.get("TracerPid") != str(
            threading.get_native_id()
        ):
            return {"not_read": "ownership_unverified"}
        result: Record = {"tracer_native_id": threading.get_native_id()}
        for label, request, length in (("signal", 0x4202, 128), ("event", 0x4201, 8)):
            buffer = ctypes.create_string_buffer(length)
            ctypes.set_errno(0)
            returned = int(
                self.libc.ptrace(request, pid, None, ctypes.addressof(buffer))
            )
            error = ctypes.get_errno()
            item: Record = {"returned": returned, "errno": error}
            if returned == 0:
                if label == "signal":
                    item["signum"] = int.from_bytes(
                        buffer.raw[:4], "little", signed=True
                    )
                    item["signal_errno"] = int.from_bytes(
                        buffer.raw[4:8], "little", signed=True
                    )
                    item["signal_code"] = int.from_bytes(
                        buffer.raw[8:12], "little", signed=True
                    )
                else:
                    item["message"] = int.from_bytes(buffer.raw, "little")
            result[label] = item
        return result

    @staticmethod
    def safe_process_status(pid: int) -> Record:
        try:
            lines = Path(f"/proc/{pid}/status").read_text().splitlines()
        except FileNotFoundError:
            return {"exists": False}
        allowed = {
            "State",
            "Pid",
            "Tgid",
            "PPid",
            "TracerPid",
            "Threads",
            "SigPnd",
            "ShdPnd",
        }
        result: Record = {"exists": True}
        for line in lines:
            key, separator, value = line.partition(":")
            if separator and key in allowed:
                result[key] = value.strip()
        return result

    def memory(self, pid: int, address: int, size: int) -> bytes:
        require(address > 0 and 0 <= size <= 128, "ipc_argument_bounds")
        data = bytearray()
        for offset in range(0, size, 8):
            word = self.ptrace(2, pid, address + offset)
            data.extend((word & ((1 << 64) - 1)).to_bytes(8, "little"))
        return bytes(data[:size])

    def active_sockets(self) -> int:
        references = {
            descriptor.socket.reference
            for task in self.tasks.values()
            for descriptor in task.descriptors.values()
            if descriptor.socket.kind == "plugin"
        }
        return len(references)

    def constrain(self) -> None:
        active = self.active_sockets()
        self.peak = max(self.peak, active)
        if active > 4 or self.connections > 8:
            write_private(
                self.record_path.with_name(self.record_path.stem + "-limit.json"),
                encode(
                    {
                        "active_sockets": active,
                        "connections": self.connections,
                        "ipc_calls": [cast(JSON, record) for record in self.ipc_calls],
                        "exit_transitions": self.exit_transitions,
                    }
                ),
            )
            raise Invalid("plugin_ipc_limit")

    def address(self, pid: int, pointer: int, length: int) -> tuple[str, str]:
        raw = self.memory(pid, pointer, length)
        require(len(raw) >= 2, "socket_address")
        family = int.from_bytes(raw[:2], "little")
        if family == socket.AF_UNIX:
            path_bytes = raw[2:].split(b"\0", 1)[0]
            require(bool(path_bytes), "abstract_plugin_socket")
            path = Path(path_bytes.decode("utf-8"))
            require(
                path.is_absolute()
                and path.resolve(strict=False) == path
                and (
                    path.is_relative_to("/evidence/outputs/tmp")
                    or path.is_relative_to("/tmp")
                ),
                "plugin_socket_owner",
            )
            return "plugin", str(path)
        require(family in (socket.AF_INET, socket.AF_INET6), "socket_family")
        require(
            len(raw) >= (16 if family == socket.AF_INET else 28), "socket_address_size"
        )
        port = int.from_bytes(raw[2:4], "big")
        address = socket.inet_ntop(
            family, raw[4:8] if family == socket.AF_INET else raw[8:24]
        )
        require(address in ("127.0.0.1", "::1"), "socket_not_private_loopback")
        return (
            "api" if family == socket.AF_INET and port == self.api_port else "plugin",
            address + ":" + str(port),
        )

    def syscall_entry(self, pid: int, number: int, arguments: tuple[int, ...]) -> None:
        task = self.tasks[pid]
        task.pending = (number, arguments)
        if number == 3:
            task.closing = (task.descriptors, task.descriptors.get(arguments[0]))
        if number in (3, 32, 33, 41, 42, 43, 49, 53, 72, 288, 292, 436):
            self.descriptor_events.append(
                {
                    "phase": "entry",
                    "process_ref": "process-" + str(pid),
                    "syscall": number,
                    "argument0": arguments[0],
                    "descriptors": {
                        str(fd): value.socket.reference
                        for fd, value in task.descriptors.items()
                    },
                }
            )
        if number in (60, 231):
            if number == 231:
                status = self.safe_process_status(pid)
                group = int(string(status["Tgid"]))
                task.group = group
                self.group_exits[group] = arguments[0] & 255
            self.termination_requests.append(
                {
                    "process_ref": "process-" + str(pid),
                    "syscall": number,
                    "exit": arguments[0] & 255,
                    "status": self.safe_process_status(pid),
                }
            )
        if number in (42, 49):  # connect, bind
            descriptor = task.descriptors.get(arguments[0])
            if descriptor is None:
                write_private(
                    self.record_path.with_name(
                        self.record_path.stem + "-descriptor-fault.json"
                    ),
                    encode(
                        {
                            "reason": "unobserved_socket_descriptor",
                            "process_ref": "process-" + str(pid),
                            "syscall": number,
                            "descriptor": arguments[0],
                            "recent_events": list(self.descriptor_events),
                        }
                    ),
                    producer="supervisor",
                )
            require(descriptor is not None, "unobserved_socket_descriptor")
            assert descriptor is not None
            kind, address = self.address(pid, arguments[1], arguments[2])
            if (
                descriptor.socket.family in (socket.AF_INET, socket.AF_INET6)
                and descriptor.socket.socket_type == socket.SOCK_DGRAM
            ):
                require(
                    number == 42 and address in ("127.0.0.1:53", "::1:53"),
                    "unowned_datagram_endpoint",
                )
                # A UDP connect selects a private DNS destination; it neither
                # creates a plugin connection nor proves any server receipt.
                kind = "isolated_dns"
            descriptor.socket.kind = kind
            descriptor.socket.address = address
            if number == 42:
                require(len(self.ipc_calls) < 128, "socket_observation_limit")
                task.connection_record = {
                    "kind": kind,
                    "process_ref": "process-" + str(pid),
                    "descriptor": arguments[0],
                    "address": address,
                    "result": None,
                }
                self.ipc_calls.append(task.connection_record)
                if kind == "plugin":
                    self.connections += 1
                    self.journal.event(
                        "ipc_open", connection="plugin-" + str(self.connections)
                    )
            self.constrain()

    def syscall_exit(self, pid: int, result: int) -> None:
        task = self.tasks[pid]
        pending, task.pending = task.pending, None
        closing, task.closing = task.closing, None
        if pending is not None and pending[0] in (
            3,
            32,
            33,
            41,
            42,
            43,
            49,
            53,
            72,
            288,
            292,
            436,
        ):
            self.descriptor_events.append(
                {
                    "phase": "exit",
                    "process_ref": "process-" + str(pid),
                    "syscall": pending[0],
                    "argument0": pending[1][0],
                    "result": result,
                }
            )
        if (
            pending is not None
            and pending[0] == 42
            and task.connection_record is not None
        ):
            task.connection_record["result"] = result
            task.connection_record = None
        if pending is None or result < 0:
            return
        number, args = pending
        table = task.descriptors
        if number == 41:  # socket
            require(
                args[0] in (socket.AF_UNIX, socket.AF_INET, socket.AF_INET6),
                "socket_family",
            )
            self.socket_serial += 1
            item = PluginSocket(
                self.socket_serial,
                args[0],
                "plugin" if args[0] == socket.AF_UNIX else "unclassified",
                socket_type=args[1] & 15,
            )
            table[result] = SocketDescriptor(item, bool(args[1] & socket.SOCK_CLOEXEC))
        elif number in (43, 288):  # accept, accept4
            listener = table.get(args[0])
            require(listener is not None, "unobserved_plugin_listener")
            assert listener is not None
            self.socket_serial += 1
            item = PluginSocket(
                self.socket_serial,
                listener.socket.family,
                listener.socket.kind,
                listener.socket.address,
            )
            table[result] = SocketDescriptor(
                item, number == 288 and bool(args[3] & socket.SOCK_CLOEXEC)
            )
        elif number == 53:  # socketpair
            require(args[0] == socket.AF_UNIX, "socketpair_family")
            raw = self.memory(pid, args[3], 8)
            for offset in (0, 4):
                self.socket_serial += 1
                descriptor_fd = int.from_bytes(raw[offset : offset + 4], "little")
                table[descriptor_fd] = SocketDescriptor(
                    PluginSocket(
                        self.socket_serial, socket.AF_UNIX, "plugin", "socketpair"
                    ),
                    bool(args[1] & socket.SOCK_CLOEXEC),
                )
            self.connections += 1
            self.journal.event("ipc_open", connection="plugin-" + str(self.connections))
        elif number == 3:  # close
            require(closing is not None, "unobserved_close_entry")
            assert closing is not None
            entry_table, descriptor = closing
            # Another shared-table thread can reuse the kernel FD before this
            # close exit is delivered. Remove only its entry-time identity.
            if descriptor is not None and entry_table.get(args[0]) is descriptor:
                del entry_table[args[0]]
            if descriptor is not None and descriptor.socket.kind == "plugin":
                self.journal.event("ipc_close")
        elif number in (32, 33, 292):  # dup, dup2, dup3
            descriptor = table.get(args[0])
            if descriptor is not None:
                table[result] = SocketDescriptor(
                    descriptor.socket, number == 292 and bool(args[2] & os.O_CLOEXEC)
                )
            else:
                table.pop(result, None)
        elif number == 72:  # fcntl
            descriptor = table.get(args[0])
            if descriptor is not None:
                if args[1] in (0, 1030):
                    table[result] = SocketDescriptor(descriptor.socket, args[1] == 1030)
                elif args[1] == 2:
                    descriptor.cloexec = bool(args[2] & 1)
        elif number == 436:  # close_range
            if args[2] & 2:
                task.descriptors = {
                    fd: SocketDescriptor(value.socket, value.cloexec)
                    for fd, value in table.items()
                }
                table = task.descriptors
            for fd in list(table):
                if args[0] <= fd <= args[1]:
                    if args[2] & 4:
                        table[fd].cloexec = True
                    else:
                        del table[fd]
        self.constrain()

    def execute_event(self, pid: int) -> None:
        from contract import EXECUTABLE_HASHES, sha256

        executable = Path(f"/proc/{pid}/exe")
        binary_hash = sha256(executable.read_bytes())
        require(
            binary_hash in EXECUTABLE_HASHES.values(),
            "unqualified_descendant_executable",
        )
        self.exec_records.append(
            {"process_ref": "process-" + str(pid), "executable_sha256": binary_hash}
        )
        task = self.tasks[pid]
        task.descriptors = {
            fd: value for fd, value in task.descriptors.items() if not value.cloexec
        }
        self.journal.event("process_start", "start")

    def run(self) -> tuple[int, Record]:
        _, status_value = os.waitpid(self.root_pid, os.WUNTRACED)
        require(os.WIFSTOPPED(status_value), "ptrace_start_barrier")
        options = 1 | 2 | 4 | 8 | 16 | 64 | 0x100000
        self.tasks[self.root_pid].state = "stopped"
        self.tasks[self.root_pid].group = int(
            string(self.safe_process_status(self.root_pid)["Tgid"])
        )
        self.ptrace(0x4200, self.root_pid, data=options)
        self.ptrace(24, self.root_pid)
        self.tasks[self.root_pid].state = "running"
        root_exit: int | None = None
        pending_stops: dict[int, int] = {}
        ordering: list[JSON] = []
        while self.tasks:
            require(time.monotonic() < self.deadline, "traced_command_deadline")
            pending_pid = next(
                (candidate for candidate in pending_stops if candidate in self.tasks),
                None,
            )
            if pending_pid is None:
                pid, status_value = os.waitpid(-1, 0x40000000)
            else:
                pid, status_value = pending_pid, pending_stops.pop(pending_pid)
            if pid not in self.tasks:
                pending_exit = (
                    pending_stops.get(pid) == signal.SIGSTOP << 8 | 0x7F
                    and os.WIFSTOPPED(status_value)
                    and os.WSTOPSIG(status_value) == signal.SIGTRAP
                    and status_value >> 16 == 6
                )
                if pending_exit:
                    # do_exit supersedes this auto-attached child's initial stop.
                    # Queue only; the parent's creation event must still prove
                    # ownership before any ptrace, metadata read or resumption.
                    pending_stops[pid] = status_value
                    ordering.append(
                        {
                            "process_ref": "process-" + str(pid),
                            "state": "exit_awaiting_parent_event",
                        }
                    )
                    continue
                initial_stop = (
                    # Every other unknown status retains the strict rejection.
                    os.WIFSTOPPED(status_value)
                    and os.WSTOPSIG(status_value) == signal.SIGSTOP
                    and pid not in pending_stops
                    and len(pending_stops) < 64
                )
                if not initial_stop:
                    # Preserve bounded kernel metadata before the unchanged
                    # ownership rejection in the already declared trace path.
                    # This incomplete record cannot certify a successful reap.
                    # Do not inspect or resume the unproven task.
                    try:
                        write_private(
                            self.record_path,
                            encode(
                                {
                                    "process_ref": "process-" + str(pid),
                                    "wait_status": status_value,
                                    "all_tracees_reaped": False,
                                    "root_exit_observed": root_exit,
                                    "pending_count": len(pending_stops),
                                    "pending_stops": [
                                        {
                                            "process_ref": "process-" + str(key),
                                            "status": value,
                                        }
                                        for key, value in list(pending_stops.items())[
                                            :64
                                        ]
                                    ],
                                    "task_count": len(self.tasks),
                                    "task_states": {
                                        str(key): value.state
                                        for key, value in list(self.tasks.items())[:64]
                                    },
                                    "recent_stops": list(self.recent_stops),
                                    "observed_exits": self.exit_records[-64:],
                                    "kernel_child_ordering": ordering[-64:],
                                }
                            ),
                            producer="supervisor",
                        )
                    except (OSError, Invalid) as exc:
                        raise Invalid("unowned_trace_event") from exc
                require(initial_stop, "unowned_trace_event")
                # Linux may report the auto-attached child's stop before its parent's
                # clone event. Keep it stopped until that kernel event proves ownership.
                pending_stops[pid] = status_value
                ordering.append(
                    {
                        "process_ref": "process-" + str(pid),
                        "state": "awaiting_parent_event",
                    }
                )
                continue
            if os.WIFEXITED(status_value) or os.WIFSIGNALED(status_value):
                code = os.waitstatus_to_exitcode(status_value)
                self.exit_records.append(
                    {
                        "process_ref": "process-" + str(pid),
                        "exit": code if code >= 0 else None,
                        "signal": -code if code < 0 else None,
                    }
                )
                if pid == self.root_pid:
                    root_exit = code
                del self.tasks[pid]
                self.journal.event("process_reaped")
                continue
            require(os.WIFSTOPPED(status_value), "unknown_process_status")
            require(
                self.tasks[pid].state != "exit_wait" or status_value >> 16 == 6,
                "group_exit_transition_not_terminal",
            )
            if self.tasks[pid].group is None:
                self.tasks[pid].group = int(
                    string(self.safe_process_status(pid)["Tgid"])
                )
            self.tasks[pid].state = "stopped"
            observed_pending = self.tasks[pid].pending
            self.recent_stops.append(
                {
                    "pid": pid,
                    "status": status_value,
                    "pending_syscall": observed_pending[0]
                    if observed_pending
                    else None,
                }
            )
            stop = os.WSTOPSIG(status_value)
            event = status_value >> 16
            deliver_signal = 0
            try:
                if event in (1, 2, 3):
                    child = ctypes.c_ulong()
                    self.ptrace(0x4201, pid, data=ctypes.addressof(child))
                    parent = self.tasks[pid]
                    flags = 0
                    if parent.pending is not None:
                        number, args = parent.pending
                        if number == 56:
                            flags = args[0]
                        elif number == 435:
                            flags = int.from_bytes(
                                self.memory(pid, args[0], 8), "little"
                            )
                    descriptors = (
                        parent.descriptors
                        if flags & 0x400
                        else {
                            fd: SocketDescriptor(value.socket, value.cloexec)
                            for fd, value in parent.descriptors.items()
                        }
                    )
                    require(child.value not in self.tasks, "duplicate_trace_child")
                    self.tasks[child.value] = TraceTask(descriptors)
                    ordering.append(
                        {
                            "process_ref": "process-" + str(child.value),
                            "state": "kernel_parent_confirmed",
                        }
                    )
                    self.journal.event("process_start", "start")
                elif event == 4:
                    self.execute_event(pid)
                elif event == 6:
                    preview = ctypes.c_ulong()
                    self.ptrace(0x4201, pid, data=ctypes.addressof(preview))
                    self.recent_stops.append(
                        {"pid": pid, "exit_preview": preview.value}
                    )
                    # Only the subsequent terminal wait status proves reap.
                elif stop == signal.SIGTRAP | 0x80:
                    information = ctypes.create_string_buffer(88)
                    size = self.ptrace(
                        0x420E, pid, address=88, data=ctypes.addressof(information)
                    )
                    raw = information.raw
                    if (
                        size == 24
                        and raw[0] == 0
                        and int.from_bytes(raw[4:8], "little") == 0xC000003E
                    ):
                        metadata = self.stopped_kernel_metadata(pid)
                        signal_metadata = mapping(metadata.get("signal"))
                        if (
                            signal_metadata.get("returned") == 0
                            and signal_metadata.get("signal_code")
                            == (signal.SIGTRAP | (6 << 8))
                            and self.await_group_exit(pid, 0x420E)
                        ):
                            # The kernel reports an EXIT stop, not a terminal
                            # wait. Resume it before awaiting the actual exit.
                            # A raced ESRCH still uses the observed group-exit
                            # path; neither outcome manufactures a reap.
                            self.tasks[pid].state = "stopped"
                            self.ptrace(24, pid)
                            self.tasks[pid].state = "running"
                            continue
                    if size < 33 or int.from_bytes(raw[4:8], "little") != 0xC000003E:
                        write_private(
                            self.record_path.with_name(
                                self.record_path.stem + "-abi.json"
                            ),
                            encode(
                                {
                                    "returned_size": size,
                                    "operation": raw[0],
                                    "architecture": int.from_bytes(raw[4:8], "little"),
                                    "process_ref": "process-" + str(pid),
                                    "status": self.safe_process_status(pid),
                                    "kernel_stop": self.stopped_kernel_metadata(pid),
                                    "termination_requests": self.termination_requests,
                                    "recent_stops": list(self.recent_stops),
                                    "exit_transitions": self.exit_transitions,
                                }
                            ),
                            producer="supervisor",
                        )
                        raise Invalid("syscall_abi")
                    if raw[0] == 1:
                        require(size >= 80, "syscall_entry_size")
                        number = int.from_bytes(raw[24:32], "little")
                        args = tuple(
                            int.from_bytes(raw[offset : offset + 8], "little")
                            for offset in range(32, 80, 8)
                        )
                        self.syscall_entry(pid, number, args)
                    elif raw[0] == 2:
                        self.syscall_exit(
                            pid, int.from_bytes(raw[24:32], "little", signed=True)
                        )
                    else:
                        raise Invalid("syscall_observation_missing")
                elif stop != signal.SIGSTOP:
                    deliver_signal = stop
                self.ptrace(24, pid, data=deliver_signal)
                self.tasks[pid].state = "running"
            except TraceExitPending:
                continue

        require(
            root_exit is not None and self.active_sockets() == 0 and not pending_stops,
            "trace_lifetime",
        )
        record: Record = {
            "plugin_connections": self.connections,
            "peak_plugin_sockets": self.peak,
            "all_tracees_reaped": True,
            "execs": self.exec_records,
            "exits": self.exit_records,
            "client_internal_observation": "not_claimed",
            "kernel_child_ordering": ordering,
            "kernel_exit_transitions": self.exit_transitions,
            "ipc_calls": [cast(JSON, item) for item in self.ipc_calls],
        }
        write_private(self.record_path, encode(record), producer="supervisor")
        assert root_exit is not None
        return root_exit, record


def start_fixed_engine(
    configuration: Record,
    command: str,
    environment: dict[str, str],
    stdout_fd: int,
    stderr_fd: int,
) -> int:
    """Spawn the same fixed worker entry; no caller-selected executable or argv."""
    packet = dict(configuration)
    packet.update({"mode": "engine", "command_id": command})
    from contract import (
        B2_CASES,
        B2U_CASES,
        C5_CASES,
        b2_command,
        b2u_command,
        c5_command,
        lifecycle_command,
        packet_suite,
        selected_suite,
    )

    case = string(packet["case_id"])
    if "suite" in packet and case not in ("LC", *C5_CASES, *B2_CASES, *B2U_CASES):
        packet["checkpoint_id"] = (
            "Q0_probe"
            if command == "ipc_probe"
            else None
            if command == "stubborn"
            else case + "_" + command
        )
    if "suite" in packet:
        suite = selected_suite(packet["suite"])
        if suite.c5 or suite.key_material:
            packet["stage_id"] = (
                b2u_command(packet["checkpoint_id"]).stage
                if suite.b2u and case in B2U_CASES
                else b2_command(packet["checkpoint_id"]).stage
                if case in B2_CASES
                else c5_command(packet["checkpoint_id"]).stage
                if case in C5_CASES
                else lifecycle_command(packet["checkpoint_id"]).stage
                if case == "LC"
                else None
            )
    packet_suite(packet)
    read_fd, write_fd = os.pipe()
    try:
        copy_fd = fcntl.fcntl(read_fd, fcntl.F_DUPFD_CLOEXEC, 40)
    except BaseException:
        os.close(read_fd)
        os.close(write_fd)
        raise
    try:
        actions = [
            (os.POSIX_SPAWN_DUP2, copy_fd, 3),
            (os.POSIX_SPAWN_DUP2, 4, 4),
            (os.POSIX_SPAWN_DUP2, 5, 5),
            (os.POSIX_SPAWN_DUP2, stdout_fd, 1),
            (os.POSIX_SPAWN_DUP2, stderr_fd, 2),
            (os.POSIX_SPAWN_OPEN, 0, "/dev/null", os.O_RDONLY, 0),
        ]
        pid = os.posix_spawn(
            "/toolchain/python/bin/python3.13",
            ["/toolchain/python/bin/python3.13", "-I", "-B", "/proof/worker.py"],
            environment,
            file_actions=actions,
            setsigmask=(),
        )
        raw = encode(packet)
        require(
            len(raw) <= 65536 and os.write(write_fd, raw) == len(raw),
            "engine_packet_write",
        )
        return pid
    finally:
        os.close(read_fd)
        os.close(write_fd)
        os.close(copy_fd)
